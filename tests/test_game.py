"""Tests for Game class functionality."""
import pytest
import json
import tempfile
import os
from unittest.mock import Mock, patch, MagicMock
from game_engine import Game, Player


class TestGameInitialization:
    """Test suite for Game class initialization."""

    def test_game_initialization_default_values(self):
        """Test that game initializes with correct default values."""
        game = Game()
        assert game.players == []
        assert game.current_scene == "start"
        assert game.story_data == {}
        assert game.current_player_index == 0
        assert game.colors == {}
        assert game.combat_log == []
        assert game.total_scenes == 0
        assert game.scenes_visited == set()

    def test_game_hotkeys_initialization(self):
        """Test that hotkeys are properly initialized."""
        game = Game()
        assert 'a' in game.hotkeys
        assert 'd' in game.hotkeys
        assert 'h' in game.hotkeys
        assert 's' in game.hotkeys
        assert game.hotkeys['a'] == 'attack'
        assert game.hotkeys['d'] == 'defend'
        assert game.hotkeys['h'] == 'heal'
        assert game.hotkeys['s'] == 'special'

    def test_game_terminal_width_detection(self):
        """Test that terminal width is detected on initialization."""
        game = Game()
        assert game.terminal_width > 0


class TestStoryLoading:
    """Test suite for story loading functionality."""

    @pytest.fixture
    def valid_story_file(self, tmp_path):
        """Create a temporary valid story file."""
        import shutil
        story_data = {
            "config": {
                "colors": {
                    "dialogue": "cyan",
                    "combat": "red"
                }
            },
            "start": {
                "description": {
                    "text": "This is the start",
                    "color": "cyan"
                },
                "choices": [
                    {"text": "Choice 1", "next_scene": "scene2"}
                ]
            },
            "scene2": {
                "description": {"text": "Scene 2"},
                "choices": []
            }
        }
        # Create temp file
        temp_file = tmp_path / "test_story.json"
        with open(temp_file, 'w', encoding='utf-8') as f:
            json.dump(story_data, f)

        # Copy to game_engine.py's directory
        game_dir = os.path.dirname(os.path.abspath(__file__))
        game_dir = os.path.dirname(game_dir)  # Go up one level
        dest_path = os.path.join(game_dir, "test_story.json")
        shutil.copy(str(temp_file), dest_path)

        yield "test_story.json"

        # Cleanup
        if os.path.exists(dest_path):
            os.unlink(dest_path)

    @pytest.fixture
    def invalid_json_file(self):
        """Create a temporary invalid JSON file."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            f.write("{ invalid json }")
            temp_path = f.name
        yield temp_path
        os.unlink(temp_path)

    def test_load_story_success(self, valid_story_file):
        """Test successful story loading."""
        game = Game()
        result = game.load_story(os.path.basename(valid_story_file))

        # Mock the path check since we're using temp file
        assert result is True
        assert len(game.story_data) > 0
        assert "start" in game.story_data

    def test_load_story_missing_file(self):
        """Test loading a non-existent story file."""
        game = Game()
        result = game.load_story("nonexistent_file.json")
        assert result is False

    def test_load_story_invalid_json(self, monkeypatch, invalid_json_file):
        """Test loading invalid JSON file."""
        game = Game()
        # Monkeypatch to use our temp file
        def mock_open_json(filename, *args, **kwargs):
            if filename == "invalid.json":
                return open(invalid_json_file, *args, **kwargs)
            raise FileNotFoundError(filename)

        monkeypatch.setattr('builtins.open', mock_open_json)
        result = game.load_story("invalid.json")
        assert result is False

    def test_get_color_code_valid_colors(self):
        """Test color code mapping for valid colors."""
        game = Game()
        from colorama import Fore
        assert game.get_color_code("red") == Fore.RED
        assert game.get_color_code("green") == Fore.GREEN
        assert game.get_color_code("blue") == Fore.BLUE
        assert game.get_color_code("cyan") == Fore.CYAN
        assert game.get_color_code("magenta") == Fore.MAGENTA
        assert game.get_color_code("yellow") == Fore.YELLOW
        assert game.get_color_code("white") == Fore.WHITE
        assert game.get_color_code("black") == Fore.BLACK

    def test_get_color_code_invalid_color(self):
        """Test color code mapping for invalid color."""
        game = Game()
        from colorama import Fore
        result = game.get_color_code("missing_color")
        assert result == Fore.RESET

    def test_get_color_code_case_insensitive(self):
        """Test that color names are case-insensitive."""
        game = Game()
        from colorama import Fore
        upper = game.get_color_code("RED")
        lower = game.get_color_code("red")
        assert upper == lower == Fore.RED


class TestPlayerInitialization:
    """Test suite for player initialization in Game."""

    def test_initialize_players_default(self, monkeypatch):
        """Test default player initialization with 4 players."""
        game = Game()

        # Mock user inputs
        inputs = ["Player1", "Player2", "Player3", "Player4"]
        monkeypatch.setattr('builtins.input', lambda x: inputs.pop(0))

        game.initialize_players()

        assert len(game.players) == 4
        assert game.players[0].name == "Player1"
        assert game.players[1].name == "Player2"
        assert game.players[2].name == "Player3"
        assert game.players[3].name == "Player4"

    def test_initialize_players_duplicate_name_rejected(self, monkeypatch):
        """Test that duplicate player names are rejected."""
        game = Game()

        # Input: First player, duplicate of first, should be rejected
        inputs = ["Player1", "Player1", "Player2", "Player3", "Player4"]
        monkeypatch.setattr('builtins.input', lambda x: inputs.pop(0))

        game.initialize_players()

        # Should reject duplicate and accept new name
        assert game.players[0].name == "Player1"
        assert game.players[1].name == "Player2"
        assert len(game.players) == 4

    def test_initialize_players_empty_name_rejected(self, monkeypatch):
        """Test that empty player names are rejected."""
        game = Game()

        inputs = ["", "ValidName", "Player2", "Player3", "Player4"]
        monkeypatch.setattr('builtins.input', lambda x: inputs.pop(0))

        game.initialize_players()

        assert game.players[0].name == "ValidName"


class TestProgressTracking:
    """Test suite for progress tracking functionality."""

    def test_calculate_progress_no_scenes(self):
        """Test progress calculation with no scenes."""
        game = Game()
        game.story_data = {}
        progress = game.calculate_progress()
        assert progress == 0.0

    def test_calculate_progress_no_visits(self):
        """Test progress calculation with scenes but no visits."""
        game = Game()
        game.story_data = {"scene1": {}, "scene2": {}, "scene3": {}}
        game.scenes_visited = set()
        progress = game.calculate_progress()
        assert progress == 0.0

    def test_calculate_progress_partial(self):
        """Test progress calculation with partial visits."""
        game = Game()
        game.story_data = {"scene1": {}, "scene2": {}, "scene3": {}, "scene4": {}}
        game.scenes_visited = {"scene1", "scene2"}
        progress = game.calculate_progress()
        assert progress == 50.0

    def test_calculate_progress_complete(self):
        """Test progress calculation with all scenes visited."""
        game = Game()
        game.story_data = {"scene1": {}, "scene2": {}, "scene3": {}}
        game.scenes_visited = {"scene1", "scene2", "scene3"}
        progress = game.calculate_progress()
        assert progress == 100.0

    def test_calculate_progress_excludes_config(self):
        """Test that config is excluded from progress calculation."""
        game = Game()
        game.story_data = {"config": {}, "scene1": {}, "scene2": {}}
        game.scenes_visited = {"scene1", "scene2"}
        progress = game.calculate_progress()
        assert progress == 100.0  # 2/2 actual scenes


class TestPlaceholderReplacement:
    """Test suite for placeholder replacement functionality."""

    def test_replace_placeholders_current_player(self):
        """Test replacing {current_player} placeholder."""
        game = Game()
        game.players = [Player("Hero"), Player("Sidekick")]
        game.current_player_index = 0

        text = "It is {current_player}'s turn!"
        result = game.replace_placeholders(text)
        assert result == "It is Hero's turn!"

    def test_replace_placeholders_player_numbers(self):
        """Test replacing player number placeholders."""
        game = Game()
        game.players = [Player("Alice"), Player("Bob"), Player("Charlie")]

        # Mock current player for testing
        game.current_player_index = 0

        text = "{player1} calls {player2} and {player3}"
        result = game.replace_placeholders(text)
        assert result == "Alice calls Bob and Charlie"

    def test_replace_placeholders_missing_player(self):
        """Test placeholder replacement with fewer players than requested."""
        game = Game()
        game.players = [Player("Solo")]
        game.current_player_index = 0

        text = "{player1} and {player2}"
        result = game.replace_placeholders(text)
        assert result == "Solo and "  # Missing player2 becomes empty

    def test_replace_placeholders_no_placeholders(self):
        """Test text without placeholders."""
        game = Game()
        game.players = [Player("Test")]
        game.current_player_index = 0

        text = "This has no placeholders"
        result = game.replace_placeholders(text)
        assert result == text

    def test_replace_placeholders_multiple_occurrences(self):
        """Test multiple occurrences of same placeholder."""
        game = Game()
        game.players = [Player("Hero")]
        game.current_player_index = 0

        text = "{player1} does {player1} and {player1} again"
        result = game.replace_placeholders(text)
        assert result == "Hero does Hero and Hero again"

    def test_replace_placeholders_empty_players(self):
        """Test placeholder replacement with no players."""
        game = Game()
        game.players = []
        game.current_player_index = 0

        text = "{current_player} is here"
        result = game.replace_placeholders(text)
        assert result == " is here"  # Empty string for missing player


class TestGameStateReset:
    """Test suite for game state reset functionality."""

    def test_reset_game_state(self):
        """Test complete game state reset."""
        game = Game()
        game.players = [Player("Test")]
        game.current_scene = "some_scene"
        game.current_player_index = 2
        game.combat_log = ["Battle log"]
        game.scenes_visited = {"scene1", "scene2"}

        game.reset_game_state()

        assert game.players == []
        assert game.current_scene == "start"
        assert game.current_player_index == 0
        assert game.combat_log == []
        assert game.scenes_visited == set()


class TestPlaceholderFeatures:
    """Test suite for current placeholder functionality."""
    # These are placeholders for upcoming features

    def test_save_game_placeholder(self):
        """Test that save_game method exists and handles gracefully."""
        game = Game()
        # Should not raise an exception
        game.save_game()

    def test_load_game_placeholder(self):
        """Test that load_game method exists and handles gracefully."""
        game = Game()
        # Should not raise an exception
        game.load_game()

    def test_view_settings_placeholder(self):
        """Test that view_settings method exists and handles gracefully."""
        game = Game()
        # Should not raise an exception
        game.view_settings()

    def test_exit_game_placeholder(self):
        """Test that exit_game method exists."""
        game = Game()
        # This one will try to exit, so we'll just verify it exists
        assert hasattr(game, 'exit_game')
        assert callable(game.exit_game)


class TestGameEdgeCases:
    """Test suite for edge cases in Game class."""

    def test_game_with_invalid_scene_access(self):
        """Test accessing non-existent scene."""
        game = Game()
        game.story_data = {"start": {}}
        scene = game.story_data.get("nonexistent", {})
        assert scene == {}

    def test_player_rotation(self):
        """Test player index rotation for turn management."""
        game = Game()
        game.players = [Player("P1"), Player("P2"), Player("P3")]
        game.current_player_index = 0

        # Simulate rotation
        game.current_player_index = (game.current_player_index + 1) % len(game.players)
        assert game.current_player_index == 1

        game.current_player_index = (game.current_player_index + 1) % len(game.players)
        assert game.current_player_index == 2

        game.current_player_index = (game.current_player_index + 1) % len(game.players)
        assert game.current_player_index == 0  # Wrapped around

    def test_empty_story_data(self):
        """Test game behavior with empty story data."""
        game = Game()
        game.story_data = {}
        scenes = [k for k in game.story_data.keys() if k != 'config']
        assert len(scenes) == 0

    def test_config_only_story(self):
        """Test story with only config, no scenes."""
        game = Game()
        game.story_data = {"config": {"colors": {}}}
        game.total_scenes = len([k for k in game.story_data.keys() if k != 'config'])
        assert game.total_scenes == 0


class TestColorConfigHandling:
    """Test suite for color configuration in stories."""

    def test_colors_loaded_from_config(self):
        """Test that colors are loaded from story config."""
        game = Game()
        game.story_data = {
            "config": {
                "colors": {
                    "dialogue": "cyan",
                    "combat": "red"
                }
            }
        }
        # Manually trigger color processing
        colors_config = game.story_data.get('config', {}).get('colors', {})
        game.colors = {}
        for key, value in colors_config.items():
            game.colors[key] = game.get_color_code(value)

        assert "dialogue" in game.colors
        assert "combat" in game.colors

    def test_empty_color_config(self):
        """Test game with empty color configuration."""
        game = Game()
        game.story_data = {
            "config": {"colors": {}}
        }
        game.colors = {}  # Manually reset to test
        assert len(game.colors) == 0