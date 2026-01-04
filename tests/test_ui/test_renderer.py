"""Tests for TerminalRenderer."""
import pytest
from unittest.mock import patch, MagicMock
from game.ui.terminal.renderer import TerminalRenderer
from game.ui.base import InputResult
from game.core.config import ConfigManager


class MockPlayer:
    """Mock player for testing."""
    def __init__(self, name: str):
        self.name = name
        self.health = 100
        self.max_health = 100
        self.attack = 10
        self.defense = 10
        self.status_effects = []


class MockScene:
    """Mock scene for testing."""
    def __init__(self, title: str = "Test Scene"):
        self.scene_id = "test"
        self.title = title
        self.description = MockDescription()
        self.choices = []

class MockDescription:
    """Mock description for testing."""
    def __init__(self):
        self.text = "Test description"
        self.color = ""


@pytest.fixture
def renderer():
    """Create a terminal renderer for tests."""
    ConfigManager.reset_instance()
    r = TerminalRenderer()
    yield r
    ConfigManager.reset_instance()


class TestTerminalRendererInitialization:
    """Test suite for renderer initialization."""

    def test_initialization(self):
        """Test default initialization."""
        ConfigManager.reset_instance()
        renderer = TerminalRenderer()
        assert renderer._terminal_width > 0
        ConfigManager.reset_instance()

    def test_set_colors(self):
        """Test setting custom colors."""
        ConfigManager.reset_instance()
        renderer = TerminalRenderer()
        renderer.set_colors({"dialogue": "cyan"})
        assert renderer._colors["dialogue"] == "cyan"
        ConfigManager.reset_instance()


class TestTerminalRendererDisplay:
    """Test suite for display methods."""

    def test_display_message_info(self, renderer, capsys):
        """Test displaying info message."""
        renderer.display_message("Test message", "info")
        captured = capsys.readouterr()
        assert "Test message" in captured.out

    def test_display_message_error(self, renderer, capsys):
        """Test displaying error message."""
        renderer.display_message("Error occurred", "error")
        captured = capsys.readouterr()
        assert "Error occurred" in captured.out

    def test_display_message_success(self, renderer, capsys):
        """Test displaying success message."""
        renderer.display_message("Success!", "success")
        captured = capsys.readouterr()
        assert "Success!" in captured.out

    def test_display_choices(self, renderer, capsys):
        """Test displaying choices."""
        choices = ["Choice 1", "Choice 2", "Choice 3"]
        renderer.display_choices(choices)
        captured = capsys.readouterr()
        
        assert "Choice 1" in captured.out
        assert "Choice 2" in captured.out
        assert "Choice 3" in captured.out

    def test_display_player_status(self, renderer, capsys):
        """Test displaying player status."""
        player = MockPlayer("Hero")
        renderer.display_player_status(player)
        captured = capsys.readouterr()
        
        assert "Hero" in captured.out

    def test_display_all_players_status(self, renderer, capsys):
        """Test displaying all players' status."""
        players = [MockPlayer("Hero1"), MockPlayer("Hero2")]
        renderer.display_all_players_status(players)
        captured = capsys.readouterr()
        
        assert "Hero1" in captured.out
        assert "Hero2" in captured.out

    def test_display_combat_log(self, renderer, capsys):
        """Test displaying combat log."""
        messages = ["Attack 1", "Attack 2", "Attack 3"]
        renderer.display_combat_log(messages)
        captured = capsys.readouterr()
        
        assert "Attack 1" in captured.out
        assert "Combat Log" in captured.out

    def test_display_progress_bar(self, renderer, capsys):
        """Test displaying progress bar."""
        renderer.display_progress_bar(50.0)
        captured = capsys.readouterr()
        
        assert "50.0%" in captured.out

    def test_display_main_menu(self, renderer, capsys):
        """Test displaying main menu."""
        options = [
            {"title": "New Game", "description": "Start a new game"},
            {"title": "Exit", "description": "Quit the game"}
        ]
        renderer.display_main_menu(options)
        captured = capsys.readouterr()
        
        assert "New Game" in captured.out
        assert "Exit" in captured.out

    def test_display_scene(self, renderer, capsys):
        """Test displaying a scene."""
        scene = MockScene("Test Title")
        players = [MockPlayer("Hero")]
        
        with patch.object(renderer, 'clear_screen'):
            renderer.display_scene(scene, players)
        
        captured = capsys.readouterr()
        assert "Test Title" in captured.out


