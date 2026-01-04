"""
Error logging utilities for comprehensive error tracking.

Provides consistent error logging with full context across the compiler.
"""

import logging
import traceback
from typing import Any, Dict, Optional, Union
from datetime import datetime


logger = logging.getLogger(__name__)


def log_exception(
    log_level: int = logging.ERROR,
    title: str = "Error occurred",
    exception: Optional[Exception] = None,
    context: Optional[Dict[str, Any]] = None,
    include_traceback: bool = True
) -> None:
    """
    Log an exception with full context.
    
    Args:
        log_level: Logging level (ERROR, WARNING, etc.)
        title: Short description of the error
        exception: The exception object
        context: Additional context dictionary
        include_traceback: Whether to include stack trace
    """
    exc_type = type(exception).__name__ if exception else "Unknown"
    exc_msg = str(exception) if exception else "No exception message"
    
    # Build context string
    context_parts = []
    if context:
        for key, value in context.items():
            context_parts.append(f"{key}={_format_value(value)}")
    
    context_str = " | ".join(context_parts) if context_parts else "No context"
    
    # Main error message
    logger.log(log_level, f"{title}: {exc_type}: {exc_msg} | Context: {context_str}")
    
    # Full traceback
    if include_traceback and exception:
        logger.debug(f"Full traceback for {title}:\n{traceback.format_exc()}")


def log_network_error(
    method: str,
    url: str,
    exception: Exception,
    attempt: int,
    context: Optional[Dict[str, Any]] = None,
    response_body: Optional[str] = None,
    headers: Optional[Dict[str, str]] = None,
    status_code: Optional[int] = None
) -> None:
    """
    Log network/HTTP errors with comprehensive details.
    
    Args:
        method: HTTP method (GET, POST, etc.)
        url: Request URL
        exception: The exception
        attempt: Current attempt number
        context: Additional context
        response_body: Response body (if available)
        headers: Response headers (if available)
        status_code: HTTP status code (if available)
    """
    exc_type = type(exception).__name__
    exc_msg = str(exception)
    
    context = context or {}
    
    # Build detailed error message
    error_parts = [
        f"Method: {method}",
        f"URL: {url}",
        f"Attempt: {attempt}",
        f"Exception: {exc_type}: {exc_msg}"
    ]
    
    if status_code:
        error_parts.append(f"Status Code: {status_code}")
    
    # Add context
    for key, value in context.items():
        error_parts.append(f"{key}: {_format_value(value)}")
    
    error_msg = " | ".join(error_parts)
    logger.error(f"Network Error: {error_msg}")
    
    # Log response body if available
    if response_body:
        logger.debug(f"Response body ({len(response_body)} chars): {response_body[:1000]}...")
    
    # Log headers (safe subset)
    if headers:
        safe_headers = {k: v for k, v in headers.items() 
                       if k.lower() not in ['authorization', 'cookie', 'set-cookie']}
        logger.debug(f"Response headers: {safe_headers}")
    
    # Full traceback for debugging
    logger.debug(f"Network error traceback:\n{traceback.format_exc()}")


def log_parsing_error(
    operation: str,
    data: Any,
    exception: Exception,
    context: Optional[Dict[str, Any]] = None
) -> None:
    """
    Log parsing errors with data context.
    
    Args:
        operation: What was being parsed
        data: The data that failed to parse
        exception: The parsing exception
        context: Additional context
    """
    exc_type = type(exception).__name__
    exc_msg = str(exception)
    
    # Log basic error
    logger.error(f"Parsing Error ({operation}): {exc_type}: {exc_msg}")
    
    # Log data sample
    data_preview = _format_value(data, max_length=500)
    logger.debug(f"Failed to parse data ({len(str(data))} chars): {data_preview}...")
    
    # Log context
    if context:
        context_str = " | ".join(f"{k}={_format_value(v)}" for k, v in context.items())
        logger.debug(f"Parsing context: {context_str}")
    
    logger.debug(f"Parsing error traceback:\n{traceback.format_exc()}")


