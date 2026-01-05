"""
Base agent class with ReAct pattern and self-healing capabilities.

All specialized agents inherit from this base class.

Enhanced with:
- Truncation continuation: When LLM output is truncated, request continuation
- Per-agent token configuration
- Improved JSON repair for truncated responses
"""

import asyncio
import hashlib
import re
import uuid
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List, Type, Tuple

from pydantic import BaseModel, ValidationError

from compiler.config import get_config, LLMConfig
from compiler.llm.client import LLMClient, LLMResponse
from compiler.llm.response_parser import ResponseParser, extract_json

# Import logging with fallback
try:
    from compiler.logging_config import get_logger
    from compiler.error_logging import (
        log_exception,
        log_agent_error,
        log_parsing_error,
        log_validation_error,
        log_operation_start,
        log_operation_success,
        log_operation_failure,
        _format_value
    )
    logger = get_logger(__name__)
except ImportError:
    import logging
    logger = logging.getLogger(__name__)


@dataclass
class AgentResult:
    """Result from an agent execution."""
    success: bool
    data: Optional[Any] = None
    error: Optional[str] = None
    raw_response: Optional[str] = None
    retries: int = 0
    duration_ms: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __bool__(self) -> bool:
        return self.success


class BaseAgent(ABC):
    """
    Base class for all LLM agents.
    
    Provides:
    - Prompt loading from files
    - ReAct pattern support
    - Self-healing (retry with error feedback)
    - Response parsing and validation
    - Generation logging
    
    Subclasses must implement:
    - agent_name: str property
    - _process_response: method to handle LLM response
    
    Example:
        class MyAgent(BaseAgent):
            @property
            def agent_name(self) -> str:
                return "my_agent"
            
            async def _process_response(self, response, context):
                # Process and validate the response
                return extract_json(response.content)
    """
    
    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        max_retries: int = 3,
        output_model: Optional[Type[BaseModel]] = None
    ):
        """
        Initialize the agent.
        
        Args:
            llm_client: Optional LLM client. Creates new one if not provided.
            max_retries: Maximum retry attempts on failure
            output_model: Optional Pydantic model for output validation
        """
        self._client = llm_client
        self._owns_client = llm_client is None
        self._max_retries = max_retries
        self._output_model = output_model
        self._parser = ResponseParser()
        self._system_prompt: Optional[str] = None
    
    @property
    @abstractmethod
    def agent_name(self) -> str:
        """Return the agent's name for logging and prompt loading."""
        pass
    
    @property
    def client(self) -> LLMClient:
        """Get the LLM client."""
        if self._client is None:
            self._client = LLMClient()
        return self._client
    
    async def close(self) -> None:
        """Close resources."""
        if self._owns_client and self._client:
            await self._client.close()
    
    async def __aenter__(self) -> "BaseAgent":
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.close()
    
    def _load_system_prompt(self) -> str:
        """Load the system prompt from file."""
        if self._system_prompt is not None:
            return self._system_prompt
        
        # Try to load from prompts directory
        prompt_path = Path(__file__).parent.parent / "llm" / "prompts" / f"{self.agent_name}.txt"
        
        if prompt_path.exists():
            self._system_prompt = prompt_path.read_text(encoding='utf-8')
            logger.debug(f"Loaded prompt for {self.agent_name} from {prompt_path}")
        else:
            # Provide a default prompt
            self._system_prompt = self._get_default_prompt()
            logger.warning(f"Using default prompt for {self.agent_name}")
        
        return self._system_prompt
    
    def _get_default_prompt(self) -> str:
        """Get default system prompt. Override in subclasses."""
        return f"You are a {self.agent_name} agent. Respond with valid JSON."
    
    def _build_user_prompt(self, context: Dict[str, Any]) -> str:
        """
        Build the user prompt from context.
        
        Override in subclasses for custom prompt building.
        
        Args:
            context: Context data for the prompt
            
        Returns:
            User prompt string
        """
        # Default implementation: format context as JSON-like structure
        parts = []
        for key, value in context.items():
            if isinstance(value, (dict, list)):
                import json
                parts.append(f"{key.upper()}:\n{json.dumps(value, indent=2)}")
            else:
                parts.append(f"{key.upper()}: {value}")
        
        return "\n\n".join(parts)
    
    def _repair_truncated_json(self, text: str) -> str:
        """
        Attempt to repair truncated JSON by closing open brackets.
        
        This is a best-effort repair for when LLM output is cut off due to max_tokens.
        """
        if not text:
            return text
        
        # Try to find the JSON part
        json_match = re.search(r'```json\s*(.*?)(?:```|$)', text, re.DOTALL)
        if json_match:
            json_text = json_match.group(1)
        elif text.strip().startswith('{') or text.strip().startswith('['):
            json_text = text.strip()
        else:
            return text
        
        # Count open brackets
        open_braces = json_text.count('{') - json_text.count('}')
        open_brackets = json_text.count('[') - json_text.count(']')
        
        # Only repair if brackets are unbalanced
        if open_braces <= 0 and open_brackets <= 0:
            return text
        
        logger.debug(f"[Agent:{self.agent_name}] Repairing truncated JSON: {open_braces} braces, {open_brackets} brackets to close")
        
        # Try to close at a reasonable point (after a comma or colon)
        repair_point = len(json_text)
        for i in range(len(json_text) - 1, max(0, len(json_text) - 100), -1):
            if json_text[i] in ',:"\'':
                # Find a good cut point
                if json_text[i] == ',':
                    repair_point = i
                    break
                elif json_text[i] == ':':
                    # We're in the middle of a value, add a placeholder
                    repair_point = i + 1
                    break
        
        # Truncate at repair point
        repaired = json_text[:repair_point]
        
        # Remove trailing incomplete values (after last comma)
        last_comma = repaired.rfind(',')
        if last_comma > repaired.rfind('}') and last_comma > repaired.rfind(']'):
            repaired = repaired[:last_comma]
        
        # Close brackets
        repaired += ']' * open_brackets
        repaired += '}' * open_braces
        
        # Wrap back in code block if original had it
        if '```json' in text:
            return f"```json\n{repaired}\n```"
        
        return repaired
    
    async def _handle_truncation_with_continuation(
        self,
        partial_response: str,
        system_prompt: str,
        original_user_prompt: str
    ) -> Tuple[str, bool]:
        """
        Handle truncated response by requesting continuation from LLM.
        
        Args:
            partial_response: The truncated response
            system_prompt: Original system prompt
            original_user_prompt: Original user prompt
            
        Returns:
            Tuple of (merged_response, was_continued)
        """
        config = get_config()
        
        if not config.llm.enable_continuation:
            logger.debug(f"[Agent:{self.agent_name}] Continuation disabled, using JSON repair only")
            return self._repair_truncated_json(partial_response), False
        
        logger.info(f"[Agent:{self.agent_name}] Response truncated, attempting continuation...")
        
        full_response = partial_response
        continuation_count = 0
        max_continuations = config.llm.max_continuations
        
        while continuation_count < max_continuations:
            continuation_count += 1
            
            # Build continuation prompt
            continuation_prompt = self._build_continuation_prompt(
                full_response, original_user_prompt
            )
            
            logger.info(f"[Agent:{self.agent_name}] Requesting continuation {continuation_count}/{max_continuations}")
            
            try:
                async with self.client as client:
                    cont_response = await client.generate(
                        system_prompt=system_prompt,
                        user_prompt=continuation_prompt,
                        max_tokens=config.llm.get_max_tokens_for_agent(self.agent_name),
                        stream=True
                    )
                
                if not cont_response.content:
                    logger.warning(f"[Agent:{self.agent_name}] Empty continuation response")
                    break
                
                # Merge responses
                full_response = self._merge_responses(full_response, cont_response.content)
                
                logger.debug(f"[Agent:{self.agent_name}] Merged response: {len(full_response)} chars")
                
                # Check if still truncated
                if cont_response.finish_reason != "length":
                    logger.info(f"[Agent:{self.agent_name}] Continuation complete after {continuation_count} continuations")
                    return full_response, True
                
                logger.warning(f"[Agent:{self.agent_name}] Continuation also truncated, continuing...")
                
            except Exception as e:
                logger.error(f"[Agent:{self.agent_name}] Continuation failed: {e}")
                break
        
        # If we've exhausted continuations, try to repair what we have
        if continuation_count >= max_continuations:
            logger.warning(f"[Agent:{self.agent_name}] Max continuations ({max_continuations}) reached, repairing result")
        
        return self._repair_truncated_json(full_response), continuation_count > 0
    
    def _build_continuation_prompt(
        self,
        partial_response: str,
        original_prompt: str
    ) -> str:
        """Build a prompt to request continuation of truncated response."""
        # Get the last portion of the partial response for context
        last_chars = 1000
        context_end = partial_response[-last_chars:] if len(partial_response) > last_chars else partial_response
        
        return f"""Your previous response was TRUNCATED due to length limits. Continue EXACTLY from where you left off.

ORIGINAL TASK:
{original_prompt[:2000]}...

YOUR TRUNCATED RESPONSE ENDED WITH:
```
{context_end}
```

IMPORTANT INSTRUCTIONS:
1. Continue EXACTLY from where the response was cut off
2. Do NOT repeat content already provided
3. Do NOT add any preamble like "Here is the continuation"
4. Output ONLY the raw continuation JSON/content
5. Make sure to properly close all JSON brackets/braces

CONTINUE FROM THE CUT-OFF POINT:"""
    
    def _merge_responses(self, partial: str, continuation: str) -> str:
        """
        Merge a partial response with its continuation.
        
        Handles JSON merging by finding the cut point and joining.
        """
        # Clean up continuation (remove markdown fences if present at start)
        continuation = continuation.strip()
        if continuation.startswith("```json"):
            continuation = continuation[7:]
        elif continuation.startswith("```"):
            continuation = continuation[3:]
        if continuation.endswith("```"):
            continuation = continuation[:-3]
        continuation = continuation.strip()
        
        # Extract JSON part from partial
        json_match = re.search(r'```json\s*(.*?)$', partial, re.DOTALL)
        if json_match:
            partial_json = json_match.group(1)
            prefix = partial[:json_match.start()] + "```json\n"
        elif partial.strip().startswith('{') or partial.strip().startswith('['):
            partial_json = partial.strip()
            prefix = ""
        else:
            # No JSON detected, just concatenate
            return partial + continuation
        
        # Remove any trailing incomplete parts from partial
        # Find where we can safely join (after a complete value)
        safe_point = len(partial_json)
        
        # Look for last complete JSON value (ends with ", " or "} " or "] ")
        for i in range(len(partial_json) - 1, max(0, len(partial_json) - 200), -1):
            if partial_json[i] == ',' or partial_json[i] in ']}':
                safe_point = i + 1
                break
            elif partial_json[i] == '"':
                # Might be end of string value, check if followed by comma/bracket
                if i < len(partial_json) - 1 and partial_json[i + 1] in ',]}':
                    safe_point = i + 2
                    break
        
        # Trim partial to safe point
        partial_json = partial_json[:safe_point]
        
        # Trim continuation start if it overlaps
        # Look for overlap of up to 100 chars
        for overlap_len in range(min(100, len(partial_json), len(continuation)), 0, -1):
            if partial_json[-overlap_len:] == continuation[:overlap_len]:
                continuation = continuation[overlap_len:]
                break
        
        # Join
        merged = partial_json.rstrip() + continuation
        
        # Wrap in code block if original had it
        if prefix:
            return prefix + merged + "\n```"
        
        return merged
    
    def _get_max_tokens(self) -> int:
        """Get the max_tokens setting for this agent."""
        config = get_config()
        return config.llm.get_max_tokens_for_agent(self.agent_name)
    
    def _build_system_prompt(self, context: Dict[str, Any]) -> str:
        """Build the system prompt. Override in subclasses if needed."""
        return self._load_system_prompt()
    
    async def execute(self, context: Dict[str, Any]) -> AgentResult:
        """
        Execute the agent with the given context.
        
        Args:
            context: Context data for generation
            
        Returns:
            AgentResult with success status and data
        """
        start_time = datetime.now()
        input_hash = hashlib.md5(str(context).encode()).hexdigest()[:16]
        
        log_operation_start(
            f"Agent execute: {self.agent_name}",
            input_hash=input_hash,
            context_keys=list(context.keys()),
            max_retries=self._max_retries
        )
        
        logger.info(f"[Agent:{self.agent_name}] Starting execution (hash={input_hash})")
        logger.debug(f"[Agent:{self.agent_name}] Context preview: {_format_value(context, max_length=200)}")
        
        # Load prompts with error handling
        try:
            system_prompt = self._load_system_prompt()
            logger.debug(f"[Agent:{self.agent_name}] System prompt: {len(system_prompt)} chars")
        except Exception as e:
            log_exception(
                title=f"Failed to load system prompt for {self.agent_name}",
                exception=e,
                context={"prompt_path": f"{self.agent_name}.txt"}
            )
            system_prompt = self._get_default_prompt()
            logger.warning(f"[Agent:{self.agent_name}] Using fallback default prompt")
        
        try:
            user_prompt = self._build_user_prompt(context)
            logger.debug(f"[Agent:{self.agent_name}] User prompt: {len(user_prompt)} chars")
        except Exception as e:
            log_exception(
                title=f"Failed to build user prompt for {self.agent_name}",
                exception=e,
                context={"context_keys": list(context.keys())}
            )
            return AgentResult(
                success=False,
                error=f"Failed to build prompt: {repr(e)}: {str(e)}",
                raw_response=None,
                retries=0,
                duration_ms=0,
                metadata={"input_hash": input_hash}
            )
        
        last_error = None
        last_exception = None
        raw_response = None
        
        for attempt in range(self._max_retries):
            attempt_start = datetime.now()
            
            try:
                # Add error feedback if retrying
                if last_error and attempt > 0:
                    logger.info(f"[Agent:{self.agent_name}] Retry {attempt + 1}/{self._max_retries} with error feedback")
                    logger.debug(f"[Agent:{self.agent_name}] Previous error: {last_error[:200]}")
                    user_prompt = self._add_error_feedback(user_prompt, last_error, raw_response)
                
                # Call LLM
                logger.debug(f"[Agent:{self.agent_name}] Calling LLM (attempt {attempt + 1}/{self._max_retries})...")
                
                try:
                    async with self.client as client:
                        response = await client.generate(
                            system_prompt=system_prompt,
                            user_prompt=user_prompt,
                            stream=True  # Enable streaming to show progress and avoid timeouts
                        )
                except Exception as llm_error:
                    elapsed_attempt = int((datetime.now() - attempt_start).total_seconds() * 1000)
                    log_agent_error(
                        agent_name=self.agent_name,
                        operation="LLM generation",
                        exception=llm_error,
                        attempt=attempt + 1,
                        input_data={"system_len": len(system_prompt), "user_len": len(user_prompt)},
                        llm_response=raw_response,
                        max_tries=self._max_retries
                    )
                    last_exception = llm_error
                    last_error = f"LLM error: {type(llm_error).__name__}: {str(llm_error) or 'No error message'}"
                    raise
                
                raw_response = response.content
                logger.debug(f"[Agent:{self.agent_name}] Got response: {len(raw_response)} chars")
                logger.debug(f"[Agent:{self.agent_name}] Response preview: {raw_response[:200]}...")
                
                # Check for truncated response
                if response.finish_reason == "length":
                    logger.warning(f"[Agent:{self.agent_name}] Response was TRUNCATED (finish_reason=length). "
                                   f"Output may be incomplete. Attempting continuation...")
                    
                    # Try continuation first, then repair
                    raw_response, was_continued = await self._handle_truncation_with_continuation(
                        raw_response, system_prompt, user_prompt
                    )
                    response.content = raw_response
                    
                    if was_continued:
                        logger.info(f"[Agent:{self.agent_name}] Response continued successfully: {len(raw_response)} chars")
                    else:
                        logger.warning(f"[Agent:{self.agent_name}] Response repaired (not continued): {len(raw_response)} chars")
                
                # Process response
                logger.debug(f"[Agent:{self.agent_name}] Processing response...")
                try:
                    result = await self._process_response(response, context)
                except Exception as process_error:
                    elapsed_attempt = int((datetime.now() - attempt_start).total_seconds() * 1000)
                    log_parsing_error(
                        operation=f"{self.agent_name}._process_response",
                        data=raw_response[:500] if raw_response else "No data",
                        exception=process_error,
                        context={"attempt": attempt + 1}
                    )
                    last_exception = process_error
                    last_error = f"Processing error: {type(process_error).__name__}: {str(process_error) or 'No error message'}"
                    raise
                
                # Validate with Pydantic if model specified
                if self._output_model and result is not None:
                    logger.debug(f"[Agent:{self.agent_name}] Validating output with {self._output_model.__name__}")
                    try:
                        result = self._validate_output(result)
                    except ValidationError as validation_error:
                        elapsed_attempt = int((datetime.now() - attempt_start).total_seconds() * 1000)
                        log_validation_error(
                            model_name=self._output_model.__name__,
                            data=result,
                            exception=validation_error,
                            context={"attempt": attempt + 1}
                        )
                        last_exception = validation_error
                        last_error = f"Validation error: {type(validation_error).__name__}: {str(validation_error) or 'Validation failed without message'}"
                        raise
                
                duration = int((datetime.now() - start_time).total_seconds() * 1000)
                
                log_operation_success(
                    f"Agent execute: {self.agent_name}",
                    duration_ms=duration,
                    retries=attempt,
                    output_type=type(result).__name__,
                    output_size=len(str(result)) if result else 0
                )
                
                logger.info(f"[Agent:{self.agent_name}] Success in {duration}ms (retries={attempt})")
                
                return AgentResult(
                    success=True,
                    data=result,
                    raw_response=raw_response,
                    retries=attempt,
                    duration_ms=duration,
                    metadata={"input_hash": input_hash}
                )
                
            except ValidationError as e:
                elapsed_attempt = int((datetime.now() - attempt_start).total_seconds() * 1000)
                log_validation_error(
                    model_name=self._output_model.__name__ if self._output_model else "unknown",
                    data=raw_response[:500] if raw_response else "No data",
                    exception=e,
                    context={"agent": self.agent_name, "attempt": attempt + 1}
                )
                last_exception = e
                last_error = f"Validation error: {type(e).__name__}: {str(e) or 'Validation failed'}"
                logger.warning(f"[Agent:{self.agent_name}] Validation error (attempt {attempt + 1}): {last_error}")
                
                if attempt == self._max_retries - 1:
                    logger.error(f"[Agent:{self.agent_name}] Validation errors: {e.errors()}")
                
            except Exception as e:
                elapsed_attempt = int((datetime.now() - attempt_start).total_seconds() * 1000)
                log_agent_error(
                    agent_name=self.agent_name,
                    operation="execute",
                    exception=e,
                    attempt=attempt + 1,
                    input_data={"context_keys": list(context.keys())},
                    llm_response=raw_response[:500] if raw_response else None,
                    max_tries=self._max_retries
                )
                last_exception = e
                last_error = f"{type(e).__name__}: {str(e) or 'No error message'}"
                logger.warning(f"[Agent:{self.agent_name}] Error (attempt {attempt + 1}): {last_error}")
        
        duration = int((datetime.now() - start_time).total_seconds() * 1000)
        
        log_operation_failure(
            f"Agent execute: {self.agent_name}",
            last_exception or Exception("Unknown error"),
            duration,
            attempts=self._max_retries,
            final_error=last_error
        )
        
        logger.error(f"[Agent:{self.agent_name}] Failed after {self._max_retries} attempts in {duration}ms: {last_error}")
        
        return AgentResult(
            success=False,
            error=last_error,
            raw_response=raw_response,
            retries=self._max_retries,
            duration_ms=duration,
            metadata={"input_hash": input_hash}
        )
    
    @abstractmethod
    async def _process_response(
        self,
        response: LLMResponse,
        context: Dict[str, Any]
    ) -> Optional[Any]:
        """
        Process the LLM response.
        
        Args:
            response: LLM response object
            context: Original context
            
        Returns:
            Processed data or None
        """
        pass
    
    def _validate_output(self, data: Any) -> Any:
        """Validate output against Pydantic model."""
        if self._output_model is None:
            return data
        
        if isinstance(data, dict):
            return self._output_model.model_validate(data)
        elif isinstance(data, list):
            return [self._output_model.model_validate(item) for item in data]
        
        return data
    
    def _add_error_feedback(
        self,
        original_prompt: str,
        error: str,
        previous_response: Optional[str]
    ) -> str:
        """Add error feedback for retry attempts."""
        feedback = f"\n\n[RETRY - Previous attempt failed]\nError: {error}\n"
        
        if previous_response:
            # Include truncated previous response for context
            truncated = previous_response[:500] + "..." if len(previous_response) > 500 else previous_response
            feedback += f"Previous response (truncated):\n{truncated}\n"
        
        feedback += "\nPlease fix the error and provide valid JSON output.\n"
        
        return original_prompt + feedback


class SimpleAgent(BaseAgent):
    """
    Simple agent that just extracts JSON from response.
    
    Useful for quick prototyping or simple extraction tasks.
    """
    
    def __init__(
        self,
        name: str,
        system_prompt: Optional[str] = None,
        **kwargs
    ):
        super().__init__(**kwargs)
        self._name = name
        if system_prompt:
            self._system_prompt = system_prompt
    
    @property
    def agent_name(self) -> str:
        return self._name
    
    async def _process_response(
        self,
        response: LLMResponse,
        context: Dict[str, Any]
    ) -> Optional[Any]:
        return extract_json(response.content)

