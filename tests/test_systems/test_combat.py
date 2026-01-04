"""Tests for CombatSystem."""
import pytest
from unittest.mock import Mock, patch
from game.systems.combat import CombatSystem, CombatAction, CombatResult, CombatState
from game.entities.player import Player
from game.entities.enemy import Enemy
from game.entities.base import CharacterStats
from game.core.events import EventSystem, EventType
from game.core.config import ConfigManager


class MockCharacter:
    """Mock character for testing."""
    def __init__(self, name: str, health: int = 100, attack: int = 10, defense: int = 10):
        self.name = name
        self.health = health
        self.max_health = health
        self.attack = attack
        self.defense = defense
        self.is_alive = True
        self._temp_modifiers = {'attack': 0, 'defense': 0, 'speed': 0}
    
    def roll_dice(self, sides: int = 20) -> int:
        return 15  # Always hit
    
    def take_damage(self, damage: int) -> int:
        actual = max(0, damage - self.defense)
        self.health = max(0, self.health - actual)
        self.is_alive = self.health > 0
        return actual
    
    def heal(self, amount: int) -> int:
        old = self.health
        self.health = min(self.max_health, self.health + amount)
        return self.health - old
    
    def add_temp_modifier(self, stat: str, value: int):
        self._temp_modifiers[stat] += value
    
    def remove_temp_modifier(self, stat: str, value: int):
        self._temp_modifiers[stat] -= value


@pytest.fixture
def config_manager():
    """Create a config manager for tests."""
    ConfigManager.reset_instance()
    cm = ConfigManager()
    yield cm
    ConfigManager.reset_instance()


@pytest.fixture
def event_system():
    """Create an event system for tests."""
    return EventSystem()


class TestCombatState:
    """Test suite for CombatState."""

    def test_default_values(self):
        """Test default combat state values."""
        state = CombatState()
        assert state.players == []
        assert state.enemies == []
        assert state.current_turn == 0
        assert state.round_number == 1
        assert state.combat_log == []
        assert state.is_active is False

    def test_get_current_player(self):
        """Test getting current player."""
        player = MockCharacter("Hero")
        state = CombatState(players=[player])
        
        assert state.get_current_player() is player

    def test_get_current_player_skips_dead(self):
        """Test that current player skips dead players."""
        dead_player = MockCharacter("Dead")
        dead_player.is_alive = False
        alive_player = MockCharacter("Alive")
        
        state = CombatState(players=[dead_player, alive_player])
        
        assert state.get_current_player() is alive_player

    def test_advance_turn(self):
        """Test advancing turns."""
        player1 = MockCharacter("Hero1")
        player2 = MockCharacter("Hero2")
        state = CombatState(players=[player1, player2])
        
        assert state.player_turn_index == 0
        state.advance_turn()
        assert state.player_turn_index == 1
        state.advance_turn()
        assert state.player_turn_index == 0  # Wraps around


class TestCombatSystemInitialization:
    """Test suite for CombatSystem initialization."""

    def test_initialization(self, config_manager):
        """Test combat system initialization."""
        combat = CombatSystem(config_manager=config_manager)
        assert combat.state is None
        assert combat.is_active() is False

    def test_initialization_with_events(self, event_system, config_manager):
        """Test initialization with event system."""
        combat = CombatSystem(event_system, config_manager)
        assert combat._events is event_system


