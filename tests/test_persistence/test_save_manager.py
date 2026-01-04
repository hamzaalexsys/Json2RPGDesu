"""Tests for SaveManager."""
import pytest
import tempfile
import os
import json
import shutil
from game.persistence.save_manager import SaveManager


@pytest.fixture
def temp_save_dir():
    """Create a temporary save directory."""
    temp_dir = tempfile.mkdtemp()
    yield temp_dir
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def save_manager(temp_save_dir):
    """Create a SaveManager with a temp directory."""
    return SaveManager(temp_save_dir)


@pytest.fixture
def sample_game_state():
    """Create sample game state data."""
    return {
        "players": [
            {"name": "Hero", "health": 80, "max_health": 100}
        ],
        "current_scene": "forest",
        "scenes_visited": ["start", "forest"]
    }


class TestSaveManagerInitialization:
    """Test suite for SaveManager initialization."""

    def test_creates_save_directory(self, temp_save_dir):
        """Test that save directory is created."""
        save_dir = os.path.join(temp_save_dir, "new_saves")
        manager = SaveManager(save_dir)
        
        assert os.path.exists(save_dir)

    def test_uses_existing_directory(self, temp_save_dir):
        """Test that existing directory is used."""
        manager = SaveManager(temp_save_dir)
        
        assert manager._save_dir == temp_save_dir


class TestSaveManagerSaveGame:
    """Test suite for saving games."""

    def test_save_game_success(self, save_manager, sample_game_state):
        """Test successful game save."""
        result = save_manager.save_game(sample_game_state, slot=1)
        
        assert result is True
        assert save_manager.slot_exists(1)

    def test_save_game_creates_file(self, save_manager, sample_game_state, temp_save_dir):
        """Test that save creates a file."""
        save_manager.save_game(sample_game_state, slot=2)
        
        filepath = os.path.join(temp_save_dir, "save_2.json")
        assert os.path.exists(filepath)

    def test_save_game_with_metadata(self, save_manager, sample_game_state):
        """Test saving with metadata."""
        metadata = {"chapter": 2, "difficulty": "hard"}
        save_manager.save_game(sample_game_state, slot=1, metadata=metadata)
        
        info = save_manager.get_save_info(1)
        assert info["metadata"]["chapter"] == 2

    def test_save_game_invalid_slot(self, save_manager, sample_game_state):
        """Test saving to invalid slot."""
        result = save_manager.save_game(sample_game_state, slot=0)
        assert result is False
        
        result = save_manager.save_game(sample_game_state, slot=100)
        assert result is False

    def test_save_game_overwrite(self, save_manager, sample_game_state):
        """Test that saving overwrites existing save."""
        save_manager.save_game(sample_game_state, slot=1)
        
        new_state = {"players": [], "current_scene": "end"}
        save_manager.save_game(new_state, slot=1)
        
        loaded = save_manager.load_game(1)
        assert loaded["current_scene"] == "end"


class TestSaveManagerLoadGame:
    """Test suite for loading games."""

    def test_load_game_success(self, save_manager, sample_game_state):
        """Test successful game load."""
        save_manager.save_game(sample_game_state, slot=1)
        
        loaded = save_manager.load_game(1)
        
        assert loaded is not None
        assert loaded["current_scene"] == "forest"

    def test_load_game_not_found(self, save_manager):
        """Test loading non-existent save."""
        loaded = save_manager.load_game(1)
        
        assert loaded is None

    def test_load_game_invalid_slot(self, save_manager):
        """Test loading from invalid slot."""
        loaded = save_manager.load_game(0)
        assert loaded is None
        
        loaded = save_manager.load_game(100)
        assert loaded is None

    def test_load_game_corrupted_file(self, save_manager, temp_save_dir):
        """Test loading corrupted save file."""
        filepath = os.path.join(temp_save_dir, "save_1.json")
        with open(filepath, 'w') as f:
            f.write("{ invalid json }")
        
        loaded = save_manager.load_game(1)
        assert loaded is None


class TestSaveManagerDeleteSave:
    """Test suite for deleting saves."""

    def test_delete_save_success(self, save_manager, sample_game_state):
        """Test successful save deletion."""
        save_manager.save_game(sample_game_state, slot=1)
        
        result = save_manager.delete_save(1)
        
        assert result is True
        assert not save_manager.slot_exists(1)

    def test_delete_nonexistent_save(self, save_manager):
        """Test deleting non-existent save."""
        result = save_manager.delete_save(1)
        
        assert result is False

    def test_delete_invalid_slot(self, save_manager):
        """Test deleting invalid slot."""
        result = save_manager.delete_save(0)
        assert result is False


