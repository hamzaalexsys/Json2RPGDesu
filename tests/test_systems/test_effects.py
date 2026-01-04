"""Tests for EffectSystem."""
import pytest
from game.systems.effects import EffectSystem, EffectApplication
from game.entities.base import BaseCharacter, StatusEffectType, CharacterStats
from game.core.events import EventSystem, EventType


class MockCharacter(BaseCharacter):
    """Mock character for testing effects."""
    pass


@pytest.fixture
def event_system():
    """Create an event system for tests."""
    return EventSystem()


@pytest.fixture
def character():
    """Create a test character."""
    return MockCharacter("Hero", CharacterStats(health=100, max_health=100, attack=10, defense=10))


class TestEffectApplication:
    """Test suite for EffectApplication."""

    def test_effect_application_creation(self):
        """Test creating an effect application result."""
        result = EffectApplication(
            effect_type="POISON",
            target_name="Hero",
            success=True,
            value=5,
            message="Poison applied"
        )
        
        assert result.effect_type == "POISON"
        assert result.target_name == "Hero"
        assert result.success is True
        assert result.value == 5


class TestEffectSystemInitialization:
    """Test suite for EffectSystem initialization."""

    def test_initialization(self):
        """Test effect system initialization."""
        effects = EffectSystem()
        assert effects._events is None

    def test_initialization_with_events(self, event_system):
        """Test initialization with event system."""
        effects = EffectSystem(event_system)
        assert effects._events is event_system


class TestEffectSystemApplyStatusEffect:
    """Test suite for applying status effects."""

    def test_apply_poison(self, character):
        """Test applying poison effect."""
        effects = EffectSystem()
        
        result = effects.apply_status_effect(
            character, StatusEffectType.POISON, duration=3, value=5
        )
        
        assert result.success is True
        assert character.has_status_effect(StatusEffectType.POISON)

    def test_apply_burn(self, character):
        """Test applying burn effect."""
        effects = EffectSystem()
        
        result = effects.apply_status_effect(
            character, StatusEffectType.BURN, duration=2, value=3
        )
        
        assert result.success is True
        assert character.has_status_effect(StatusEffectType.BURN)

    def test_apply_effect_emits_event(self, event_system, character):
        """Test that applying effect emits event."""
        effects = EffectSystem(event_system)
        events = []
        event_system.subscribe(EventType.EFFECT_APPLIED, lambda e: events.append(e))
        
        effects.apply_status_effect(character, StatusEffectType.POISON, 3, 5)
        
        assert len(events) == 1
        assert events[0].data['target'] == "Hero"
        assert events[0].data['effect_type'] == "POISON"


class TestEffectSystemRemoveStatusEffect:
    """Test suite for removing status effects."""

    def test_remove_effect(self, character):
        """Test removing a status effect."""
        effects = EffectSystem()
        effects.apply_status_effect(character, StatusEffectType.POISON, 3, 5)
        
        result = effects.remove_status_effect(character, StatusEffectType.POISON)
        
        assert result is True
        assert not character.has_status_effect(StatusEffectType.POISON)

    def test_remove_nonexistent_effect(self, character):
        """Test removing an effect that doesn't exist."""
        effects = EffectSystem()
        
        result = effects.remove_status_effect(character, StatusEffectType.POISON)
        
        assert result is False

    def test_remove_effect_emits_event(self, event_system, character):
        """Test that removing effect emits event."""
        effects = EffectSystem(event_system)
        events = []
        event_system.subscribe(EventType.EFFECT_REMOVED, lambda e: events.append(e))
        
        effects.apply_status_effect(character, StatusEffectType.POISON, 3, 5)
        effects.remove_status_effect(character, StatusEffectType.POISON)
        
        assert len(events) == 1