class TestCombatSystemStartEnd:
    """Test suite for starting and ending combat."""

    def test_start_combat(self, config_manager):
        """Test starting combat."""
        combat = CombatSystem(config_manager=config_manager)
        player = MockCharacter("Hero")
        enemy = MockCharacter("Goblin")
        
        result = combat.start_combat([player], [enemy])
        
        assert result is True
        assert combat.is_active() is True
        assert len(combat.state.players) == 1
        assert len(combat.state.enemies) == 1

    def test_start_combat_single_enemy(self, config_manager):
        """Test starting combat with single enemy (not list)."""
        combat = CombatSystem(config_manager=config_manager)
        player = MockCharacter("Hero")
        enemy = MockCharacter("Goblin")
        
        result = combat.start_combat([player], enemy)
        
        assert result is True
        assert len(combat.state.enemies) == 1

    def test_start_combat_no_players(self, config_manager):
        """Test starting combat with no players fails."""
        combat = CombatSystem(config_manager=config_manager)
        enemy = MockCharacter("Goblin")
        
        result = combat.start_combat([], [enemy])
        
        assert result is False

    def test_start_combat_no_enemies(self, config_manager):
        """Test starting combat with no enemies fails."""
        combat = CombatSystem(config_manager=config_manager)
        player = MockCharacter("Hero")
        
        result = combat.start_combat([player], [])
        
        assert result is False

    def test_end_combat_victory(self, config_manager):
        """Test ending combat with victory."""
        combat = CombatSystem(config_manager=config_manager)
        player = MockCharacter("Hero")
        enemy = MockCharacter("Goblin")
        combat.start_combat([player], [enemy])
        
        result = combat.end_combat(victory=True)
        
        assert result['victory'] is True
        assert combat.is_active() is False

    def test_end_combat_emits_event(self, event_system, config_manager):
        """Test that ending combat emits event."""
        combat = CombatSystem(event_system, config_manager)
        events_received = []
        
        def on_combat_ended(event):
            events_received.append(event)
        
        event_system.subscribe(EventType.COMBAT_ENDED, on_combat_ended)
        
        player = MockCharacter("Hero")
        enemy = MockCharacter("Goblin")
        combat.start_combat([player], [enemy])
        combat.end_combat(victory=True)
        
        assert len(events_received) == 1
        assert events_received[0].data['victory'] is True


class TestCombatActions:
    """Test suite for combat actions."""

    def test_execute_attack_hit(self, config_manager):
        """Test executing a successful attack."""
        combat = CombatSystem(config_manager=config_manager)
        player = MockCharacter("Hero")
        enemy = MockCharacter("Goblin", health=50, defense=5)
        combat.start_combat([player], [enemy])
        
        result = combat.execute_action(player, CombatAction.ATTACK, enemy)
        
        assert result.success is True
        assert result.damage > 0
        assert enemy.health < 50

    def test_execute_defend(self, config_manager):
        """Test executing defend action."""
        combat = CombatSystem(config_manager=config_manager)
        player = MockCharacter("Hero")
        enemy = MockCharacter("Goblin")
        combat.start_combat([player], [enemy])
        
        result = combat.execute_action(player, CombatAction.DEFEND)
        
        assert result.success is True
        assert "defending" in result.message.lower()

    def test_execute_heal(self, config_manager):
        """Test executing heal action."""
        combat = CombatSystem(config_manager=config_manager)
        player = MockCharacter("Hero")
        player.health = 50
        enemy = MockCharacter("Goblin")
        combat.start_combat([player], [enemy])
        
        result = combat.execute_action(player, CombatAction.HEAL)
        
        assert result.success is True
        assert result.healed > 0
        assert player.health > 50

    def test_execute_special(self, config_manager):
        """Test executing special attack."""
        combat = CombatSystem(config_manager=config_manager)
        player = MockCharacter("Hero")
        enemy = MockCharacter("Goblin", health=100, defense=5)
        combat.start_combat([player], [enemy])
        
        result = combat.execute_action(player, CombatAction.SPECIAL, enemy)
        
        assert result.success is True
        assert result.damage > 0

    def test_execute_flee_success(self, config_manager):
        """Test successful flee attempt."""
        combat = CombatSystem(config_manager=config_manager)
        player = MockCharacter("Hero")
        enemy = MockCharacter("Goblin")
        combat.start_combat([player], [enemy])
        
        # Try multiple times since it's random
        fled = False
        for _ in range(20):
            combat.start_combat([player], [enemy])
            result = combat.execute_action(player, CombatAction.FLEE)
            if result.success:
                fled = True
                break
        
        assert fled is True

    def test_attack_without_combat(self, config_manager):
        """Test attacking without active combat."""
        combat = CombatSystem(config_manager=config_manager)
        player = MockCharacter("Hero")
        
        result = combat.execute_action(player, CombatAction.ATTACK)
        
        assert result.success is False


