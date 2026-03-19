"""
Tests for truncation fixes and large book handling.

Tests the new features:
- Per-agent token configuration
- Truncation continuation
- Chunked narrative generation
- Batched relationship mapping
- Checkpointing
- Accuracy verification
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from pathlib import Path
import json
import tempfile

# Import modules to test
from compiler.config import (
    LLMConfig, 
    CompilerConfig, 
    CheckpointConfig, 
    AccuracyConfig,
    get_config,
    DEFAULT_AGENT_TOKENS
)


class TestLLMConfig:
    """Test LLM configuration with per-agent tokens."""
    
    def test_default_max_tokens_increased(self):
        """Test that default max_tokens is increased from 16384."""
        config = LLMConfig()
        assert config.max_tokens >= 32768, "Default max_tokens should be at least 32768"
    
    def test_per_agent_tokens_exist(self):
        """Test that per-agent token budgets are defined."""
        config = LLMConfig()
        assert hasattr(config, 'agent_tokens'), "LLMConfig should have agent_tokens"
        assert len(config.agent_tokens) > 0, "agent_tokens should not be empty"
    
    def test_narrative_architect_has_high_token_limit(self):
        """Test narrative_architect has high token limit for large outputs."""
        config = LLMConfig()
        narrative_tokens = config.get_max_tokens_for_agent("narrative_architect")
        assert narrative_tokens >= 32768, "narrative_architect needs high token limit"
    
    def test_get_max_tokens_for_unknown_agent(self):
        """Test fallback to default for unknown agent."""
        config = LLMConfig()
        tokens = config.get_max_tokens_for_agent("unknown_agent")
        assert tokens == config.max_tokens, "Unknown agent should use default max_tokens"
    
    def test_continuation_settings_exist(self):
        """Test truncation continuation settings exist."""
        config = LLMConfig()
        assert hasattr(config, 'enable_continuation'), "Should have enable_continuation"
        assert hasattr(config, 'max_continuations'), "Should have max_continuations"


class TestCheckpointConfig:
    """Test checkpoint configuration."""
    
    def test_checkpoint_enabled_by_default(self):
        """Test checkpoint is enabled by default."""
        config = CheckpointConfig()
        assert config.enabled is True
    
    def test_checkpoint_path_property(self):
        """Test checkpoint_path returns full path."""
        config = CheckpointConfig()
        path = config.checkpoint_path
        assert path.name == "checkpoint.json"
    
    def test_auto_resume_disabled(self):
        """Test auto_resume is disabled by default."""
        config = CheckpointConfig()
        assert config.auto_resume is False


class TestAccuracyConfig:
    """Test accuracy verification configuration."""
    
    def test_accuracy_enabled_by_default(self):
        """Test accuracy verification is enabled by default."""
        config = AccuracyConfig()
        assert config.enabled is True
    
    def test_verification_types_configurable(self):
        """Test individual verification types are configurable."""
        config = AccuracyConfig()
        assert hasattr(config, 'verify_dialogues')
        assert hasattr(config, 'verify_scenes')
        assert hasattr(config, 'verify_relationships')
    
    def test_min_accuracy_score_default(self):
        """Test minimum accuracy score has sensible default."""
        config = AccuracyConfig()
        assert 0 <= config.min_accuracy_score <= 1


class TestCompilerConfig:
    """Test main compiler configuration."""
    
    def test_config_has_all_sections(self):
        """Test CompilerConfig has all required sections."""
        config = CompilerConfig()
        assert hasattr(config, 'llm')
        assert hasattr(config, 'checkpoint')
        assert hasattr(config, 'accuracy')
    
    def test_large_book_threshold_exists(self):
        """Test large_book_chunk_threshold is configured."""
        config = CompilerConfig()
        assert hasattr(config, 'large_book_chunk_threshold')
        assert config.large_book_chunk_threshold > 0
    
    def test_entity_batch_size_exists(self):
        """Test entity_batch_size is configured."""
        config = CompilerConfig()
        assert hasattr(config, 'entity_batch_size')
        assert config.entity_batch_size > 0


class TestDefaultAgentTokens:
    """Test DEFAULT_AGENT_TOKENS dictionary."""
    
    def test_all_main_agents_have_tokens(self):
        """Test all main agents have token budgets."""
        required_agents = [
            "narrative_architect",
            "relationship_mapper",
            "entity_extractor",
            "room_builder",
            "npc_spawner",
            "combat_designer",
        ]
        
        for agent in required_agents:
            assert agent in DEFAULT_AGENT_TOKENS, f"{agent} should have token budget"
    
    def test_narrative_architect_has_highest_tokens(self):
        """Test narrative_architect has highest token budget (needs large output)."""
        narrative_tokens = DEFAULT_AGENT_TOKENS.get("narrative_architect", 0)
        
        for agent, tokens in DEFAULT_AGENT_TOKENS.items():
            if agent != "narrative_architect":
                assert narrative_tokens >= tokens, \
                    f"narrative_architect should have highest tokens, but {agent} has {tokens}"


class TestJSONRepair:
    """Test JSON repair functionality."""
    
    def test_repair_truncated_json_closes_brackets(self):
        """Test _repair_truncated_json closes open brackets."""
        from compiler.agents.base import BaseAgent
        
        # Create a concrete implementation for testing
        class TestAgent(BaseAgent):
            @property
            def agent_name(self):
                return "test_agent"
            
            async def _process_response(self, response, context):
                return None
        
        agent = TestAgent()
        
        # Test truncated JSON with open brackets
        truncated = '{"chapters": [{"id": "ch1", "title": "Test"'
        repaired = agent._repair_truncated_json(truncated)
        
        # Should be able to parse as JSON after repair
        try:
            data = json.loads(repaired)
            assert "chapters" in data
        except json.JSONDecodeError:
            # Repair may not produce perfect JSON, but should at least close brackets
            assert repaired.count('{') == repaired.count('}')
            assert repaired.count('[') == repaired.count(']')
    
    def test_repair_already_valid_json(self):
        """Test repair doesn't break valid JSON."""
        from compiler.agents.base import BaseAgent
        
        class TestAgent(BaseAgent):
            @property
            def agent_name(self):
                return "test_agent"
            
            async def _process_response(self, response, context):
                return None
        
        agent = TestAgent()
        
        valid_json = '{"chapters": [{"id": "ch1", "title": "Test"}]}'
        result = agent._repair_truncated_json(valid_json)
        
        # Should parse correctly
        data = json.loads(result)
        assert data == {"chapters": [{"id": "ch1", "title": "Test"}]}


