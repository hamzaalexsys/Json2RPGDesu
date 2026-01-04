"""
Response parser for extracting structured JSON from LLM outputs.

Handles various output formats and provides robust JSON extraction.
"""

import json
import re
import logging
import traceback
from typing import Optional, Any, Dict, List, Union, Type
from pydantic import BaseModel, ValidationError

logger = logging.getLogger(__name__)

# Import error logging utilities
try:
    from compiler.error_logging import log_parsing_error
except ImportError:
    def log_parsing_error(*args, **kwargs):
        logger.debug(f"Parsing error (detailed logging unavailable): {args}")


def extract_json(text: str) -> Optional[Dict[str, Any]]:
    """
    Extract JSON from LLM response text.
    
    Handles various formats:
    - Raw JSON
    - JSON in markdown code blocks
    - JSON with surrounding text
    
    Args:
        text: The raw LLM response text
        
    Returns:
        Parsed JSON dictionary, or None if extraction fails
    """
    if not text:
        logger.debug("extract_json called with empty text")
        return None
    
    logger.debug(f"Attempting to extract JSON from {len(text)} characters")
    
    # Try parsing the entire response as JSON
    try:
        result = json.loads(text.strip())
        logger.debug(f"Successfully parsed entire response as JSON with {len(result)} top-level keys")
        return result
    except json.JSONDecodeError as e:
        logger.debug(f"Failed to parse entire response as JSON: {e}")
        logger.debug(f"JSON decode error at line {e.lineno}, col {e.colno}: {e.msg}")
    
    # Try extracting from markdown code blocks
    patterns = [
        (r"```json\s*(.*?)\s*```", "json code block"),  # ```json ... ```
        (r"```\s*(.*?)\s*```", "code block"),       # ``` ... ```
        (r"\{.*?\}", "braces"),                   # Raw { ... }
        (r"\[.*?\]", "brackets"),                   # Raw [ ... ]
    ]
    
    for pattern, pattern_name in patterns:
        try:
            matches = re.findall(pattern, text, re.MULTILINE | re.DOTALL)
            if matches:
                logger.debug(f"Found {len(matches)} potential JSON matches using pattern: {pattern_name}")
                for i, match in enumerate(matches):
                    try:
                        cleaned = match.strip()
                        if not cleaned.startswith(("{", "[")):
                            logger.debug(f"Skipping match {i}: doesn't start with {{ or [")
                            continue
                            
                        result = json.loads(cleaned)
                        logger.debug(f"Successfully extracted JSON using {pattern_name} pattern (match {i}/{len(matches)})")
                        return result
                    except json.JSONDecodeError as e:
                        logger.debug(f"Match {i} failed to parse as JSON: {e}")
                        continue
        except Exception as e:
            logger.debug(f"Error applying pattern {pattern_name}: {e}")
    
    # Try finding JSON-like structures by finding matching braces
    logger.debug("Attempting brace-matching approach")
    try:
        brace_start = text.find("{")
        bracket_start = text.find("[")
        
        if brace_start >= 0:
            depth = 0
            for i, char in enumerate(text[brace_start:], brace_start):
                if char == "{":
                    depth += 1
                elif char == "}":
                    depth -= 1
                    if depth == 0:
                        try:
                            result = json.loads(text[brace_start:i+1])
                            logger.debug(f"Successfully extracted JSON using brace matching (closed at {i})")
                            return result
                        except json.JSONDecodeError as e:
                            logger.debug(f"Brace-matched content failed to parse: {e}")
                            break
        
        if bracket_start >= 0:
            depth = 0
            for i, char in enumerate(text[bracket_start:], bracket_start):
                if char == "[":
                    depth += 1
                elif char == "]":
                    depth -= 1
                    if depth == 0:
                        try:
                            result = json.loads(text[bracket_start:i+1])
                            logger.debug(f"Successfully extracted JSON using bracket matching (closed at {i})")
                            return result
                        except json.JSONDecodeError as e:
                            logger.debug(f"Bracket-matched content failed to parse: {e}")
                            break
    except Exception as e:
        logger.debug(f"Bracket/brace matching failed with exception: {e}")
    
    # All extraction attempts failed
    log_parsing_error(
        operation="extract_json",
        data=text[:500],
        exception=Exception("Failed to extract JSON using all available methods"),
        context={"text_length": len(text), "methods_tried": 5}
    )
    
    logger.warning(f"Failed to extract JSON from {len(text)} character response")
    logger.debug(f"Response preview: {text[:200]}...")
    return None


