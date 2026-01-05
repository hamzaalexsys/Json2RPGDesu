"""Tests for the checkpoint system with source awareness."""
import pytest
import tempfile
import json
import os
from pathlib import Path
from unittest.mock import patch, MagicMock

from compiler.config import CheckpointConfig, CompilerConfig, get_config, set_config


class TestSourceHashGeneration:
    """Test suite for source hash generation."""

    def test_generate_source_hash_basic(self):
        """Test basic hash generation."""
        config = CheckpointConfig()
        hash1 = config.generate_source_hash("book.pdf", "This is the content")
        
        assert hash1 is not None
        assert len(hash1) == 8  # 8-character hex hash
        assert all(c in "0123456789abcdef" for c in hash1)

    def test_same_source_same_hash(self):
        """Test that same source produces same hash."""
        config = CheckpointConfig()
        content = "Once upon a time in a land far away..."
        
        hash1 = config.generate_source_hash("story.pdf", content)
        hash2 = config.generate_source_hash("story.pdf", content)
        
        assert hash1 == hash2

    def test_different_filename_different_hash(self):
        """Test that different filenames produce different hashes."""
        config = CheckpointConfig()
        content = "Once upon a time in a land far away..."
        
        hash1 = config.generate_source_hash("book1.pdf", content)
        hash2 = config.generate_source_hash("book2.pdf", content)
        
        assert hash1 != hash2

    def test_different_content_different_hash(self):
        """Test that different content produces different hashes."""
        config = CheckpointConfig()
        
        hash1 = config.generate_source_hash("book.pdf", "Content version 1")
        hash2 = config.generate_source_hash("book.pdf", "Content version 2")
        
        assert hash1 != hash2

    def test_edition_detection(self):
        """Test that different editions of same book get different hashes."""
        config = CheckpointConfig()
        
        # Simulating different editions - same title but different content
        content_v1 = "Animal Farm by George Orwell. First edition. " + "x" * 10000
        content_v2 = "Animal Farm by George Orwell. Second edition. " + "x" * 10000
        
        hash1 = config.generate_source_hash("animal_farm.pdf", content_v1)
        hash2 = config.generate_source_hash("animal_farm.pdf", content_v2)
        
        assert hash1 != hash2

    def test_hash_uses_first_10kb(self):
        """Test that only first 10KB of content affects hash."""
        config = CheckpointConfig()
        
        # Content that differs only after 10KB
        base_content = "A" * 10240  # Exactly 10KB
        content1 = base_content + "Different ending 1"
        content2 = base_content + "Different ending 2"
        
        hash1 = config.generate_source_hash("book.pdf", content1)
        hash2 = config.generate_source_hash("book.pdf", content2)
        
        # Should be the same because difference is after 10KB
        assert hash1 == hash2


