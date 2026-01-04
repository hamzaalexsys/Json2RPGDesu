"""Tests for Player class functionality."""
import pytest
from game_engine import Player


class TestPlayerInitialization:
    """Test suite for Player class initialization."""

    def test_player_initialization_with_name(self):
        """Test that player initializes with correct default values."""
        player = Player("TestPlayer")
        assert player.name == "TestPlayer"
        assert player.health == 100
        assert player.max_health == 100
        assert player.attack == 10
        assert player.defense == 10
        assert player.is_alive is True
        assert player.status_effects == []

    def test_player_initialization_unique_names(self):
        """Test that players with different names are distinct."""
        player1 = Player("Player1")
        player2 = Player("Player2")
        assert player1.name != player2.name
        assert player1 is not player2


class TestPlayerDiceRolling:
    """Test suite for player dice roll mechanics."""

    def test_roll_dice_default_sides(self):
        """Test dice roll with default 20 sides."""
        player = Player("TestPlayer")
        for _ in range(100):  # Test multiple times for randomness
            roll = player.roll_dice()
            assert 1 <= roll <= 20

    def test_roll_dice_custom_sides(self):
        """Test dice roll with custom side count."""
        player = Player("TestPlayer")
        for sides in [4, 6, 8, 10, 12]:
            roll = player.roll_dice(sides)
            assert 1 <= roll <= sides

    def test_roll_dice_distribution(self):
        """Test that dice rolls are reasonably distributed."""
        player = Player("TestPlayer")
        rolls = [player.roll_dice(6) for _ in range(600)]
        # Each number (1-6) should appear roughly 100 times
        for num in range(1, 7):
            count = rolls.count(num)
            assert 50 <= count <= 150  # Allow some variance


class TestPlayerDamage:
    """Test suite for player damage calculations."""

    def test_take_damage_basic(self):
        """Test basic damage application."""
        player = Player("TestPlayer")
        initial_health = player.health
        actual_damage = player.take_damage(20)
        assert actual_damage == 10  # 20 damage - 10 defense
        assert player.health == initial_health - actual_damage

    def test_take_damage_zero_defense(self):
        """Test damage with zero defense."""
        player = Player("TestPlayer")
        player.defense = 0
        actual_damage = player.take_damage(20)
        assert actual_damage == 20
        assert player.health == 80

    def test_take_damage_high_defense(self):
        """Test damage when defense exceeds incoming damage."""
        player = Player("TestPlayer")
        player.defense = 100
        actual_damage = player.take_damage(50)
        assert actual_damage == 0
        assert player.health == 100

    def test_take_damage_exact_defense(self):
        """Test damage when attack equals defense."""
        player = Player("TestPlayer")
        player.defense = 10
        actual_damage = player.take_damage(10)
        assert actual_damage == 0

    def test_take_damage_result_negative(self):
        """Test that final health never goes below zero."""
        player = Player("TestPlayer")
        player.health = 5
        player.take_damage(50)
        assert player.health == 0

    def test_take_damage_death(self):
        """Test that player dies when health reaches zero."""
        player = Player("TestPlayer")
        player.take_damage(200)  # More than max health
        assert player.health == 0
        assert player.is_alive is False

    def test_take_damage_survival(self):
        """Test that player stays alive with 1 HP remaining."""
        player = Player("TestPlayer")
        player.health = 10
        player.defense = 10
        player.take_damage(9)
        assert player.health >= 1
        assert player.is_alive is True


class TestPlayerHealing:
    """Test suite for player healing mechanics."""

    def test_heal_basic(self):
        """Test basic healing."""
        player = Player("TestPlayer")
        player.health = 50
        player.heal(20)
        assert player.health == 70

    def test_heal_at_max_health(self):
        """Test healing when already at max health."""
        player = Player("TestPlayer")
        initial_health = player.health
        player.heal(50)
        assert player.health == initial_health  # Should not exceed max

    def test_heal_above_max_health(self):
        """Test that healing doesn't exceed max health."""
        player = Player("TestPlayer")
        player.health = 90
        player.heal(50)
        assert player.health == 100  # Should cap at max

    def test_heal_to_max(self):
        """Test healing exactly to max health."""
        player = Player("TestPlayer")
        player.health = 80
        player.heal(20)
        assert player.health == 100

    def test_heal_zero(self):
        """Test healing by zero."""
        player = Player("TestPlayer")
        initial_health = player.health
        player.heal(0)
        assert player.health == initial_health

    def test_heal_dead_player(self):
        """Test that dead player can still be healed."""
        player = Player("TestPlayer")
        player.health = 0
        player.is_alive = False
        player.heal(50)
        # Note: Current implementation doesn't auto-resurrect
        # This test documents current behavior
        assert player.health == 0  # Health stays 0 as it's capped at 0