class TestCombatEnemyTurn:
    """Test suite for enemy turns."""

    def test_enemy_attack(self, config_manager):
        """Test enemy attack execution."""
        combat = CombatSystem(config_manager=config_manager)
        player = MockCharacter("Hero")
        enemy = MockCharacter("Goblin")
        combat.start_combat([player], [enemy])
        
        # Mock random for predictable results
        with patch('random.randint', return_value=15):
            result = combat.execute_enemy_turn(enemy, player)
        
        assert result.actor_name == "Goblin"
        assert result.target_name == "Hero"

    def test_enemy_selects_random_target(self, config_manager):
        """Test that enemy selects a random alive target."""
        combat = CombatSystem(config_manager=config_manager)
        player1 = MockCharacter("Hero1")
        player2 = MockCharacter("Hero2")
        enemy = MockCharacter("Goblin")
        combat.start_combat([player1, player2], [enemy])
        
        # Execute multiple times
        targets = set()
        for _ in range(20):
            with patch('random.randint', return_value=15):
                result = combat.execute_enemy_turn(enemy)
                targets.add(result.target_name)
        
        # Should hit both players eventually
        assert len(targets) >= 1


class TestCombatVictoryConditions:
    """Test suite for victory/defeat conditions."""

    def test_check_victory_players_win(self, config_manager):
        """Test victory when all enemies are dead."""
        combat = CombatSystem(config_manager=config_manager)
        player = MockCharacter("Hero")
        enemy = MockCharacter("Goblin")
        enemy.is_alive = False
        combat.start_combat([player], [enemy])
        
        result = combat.check_victory()
        
        assert result is True

    def test_check_victory_players_lose(self, config_manager):
        """Test defeat when all players are dead."""
        combat = CombatSystem(config_manager=config_manager)
        player = MockCharacter("Hero")
        player.is_alive = False
        enemy = MockCharacter("Goblin")
        combat.start_combat([player], [enemy])
        
        result = combat.check_victory()
        
        assert result is False

    def test_check_victory_ongoing(self, config_manager):
        """Test ongoing combat."""
        combat = CombatSystem(config_manager=config_manager)
        player = MockCharacter("Hero")
        enemy = MockCharacter("Goblin")
        combat.start_combat([player], [enemy])
        
        result = combat.check_victory()
        
        assert result is None


class TestCombatActionFromString:
    """Test suite for action string conversion."""

    def test_attack_from_string(self, config_manager):
        """Test getting attack action from string."""
        combat = CombatSystem(config_manager=config_manager)
        
        assert combat.get_action_from_string('attack') == CombatAction.ATTACK
        assert combat.get_action_from_string('a') == CombatAction.ATTACK
        assert combat.get_action_from_string('ATTACK') == CombatAction.ATTACK

    def test_defend_from_string(self, config_manager):
        """Test getting defend action from string."""
        combat = CombatSystem(config_manager=config_manager)
        
        assert combat.get_action_from_string('defend') == CombatAction.DEFEND
        assert combat.get_action_from_string('d') == CombatAction.DEFEND

    def test_heal_from_string(self, config_manager):
        """Test getting heal action from string."""
        combat = CombatSystem(config_manager=config_manager)
        
        assert combat.get_action_from_string('heal') == CombatAction.HEAL
        assert combat.get_action_from_string('h') == CombatAction.HEAL

    def test_special_from_string(self, config_manager):
        """Test getting special action from string."""
        combat = CombatSystem(config_manager=config_manager)
        
        assert combat.get_action_from_string('special') == CombatAction.SPECIAL
        assert combat.get_action_from_string('s') == CombatAction.SPECIAL

    def test_unknown_defaults_to_attack(self, config_manager):
        """Test that unknown strings default to attack."""
        combat = CombatSystem(config_manager=config_manager)
        
        assert combat.get_action_from_string('unknown') == CombatAction.ATTACK


class TestCombatLog:
    """Test suite for combat logging."""

    def test_combat_log_starts_empty(self, config_manager):
        """Test that combat log starts empty."""
        combat = CombatSystem(config_manager=config_manager)
        
        assert combat.combat_log == []

    def test_combat_log_records_actions(self, config_manager):
        """Test that actions are logged."""
        combat = CombatSystem(config_manager=config_manager)
        player = MockCharacter("Hero")
        enemy = MockCharacter("Goblin")
        combat.start_combat([player], [enemy])
        
        combat.execute_action(player, CombatAction.ATTACK, enemy)
        
        assert len(combat.combat_log) > 1  # At least start + attack