def log_agent_error(
    agent_name: str,
    operation: str,
    exception: Exception,
    attempt: int,
    input_data: Optional[Dict[str, Any]] = None,
    llm_response: Optional[str] = None,
    max_tries: int = 3
) -> None:
    """
    Log agent execution errors with full context.
    
    Args:
        agent_name: Name of the agent
        operation: What the agent was doing
        exception: The exception
        attempt: Current attempt number
        input_data: Agent input data
        llm_response: LLM response (if available)
        max_tries: Maximum retry attempts
    """
    exc_type = type(exception).__name__
    exc_msg = str(exception) or "No error message"
    
    error_parts = [
        f"Agent: {agent_name}",
        f"Operation: {operation}",
        f"Attempt: {attempt}/{max_tries}",
        f"Error: {exc_type}",
        f"Message: {exc_msg}"
    ]
    
    error_msg = " | ".join(error_parts)
    logger.error(error_msg)
    
    # Log input data preview
    if input_data:
        input_preview = _format_value(input_data, max_length=300)
        logger.debug(f"Agent input: {input_preview}")
    
    # Log LLM response if available
    if llm_response:
        response_preview = llm_response[:1000] if len(llm_response) > 1000 else llm_response
        logger.debug(f"LLM response ({len(llm_response)} chars): {response_preview}")
    
    # Full traceback
    logger.debug(f"Agent error traceback:\n{traceback.format_exc()}")


def log_validation_error(
    model_name: str,
    data: Any,
    exception: Exception,
    context: Optional[Dict[str, Any]] = None
) -> None:
    """
    Log validation errors with data preview.
    
    Args:
        model_name: Name of the model being validated against
        data: The data that failed validation
        exception: The validation exception
        context: Additional context
    """
    exc_type = type(exception).__name__
    exc_msg = str(exception)
    
    logger.error(f"Validation Error (model: {model_name}): {exc_type}: {exc_msg}")
    
    # Log data preview
    data_preview = _format_value(data, max_length=500)
    logger.debug(f"Failed validation data: {data_preview}...")
    
    if context:
        context_str = " | ".join(f"{k}={_format_value(v)}" for k, v in context.items())
        logger.debug(f"Validation context: {context_str}")
    
    logger.debug(f"Validation error traceback:\n{traceback.format_exc()}")


def log_timeout(
    operation: str,
    timeout_threshold: float,
    elapsed_time: float,
    context: Optional[Dict[str, Any]] = None
) -> None:
    """
    Log timeout errors.
    
    Args:
        operation: What timed out
        timeout_threshold: The timeout limit
        elapsed_time: Actual time elapsed
        context: Additional context
    """
    error_msg = f"Timeout ({operation}): Exceed limit of {timeout_threshold}s by {elapsed_time - timeout_threshold:.2f}s"
    logger.error(error_msg)
    
    if context:
        context_str = " | ".join(f"{k}={_format_value(v)}" for k, v in context.items())
        logger.debug(f"Timeout context: {context_str}")


def _format_value(value: Any, max_length: int = 200) -> str:
    """
    Safely format a value for logging.
    
    Args:
        value: Value to format
        max_length: Maximum string length
        
    Returns:
        Formatted string representation
    """
    try:
        str_value = str(value)
        if len(str_value) > max_length:
            return str_value[:max_length] + "..."
        return str_value
    except Exception:
        return f"<{type(value).__name__} (unrepresentable)>"


def get_exception_chain(exception: Exception) -> str:
    """
    Get the full exception chain as a string.
    
    Args:
        exception: The base exception
        
    Returns:
        String representation of exception chain
    """
    chain_parts = [f"{type(exception).__name__}: {str(exception)}"]
    
    if hasattr(exception, '__cause__') and exception.__cause__:
        chain_parts.append(f"Caused by: {get_exception_chain(exception.__cause__)}")
    elif hasattr(exception, '__context__') and exception.__context__:
        chain_parts.append(f"Context: {get_exception_chain(exception.__context__)}")
    
    return " | ".join(chain_parts)


def log_operation_start(operation: str, **kwargs) -> None:
    """Log the start of an operation with context."""
    if kwargs:
        context_str = " | ".join(f"{k}={_format_value(v)}" for k, v in kwargs.items())
        logger.debug(f"Starting: {operation} | {context_str}")
    else:
        logger.debug(f"Starting: {operation}")


def log_operation_success(operation: str, duration_ms: int, **kwargs) -> None:
    """Log successful operation completion."""
    if kwargs:
        context_str = " | ".join(f"{k}={_format_value(v)}" for k, v in kwargs.items())
        logger.info(f"Success: {operation} in {duration_ms}ms | {context_str}")
    else:
        logger.info(f"Success: {operation} in {duration_ms}ms")


def log_operation_failure(operation: str, exception: Exception, duration_ms: int, **kwargs) -> None:
    """Log failed operation with full error details."""
    log_exception(
        log_level=logging.ERROR,
        title=f"Failed: {operation} (after {duration_ms}ms)",
        exception=exception,
        context=kwargs
    )