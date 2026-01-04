"""Tests for StoryLoader."""
import pytest
import json
import tempfile
import os
from game.story.loader import StoryLoader, StoryValidationError


@pytest.fixture
def temp_story_file():
    """Create a temporary story file."""
    def _create(content):
        fd, path = tempfile.mkstemp(suffix='.json')
        os.close(fd)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(content, f)
        return path
    
    paths = []
    def factory(content):
        path = _create(content)
        paths.append(path)
        return path
    
    yield factory
    
    for path in paths:
        if os.path.exists(path):
            os.unlink(path)


class TestStoryLoaderInitialization:
    """Test suite for StoryLoader initialization."""

    def test_initialization_default(self):
        """Test default initialization."""
        loader = StoryLoader()
        assert loader._base_path is not None
        assert loader.story_data == {}
        assert loader.config == {}

    def test_initialization_custom_path(self):
        """Test initialization with custom path."""
        loader = StoryLoader("/custom/path")
        assert loader._base_path == "/custom/path"


class TestStoryLoaderLoad:
    """Test suite for story loading."""

    def test_load_valid_story(self, temp_story_file):
        """Test loading a valid story file."""
        story = {
            "config": {"colors": {"dialogue": "cyan"}},
            "start": {
                "title": "Beginning",
                "description": {"text": "Welcome!"},
                "choices": [{"text": "Continue", "next_scene": "scene2"}]
            },
            "scene2": {
                "description": {"text": "Scene 2"},
                "choices": []
            }
        }
        path = temp_story_file(story)
        
        loader = StoryLoader()
        success, data = loader.load(path)
        
        assert success is True
        assert "start" in data
        assert "scene2" in data

    def test_load_extracts_config(self, temp_story_file):
        """Test that config is extracted on load."""
        story = {
            "config": {"colors": {"dialogue": "cyan"}},
            "start": {"choices": []}
        }
        path = temp_story_file(story)
        
        loader = StoryLoader()
        loader.load(path)
        
        assert loader.config.get("colors") == {"dialogue": "cyan"}

    def test_load_nonexistent_file(self):
        """Test loading a file that doesn't exist."""
        loader = StoryLoader()
        success, data = loader.load("nonexistent_file.json")
        
        assert success is False
        assert data == {}
        assert len(loader.validation_errors) > 0

    def test_load_invalid_json(self, temp_story_file):
        """Test loading invalid JSON."""
        fd, path = tempfile.mkstemp(suffix='.json')
        os.close(fd)
        with open(path, 'w') as f:
            f.write("{ invalid json }")
        
        try:
            loader = StoryLoader()
            success, data = loader.load(path)
            
            assert success is False
            assert len(loader.validation_errors) > 0
        finally:
            os.unlink(path)


class TestStoryLoaderValidation:
    """Test suite for story validation."""

    def test_validate_valid_story(self, temp_story_file):
        """Test validating a valid story."""
        story = {
            "start": {
                "choices": [{"text": "Go", "next_scene": "scene2"}]
            },
            "scene2": {"choices": []}
        }
        path = temp_story_file(story)
        
        loader = StoryLoader()
        loader.load(path)
        
        assert loader.validate() is True
        assert len(loader.validation_errors) == 0

    def test_validate_missing_start(self, temp_story_file):
        """Test validation fails without start scene."""
        story = {
            "scene1": {"choices": []}
        }
        path = temp_story_file(story)
        
        loader = StoryLoader()
        loader.load(path)
        
        assert loader.validate() is False
        assert any("start" in e.lower() for e in loader.validation_errors)

    def test_validate_broken_reference(self, temp_story_file):
        """Test validation catches broken scene references."""
        story = {
            "start": {
                "choices": [{"text": "Go", "next_scene": "nonexistent"}]
            }
        }
        path = temp_story_file(story)
        
        loader = StoryLoader()
        loader.load(path)
        
        assert loader.validate() is False
        assert any("nonexistent" in e for e in loader.validation_errors)

    def test_validate_allows_end_reference(self, temp_story_file):
        """Test that 'end' is a valid scene reference."""
        story = {
            "start": {
                "choices": [{"text": "End", "next_scene": "end"}]
            }
        }
        path = temp_story_file(story)
        
        loader = StoryLoader()
        loader.load(path)
        
        assert loader.validate() is True

    def test_validate_no_data(self):
        """Test validation with no data loaded."""
        loader = StoryLoader()
        
        assert loader.validate() is False


class TestStoryLoaderGetters:
    """Test suite for getter methods."""

    def test_get_scenes(self, temp_story_file):
        """Test getting scenes (excluding config)."""
        story = {
            "config": {},
            "start": {"choices": []},
            "scene2": {"choices": []}
        }
        path = temp_story_file(story)
        
        loader = StoryLoader()
        loader.load(path)
        
        scenes = loader.get_scenes()
        
        assert "start" in scenes
        assert "scene2" in scenes
        assert "config" not in scenes

    def test_get_scene(self, temp_story_file):
        """Test getting a specific scene."""
        story = {
            "start": {"title": "Beginning", "choices": []}
        }
        path = temp_story_file(story)
        
        loader = StoryLoader()
        loader.load(path)
        
        scene = loader.get_scene("start")
        
        assert scene is not None
        assert scene.get("title") == "Beginning"

    def test_get_scene_nonexistent(self, temp_story_file):
        """Test getting a scene that doesn't exist."""
        story = {"start": {"choices": []}}
        path = temp_story_file(story)
        
        loader = StoryLoader()
        loader.load(path)
        
        scene = loader.get_scene("nonexistent")
        
        assert scene is None

    def test_get_scene_count(self, temp_story_file):
        """Test getting scene count."""
        story = {
            "config": {},
            "start": {},
            "scene2": {},
            "scene3": {}
        }
        path = temp_story_file(story)
        
        loader = StoryLoader()
        loader.load(path)
        
        assert loader.get_scene_count() == 3

    def test_get_colors_config(self, temp_story_file):
        """Test getting colors config."""
        story = {
            "config": {"colors": {"dialogue": "cyan", "combat": "red"}},
            "start": {}
        }
        path = temp_story_file(story)
        
        loader = StoryLoader()
        loader.load(path)
        
        colors = loader.get_colors_config()
        
        assert colors.get("dialogue") == "cyan"
        assert colors.get("combat") == "red"

    def test_get_all_scene_ids(self, temp_story_file):
        """Test getting all scene IDs."""
        story = {
            "config": {},
            "start": {},
            "forest": {},
            "castle": {}
        }
        path = temp_story_file(story)
        
        loader = StoryLoader()
        loader.load(path)
        
        ids = loader.get_all_scene_ids()
        
        assert "start" in ids
        assert "forest" in ids
        assert "castle" in ids
        assert "config" not in ids

