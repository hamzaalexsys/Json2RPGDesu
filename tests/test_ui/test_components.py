"""Tests for terminal UI components."""
import pytest
from game.ui.terminal.components import (
    create_health_bar, create_status_box, create_progress_bar,
    create_menu_box, create_combat_header, create_section_header,
    create_divider, create_dialog_box, get_terminal_width
)


class MockPlayer:
    """Mock player for testing."""
    def __init__(self, name: str, health: int = 100, max_health: int = 100):
        self.name = name
        self.health = health
        self.max_health = max_health
        self.attack = 10
        self.defense = 10
        self.status_effects = []


class TestGetTerminalWidth:
    """Test suite for terminal width detection."""

    def test_returns_positive_number(self):
        """Test that terminal width is positive."""
        width = get_terminal_width()
        assert width > 0

    def test_returns_integer(self):
        """Test that terminal width is an integer."""
        width = get_terminal_width()
        assert isinstance(width, int)


class TestCreateHealthBar:
    """Test suite for health bar creation."""

    def test_full_health(self):
        """Test health bar at full health."""
        bar = create_health_bar(100, 100)
        assert "100/100 HP" in bar
        assert "♥" in bar  # Hearts for filled

    def test_partial_health(self):
        """Test health bar at partial health."""
        bar = create_health_bar(50, 100)
        assert "50/100 HP" in bar
        assert "♥" in bar
        assert "♡" in bar  # Hollow hearts for missing

    def test_zero_health(self):
        """Test health bar at zero health."""
        bar = create_health_bar(0, 100)
        assert "0/100 HP" in bar

    def test_custom_width(self):
        """Test health bar with custom width."""
        bar = create_health_bar(50, 100, width=10)
        # Should still work
        assert "HP" in bar

    def test_zero_max_health(self):
        """Test health bar with zero max health."""
        bar = create_health_bar(0, 0)
        assert "?" in bar  # Should show question marks


class TestCreateStatusBox:
    """Test suite for status box creation."""

    def test_creates_box(self):
        """Test that status box is created."""
        player = MockPlayer("Hero")
        box = create_status_box(player)
        
        assert "Hero" in box
        assert "┏" in box  # Box characters
        assert "┗" in box

    def test_includes_health_bar(self):
        """Test that status box includes health bar."""
        player = MockPlayer("Hero", health=80)
        box = create_status_box(player)
        
        assert "80/100 HP" in box

    def test_includes_attack_defense(self):
        """Test that status box includes attack and defense."""
        player = MockPlayer("Hero")
        player.attack = 15
        player.defense = 12
        box = create_status_box(player)
        
        assert "Attack" in box
        assert "Defense" in box

    def test_includes_status_effects(self):
        """Test that status box includes status effects."""
        player = MockPlayer("Hero")
        player.status_effects = ["Poisoned", "Blessed"]
        box = create_status_box(player)
        
        assert "Poisoned" in box
        assert "Blessed" in box

    def test_no_status_effects(self):
        """Test status box with no status effects."""
        player = MockPlayer("Hero")
        box = create_status_box(player)
        
        assert "None" in box  # Should show "None"


class TestCreateProgressBar:
    """Test suite for progress bar creation."""

    def test_zero_progress(self):
        """Test progress bar at 0%."""
        bar = create_progress_bar(0.0)
        assert "0.0%" in bar

    def test_full_progress(self):
        """Test progress bar at 100%."""
        bar = create_progress_bar(100.0)
        assert "100.0%" in bar
        assert "✿" in bar  # Filled character

    def test_partial_progress(self):
        """Test progress bar at partial completion."""
        bar = create_progress_bar(50.0)
        assert "50.0%" in bar

    def test_contains_progress_label(self):
        """Test that bar contains 'Progress' label."""
        bar = create_progress_bar(50.0)
        assert "Progress:" in bar


class TestCreateMenuBox:
    """Test suite for menu box creation."""

    def test_creates_menu(self):
        """Test that menu box is created."""
        menu = create_menu_box("Test Menu", ["Option 1", "Option 2"])
        
        assert "Test Menu" in menu
        assert "Option 1" in menu
        assert "Option 2" in menu

    def test_numbered_options(self):
        """Test that options are numbered."""
        menu = create_menu_box("Menu", ["A", "B", "C"])
        
        assert "1." in menu
        assert "2." in menu
        assert "3." in menu

    def test_empty_options(self):
        """Test menu with no options."""
        menu = create_menu_box("Empty", [])
        
        assert "Empty" in menu
        assert "╔" in menu  # Box still created


class TestCreateCombatHeader:
    """Test suite for combat header creation."""

    def test_includes_enemy_name(self):
        """Test that header includes enemy name."""
        header = create_combat_header("Dragon", 100, 100)
        assert "Dragon" in header

    def test_includes_health_bar(self):
        """Test that header includes health bar."""
        header = create_combat_header("Goblin", 30, 50)
        assert "30/50 HP" in header


class TestCreateSectionHeader:
    """Test suite for section header creation."""

    def test_includes_title(self):
        """Test that section header includes title."""
        header = create_section_header("Combat")
        assert "Combat" in header

    def test_includes_decorations(self):
        """Test that section header has decorations."""
        header = create_section_header("Status")
        assert "=" in header


class TestCreateDivider:
    """Test suite for divider creation."""

    def test_creates_divider(self):
        """Test that divider is created."""
        divider = create_divider(width=20)
        assert len(divider) == 20

    def test_custom_character(self):
        """Test divider with custom character."""
        divider = create_divider(width=10, char="*")
        assert divider == "*" * 10


class TestCreateDialogBox:
    """Test suite for dialog box creation."""

    def test_includes_speaker(self):
        """Test that dialog includes speaker name."""
        dialog = create_dialog_box("NPC", "Hello there!")
        assert "NPC" in dialog

    def test_includes_text(self):
        """Test that dialog includes text."""
        dialog = create_dialog_box("Guard", "Halt!")
        assert "Halt!" in dialog

    def test_wraps_long_text(self):
        """Test that long text is wrapped."""
        long_text = "This is a very long line of text that should be wrapped " * 5
        dialog = create_dialog_box("Narrator", long_text, width=40)
        
        # Should have multiple lines
        lines = dialog.split('\n')
        assert len(lines) > 3

