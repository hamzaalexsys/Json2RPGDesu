"""
Async LLM client for the Chutes API using DeepSeek-V3.2-TEE model.

Features:
- Async HTTP requests with aiohttp
- Streaming response handling
- Retry logic with exponential backoff
- JSON extraction from responses
- Comprehensive error logging
"""

import asyncio
import json
import time
import traceback
from dataclasses import dataclass
from typing import Optional, List, Dict, Any, AsyncIterator
import aiohttp

from compiler.config import get_config, LLMConfig

# Import logging with fallback
try:
    from compiler.logging_config import get_logger
    from compiler.error_logging import (
        log_network_error,
        log_operation_start,
        log_operation_success,
        log_operation_failure,
        log_timeout
    )
    logger = get_logger(__name__)
except ImportError:
    import logging
    logger = logging.getLogger(__name__)


@dataclass
class LLMResponse:
    """Represents a response from the LLM."""
    content: str
    finish_reason: str
    usage: Dict[str, int]
    raw_response: Dict[str, Any]
    
    @property
    def is_complete(self) -> bool:
        return self.finish_reason == "stop"


class LLMClient:
    """
    Async client for the Chutes AI LLM API.
    
    Example:
        async with LLMClient() as client:
            response = await client.generate(
                system_prompt="You are a helpful assistant.",
                user_prompt="Tell me a story."
            )
            print(response.content)
    """
    
    def __init__(self, config: Optional[LLMConfig] = None):
        """
        Initialize the LLM client.
        
        Args:
            config: Optional LLM configuration. Uses global config if not provided.
        """
        self.config = config or get_config().llm
        self._session: Optional[aiohttp.ClientSession] = None
    
    async def __aenter__(self) -> "LLMClient":
        """Async context manager entry."""
        await self._ensure_session()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit."""
        await self.close()
    
    async def _ensure_session(self) -> None:
        """Ensure aiohttp session exists."""
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=self.config.timeout)
            self._session = aiohttp.ClientSession(timeout=timeout)
    
    async def close(self) -> None:
        """Close the HTTP session."""
        if self._session and not self._session.closed:
            await self._session.close()
            self._session = None
    
    def _build_headers(self) -> Dict[str, str]:
        """Build request headers."""
        return {
            "Authorization": f"Bearer {self.config.api_token}",
            "Content-Type": "application/json"
        }
    
    def _build_messages(
        self,
        system_prompt: str,
        user_prompt: str,
        context: Optional[str] = None
    ) -> List[Dict[str, str]]:
        """Build the messages array for the API request."""
        messages = [{"role": "system", "content": system_prompt}]
        
        if context:
            messages.append({"role": "user", "content": f"Context:\n{context}"})
            messages.append({"role": "assistant", "content": "I understand the context. Please provide your request."})
        
        messages.append({"role": "user", "content": user_prompt})
        return messages
    
    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        context: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        stream: bool = False
    ) -> LLMResponse:
        """
        Generate a completion from the LLM.
        
        Args:
            system_prompt: The system prompt defining the assistant's role
            user_prompt: The user's request
            context: Optional additional context to include
            temperature: Override default temperature
            max_tokens: Override default max tokens
            stream: Whether to use streaming (returns full response after completion)
            
        Returns:
            LLMResponse with the generated content
        """
        start_time = time.time()
        
        log_operation_start(
            "LLM generate",
            model=self.config.model,
            stream=stream,
            system_chars=len(system_prompt),
            user_chars=len(user_prompt),
            context_chars=len(context) if context else 0
        )
        
        await self._ensure_session()
        
        if self._session is None:
            raise RuntimeError("Failed to initialize HTTP session")
        
        logger.debug(f"LLM Request details: model={self.config.model}, stream={stream}")
        logger.debug(f"  System prompt: {len(system_prompt)} chars")
        logger.debug(f"  User prompt: {len(user_prompt)} chars")
        if context:
            logger.debug(f"  Context: {len(context)} chars")
        
        body = {
            "model": self.config.model,
            "messages": self._build_messages(system_prompt, user_prompt, context),
            "stream": stream,
            "max_tokens": max_tokens or self.config.max_tokens,
            "temperature": temperature or self.config.temperature
        }
        
        total_input = len(system_prompt) + len(user_prompt) + (len(context) if context else 0)
        logger.debug(f"  Total input: ~{total_input} chars")
        logger.debug(f"  Request body keys: {list(body.keys())}")
        
        last_exception = None
        
        for attempt in range(self.config.max_retries):
            try:
                logger.debug(f"  Sending request (attempt {attempt + 1}/{self.config.max_retries})...")
                logger.debug(f"  URL: {self.config.api_url}")
                logger.debug(f"  Timeout: {self.config.timeout}s")
                logger.debug(f"  Auth token present: {'Yes' if self.config.api_token else 'No'}")
                
                if stream:
                    response = await self._generate_streaming(body, attempt=attempt)
                else:
                    response = await self._generate_non_streaming(body, attempt=attempt)
                
                elapsed_ms = int((time.time() - start_time) * 1000)
                log_operation_success(
                    "LLM generate",
                    duration_ms=elapsed_ms,
                    output_chars=len(response.content),
                    finish_reason=response.finish_reason
                )
                
                logger.info(f"LLM Response: {len(response.content)} chars in {elapsed_ms/1000:.1f}s (finish={response.finish_reason})")
                logger.debug(f"  First 100 chars: {response.content[:100]}...")
                
                return response
                    
            except aiohttp.ClientResponseError as e:
                elapsed_ms = int((time.time() - start_time) * 1000)
                last_exception = e
                
                error_context = {
                    "attempt": attempt + 1,
                    "max_retries": self.config.max_retries,
                    "elapsed_ms": elapsed_ms,
                    "url": self.config.api_url,
                    "timeout": self.config.timeout,
                    "stream": stream,
                    "status_code": e.status,
                    "message": e.message
                }
                
                response_body = None
                headers = None
                status_code = e.status
                
                try:
                    response_body = await e.text() if hasattr(e, 'text') else str(e)
                except Exception:
                    response_body = str(e)
                
                headers = dict(e.headers) if hasattr(e, 'headers') and e.headers else None
                
                log_network_error(
                    method="POST",
                    url=self.config.api_url,
                    exception=e,
                    attempt=attempt + 1,
                    context=error_context,
                    response_body=response_body,
                    headers=headers,
                    status_code=status_code
                )
                
                if attempt < self.config.max_retries - 1:
                    delay = self.config.retry_delay * (2 ** attempt)
                    logger.debug(f"  Retrying in {delay:.1f}s...")
                    await asyncio.sleep(delay)
                else:
                    raise
                    
            except aiohttp.ClientError as e:
                elapsed_ms = int((time.time() - start_time) * 1000)
                last_exception = e
                
                error_context = {
                    "attempt": attempt + 1,
                    "max_retries": self.config.max_retries,
                    "elapsed_ms": elapsed_ms,
                    "url": self.config.api_url,
                    "timeout": self.config.timeout,
                    "stream": stream,
                    "error_type": type(e).__name__
                }
                
                log_network_error(
                    method="POST",
                    url=self.config.api_url,
                    exception=e,
                    attempt=attempt + 1,
                    context=error_context
                )
                
                if attempt < self.config.max_retries - 1:
                    delay = self.config.retry_delay * (2 ** attempt)
                    logger.debug(f"  Retrying in {delay:.1f}s...")
                    await asyncio.sleep(delay)
                else:
                    raise
                    
            except asyncio.TimeoutError as e:
                elapsed_ms = int((time.time() - start_time) * 1000)
                last_exception = e
                
                log_timeout(
                    operation="LLM generate",
                    timeout_threshold=self.config.timeout,
                    elapsed_time=elapsed_ms / 1000.0,
                    context={
                        "attempt": attempt + 1,
                        "url": self.config.api_url,
                        "stream": stream
                    }
                )
                
                if attempt < self.config.max_retries - 1:
                    delay = self.config.retry_delay * (2 ** attempt)
                    logger.debug(f"  Retrying in {delay:.1f}s...")
                    await asyncio.sleep(delay)
                else:
                    raise
                    
            except json.JSONDecodeError as e:
                elapsed_ms = int((time.time() - start_time) * 1000)
                last_exception = e
                
                logger.error(f"JSON Decode Error: Failed to parse LLM response")
                logger.error(f"  Exception: {type(e).__name__}: {str(e)}")
                logger.error(f"  Position: line {e.lineno}, column {e.colno}")
                logger.error(f"  Message: {e.msg}")
                logger.error(f"  Document: {e.doc[:500] if e.doc else 'No document'}...")
                logger.debug(f"Full traceback:\n{traceback.format_exc()}")
                log_operation_failure("LLM generate", e, elapsed_ms)
                raise
                    
            except Exception as e:
                elapsed_ms = int((time.time() - start_time) * 1000)
                last_exception = e
                
                logger.error(f"Unexpected error during LLM request")
                logger.error(f"  Exception type: {type(e).__name__}")
                logger.error(f"  Message: {str(e)}")
                logger.debug(f"Full traceback:\n{traceback.format_exc()}")
                log_operation_failure("LLM generate", e, elapsed_ms)
                raise
        
        raise RuntimeError(f"Should not reach here - last exception: {last_exception}")
    
    async def _generate_non_streaming(self, body: Dict[str, Any], attempt: int = 0) -> LLMResponse:
        """Handle non-streaming API request."""
        url = self.config.api_url
        headers = self._build_headers()
        
        logger.debug(f"  Making POST request to {url}")
        logger.debug(f"  Request headers: {list(headers.keys())}")
        logger.debug(f"  Body size: ~{len(json.dumps(body))} chars")
        
        try:
            async with self._session.post(
                url,
                headers=headers,
                json=body
            ) as response:
                logger.debug(f"  Response status: {response.status}")
                
                response.raise_for_status()
                
                data = await response.json()
                logger.debug(f"  Response JSON keys: {list(data.keys())}")
                
                if "choices" not in data or not data["choices"]:
                    error_msg = f"Invalid response format: missing 'choices' field. Response keys: {list(data.keys())}"
                    logger.error(error_msg)
                    logger.error(f"  Full response: {data}")
                    raise ValueError(error_msg)
                
                choice = data["choices"][0]
                
                if "message" not in choice or "content" not in choice["message"]:
                    error_msg = f"Invalid choice format. Choice keys: {list(choice.keys())}"
                    logger.error(error_msg)
                    logger.error(f"  Full choice: {choice}")
                    raise ValueError(error_msg)
                
                return LLMResponse(
                    content=choice["message"]["content"],
                    finish_reason=choice.get("finish_reason", "unknown"),
                    usage=data.get("usage", {}),
                    raw_response=data
                )
        except aiohttp.ClientResponseError as e:
            response_text = "Could not read response"
            try:
                response_text = await e.text()
            except Exception:
                response_text = str(e)
            
            logger.error(f"HTTP Error: {e.status} - {e.message}")
            logger.error(f"  Response body: {response_text[:1000]}...")
            raise
            
        except Exception as e:
            logger.error(f"Error in non-streaming request: {type(e).__name__}: {str(e)}")
            logger.debug(f"Full traceback:\n{traceback.format_exc()}")
            raise
    
    async def _generate_streaming(self, body: Dict[str, Any], attempt: int = 0) -> LLMResponse:
        """Handle streaming API request with progress feedback."""
        url = self.config.api_url
        headers = self._build_headers()
        
        logger.debug(f"  Making streaming POST request to {url}")
        logger.info("  Streaming LLM response (this may take a while for long outputs)...")
        
        full_content = []
        finish_reason = "unknown"
        chunks_received = 0
        last_progress_log = time.time()
        chars_received = 0
        progress_dots = 0
        
        try:
            async with self._session.post(
                url,
                headers=headers,
                json=body
            ) as response:
                logger.debug(f"  Response status: {response.status}")
                response.raise_for_status()
                
                async for line in response.content:
                    line = line.decode("utf-8").strip()
                    
                    if not line:
                        continue
                    
                    if line.startswith("data: "):
                        data = line[6:]
                        
                        if data == "[DONE]":
                            logger.info(f"  Stream complete (received {chunks_received} chunks, {chars_received} chars)")
                            break
                        
                        try:
                            chunk = json.loads(data)
                            
                            if "choices" in chunk and chunk["choices"]:
                                choice = chunk["choices"][0]
                                delta = choice.get("delta", {})
                                
                                if "content" in delta and delta["content"] is not None:
                                    content_chunk = delta["content"]
                                    full_content.append(content_chunk)
                                    chunks_received += 1
                                    chars_received += len(content_chunk)
                                    
                                    # Log progress every 2 seconds or every 50 chunks
                                    current_time = time.time()
                                    if chunks_received % 50 == 0 or (current_time - last_progress_log) >= 2.0:
                                        # Visual progress indicator
                                        progress_dots = (progress_dots % 3) + 1
                                        dots = "." * progress_dots
                                        logger.info(f"  ... received {chunks_received} chunks ({chars_received} chars so far){dots}")
                                        last_progress_log = current_time
                                
                                # Only update and log finish_reason when it's actually set (not null)
                                chunk_finish_reason = choice.get("finish_reason")
                                if chunk_finish_reason:  # Only if not None/null
                                    finish_reason = chunk_finish_reason
                                    logger.debug(f"  Stream finished with reason: {finish_reason}")
                        
                        except json.JSONDecodeError as e:
                            logger.warning(f"  Failed to parse streaming chunk: {e}")
                            logger.debug(f"  Chunk data: {data[:100]}...")
                            continue
                
                logger.info(f"  Streaming complete. Total: {len(''.join(full_content))} chars in {chunks_received} chunks")
                
                return LLMResponse(
                    content="".join(full_content),
                    finish_reason=finish_reason,
                    usage={},
                    raw_response={"streaming": True, "chunks_count": chunks_received}
                )
                
        except aiohttp.ClientResponseError as e:
            response_text = "Could not read response"
            try:
                response_text = await e.text()
            except Exception:
                response_text = str(e)
            
            logger.error(f"HTTP Error during streaming: {e.status} - {e.message}")
            logger.error(f"  Chunks received so far: {chunks_received}")
            logger.error(f"  Response body: {response_text[:1000]}...")
            raise
            
        except Exception as e:
            logger.error(f"Error in streaming request: {type(e).__name__}: {str(e)}")
            logger.error(f"  Chunks received so far: {chunks_received}")
            logger.debug(f"Full traceback:\n{traceback.format_exc()}")
            raise
    
    async def generate_stream(
        self,
        system_prompt: str,
        user_prompt: str,
        context: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> AsyncIterator[str]:
        """
        Generate a streaming completion, yielding chunks as they arrive.
        
        Args:
            system_prompt: The system prompt
            user_prompt: The user's request
            context: Optional additional context
            temperature: Override default temperature
            max_tokens: Override default max tokens
            
        Yields:
            String chunks as they are received
        """
        start_time = time.time()
        log_operation_start("LLM generate_stream", model=self.config.model)
        
        await self._ensure_session()
        
        if self._session is None:
            raise RuntimeError("Failed to initialize HTTP session")
        
        body = {
            "model": self.config.model,
            "messages": self._build_messages(system_prompt, user_prompt, context),
            "stream": True,
            "max_tokens": max_tokens or self.config.max_tokens,
            "temperature": temperature or self.config.temperature
        }
        
        try:
            async with self._session.post(
                self.config.api_url,
                headers=self._build_headers(),
                json=body
            ) as response:
                response.raise_for_status()
                
                chunk_count = 0
                async for line in response.content:
                    line = line.decode("utf-8").strip()
                    if line.startswith("data: "):
                        data = line[6:]
                        if data == "[DONE]":
                            logger.debug(f"Streaming complete: {chunk_count} chunks")
                            break
                        try:
                            chunk = json.loads(data)
                            if "choices" in chunk and chunk["choices"]:
                                delta = chunk["choices"][0].get("delta", {})
                                if "content" in delta:
                                    chunk_count += 1
                                    yield delta["content"]
                        except json.JSONDecodeError as e:
                            logger.warning(f"Failed to parse stream chunk: {e}")
                            logger.debug(f"Chunk: {data[:100]}...")
                            continue
                
                elapsed_ms = int((time.time() - start_time) * 1000)
                log_operation_success("LLM generate_stream", elapsed_ms, chunks=chunk_count)
                
        except Exception as e:
            elapsed_ms = int((time.time() - start_time) * 1000)
            logger.error(f"Streaming error: {type(e).__name__}: {str(e)}")
            log_operation_failure("LLM generate_stream", e, elapsed_ms)
            raise


async def test_client():
    """Test the LLM client with a simple request."""
    try:
        async with LLMClient() as client:
            logger.info("Testing LLM client...")
            response = await client.generate(
                system_prompt="You are a helpful assistant. Respond briefly.",
                user_prompt="Say hello in one sentence."
            )
            print(f"Response: {response.content}")
            print(f"Finish reason: {response.finish_reason}")
            return response
    except Exception as e:
        logger.error(f"Test client failed: {e}")
        logger.debug(traceback.format_exc())
        raise


if __name__ == "__main__":
    asyncio.run(test_client())