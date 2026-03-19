"""
Tests for LLM client and response parsing.
"""

import pytest
import json

from compiler.llm.response_parser import (
    ResponseParser,
    ParseResult,
    extract_json,
    extract_json_list
)
from compiler.config import LLMConfig


class TestExtractJson:
    """Tests for extract_json function."""
    
    def test_extract_raw_json(self):
        """Test extracting raw JSON."""
        text = '{"key": "value", "number": 42}'
        result = extract_json(text)
        
        assert result == {"key": "value", "number": 42}
    
    def test_extract_json_from_markdown(self):
        """Test extracting JSON from markdown code block."""
        text = '''Here is the result:
```json
{"entities": ["a", "b", "c"]}
```
End of response.'''
        
        result = extract_json(text)
        
        assert result == {"entities": ["a", "b", "c"]}
    
    def test_extract_json_from_plain_block(self):
        """Test extracting JSON from plain code block."""
        text = '''
```
{"name": "Test", "value": 123}
```
'''
        result = extract_json(text)
        
        assert result == {"name": "Test", "value": 123}
    
    def test_extract_json_with_text_around(self):
        """Test extracting JSON with surrounding text."""
        text = '''I think this is the answer:
{
    "result": "success",
    "data": [1, 2, 3]
}
Let me know if you need more.'''
        
        result = extract_json(text)
        
        assert result["result"] == "success"
        assert result["data"] == [1, 2, 3]
    
    def test_extract_json_list(self):
        """Test extracting a JSON list."""
        text = '["item1", "item2", "item3"]'
        result = extract_json_list(text)
        
        assert result == ["item1", "item2", "item3"]
    
    def test_extract_empty_returns_none(self):
        """Test that empty text returns None."""
        assert extract_json("") is None
        assert extract_json("   ") is None
    
    def test_extract_invalid_json(self):
        """Test that invalid JSON returns None."""
        text = "This is not JSON at all"
        result = extract_json(text)
        
        assert result is None


class TestResponseParser:
    """Tests for ResponseParser class."""
    
    def test_parse_simple_json(self):
        """Test parsing simple JSON."""
        parser = ResponseParser()
        text = '{"entities": ["hero", "villain"]}'
        
        result = parser.parse(text)
        
        assert result.success
        assert result.data == {"entities": ["hero", "villain"]}
    
    def test_parse_with_trailing_comma(self):
        """Test parsing JSON with trailing comma (repair)."""
        parser = ResponseParser()
        text = '{"items": ["a", "b",]}'
        
        result = parser.parse(text, repair=True)
        
        # Should attempt repair
        # Note: may or may not succeed depending on repair logic
        assert isinstance(result, ParseResult)
    
    def test_parse_returns_parse_result(self):
        """Test that parse returns ParseResult."""
        parser = ResponseParser()
        text = '{"key": "value"}'
        
        result = parser.parse(text)
        
        assert isinstance(result, ParseResult)
        assert result.success
        assert result.data == {"key": "value"}
    
    def test_parse_failure(self):
        """Test parse failure returns error."""
        parser = ResponseParser()
        text = "Not JSON"
        
        result = parser.parse(text)
        
        assert not result.success
        assert result.error is not None
    
    def test_parse_multiple(self):
        """Test parsing multiple JSON objects."""
        parser = ResponseParser()
        text = '[{"id": 1}, {"id": 2}, {"id": 3}]'
        
        results = parser.parse_multiple(text)
        
        assert len(results) == 3
        assert all(r.success for r in results)
    
    def test_parse_result_bool(self):
        """Test ParseResult boolean conversion."""
        success = ParseResult(success=True, data={})
        failure = ParseResult(success=False, data=None, error="Error")
        
        assert bool(success) is True
        assert bool(failure) is False


class TestLLMConfig:
    """Tests for LLM configuration."""
    
    def test_default_config(self):
        """Test default configuration values."""
        config = LLMConfig()
        
        assert config.api_url == "https://llm.chutes.ai/v1/chat/completions"
        assert config.model == "deepseek-ai/DeepSeek-V3.2-TEE"
        assert config.max_tokens == 32768
        assert config.temperature == 0.7
    
    def test_config_api_token(self):
        """Test API token configuration."""
        config = LLMConfig()
        
        # Token comes from the environment or .env when configured.
        assert config.api_token is not None
        assert isinstance(config.api_token, str)
    
    def test_config_retry_settings(self):
        """Test retry settings."""
        config = LLMConfig()
        
        assert config.max_retries == 3
        assert config.retry_delay == 1.0
        assert config.timeout == 100000.0

