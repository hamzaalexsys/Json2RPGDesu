"""Tests for UI base classes."""
import pytest
from game.ui.base import UIInterface, InputResult


class TestInputResult:
    """Test suite for InputResult."""

    def test_default_values(self):
        """Test default input result values."""
        result = InputResult(value="test")
        
        assert result.value == "test"
        assert result.index == -1
        assert result.cancelled is False

    def test_with_index(self):
        """Test input result with index."""
        result = InputResult(value="2", index=1)
        
        assert result.index == 1

    def test_cancelled(self):
        """Test cancelled input result."""
        result = InputResult(value="", cancelled=True)
        
        assert result.cancelled is True


class TestUIInterface:
    """Test suite for UIInterface abstract class."""

    def test_is_abstract(self):
        """Test that UIInterface cannot be instantiated."""
        with pytest.raises(TypeError):
            UIInterface()

    def test_has_required_methods(self):
        """Test that UIInterface defines required methods."""
        assert hasattr(UIInterface, 'clear_screen')
        assert hasattr(UIInterface, 'display_title_screen')
        assert hasattr(UIInterface, 'display_main_menu')
        assert hasattr(UIInterface, 'display_scene')
        assert hasattr(UIInterface, 'display_choices')
        assert hasattr(UIInterface, 'display_player_status')
        assert hasattr(UIInterface, 'display_combat_state')
        assert hasattr(UIInterface, 'display_combat_log')
        assert hasattr(UIInterface, 'display_progress_bar')
        assert hasattr(UIInterface, 'display_message')
        assert hasattr(UIInterface, 'display_credits')
        assert hasattr(UIInterface, 'get_text_input')
        assert hasattr(UIInterface, 'get_choice_input')
        assert hasattr(UIInterface, 'get_yes_no_input')
        assert hasattr(UIInterface, 'get_combat_action')
        assert hasattr(UIInterface, 'animate_attack')
        assert hasattr(UIInterface, 'loading_animation')
        assert hasattr(UIInterface, 'wait_for_continue')
        assert hasattr(UIInterface, 'pause')