class TestCheckpointData:
    """Test checkpoint data serialization."""
    
    def test_checkpoint_to_dict(self):
        """Test CheckpointData.to_dict()."""
        from compiler.orchestrator import CheckpointData
        
        checkpoint = CheckpointData(
            phase="ONTOLOGY",
            progress=0.5,
            timestamp="2025-01-05T12:00:00",
            full_text="Test text",
            chunks=[{"id": "chunk_1", "content": "Test"}],
            ontology={"entities": []}
        )
        
        data = checkpoint.to_dict()
        
        assert data["phase"] == "ONTOLOGY"
        assert data["progress"] == 0.5
        assert len(data["chunks"]) == 1
    
    def test_checkpoint_from_dict(self):
        """Test CheckpointData.from_dict()."""
        from compiler.orchestrator import CheckpointData
        
        data = {
            "phase": "NARRATIVE",
            "progress": 0.7,
            "timestamp": "2025-01-05T13:00:00",
            "chunks": [{"id": "c1"}],
            "ontology": {"entities": [{"id": "e1"}]}
        }
        
        checkpoint = CheckpointData.from_dict(data)
        
        assert checkpoint.phase == "NARRATIVE"
        assert checkpoint.progress == 0.7
        assert len(checkpoint.chunks) == 1


class TestAccuracyVerifierImport:
    """Test AccuracyVerifierAgent can be imported."""
    
    def test_accuracy_verifier_importable(self):
        """Test AccuracyVerifierAgent can be imported."""
        from compiler.agents import AccuracyVerifierAgent
        assert AccuracyVerifierAgent is not None
    
    def test_accuracy_report_importable(self):
        """Test AccuracyReport can be imported."""
        from compiler.agents import AccuracyReport
        assert AccuracyReport is not None
    
    def test_verification_result_importable(self):
        """Test VerificationResult can be imported."""
        from compiler.agents import VerificationResult
        assert VerificationResult is not None


class TestAccuracyLevel:
    """Test AccuracyLevel enum."""
    
    def test_accuracy_levels_exist(self):
        """Test all accuracy levels exist."""
        from compiler.agents.accuracy_verifier import AccuracyLevel
        
        assert AccuracyLevel.FAITHFUL
        assert AccuracyLevel.ACCEPTABLE
        assert AccuracyLevel.GENERIC
        assert AccuracyLevel.CONTRADICTORY


class TestVerificationResult:
    """Test VerificationResult dataclass."""
    
    def test_verification_result_to_dict(self):
        """Test VerificationResult.to_dict()."""
        from compiler.agents.accuracy_verifier import VerificationResult, AccuracyLevel
        
        result = VerificationResult(
            entity_id="char_1",
            entity_type="character",
            accuracy_level=AccuracyLevel.FAITHFUL,
            accuracy_score=0.9,
            issues=["Minor issue"],
            suggestions=["Consider updating"]
        )
        
        data = result.to_dict()
        
        assert data["entity_id"] == "char_1"
        assert data["accuracy_level"] == "faithful"
        assert data["accuracy_score"] == 0.9


class TestPipelinePhases:
    """Test pipeline phases include accuracy phase."""
    
    def test_accuracy_phase_exists(self):
        """Test ACCURACY phase exists in PipelinePhase enum."""
        from compiler.orchestrator import PipelinePhase
        
        assert hasattr(PipelinePhase, 'ACCURACY')


# Run tests if executed directly
if __name__ == "__main__":
    pytest.main([__file__, "-v"])