def extract_json_list(text: str) -> Optional[List[Any]]:
    """
    Extract a JSON list from LLM response text.
    
    Args:
        text: The raw LLM response text
        
    Returns:
        Parsed JSON list, or None if extraction fails
    """
    result = extract_json(text)
    if isinstance(result, list):
        return result
    if isinstance(result, dict) and len(result) == 1:
        # Check if the dict contains a single list
        value = list(result.values())[0]
        if isinstance(value, list):
            return value
    return None


class ResponseParser:
    """
    Parser for extracting and validating structured data from LLM responses.
    
    Example:
        parser = ResponseParser()
        
        # Parse with Pydantic model
        result = parser.parse(response_text, MyModel)
        if result.success:
            model_instance = result.data
    """
    
    def __init__(self):
        """Initialize the response parser."""
        self._json_repair_patterns = [
            # Fix trailing commas
            (r",\s*}", "}"),
            (r",\s*\]", "]"),
            # Fix missing quotes on keys
            (r"(\{|\,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*:", r'\1"\2":'),
            # Fix single quotes to double quotes
            (r"'([^']*)'", r'"\1"'),
        ]
    
    def parse(
        self,
        text: str,
        model: Optional[Type[BaseModel]] = None,
        repair: bool = True
    ) -> "ParseResult":
        """
        Parse LLM response and optionally validate against a Pydantic model.
        
        Args:
            text: The raw LLM response text
            model: Optional Pydantic model class to validate against
            repair: Whether to attempt JSON repair on failure
            
        Returns:
            ParseResult with success status and parsed data
        """
        # Try standard extraction
        data = extract_json(text)
        
        # If extraction failed and repair is enabled, try repairs
        if data is None and repair:
            repaired_text = self._repair_json(text)
            data = extract_json(repaired_text)
        
        if data is None:
            return ParseResult(
                success=False,
                data=None,
                error="Failed to extract JSON from response",
                raw_text=text
            )
        
        # If no model specified, return raw data
        if model is None:
            return ParseResult(success=True, data=data, raw_text=text)
        
        # Validate against Pydantic model
        try:
            validated = model.model_validate(data)
            return ParseResult(success=True, data=validated, raw_text=text)
        except ValidationError as e:
            return ParseResult(
                success=False,
                data=data,
                error=str(e),
                raw_text=text,
                validation_errors=[dict(err) for err in e.errors()]
            )
    
    def _repair_json(self, text: str) -> str:
        """Attempt to repair common JSON errors."""
        result = text
        for pattern, replacement in self._json_repair_patterns:
            result = re.sub(pattern, replacement, result)
        return result
    
    def parse_multiple(
        self,
        text: str,
        model: Optional[Type[BaseModel]] = None
    ) -> List["ParseResult"]:
        """
        Parse multiple JSON objects from a response.
        
        Args:
            text: The raw LLM response text
            model: Optional Pydantic model class to validate against
            
        Returns:
            List of ParseResult objects
        """
        results = []
        
        # Try extracting as a list first
        data_list = extract_json_list(text)
        if data_list:
            for item in data_list:
                if model:
                    try:
                        validated = model.model_validate(item)
                        results.append(ParseResult(success=True, data=validated, raw_text=text))
                    except ValidationError as e:
                        results.append(ParseResult(
                            success=False,
                            data=item,
                            error=str(e),
                            raw_text=text
                        ))
                else:
                    results.append(ParseResult(success=True, data=item, raw_text=text))
            return results
        
        # Try extracting individual JSON objects
        pattern = r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}"
        matches = re.findall(pattern, text)
        
        for match in matches:
            try:
                data = json.loads(match)
                if model:
                    validated = model.model_validate(data)
                    results.append(ParseResult(success=True, data=validated, raw_text=match))
                else:
                    results.append(ParseResult(success=True, data=data, raw_text=match))
            except (json.JSONDecodeError, ValidationError) as e:
                results.append(ParseResult(
                    success=False,
                    data=None,
                    error=str(e),
                    raw_text=match
                ))
        
        return results


class ParseResult:
    """Result of parsing an LLM response."""
    
    def __init__(
        self,
        success: bool,
        data: Any,
        error: Optional[str] = None,
        raw_text: Optional[str] = None,
        validation_errors: Optional[List[Dict]] = None
    ):
        self.success = success
        self.data = data
        self.error = error
        self.raw_text = raw_text
        self.validation_errors = validation_errors or []
    
    def __bool__(self) -> bool:
        return self.success
    
    def __repr__(self) -> str:
        if self.success:
            return f"ParseResult(success=True, data={type(self.data).__name__})"
        return f"ParseResult(success=False, error={self.error!r})"

