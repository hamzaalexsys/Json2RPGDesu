"""
Base agent class with ReAct pattern and self-healing capabilities.

All specialized agents inherit from this base class.
"""

import asyncio
import hashlib
import uuid
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List, Type

from pydantic import BaseModel, ValidationError

from compiler.config import get_config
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
                            stream=False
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

