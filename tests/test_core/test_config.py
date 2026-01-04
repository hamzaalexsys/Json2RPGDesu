"""Tests for the ConfigManager."""
import pytest
import tempfile
import os
import json
from game.core.config import (
    ConfigManager, GameConfig, CombatConfig, PlayerConfig, UIConfig, Difficulty
)


class TestDifficulty:
    """Test suite for Difficulty enum."""

    def test_difficulty_values(self):
        """Test that all difficulty levels exist."""
        assert Difficulty.EASY.value == "easy"
        assert Difficulty.NORMAL.value == "normal"
        assert Difficulty.HARD.value == "hard"
        assert Difficulty.NIGHTMARE.value == "nightmare"


class TestCombatConfig:
    """Test suite for CombatConfig."""

    def test_default_values(self):
        """Test default combat configuration values."""
        config = CombatConfig()
        assert config.base_hit_chance == 10
        assert config.critical_threshold == 20
        assert config.defend_bonus == 5
        assert config.special_attack_bonus == 10
        assert config.base_enemy_hit_chance == 10

    def test_to_dict(self):
        """Test converting to dictionary."""
        config = CombatConfig(base_hit_chance=8, defend_bonus=7)
        d = config.to_dict()

        assert d['base_hit_chance'] == 8
        assert d['defend_bonus'] == 7

    def test_from_dict(self):
        """Test creating from dictionary."""
        data = {'base_hit_chance': 12, 'critical_threshold': 19}
        config = CombatConfig.from_dict(data)

        assert config.base_hit_chance == 12
        assert config.critical_threshold == 19
        assert config.defend_bonus == 5  # Default value

    def test_from_dict_ignores_unknown_keys(self):
        """Test that unknown keys are ignored."""
        data = {'base_hit_chance': 12, 'unknown_key': 999}
        config = CombatConfig.from_dict(data)
        assert config.base_hit_chance == 12


class TestPlayerConfig:
    """Test suite for PlayerConfig."""

    def test_default_values(self):
        """Test default player configuration values."""
        config = PlayerConfig()
        assert config.default_health == 100
        assert config.default_attack == 10
        assert config.default_defense == 10
        assert config.max_players == 4
        assert config.min_players == 1
        assert config.dice_sides == 20
        assert config.damage_dice_sides == 6
        assert config.base_heal_amount == 15

    def test_to_dict(self):
        """Test converting to dictionary."""
        config = PlayerConfig(default_health=150, max_players=6)
        d = config.to_dict()

        assert d['default_health'] == 150
        assert d['max_players'] == 6

    def test_from_dict(self):
        """Test creating from dictionary."""
        data = {'default_health': 80, 'default_attack': 15}
        config = PlayerConfig.from_dict(data)

        assert config.default_health == 80
        assert config.default_attack == 15
        assert config.default_defense == 10  # Default value


class TestUIConfig:
    """Test suite for UIConfig."""

    def test_default_values(self):
        """Test default UI configuration values."""
        config = UIConfig()
        assert config.health_bar_width == 20
        assert config.status_box_width == 50
        assert config.combat_log_max_lines == 5
        assert config.animation_delay == 0.15
        assert config.enable_animations is True
        assert config.enable_colors is True

    def test_to_dict(self):
        """Test converting to dictionary."""
        config = UIConfig(health_bar_width=30, enable_animations=False)
        d = config.to_dict()

        assert d['health_bar_width'] == 30
        assert d['enable_animations'] is False

    def test_from_dict(self):
        """Test creating from dictionary."""
        data = {'health_bar_width': 25, 'enable_colors': False}
        config = UIConfig.from_dict(data)

        assert config.health_bar_width == 25
        assert config.enable_colors is False


class TestGameConfig:
    """Test suite for GameConfig."""

    def test_default_values(self):
        """Test default game configuration."""
        config = GameConfig()
        assert isinstance(config.combat, CombatConfig)
        assert isinstance(config.player, PlayerConfig)
        assert isinstance(config.ui, UIConfig)
        assert config.difficulty == Difficulty.NORMAL
        assert config.story_file == "story.json"
        assert config.start_scene == "start"
        assert config.end_scene == "end"

    def test_to_dict(self):
        """Test converting to dictionary."""
        config = GameConfig(difficulty=Difficulty.HARD)
        d = config.to_dict()

        assert d['difficulty'] == 'hard'
        assert 'combat' in d
        assert 'player' in d
        assert 'ui' in d

    def test_from_dict(self):
        """Test creating from dictionary."""
        data = {
            'difficulty': 'easy',
            'story_file': 'custom_story.json',
            'combat': {'base_hit_chance': 8},
            'player': {'default_health': 150}
        }
        config = GameConfig.from_dict(data)

        assert config.difficulty == Difficulty.EASY
        assert config.story_file == 'custom_story.json'
        assert config.combat.base_hit_chance == 8
        assert config.player.default_health == 150


