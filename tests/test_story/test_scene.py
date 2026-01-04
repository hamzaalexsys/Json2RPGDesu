"""Tests for SceneManager."""
import pytest
from game.story.scene import SceneManager, Scene, SceneDescription
from game.core.events import EventSystem, EventType


@pytest.fixture
def event_system():
    """Create an event system for tests."""
    return EventSystem()


@pytest.fixture
def sample_story_data():
    """Create sample story data."""
    return {
        "config": {"colors": {}},
        "start": {
            "title": "Beginning",
            "description": {"text": "Welcome to the adventure!", "color": "cyan"},
            "choices": [
                {"text": "Go left", "next_scene": "forest"},
                {"text": "Go right", "next_scene": "cave"}
            ]
        },
        "forest": {
            "title": "Forest",
            "description": {"text": "You enter a dark forest."},
            "choices": [{"text": "Continue", "next_scene": "end"}]
        },
        "cave": {
            "title": "Cave",
            "description": {"text": "You enter a mysterious cave."},
            "choices": []
        }
    }


class TestSceneDescription:
    """Test suite for SceneDescription."""

    def test_creation(self):
        """Test creating a scene description."""
        desc = SceneDescription(text="Hello", color="cyan")
        assert desc.text == "Hello"
        assert desc.color == "cyan"

    def test_default_color(self):
        """Test default color is empty."""
        desc = SceneDescription(text="Hello")
        assert desc.color == ""


class TestScene:
    """Test suite for Scene."""

    def test_from_dict_full(self):
        """Test creating scene from full dictionary."""
        data = {
            "title": "Test Scene",
            "description": {"text": "Description", "color": "cyan"},
            "choices": [{"text": "Choice 1"}]
        }
        
        scene = Scene.from_dict("test", data)
        
        assert scene.scene_id == "test"
        assert scene.title == "Test Scene"
        assert scene.description.text == "Description"
        assert len(scene.choices) == 1

    def test_from_dict_minimal(self):
        """Test creating scene from minimal dictionary."""
        data = {}
        
        scene = Scene.from_dict("test", data)
        
        assert scene.scene_id == "test"
        assert scene.title == "test"  # Falls back to scene_id

    def test_from_dict_string_description(self):
        """Test creating scene with string description."""
        data = {"description": "Simple text"}
        
        scene = Scene.from_dict("test", data)
        
        assert scene.description.text == "Simple text"

    def test_has_choices(self):
        """Test has_choices method."""
        scene_with = Scene(scene_id="test", choices=[{"text": "Choice"}])
        scene_without = Scene(scene_id="test", choices=[])
        
        assert scene_with.has_choices() is True
        assert scene_without.has_choices() is False

    def test_get_choice_count(self):
        """Test get_choice_count method."""
        scene = Scene(scene_id="test", choices=[{}, {}, {}])
        assert scene.get_choice_count() == 3

    def test_is_end_scene(self):
        """Test is_end detection."""
        end_scene = Scene.from_dict("end", {})
        no_choices = Scene.from_dict("empty", {"choices": []})
        has_choices = Scene.from_dict("normal", {"choices": [{}]})
        
        assert end_scene.is_end is True
        assert no_choices.is_end is True
        assert has_choices.is_end is False


class TestSceneManagerInitialization:
    """Test suite for SceneManager initialization."""

    def test_initialization_default(self):
        """Test default initialization."""
        manager = SceneManager()
        
        assert manager.current_scene_id == "start"
        assert manager.scenes_visited == set()
        assert manager.scene_history == []

    def test_initialization_with_data(self, sample_story_data):
        """Test initialization with story data."""
        manager = SceneManager(sample_story_data)
        
        assert manager._total_scenes == 3  # Excludes config

    def test_initialization_custom_start(self):
        """Test initialization with custom start scene."""
        manager = SceneManager(start_scene="intro")
        
        assert manager.current_scene_id == "intro"


class TestSceneManagerTransitions:
    """Test suite for scene transitions."""

    def test_transition_to_valid_scene(self, sample_story_data):
        """Test transitioning to a valid scene."""
        manager = SceneManager(sample_story_data)
        
        result = manager.transition_to("forest")
        
        assert result is True
        assert manager.current_scene_id == "forest"

    def test_transition_to_invalid_scene(self, sample_story_data):
        """Test transitioning to an invalid scene."""
        manager = SceneManager(sample_story_data)
        
        result = manager.transition_to("nonexistent")
        
        assert result is False
        assert manager.current_scene_id == "start"

    def test_transition_to_end(self, sample_story_data):
        """Test transitioning to 'end'."""
        manager = SceneManager(sample_story_data)
        
        result = manager.transition_to("end")
        
        assert result is True
        assert manager.current_scene_id == "end"

    def test_transition_tracks_visited(self, sample_story_data):
        """Test that transitions track visited scenes."""
        manager = SceneManager(sample_story_data)
        
        manager.transition_to("forest")
        manager.transition_to("cave")
        
        assert "forest" in manager.scenes_visited
        assert "cave" in manager.scenes_visited

    def test_transition_tracks_history(self, sample_story_data):
        """Test that transitions track scene history."""
        manager = SceneManager(sample_story_data)
        
        manager.transition_to("forest")
        manager.transition_to("cave")
        
        assert manager.scene_history == ["forest", "cave"]

    def test_transition_emits_event(self, sample_story_data, event_system):
        """Test that transition emits event."""
        manager = SceneManager(sample_story_data, event_system)
        events = []
        event_system.subscribe(EventType.SCENE_CHANGED, lambda e: events.append(e))
        
        manager.transition_to("forest")
        
        assert len(events) == 1
        assert events[0].data['new_scene'] == "forest"


