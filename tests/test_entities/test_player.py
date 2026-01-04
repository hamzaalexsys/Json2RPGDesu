"""Tests for Player class."""
import pytest
from unittest.mock import patch
from game.entities.player import Player
from game.entities.base import CharacterStats
from game.core.config import ConfigManager


class TestPlayerInitialization:
    """Test suite for Player initialization."""

    @pytest.fixture(autouse=True)
    def reset_config(self):
        """Reset config manager before each test."""
        ConfigManager.reset_instance()
        yield
        ConfigManager.reset_instance()

    def test_initialization_with_name(self):
        """Test player initialization with just a name."""
        player = Player("Hero")
        assert player.name == "Hero"
        assert player.health == 100
        assert player.max_health == 100
        assert player.attack == 10
        assert player.defense == 10
        assert player.is_alive is True

    def test_initialization_with_custom_stats(self):
        """Test player initialization with custom stats."""
        stats = CharacterStats(health=80, max_health=80, attack=15)
        player = Player("Fighter", stats)

        assert player.health == 80
        assert player.attack == 15

    def test_initialization_creates_empty_inventory(self):
        """Test that player starts with empty inventory."""
        player = Player("Hero")
        assert player.inventory == []

    def test_initialization_creates_level_1(self):
        """Test that player starts at level 1."""
        player = Player("Hero")
        assert player.level == 1
        assert player.experience == 0


class TestPlayerInventory:
    """Test suite for player inventory."""

    def test_add_item(self):
        """Test adding an item to inventory."""
        player = Player("Hero")
        result = player.add_item({"name": "Potion", "type": "consumable"})

        assert result is True
        assert player.has_item("Potion")

    def test_add_item_without_name(self):
        """Test adding item without name fails."""
        player = Player("Hero")
        result = player.add_item({"type": "consumable"})

        assert result is False

    def test_remove_item(self):
        """Test removing an item from inventory."""
        player = Player("Hero")
        player.add_item({"name": "Potion"})

        item = player.remove_item("Potion")

        assert item is not None
        assert item['name'] == "Potion"
        assert not player.has_item("Potion")

    def test_remove_nonexistent_item(self):
        """Test removing an item that doesn't exist."""
        player = Player("Hero")
        item = player.remove_item("Ghost Item")

        assert item is None

    def test_has_item(self):
        """Test checking for item."""
        player = Player("Hero")
        player.add_item({"name": "Sword"})

        assert player.has_item("Sword")
        assert not player.has_item("Shield")


class TestPlayerExperience:
    """Test suite for experience and leveling."""

    def test_add_experience(self):
        """Test adding experience."""
        player = Player("Hero")
        leveled = player.add_experience(50)

        assert player.experience == 50
        assert leveled is False
        assert player.level == 1

    def test_add_experience_level_up(self):
        """Test leveling up from experience."""
        player = Player("Hero")
        leveled = player.add_experience(100)

        assert leveled is True
        assert player.level == 2
        assert player.experience == 0  # Reset after level up

    def test_level_up_increases_stats(self):
        """Test that leveling up increases stats."""
        player = Player("Hero")
        initial_max_health = player.max_health
        initial_attack = player._stats.attack

        player.add_experience(100)

        assert player.max_health == initial_max_health + 10
        assert player._stats.attack == initial_attack + 2

    def test_add_zero_experience(self):
        """Test adding zero experience."""
        player = Player("Hero")
        leveled = player.add_experience(0)

        assert leveled is False
        assert player.experience == 0


class TestPlayerHealing:
    """Test suite for player healing."""

    def test_heal_prints_message(self, capsys):
        """Test that healing prints a message."""
        player = Player("Hero")
        player.health = 50
        player.heal(30)

        captured = capsys.readouterr()
        assert "Hero" in captured.out
        assert "heals" in captured.out

    def test_heal_no_message_when_zero(self, capsys):
        """Test no message when heal amount is zero."""
        player = Player("Hero")
        player.heal(0)

        captured = capsys.readouterr()
        assert captured.out == ""


class TestPlayerApplyEffect:
    """Test suite for apply_effect with messages."""

    def test_apply_effect_buff_attack_message(self, capsys):
        """Test attack buff prints message."""
        player = Player("Hero")
        player.apply_effect({"buff_attack": 5})

        captured = capsys.readouterr()
        assert "attack increased" in captured.out

    def test_apply_effect_buff_defense_message(self, capsys):
        """Test defense buff prints message."""
        player = Player("Hero")
        player.apply_effect({"buff_defense": 3})

        captured = capsys.readouterr()
        assert "defense increased" in captured.out

    def test_apply_effect_damage_message(self, capsys):
        """Test damage prints message."""
        player = Player("Hero")
        player.apply_effect({"damage": 25})

        captured = capsys.readouterr()
        assert "damage" in captured.out


class TestPlayerSerialization:
    """Test suite for player serialization."""

    def test_to_dict(self):
        """Test converting player to dictionary."""
        player = Player("Hero")
        player.health = 80
        player.add_item({"name": "Sword"})
        player._experience = 50

        d = player.to_dict()

        assert d['name'] == "Hero"
        assert d['health'] == 80
        assert d['level'] == 1
        assert d['experience'] == 50
        assert len(d['inventory']) == 1

    def test_from_dict(self):
        """Test creating player from dictionary."""
        data = {
            'name': 'Hero',
            'health': 80,
            'max_health': 100,
            'attack': 15,
            'defense': 12,
            'is_alive': True,
            'inventory': [{"name": "Potion"}],
            'experience': 50,
            'level': 2
        }

        player = Player.from_dict(data)

        assert player.name == 'Hero'
        assert player.health == 80
        assert player._stats.attack == 15
        assert player.level == 2
        assert player.has_item("Potion")

    def test_round_trip_serialization(self):
        """Test that serialization and deserialization preserves data."""
        original = Player("Hero")
        original.health = 75
        original.add_item({"name": "Shield"})
        original._experience = 25
        original._level = 3

        data = original.to_dict()
        restored = Player.from_dict(data)

        assert restored.name == original.name
        assert restored.health == original.health
        assert restored.level == original.level
        assert restored.experience == original.experience


class TestPlayerCompatibility:
    """Test suite for backward compatibility with old Player class."""

    def test_status_effects_list(self):
        """Test that status_effects is a list of strings."""
        player = Player("Hero")
        assert isinstance(player.status_effects, list)

    def test_is_alive_attribute(self):
        """Test is_alive attribute exists."""
        player = Player("Hero")
        assert hasattr(player, 'is_alive')
        assert player.is_alive is True

    def test_roll_dice_method(self):
        """Test roll_dice method exists and works."""
        player = Player("Hero")
        for _ in range(50):
            roll = player.roll_dice()
            assert 1 <= roll <= 20

    def test_take_damage_method(self):
        """Test take_damage method works as expected."""
        player = Player("Hero")
        actual = player.take_damage(25)

        assert actual == 15  # 25 - 10 defense
        assert player.health == 85