class TestConfigManager:
    """Test suite for ConfigManager."""

    @pytest.fixture(autouse=True)
    def reset_singleton(self):
        """Reset the singleton before each test."""
        ConfigManager.reset_instance()
        yield
        ConfigManager.reset_instance()

    def test_singleton_pattern(self):
        """Test that ConfigManager uses singleton pattern."""
        cm1 = ConfigManager()
        cm2 = ConfigManager()
        assert cm1 is cm2

    def test_get_config(self):
        """Test getting the configuration."""
        cm = ConfigManager()
        config = cm.get_config()

        assert isinstance(config, GameConfig)

    def test_set_config(self):
        """Test setting a new configuration."""
        cm = ConfigManager()
        new_config = GameConfig(difficulty=Difficulty.HARD)

        cm.set_config(new_config)

        assert cm.get_config().difficulty == Difficulty.HARD

    def test_property_shortcuts(self):
        """Test property shortcuts for config sections."""
        cm = ConfigManager()

        assert cm.combat is cm.get_config().combat
        assert cm.player is cm.get_config().player
        assert cm.ui is cm.get_config().ui


class TestConfigManagerFileSave:
    """Test suite for ConfigManager file operations."""

    @pytest.fixture(autouse=True)
    def reset_singleton(self):
        """Reset the singleton before each test."""
        ConfigManager.reset_instance()
        yield
        ConfigManager.reset_instance()

    @pytest.fixture
    def temp_config_file(self):
        """Create a temporary config file."""
        fd, path = tempfile.mkstemp(suffix='.json')
        os.close(fd)
        yield path
        if os.path.exists(path):
            os.unlink(path)

    def test_save_to_file(self, temp_config_file):
        """Test saving configuration to file."""
        cm = ConfigManager()
        cm.get_config().difficulty = Difficulty.HARD

        result = cm.save_to_file(temp_config_file)

        assert result is True
        with open(temp_config_file, 'r') as f:
            data = json.load(f)
        assert data['difficulty'] == 'hard'

    def test_load_from_file(self, temp_config_file):
        """Test loading configuration from file."""
        # Write test config
        config_data = {
            'difficulty': 'easy',
            'story_file': 'test_story.json',
            'combat': {'base_hit_chance': 8},
            'player': {'default_health': 150},
            'ui': {'enable_animations': False}
        }
        with open(temp_config_file, 'w') as f:
            json.dump(config_data, f)

        cm = ConfigManager()
        result = cm.load_from_file(temp_config_file)

        assert result is True
        assert cm.get_config().difficulty == Difficulty.EASY
        assert cm.get_config().story_file == 'test_story.json'
        assert cm.combat.base_hit_chance == 8

    def test_load_from_nonexistent_file(self):
        """Test loading from a file that doesn't exist."""
        cm = ConfigManager()
        result = cm.load_from_file('nonexistent_file.json')

        assert result is False

    def test_load_from_invalid_json(self, temp_config_file):
        """Test loading from an invalid JSON file."""
        with open(temp_config_file, 'w') as f:
            f.write("{ invalid json }")

        cm = ConfigManager()
        result = cm.load_from_file(temp_config_file)

        assert result is False


class TestConfigManagerDifficulty:
    """Test suite for difficulty application."""

    @pytest.fixture(autouse=True)
    def reset_singleton(self):
        """Reset the singleton before each test."""
        ConfigManager.reset_instance()
        yield
        ConfigManager.reset_instance()

    def test_apply_easy_difficulty(self):
        """Test applying easy difficulty."""
        cm = ConfigManager()
        cm.apply_difficulty(Difficulty.EASY)

        assert cm.get_config().difficulty == Difficulty.EASY
        assert cm.player.default_health == 150
        assert cm.player.default_attack == 12
        assert cm.combat.base_hit_chance == 8
        assert cm.combat.base_enemy_hit_chance == 12

    def test_apply_normal_difficulty(self):
        """Test applying normal difficulty."""
        cm = ConfigManager()
        cm.apply_difficulty(Difficulty.NORMAL)

        assert cm.get_config().difficulty == Difficulty.NORMAL
        assert cm.player.default_health == 100
        assert cm.player.default_attack == 10
        assert cm.combat.base_hit_chance == 10

    def test_apply_hard_difficulty(self):
        """Test applying hard difficulty."""
        cm = ConfigManager()
        cm.apply_difficulty(Difficulty.HARD)

        assert cm.get_config().difficulty == Difficulty.HARD
        assert cm.player.default_health == 80
        assert cm.player.default_attack == 8
        assert cm.combat.base_hit_chance == 12

    def test_apply_nightmare_difficulty(self):
        """Test applying nightmare difficulty."""
        cm = ConfigManager()
        cm.apply_difficulty(Difficulty.NIGHTMARE)

        assert cm.get_config().difficulty == Difficulty.NIGHTMARE
        assert cm.player.default_health == 50
        assert cm.player.default_attack == 6
        assert cm.combat.base_hit_chance == 14


class TestConfigManagerColorMapping:
    """Test suite for color mapping."""

    @pytest.fixture(autouse=True)
    def reset_singleton(self):
        """Reset the singleton before each test."""
        ConfigManager.reset_instance()
        yield
        ConfigManager.reset_instance()

    def test_get_color_mapping(self):
        """Test getting color mapping."""
        cm = ConfigManager()
        colors = cm.get_color_mapping()

        assert 'red' in colors
        assert 'green' in colors
        assert 'blue' in colors
        assert 'cyan' in colors
        assert 'magenta' in colors
        assert 'yellow' in colors
        assert 'white' in colors
        assert 'black' in colors
        assert 'reset' in colors