class TestEffectSystemApplyDictEffect:
    """Test suite for applying effects from dictionary."""

    def test_apply_heal_effect(self, character):
        """Test applying heal from dict."""
        effects = EffectSystem()
        character.health = 50
        
        results = effects.apply_dict_effect(character, {"heal": 30})
        
        assert len(results) == 1
        assert results[0].effect_type == "heal"
        assert character.health == 80

    def test_apply_buff_attack(self, character):
        """Test applying attack buff from dict."""
        effects = EffectSystem()
        initial_attack = character._stats.attack
        
        results = effects.apply_dict_effect(character, {"buff_attack": 5})
        
        assert results[0].effect_type == "buff_attack"
        assert character._stats.attack == initial_attack + 5

    def test_apply_buff_defense(self, character):
        """Test applying defense buff from dict."""
        effects = EffectSystem()
        initial_defense = character._stats.defense
        
        results = effects.apply_dict_effect(character, {"buff_defense": 3})
        
        assert results[0].effect_type == "buff_defense"
        assert character._stats.defense == initial_defense + 3

    def test_apply_damage_effect(self, character):
        """Test applying damage from dict."""
        effects = EffectSystem()
        
        results = effects.apply_dict_effect(character, {"damage": 25})
        
        assert results[0].effect_type == "damage"
        assert character.health < 100

    def test_apply_poison_from_dict(self, character):
        """Test applying poison from dict."""
        effects = EffectSystem()
        
        results = effects.apply_dict_effect(character, {"poison": {"duration": 3, "damage": 5}})
        
        assert character.has_status_effect(StatusEffectType.POISON)

    def test_apply_multiple_effects(self, character):
        """Test applying multiple effects at once."""
        effects = EffectSystem()
        character.health = 50
        
        results = effects.apply_dict_effect(character, {
            "heal": 20,
            "buff_attack": 5,
            "buff_defense": 3
        })
        
        assert len(results) == 3
        assert character.health == 70


class TestEffectSystemTickEffects:
    """Test suite for processing effect ticks."""

    def test_tick_poison(self, character):
        """Test poison damage on tick."""
        effects = EffectSystem()
        effects.apply_status_effect(character, StatusEffectType.POISON, 3, 5)
        
        results = effects.tick_character_effects(character)
        
        assert len(results) == 1
        assert results[0]['damage'] == 5
        assert character.health == 95

    def test_tick_removes_expired(self, character):
        """Test that expired effects are removed."""
        effects = EffectSystem()
        effects.apply_status_effect(character, StatusEffectType.POISON, 1, 5)
        
        results = effects.tick_character_effects(character)
        
        assert results[0]['expired'] is True
        assert not character.has_status_effect(StatusEffectType.POISON)

    def test_tick_all_effects(self):
        """Test ticking effects for multiple characters."""
        effects = EffectSystem()
        char1 = MockCharacter("Hero1")
        char2 = MockCharacter("Hero2")
        
        effects.apply_status_effect(char1, StatusEffectType.POISON, 3, 5)
        effects.apply_status_effect(char2, StatusEffectType.BURN, 2, 3)
        
        results = effects.tick_all_effects([char1, char2])
        
        assert "Hero1" in results
        assert "Hero2" in results

    def test_tick_skips_dead(self):
        """Test that dead characters are skipped."""
        effects = EffectSystem()
        char = MockCharacter("Dead")
        char._is_alive = False
        effects.apply_status_effect(char, StatusEffectType.POISON, 3, 5)
        
        results = effects.tick_all_effects([char])
        
        assert "Dead" not in results


class TestEffectSystemUtilities:
    """Test suite for utility methods."""

    def test_get_character_effects(self, character):
        """Test getting character effects."""
        effects = EffectSystem()
        effects.apply_status_effect(character, StatusEffectType.POISON, 3, 5)
        effects.apply_status_effect(character, StatusEffectType.BURN, 2, 3)
        
        active_effects = effects.get_character_effects(character)
        
        assert len(active_effects) == 2

    def test_clear_all_effects(self, character):
        """Test clearing all effects."""
        effects = EffectSystem()
        effects.apply_status_effect(character, StatusEffectType.POISON, 3, 5)
        effects.apply_status_effect(character, StatusEffectType.BURN, 2, 3)
        
        count = effects.clear_all_effects(character)
        
        assert count == 2
        assert len(effects.get_character_effects(character)) == 0

    def test_has_effect(self, character):
        """Test checking for specific effect."""
        effects = EffectSystem()
        effects.apply_status_effect(character, StatusEffectType.POISON, 3, 5)
        
        assert effects.has_effect(character, StatusEffectType.POISON) is True
        assert effects.has_effect(character, StatusEffectType.BURN) is False