class TestTerminalRendererInput:
    """Test suite for input methods."""

    def test_get_text_input(self, renderer):
        """Test getting text input."""
        with patch('builtins.input', return_value="test input"):
            result = renderer.get_text_input("Enter text:")
            
            assert result.value == "test input"
            assert result.cancelled is False

    def test_get_text_input_cancelled(self, renderer):
        """Test cancelled text input."""
        with patch('builtins.input', side_effect=KeyboardInterrupt):
            result = renderer.get_text_input("Enter text:")
            
            assert result.cancelled is True

    def test_get_choice_input_valid(self, renderer):
        """Test getting valid choice input."""
        with patch('builtins.input', return_value="2"):
            result = renderer.get_choice_input("Choose:", 3)
            
            assert result.index == 1  # 0-based
            assert result.cancelled is False

    def test_get_choice_input_invalid_then_valid(self, renderer):
        """Test invalid then valid choice input."""
        inputs = iter(["5", "abc", "2"])
        with patch('builtins.input', side_effect=lambda x: next(inputs)):
            result = renderer.get_choice_input("Choose:", 3)
            
            assert result.index == 1

    def test_get_yes_no_input_yes(self, renderer):
        """Test yes input."""
        with patch('builtins.input', return_value="yes"):
            result = renderer.get_yes_no_input("Continue?")
            assert result is True

    def test_get_yes_no_input_no(self, renderer):
        """Test no input."""
        with patch('builtins.input', return_value="no"):
            result = renderer.get_yes_no_input("Continue?")
            assert result is False

    def test_get_yes_no_input_y(self, renderer):
        """Test y input."""
        with patch('builtins.input', return_value="y"):
            result = renderer.get_yes_no_input("Continue?")
            assert result is True

    def test_get_combat_action_hotkey(self, renderer):
        """Test combat action with hotkey."""
        actions = [
            {"name": "Attack (A)", "description": "Attack enemy"},
            {"name": "Defend (D)", "description": "Defend yourself"}
        ]
        
        with patch('builtins.input', return_value="a"):
            result = renderer.get_combat_action("Hero", actions)
            
            assert result.index == 0

    def test_get_combat_action_number(self, renderer):
        """Test combat action with number."""
        actions = [
            {"name": "Attack", "description": "Attack enemy"},
            {"name": "Defend", "description": "Defend yourself"}
        ]
        
        with patch('builtins.input', return_value="2"):
            result = renderer.get_combat_action("Hero", actions)
            
            assert result.index == 1


class TestTerminalRendererAnimations:
    """Test suite for animation methods."""

    def test_pause(self, renderer):
        """Test pause method."""
        import time
        start = time.time()
        renderer.pause(0.1)
        elapsed = time.time() - start
        
        assert elapsed >= 0.1

    def test_wait_for_continue(self, renderer):
        """Test wait for continue."""
        with patch('builtins.input', return_value=""):
            # Should not raise
            renderer.wait_for_continue()


class TestTerminalRendererColorHelpers:
    """Test suite for color helper methods."""

    def test_get_color_valid(self, renderer):
        """Test getting a valid color."""
        color = renderer._get_color("red")
        # Should return something (empty string if colorama not available)
        assert isinstance(color, str)

    def test_get_color_invalid(self, renderer):
        """Test getting an invalid color."""
        color = renderer._get_color("notacolor")
        assert isinstance(color, str)

    def test_get_color_case_insensitive(self, renderer):
        """Test that color lookup is case insensitive."""
        color1 = renderer._get_color("RED")
        color2 = renderer._get_color("red")
        assert color1 == color2