class TestSaveManagerSlotExists:
    """Test suite for slot existence checking."""

    def test_slot_exists_true(self, save_manager, sample_game_state):
        """Test slot exists returns true."""
        save_manager.save_game(sample_game_state, slot=1)
        
        assert save_manager.slot_exists(1) is True

    def test_slot_exists_false(self, save_manager):
        """Test slot exists returns false."""
        assert save_manager.slot_exists(1) is False

    def test_slot_exists_invalid(self, save_manager):
        """Test slot exists with invalid slot."""
        assert save_manager.slot_exists(0) is False
        assert save_manager.slot_exists(100) is False


class TestSaveManagerGetSaveInfo:
    """Test suite for getting save info."""

    def test_get_save_info_success(self, save_manager, sample_game_state):
        """Test getting save info."""
        save_manager.save_game(sample_game_state, slot=1, 
                               metadata={"chapter": 3})
        
        info = save_manager.get_save_info(1)
        
        assert info is not None
        assert info["slot"] == 1
        assert info["metadata"]["chapter"] == 3
        assert "timestamp" in info
        assert "version" in info

    def test_get_save_info_not_found(self, save_manager):
        """Test getting info for non-existent save."""
        info = save_manager.get_save_info(1)
        
        assert info is None


class TestSaveManagerListSaves:
    """Test suite for listing saves."""

    def test_list_saves_empty(self, save_manager):
        """Test listing saves when none exist."""
        saves = save_manager.list_saves()
        
        assert saves == []

    def test_list_saves_multiple(self, save_manager, sample_game_state):
        """Test listing multiple saves."""
        save_manager.save_game(sample_game_state, slot=1)
        save_manager.save_game(sample_game_state, slot=3)
        save_manager.save_game(sample_game_state, slot=5)
        
        saves = save_manager.list_saves()
        
        assert len(saves) == 3
        slots = [s["slot"] for s in saves]
        assert 1 in slots
        assert 3 in slots
        assert 5 in slots


class TestSaveManagerGetNextAvailableSlot:
    """Test suite for getting next available slot."""

    def test_first_slot_available(self, save_manager):
        """Test that first slot is available."""
        slot = save_manager.get_next_available_slot()
        
        assert slot == 1

    def test_finds_gap(self, save_manager, sample_game_state):
        """Test finding gap in save slots."""
        save_manager.save_game(sample_game_state, slot=1)
        save_manager.save_game(sample_game_state, slot=2)
        
        slot = save_manager.get_next_available_slot()
        
        assert slot == 3


class TestSaveManagerExportImport:
    """Test suite for export/import functionality."""

    def test_export_save(self, save_manager, sample_game_state, temp_save_dir):
        """Test exporting a save."""
        save_manager.save_game(sample_game_state, slot=1)
        
        export_path = os.path.join(temp_save_dir, "export.json")
        result = save_manager.export_save(1, export_path)
        
        assert result is True
        assert os.path.exists(export_path)

    def test_export_nonexistent_save(self, save_manager, temp_save_dir):
        """Test exporting non-existent save."""
        export_path = os.path.join(temp_save_dir, "export.json")
        result = save_manager.export_save(1, export_path)
        
        assert result is False

    def test_import_save(self, save_manager, sample_game_state, temp_save_dir):
        """Test importing a save."""
        # Create export file
        export_path = os.path.join(temp_save_dir, "import.json")
        with open(export_path, 'w') as f:
            json.dump({
                "version": "2.0.0",
                "game_state": sample_game_state
            }, f)
        
        result = save_manager.import_save(export_path, slot=2)
        
        assert result is True
        assert save_manager.slot_exists(2)

    def test_import_invalid_file(self, save_manager, temp_save_dir):
        """Test importing invalid file."""
        import_path = os.path.join(temp_save_dir, "invalid.json")
        with open(import_path, 'w') as f:
            json.dump({"no_game_state": True}, f)
        
        result = save_manager.import_save(import_path, slot=1)
        
        assert result is False


class TestSaveManagerBackup:
    """Test suite for backup functionality."""

    def test_create_backup(self, save_manager, sample_game_state, temp_save_dir):
        """Test creating a backup."""
        save_manager.save_game(sample_game_state, slot=1)
        
        backup_path = save_manager.create_backup(1)
        
        assert backup_path is not None
        assert os.path.exists(backup_path)

    def test_create_backup_nonexistent(self, save_manager):
        """Test creating backup of non-existent save."""
        backup_path = save_manager.create_backup(1)
        
        assert backup_path is None

