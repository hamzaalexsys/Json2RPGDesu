"""Tests for BaseCharacter class."""
import pytest
from game.entities.base import (
    BaseCharacter, CharacterStats, StatusEffect, StatusEffectType
)


class TestCharacterStats:
    """Test suite for CharacterStats."""

    def test_default_values(self):
        """Test default stat values."""
        stats = CharacterStats()
        assert stats.health == 100
        assert stats.max_health == 100
        assert stats.attack == 10
        assert stats.defense == 10
        assert stats.speed == 10

    def test_custom_values(self):
        """Test custom stat values."""
        stats = CharacterStats(health=80, max_health=120, attack=15)
        assert stats.health == 80
        assert stats.max_health == 120
        assert stats.attack == 15

    def test_clone(self):
        """Test cloning stats."""
        original = CharacterStats(health=50, attack=20)
        clone = original.clone()

        assert clone.health == original.health
        assert clone.attack == original.attack

        # Modify clone
        clone.health = 30
        assert original.health == 50  # Original unchanged


class TestStatusEffect:
    """Test suite for StatusEffect."""

    def test_default_values(self):
        """Test default status effect values."""
        effect = StatusEffect(effect_type=StatusEffectType.POISON)
        assert effect.duration == 1
        assert effect.value == 0
        assert effect.source == ""

    def test_tick_decreases_duration(self):
        """Test that tick decreases duration."""
        effect = StatusEffect(effect_type=StatusEffectType.POISON, duration=3)
        
        result = effect.tick()
        assert effect.duration == 2
        assert result is True

    def test_tick_returns_false_when_expired(self):
        """Test that tick returns False when effect expires."""
        effect = StatusEffect(effect_type=StatusEffectType.POISON, duration=1)
        
        result = effect.tick()
        assert effect.duration == 0
        assert result is False


class TestBaseCharacterInitialization:
    """Test suite for BaseCharacter initialization."""

    def test_initialization_with_name(self):
        """Test character initialization with just a name."""
        char = BaseCharacter("Hero")
        assert char.name == "Hero"
        assert char.health == 100
        assert char.max_health == 100
        assert char.attack == 10
        assert char.defense == 10
        assert char.is_alive is True

    def test_initialization_with_stats(self):
        """Test character initialization with custom stats."""
        stats = CharacterStats(health=80, max_health=80, attack=15)
        char = BaseCharacter("Fighter", stats)

        assert char.health == 80
        assert char.attack == 15


class TestBaseCharacterProperties:
    """Test suite for BaseCharacter properties."""

    def test_health_setter_clamps_to_zero(self):
        """Test that health doesn't go below zero."""
        char = BaseCharacter("Hero")
        char.health = -50
        assert char.health == 0
        assert char.is_alive is False

    def test_health_setter_clamps_to_max(self):
        """Test that health doesn't exceed max."""
        char = BaseCharacter("Hero")
        char.health = 200
        assert char.health == 100

    def test_max_health_setter(self):
        """Test setting max health."""
        char = BaseCharacter("Hero")
        char.max_health = 150
        assert char.max_health == 150

    def test_max_health_reduces_current_health(self):
        """Test that reducing max health reduces current if needed."""
        char = BaseCharacter("Hero")
        char.health = 100
        char.max_health = 50
        assert char.health == 50

    def test_status_effects_property(self):
        """Test status_effects property returns names."""
        char = BaseCharacter("Hero")
        char.add_status_effect(StatusEffect(StatusEffectType.POISON))
        
        effects = char.status_effects
        assert "POISON" in effects


class TestBaseCharacterDamage:
    """Test suite for damage handling."""

    def test_take_damage_basic(self):
        """Test basic damage calculation."""
        char = BaseCharacter("Hero")
        actual = char.take_damage(20)

        assert actual == 10  # 20 - 10 defense
        assert char.health == 90

    def test_take_damage_high_defense(self):
        """Test damage when defense exceeds attack."""
        char = BaseCharacter("Hero")
        char.defense = 50
        actual = char.take_damage(30)

        assert actual == 0
        assert char.health == 100

    def test_take_damage_kills_character(self):
        """Test that fatal damage kills character."""
        char = BaseCharacter("Hero")
        char.take_damage(200)

        assert char.health == 0
        assert char.is_alive is False

    def test_take_raw_damage(self):
        """Test raw damage ignores defense."""
        char = BaseCharacter("Hero")
        char.defense = 50
        actual = char.take_raw_damage(30)

        assert actual == 30
        assert char.health == 70


class TestBaseCharacterHealing:
    """Test suite for healing."""

    def test_heal_basic(self):
        """Test basic healing."""
        char = BaseCharacter("Hero")
        char.health = 50
        healed = char.heal(30)

        assert healed == 30
        assert char.health == 80

    def test_heal_at_max(self):
        """Test healing at max health."""
        char = BaseCharacter("Hero")
        healed = char.heal(50)

        assert healed == 0
        assert char.health == 100

    def test_heal_partial(self):
        """Test healing that would exceed max."""
        char = BaseCharacter("Hero")
        char.health = 90
        healed = char.heal(50)

        assert healed == 10
        assert char.health == 100

    def test_heal_zero(self):
        """Test zero healing."""
        char = BaseCharacter("Hero")
        char.health = 50
        healed = char.heal(0)

        assert healed == 0
        assert char.health == 50

    def test_heal_dead_character(self):
        """Test healing a dead character."""
        char = BaseCharacter("Hero")
        char.health = 0
        char._is_alive = False
        healed = char.heal(50)

        assert healed == 0