class TestSceneManagerGetters:
    """Test suite for getter methods."""

    def test_get_current_scene(self, sample_story_data):
        """Test getting current scene."""
        manager = SceneManager(sample_story_data)
        
        scene = manager.get_current_scene()
        
        assert scene is not None
        assert scene.scene_id == "start"
        assert scene.title == "Beginning"

    def test_get_scene(self, sample_story_data):
        """Test getting a specific scene."""
        manager = SceneManager(sample_story_data)
        
        scene = manager.get_scene("forest")
        
        assert scene is not None
        assert scene.title == "Forest"

    def test_get_scene_nonexistent(self, sample_story_data):
        """Test getting a nonexistent scene."""
        manager = SceneManager(sample_story_data)
        
        scene = manager.get_scene("nonexistent")
        
        assert scene is None

    def test_get_scene_raw_data(self, sample_story_data):
        """Test getting raw scene data."""
        manager = SceneManager(sample_story_data)
        
        data = manager.get_scene_raw_data("start")
        
        assert data.get("title") == "Beginning"


class TestSceneManagerProgress:
    """Test suite for progress tracking."""

    def test_calculate_progress_no_visits(self, sample_story_data):
        """Test progress with no visits."""
        manager = SceneManager(sample_story_data)
        
        progress = manager.calculate_progress()
        
        assert progress == 0.0

    def test_calculate_progress_partial(self, sample_story_data):
        """Test progress with partial visits."""
        manager = SceneManager(sample_story_data)
        manager._scenes_visited = {"start", "forest"}  # 2 of 3
        
        progress = manager.calculate_progress()
        
        assert abs(progress - 66.67) < 1  # ~66.67%

    def test_calculate_progress_complete(self, sample_story_data):
        """Test progress at 100%."""
        manager = SceneManager(sample_story_data)
        manager._scenes_visited = {"start", "forest", "cave"}
        
        progress = manager.calculate_progress()
        
        assert progress == 100.0

    def test_mark_visited(self, sample_story_data):
        """Test marking current scene as visited."""
        manager = SceneManager(sample_story_data)
        
        manager.mark_visited()
        
        assert "start" in manager.scenes_visited


class TestSceneManagerNavigation:
    """Test suite for navigation methods."""

    def test_is_at_end_false(self, sample_story_data):
        """Test is_at_end when not at end."""
        manager = SceneManager(sample_story_data)
        
        assert manager.is_at_end() is False

    def test_is_at_end_true(self, sample_story_data):
        """Test is_at_end at end scene."""
        manager = SceneManager(sample_story_data)
        manager.transition_to("end")
        
        assert manager.is_at_end() is True

    def test_is_at_end_no_choices(self, sample_story_data):
        """Test is_at_end for scene with no choices."""
        manager = SceneManager(sample_story_data)
        manager.transition_to("cave")  # Has no choices
        
        assert manager.is_at_end() is True

    def test_can_go_back(self, sample_story_data):
        """Test can_go_back."""
        manager = SceneManager(sample_story_data)
        
        assert manager.can_go_back() is False
        
        manager.transition_to("forest")
        manager.transition_to("cave")
        
        assert manager.can_go_back() is True

    def test_go_back(self, sample_story_data):
        """Test going back to previous scene."""
        manager = SceneManager(sample_story_data)
        manager.transition_to("forest")
        manager.transition_to("cave")
        
        result = manager.go_back()
        
        assert result is True
        assert manager.current_scene_id == "forest"

    def test_go_back_no_history(self, sample_story_data):
        """Test go_back with no history."""
        manager = SceneManager(sample_story_data)
        
        result = manager.go_back()
        
        assert result is False


class TestSceneManagerReset:
    """Test suite for reset functionality."""

    def test_reset(self, sample_story_data):
        """Test resetting scene manager."""
        manager = SceneManager(sample_story_data)
        manager.transition_to("forest")
        manager.transition_to("cave")
        
        manager.reset()
        
        assert manager.current_scene_id == "start"
        assert manager.scenes_visited == set()
        assert manager.scene_history == []