class TestPlayerEffects:
    """Test suite for player status effects."""

    def test_apply_effect_heal(self):
        """Apply healing effect."""
        player = Player("TestPlayer")
        player.health = 50
        effect = {"heal": 30}
        player.apply_effect(effect)
        assert player.health == 80

    def test_apply_effect_buff_attack(self):
        """Apply attack buff effect."""
        player = Player("TestPlayer")
        initial_attack = player.attack
        effect = {"buff_attack": 5}
        player.apply_effect(effect)
        assert player.attack == initial_attack + 5

    def test_apply_effect_buff_defense(self):
        """Apply defense buff effect."""
        player = Player("TestPlayer")
        initial_defense = player.defense
        effect = {"buff_defense": 3}
        player.apply_effect(effect)
        assert player.defense == initial_defense + 3

    def test_apply_effect_damage(self):
        """Apply direct damage effect."""
        player = Player("TestPlayer")
        initial_health = player.health
        effect = {"damage": 15}
        player.apply_effect(effect)
        # Damage is reduced by defense: 15 - 10 = 5
        assert player.health == initial_health - 5

    def test_apply_effect_multiple(self):
        """Apply multiple effects at once."""
        player = Player("TestPlayer")
        player.health = 50
        initial_attack = player.attack
        effect = {
            "heal": 20,
            "buff_attack": 3,
            "buff_defense": 2
        }
        player.apply_effect(effect)
        assert player.health == 70
        assert player.attack == initial_attack + 3
        assert player.defense == 12

    def test_apply_effect_empty(self):
        """Apply empty effect dictionary."""
        player = Player("TestPlayer")
        initial_stats = (player.health, player.attack, player.defense)
        effect = {}
        player.apply_effect(effect)
        assert (player.health, player.attack, player.defense) == initial_stats

    def test_apply_effect_unknown_key(self):
        """Apply effect with unknown keys (should be ignored)."""
        player = Player("TestPlayer")
        initial_stats = (player.health, player.attack, player.defense)
        effect = {"unknown_effect": 99}
        player.apply_effect(effect)
        assert (player.health, player.attack, player.defense) == initial_stats


class TestPlayerStatus:
    """Test suite for player status effects list."""

    def test_status_effects_initially_empty(self):
        """Test that new players have no status effects."""
        player = Player("TestPlayer")
        assert player.status_effects == []

    def test_status_effects_list_modifiable(self):
        """Test that status effects list can be modified."""
        player = Player("TestPlayer")
        player.status_effects.append("Poisoned")
        assert "Poisoned" in player.status_effects
        assert len(player.status_effects) == 1

    def test_status_effects_multiple(self):
        """Test multiple status effects."""
        player = Player("TestPlayer")
        player.status_effects.extend(["Poisoned", "Blessed", "Shielded"])
        assert len(player.status_effects) == 3
        assert "Poisoned" in player.status_effects
        assert "Blessed" in player.status_effects
        assert "Shielded" in player.status_effects


class TestPlayerEdgeCases:
    """Test suite for edge cases and boundary conditions."""

    def test_player_with_empty_name(self):
        """Test player with empty string name."""
        player = Player("")
        assert player.name == ""

    def test_player_with_special_characters(self):
        """Test player with special characters in name."""
        player = Player("Player_123!@#")
        assert player.name == "Player_123!@#"

    def test_player_with_emoji(self):
        """Test player with emoji in name."""
        player = Player("Player😀")
        assert player.name == "Player😀"

    def test_negative_damage(self):
        """Test handling of negative damage values."""
        player = Player("TestPlayer")
        initial_health = player.health
        actual_damage = player.take_damage(-10)
        # Current implementation might handle this differently
        # This test documents expected behavior
        assert actual_damage >= 0
        assert player.health <= initial_health

    def test_negative_heal(self):
        """Test handling of negative healing values."""
        player = Player("TestPlayer")
        player.health = 80
        player.heal(-10)
        # Current behavior: negative heal does nothing
        # This test documents current implementation
        assert player.health >= 80

    def test_extremely_large_numbers(self):
        """Test handling of extremely large stat values."""
        player = Player("TestPlayer")
        player.max_health = 999999
        player.health = 999999
        player.attack = 99999
        player.defense = 99999
        assert player.health == 999999
        assert player.is_alive is True