class TestCheckpointConfig:
    """Test suite for CheckpointConfig."""

    def test_default_auto_resume_disabled(self):
        """Test that auto_resume is disabled by default."""
        config = CheckpointConfig()
        assert config.auto_resume is False

    def test_checkpoint_filename_without_source(self):
        """Test fallback filename when no source is set."""
        config = CheckpointConfig()
        assert config.checkpoint_filename == "checkpoint.json"

    def test_checkpoint_filename_with_source(self):
        """Test filename includes source hash when source is set."""
        config = CheckpointConfig()
        config.set_source("my_book.pdf", "Book content here")
        
        filename = config.checkpoint_filename
        assert filename.startswith("checkpoint_")
        assert filename.endswith(".json")
        assert len(filename) == len("checkpoint_12345678.json")

    def test_checkpoint_path_uses_filename(self):
        """Test that checkpoint_path uses the correct filename."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = CheckpointConfig(checkpoint_dir=Path(tmpdir))
            config.set_source("story.pdf", "Story content")
            
            path = config.checkpoint_path
            assert path.parent == Path(tmpdir)
            assert "checkpoint_" in path.name

    def test_explicit_checkpoint_file_overrides(self):
        """Test that explicit checkpoint file overrides computed path."""
        config = CheckpointConfig()
        explicit_path = Path("/custom/path/checkpoint.json")
        config.explicit_checkpoint_file = explicit_path
        
        assert config.checkpoint_path == explicit_path

    def test_should_resume_with_explicit_resume(self):
        """Test should_resume returns True when explicit_resume is set."""
        config = CheckpointConfig()
        config.explicit_resume = True
        
        assert config.should_resume() is True

    def test_should_resume_with_explicit_file(self):
        """Test should_resume returns True when checkpoint_file is set."""
        config = CheckpointConfig()
        config.explicit_checkpoint_file = Path("checkpoint.json")
        
        assert config.should_resume() is True

    def test_should_resume_with_auto_resume(self):
        """Test should_resume returns True when auto_resume is enabled."""
        config = CheckpointConfig()
        config.auto_resume = True
        
        assert config.should_resume() is True

    def test_should_resume_default_false(self):
        """Test should_resume returns False by default."""
        config = CheckpointConfig()
        
        assert config.should_resume() is False


class TestCheckpointDataSourceMatching:
    """Test suite for CheckpointData source matching."""

    def test_matches_source_same_hash(self):
        """Test that matching hashes return True."""
        from compiler.orchestrator import CheckpointData
        
        checkpoint = CheckpointData(
            phase="ONTOLOGY",
            progress=0.35,
            timestamp="2026-01-05T12:00:00",
            source_filename="book.pdf",
            source_hash="abc12345"
        )
        
        assert checkpoint.matches_source("abc12345") is True

    def test_matches_source_different_hash(self):
        """Test that different hashes return False."""
        from compiler.orchestrator import CheckpointData
        
        checkpoint = CheckpointData(
            phase="ONTOLOGY",
            progress=0.35,
            timestamp="2026-01-05T12:00:00",
            source_filename="book.pdf",
            source_hash="abc12345"
        )
        
        assert checkpoint.matches_source("xyz98765") is False

    def test_checkpoint_serialization_includes_source(self):
        """Test that serialized checkpoint includes source info."""
        from compiler.orchestrator import CheckpointData
        
        checkpoint = CheckpointData(
            phase="INGESTION",
            progress=0.15,
            timestamp="2026-01-05T12:00:00",
            source_filename="animal.pdf",
            source_hash="a1b2c3d4"
        )
        
        data = checkpoint.to_dict()
        
        assert data["source_filename"] == "animal.pdf"
        assert data["source_hash"] == "a1b2c3d4"

    def test_checkpoint_deserialization_loads_source(self):
        """Test that deserialized checkpoint has source info."""
        from compiler.orchestrator import CheckpointData
        
        data = {
            "phase": "NARRATIVE",
            "progress": 0.50,
            "timestamp": "2026-01-05T12:00:00",
            "source_filename": "1984.pdf",
            "source_hash": "e5f6g7h8",
            "chunks": [{"id": "1"}]
        }
        
        checkpoint = CheckpointData.from_dict(data)
        
        assert checkpoint.source_filename == "1984.pdf"
        assert checkpoint.source_hash == "e5f6g7h8"


class TestCheckpointFileSaveLoad:
    """Test suite for checkpoint file operations."""

    @pytest.fixture
    def temp_checkpoint_dir(self):
        """Create a temporary checkpoint directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield Path(tmpdir)

    def test_save_and_load_checkpoint_with_source(self, temp_checkpoint_dir):
        """Test saving and loading checkpoint preserves source info."""
        from compiler.orchestrator import CheckpointData
        
        # Create checkpoint with source info
        checkpoint = CheckpointData(
            phase="ONTOLOGY",
            progress=0.35,
            timestamp="2026-01-05T12:00:00",
            source_filename="test_book.pdf",
            source_hash="12345678",
            chunks=[{"id": "chunk1", "text": "Sample text"}]
        )
        
        # Save to file
        checkpoint_path = temp_checkpoint_dir / "checkpoint_12345678.json"
        with open(checkpoint_path, 'w', encoding='utf-8') as f:
            json.dump(checkpoint.to_dict(), f)
        
        # Load from file
        with open(checkpoint_path, 'r', encoding='utf-8') as f:
            loaded_data = json.load(f)
        
        loaded_checkpoint = CheckpointData.from_dict(loaded_data)
        
        assert loaded_checkpoint.source_filename == "test_book.pdf"
        assert loaded_checkpoint.source_hash == "12345678"
        assert loaded_checkpoint.matches_source("12345678")

    def test_list_checkpoints(self, temp_checkpoint_dir):
        """Test listing checkpoint files."""
        config = CheckpointConfig(checkpoint_dir=temp_checkpoint_dir)
        
        # Create some checkpoint files
        (temp_checkpoint_dir / "checkpoint_aaa11111.json").write_text("{}")
        (temp_checkpoint_dir / "checkpoint_bbb22222.json").write_text("{}")
        (temp_checkpoint_dir / "other_file.txt").write_text("")  # Should be ignored
        
        checkpoints = config.list_checkpoints()
        
        assert len(checkpoints) == 2
        assert all("checkpoint_" in cp.name for cp in checkpoints)