class TestBaseCharacterDiceRoll:
    """Test suite for dice rolling."""

    def test_roll_dice_default(self):
        """Test default d20 roll."""
        char = BaseCharacter("Hero")
        for _ in range(100):
            roll = char.roll_dice()
            assert 1 <= roll <= 20

    def test_roll_dice_custom(self):
        """Test custom dice roll."""
        char = BaseCharacter("Hero")
        for sides in [4, 6, 8, 10, 12]:
            roll = char.roll_dice(sides)
            assert 1 <= roll <= sides


class TestBaseCharacterStatusEffects:
    """Test suite for status effects."""

    def test_add_status_effect(self):
        """Test adding a status effect."""
        char = BaseCharacter("Hero")
        effect = StatusEffect(StatusEffectType.POISON, duration=3, value=5)

        char.add_status_effect(effect)

        assert char.has_status_effect(StatusEffectType.POISON)
        assert len(char.get_status_effects()) == 1

    def test_add_duplicate_effect_refreshes(self):
        """Test that adding duplicate effect refreshes duration."""
        char = BaseCharacter("Hero")
        char.add_status_effect(StatusEffect(StatusEffectType.POISON, duration=2))
        char.add_status_effect(StatusEffect(StatusEffectType.POISON, duration=5))

        effects = char.get_status_effects()
        assert len(effects) == 1
        assert effects[0].duration == 5

    def test_remove_status_effect(self):
        """Test removing a status effect."""
        char = BaseCharacter("Hero")
        char.add_status_effect(StatusEffect(StatusEffectType.POISON))

        result = char.remove_status_effect(StatusEffectType.POISON)

        assert result is True
        assert not char.has_status_effect(StatusEffectType.POISON)

    def test_remove_nonexistent_effect(self):
        """Test removing an effect that doesn't exist."""
        char = BaseCharacter("Hero")
        result = char.remove_status_effect(StatusEffectType.POISON)
        assert result is False

    def test_tick_status_effects(self):
        """Test processing status effects."""
        char = BaseCharacter("Hero")
        char.add_status_effect(StatusEffect(StatusEffectType.POISON, duration=2, value=5))

        results = char.tick_status_effects()

        assert len(results) == 1
        assert results[0]['damage'] == 5
        assert char.health == 95

    def test_tick_removes_expired_effects(self):
        """Test that expired effects are removed."""
        char = BaseCharacter("Hero")
        char.add_status_effect(StatusEffect(StatusEffectType.POISON, duration=1, value=5))

        char.tick_status_effects()

        assert not char.has_status_effect(StatusEffectType.POISON)


class TestBaseCharacterTempModifiers:
    """Test suite for temporary stat modifiers."""

    def test_add_temp_modifier(self):
        """Test adding a temporary modifier."""
        char = BaseCharacter("Hero")
        char.add_temp_modifier('attack', 5)

        assert char.attack == 15  # 10 base + 5 modifier

    def test_remove_temp_modifier(self):
        """Test removing a temporary modifier."""
        char = BaseCharacter("Hero")
        char.add_temp_modifier('defense', 5)
        char.remove_temp_modifier('defense', 5)

        assert char.defense == 10

    def test_clear_temp_modifiers(self):
        """Test clearing all temporary modifiers."""
        char = BaseCharacter("Hero")
        char.add_temp_modifier('attack', 5)
        char.add_temp_modifier('defense', 3)

        char.clear_temp_modifiers()

        assert char.attack == 10
        assert char.defense == 10


class TestBaseCharacterApplyEffect:
    """Test suite for apply_effect method."""

    def test_apply_heal_effect(self):
        """Test applying heal effect."""
        char = BaseCharacter("Hero")
        char.health = 50
        results = char.apply_effect({"heal": 30})

        assert results['healed'] == 30
        assert char.health == 80

    def test_apply_buff_attack(self):
        """Test applying attack buff."""
        char = BaseCharacter("Hero")
        results = char.apply_effect({"buff_attack": 5})

        assert results['attack_buffed'] == 5
        assert char._stats.attack == 15

    def test_apply_buff_defense(self):
        """Test applying defense buff."""
        char = BaseCharacter("Hero")
        results = char.apply_effect({"buff_defense": 3})

        assert results['defense_buffed'] == 3
        assert char._stats.defense == 13

    def test_apply_damage_effect(self):
        """Test applying damage effect."""
        char = BaseCharacter("Hero")
        results = char.apply_effect({"damage": 25})

        assert results['damage_taken'] == 15  # 25 - 10 defense
        assert char.health == 85

    def test_apply_multiple_effects(self):
        """Test applying multiple effects at once."""
        char = BaseCharacter("Hero")
        char.health = 50
        results = char.apply_effect({
            "heal": 20,
            "buff_attack": 5,
            "buff_defense": 3
        })

        assert results['healed'] == 20
        assert results['attack_buffed'] == 5
        assert results['defense_buffed'] == 3


class TestBaseCharacterSerialization:
    """Test suite for serialization."""

    def test_get_stats_dict(self):
        """Test getting stats as dictionary."""
        char = BaseCharacter("Hero")
        char.health = 80

        stats = char.get_stats_dict()

        assert stats['name'] == "Hero"
        assert stats['health'] == 80
        assert stats['max_health'] == 100
        assert stats['attack'] == 10
        assert stats['defense'] == 10
        assert stats['is_alive'] is True

    def test_repr(self):
        """Test string representation."""
        char = BaseCharacter("Hero")
        char.health = 80

        repr_str = repr(char)
        assert "Hero" in repr_str
        assert "80/100" in repr_str