class TestCLICheckpointArgs:
    """Test suite for CLI checkpoint argument handling."""

    def test_resume_flag_sets_explicit_resume(self):
        """Test that --resume flag sets explicit_resume."""
        # This tests the integration between CLI and config
        config = CompilerConfig()
        
        # Simulate what compile_story.py does
        config.checkpoint.explicit_resume = True
        
        assert config.checkpoint.should_resume() is True

    def test_no_checkpoint_disables_checkpoint(self):
        """Test that --no-checkpoint disables checkpointing."""
        config = CompilerConfig()
        
        # Simulate what compile_story.py does
        config.checkpoint.enabled = False
        
        assert config.checkpoint.enabled is False

    def test_checkpoint_file_sets_explicit_path(self):
        """Test that --checkpoint-file sets explicit checkpoint path."""
        config = CompilerConfig()
        
        # Simulate what compile_story.py does
        explicit_path = Path("custom/checkpoint.json")
        config.checkpoint.explicit_checkpoint_file = explicit_path
        
        assert config.checkpoint.checkpoint_path == explicit_path
        assert config.checkpoint.should_resume() is True


class TestCrossBookCheckpointPrevention:
    """Test suite for preventing cross-book checkpoint collisions."""

    @pytest.fixture
    def temp_checkpoint_dir(self):
        """Create a temporary checkpoint directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield Path(tmpdir)

    def test_different_books_get_different_checkpoint_files(self, temp_checkpoint_dir):
        """Test that different books create different checkpoint files."""
        config1 = CheckpointConfig(checkpoint_dir=temp_checkpoint_dir)
        config2 = CheckpointConfig(checkpoint_dir=temp_checkpoint_dir)
        
        config1.set_source("animal_farm.pdf", "Animal Farm content...")
        config2.set_source("1984.pdf", "1984 content...")
        
        # Different files
        assert config1.checkpoint_filename != config2.checkpoint_filename
        assert config1.checkpoint_path != config2.checkpoint_path

    def test_same_book_different_editions_get_different_files(self, temp_checkpoint_dir):
        """Test that different editions create different checkpoint files."""
        config1 = CheckpointConfig(checkpoint_dir=temp_checkpoint_dir)
        config2 = CheckpointConfig(checkpoint_dir=temp_checkpoint_dir)
        
        config1.set_source("book.pdf", "First edition content...")
        config2.set_source("book.pdf", "Second edition content...")
        
        # Different files even with same filename
        assert config1.checkpoint_filename != config2.checkpoint_filename

    def test_checkpoint_wont_load_wrong_source(self, temp_checkpoint_dir):
        """Test that checkpoint for wrong source is not loaded."""
        from compiler.orchestrator import CheckpointData
        
        # Create a checkpoint for "book1.pdf"
        checkpoint = CheckpointData(
            phase="ONTOLOGY",
            progress=0.35,
            timestamp="2026-01-05T12:00:00",
            source_filename="book1.pdf",
            source_hash="aaaa1111",
            chunks=[{"id": "1"}]
        )
        
        # Save it
        checkpoint_path = temp_checkpoint_dir / "checkpoint_aaaa1111.json"
        with open(checkpoint_path, 'w', encoding='utf-8') as f:
            json.dump(checkpoint.to_dict(), f)
        
        # Try to load for "book2.pdf" - should not match
        config = CheckpointConfig(checkpoint_dir=temp_checkpoint_dir)
        config.set_source("book2.pdf", "Different book content")
        config.explicit_resume = True
        
        # The checkpoint path for book2 would be different
        assert not config.checkpoint_path.exists()


class TestBackwardCompatibility:
    """Test suite for backward compatibility with old checkpoints."""

    def test_old_checkpoint_without_source_info(self):
        """Test loading checkpoint that doesn't have source info."""
        from compiler.orchestrator import CheckpointData
        
        # Old checkpoint format without source fields
        old_data = {
            "phase": "ONTOLOGY",
            "progress": 0.35,
            "timestamp": "2026-01-05T12:00:00",
            "chunks": [{"id": "1"}]
        }
        
        checkpoint = CheckpointData.from_dict(old_data)
        
        # Should load with empty source info
        assert checkpoint.source_filename == ""
        assert checkpoint.source_hash == ""
        assert checkpoint.phase == "ONTOLOGY"

    def test_fallback_checkpoint_filename(self):
        """Test fallback filename when source not set."""
        config = CheckpointConfig()
        
        # Without setting source, should use legacy filename
        assert config.checkpoint_filename == "checkpoint.json"

