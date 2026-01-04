"""Tests for Enemy class."""
import pytest
from game.entities.enemy import Enemy, EnemyType, EnemyBehavior
from game.entities.base import CharacterStats


class TestEnemyType:
    """Test suite for EnemyType enum."""

    def test_enemy_types_exist(self):
        """Test that all enemy types exist."""
        assert hasattr(EnemyType, 'NORMAL')
        assert hasattr(EnemyType, 'ELITE')
        assert hasattr(EnemyType, 'BOSS')
        assert hasattr(EnemyType, 'MINION')


class TestEnemyBehavior:
    """Test suite for EnemyBehavior enum."""

    def test_behaviors_exist(self):
        """Test that all behaviors exist."""
        assert hasattr(EnemyBehavior, 'AGGRESSIVE')
        assert hasattr(EnemyBehavior, 'DEFENSIVE')
        assert hasattr(EnemyBehavior, 'BALANCED')
        assert hasattr(EnemyBehavior, 'RANDOM')
        assert hasattr(EnemyBehavior, 'SUPPORT')


class TestEnemyInitialization:
    """Test suite for Enemy initialization."""

    def test_initialization_minimal(self):
        """Test enemy initialization with just a name."""
        enemy = Enemy("Goblin")
        assert enemy.name == "Goblin"
        assert enemy.health == 50
        assert enemy.max_health == 50
        assert enemy.attack == 8
        assert enemy.defense == 5
        assert enemy.enemy_type == EnemyType.NORMAL
        assert enemy.behavior == EnemyBehavior.AGGRESSIVE

    def test_initialization_with_stats(self):
        """Test enemy initialization with custom stats."""
        stats = CharacterStats(health=100, max_health=100, attack=15, defense=10)
        enemy = Enemy("Dragon", stats, EnemyType.BOSS)

        assert enemy.health == 100
        assert enemy.attack == 15
        assert enemy.enemy_type == EnemyType.BOSS

    def test_initialization_with_color(self):
        """Test enemy initialization with color."""
        enemy = Enemy("Fire Elemental", color="red")
        assert enemy.color == "red"


class TestEnemyProperties:
    """Test suite for Enemy properties."""

    def test_color_property(self):
        """Test color getter and setter."""
        enemy = Enemy("Slime")
        enemy.color = "green"
        assert enemy.color == "green"

    def test_experience_reward(self):
        """Test experience reward property."""
        enemy = Enemy("Goblin")
        assert enemy.experience_reward == 10

        enemy.experience_reward = 25
        assert enemy.experience_reward == 25

    def test_experience_reward_no_negative(self):
        """Test that experience reward can't be negative."""
        enemy = Enemy("Goblin")
        enemy.experience_reward = -10
        assert enemy.experience_reward == 0


class TestEnemyLoot:
    """Test suite for loot system."""

    def test_add_loot(self):
        """Test adding loot to enemy."""
        enemy = Enemy("Dragon")
        enemy.add_loot({"name": "Gold", "value": 100}, drop_chance=1.0)

        assert len(enemy.loot) == 1

    def test_add_loot_clamps_drop_chance(self):
        """Test that drop chance is clamped."""
        enemy = Enemy("Dragon")
        enemy.add_loot({"name": "Rare Item"}, drop_chance=2.0)

        assert enemy._loot[0]['drop_chance'] == 1.0

    def test_get_loot_drops_guaranteed(self):
        """Test guaranteed loot drops."""
        enemy = Enemy("Dragon")
        enemy.add_loot({"name": "Gold"}, drop_chance=1.0)

        drops = enemy.get_loot_drops()

        assert len(drops) == 1
        assert drops[0]['name'] == "Gold"

    def test_get_loot_drops_zero_chance(self):
        """Test zero chance drops never drop."""
        enemy = Enemy("Dragon")
        enemy.add_loot({"name": "Ultra Rare"}, drop_chance=0.0)

        # Run multiple times to be sure
        for _ in range(100):
            drops = enemy.get_loot_drops()
            assert len(drops) == 0


class TestEnemyBehaviorAI:
    """Test suite for enemy AI behavior."""

    def test_aggressive_behavior(self):
        """Test aggressive behavior always attacks."""
        enemy = Enemy("Berserker", behavior=EnemyBehavior.AGGRESSIVE)
        
        # With full health, should attack
        actions = [enemy.choose_action() for _ in range(10)]
        assert all(a in ['attack', 'defend'] for a in actions)
        assert actions.count('attack') > 5  # Mostly attacks

    def test_defensive_behavior_low_health(self):
        """Test defensive behavior when low health."""
        enemy = Enemy("Turtle", behavior=EnemyBehavior.DEFENSIVE)
        enemy.health = int(enemy.max_health * 0.3)

        # Low health should favor defense
        actions = [enemy.choose_action() for _ in range(20)]
        assert 'defend' in actions

    def test_random_behavior(self):
        """Test random behavior uses all actions."""
        enemy = Enemy("Chaos", behavior=EnemyBehavior.RANDOM)

        actions = set()
        for _ in range(100):
            actions.add(enemy.choose_action())

        # Should have variety
        assert len(actions) >= 2

    def test_support_behavior_heals(self):
        """Test support behavior heals when low."""
        enemy = Enemy("Healer", behavior=EnemyBehavior.SUPPORT)
        enemy.health = int(enemy.max_health * 0.3)

        actions = [enemy.choose_action() for _ in range(20)]
        assert 'heal' in actions


class TestEnemyScaling:
    """Test suite for level scaling."""

    def test_scale_to_level_1_no_change(self):
        """Test scaling to level 1 doesn't change stats."""
        enemy = Enemy("Goblin")
        initial_health = enemy.max_health

        enemy.scale_to_level(1)

        assert enemy.max_health == initial_health

    def test_scale_to_level_increases_stats(self):
        """Test scaling to higher level increases stats."""
        enemy = Enemy("Goblin")
        initial_health = enemy.max_health
        initial_attack = enemy._stats.attack

        enemy.scale_to_level(5)

        assert enemy.max_health > initial_health
        assert enemy._stats.attack > initial_attack
        assert enemy.health == enemy.max_health  # Full health after scaling


class TestEnemySerialization:
    """Test suite for enemy serialization."""

    def test_to_dict(self):
        """Test converting enemy to dictionary."""
        enemy = Enemy("Dragon", enemy_type=EnemyType.BOSS, color="red")
        enemy.experience_reward = 100

        d = enemy.to_dict()

        assert d['name'] == "Dragon"
        assert d['enemy_type'] == "BOSS"
        assert d['color'] == "red"
        assert d['experience_reward'] == 100

    def test_from_dict(self):
        """Test creating enemy from dictionary."""
        data = {
            'name': 'Dragon',
            'health': 200,
            'max_health': 200,
            'attack': 20,
            'defense': 15,
            'enemy_type': 'BOSS',
            'behavior': 'DEFENSIVE',
            'color': 'red',
            'experience_reward': 100
        }

        enemy = Enemy.from_dict(data)

        assert enemy.name == 'Dragon'
        assert enemy.health == 200
        assert enemy.enemy_type == EnemyType.BOSS
        assert enemy.behavior == EnemyBehavior.DEFENSIVE
        assert enemy.color == 'red'

    def test_from_dict_invalid_type(self):
        """Test from_dict with invalid enemy type."""
        data = {
            'name': 'Unknown',
            'enemy_type': 'INVALID_TYPE'
        }

        enemy = Enemy.from_dict(data)

        assert enemy.enemy_type == EnemyType.NORMAL  # Default


class TestEnemyFromCombatDict:
    """Test suite for from_combat_dict factory method."""

    def test_from_combat_dict_basic(self):
        """Test creating enemy from combat dictionary."""
        combat_data = {
            'name': 'Goblin',
            'health': 50,
            'attack': 8,
            'defense': 5
        }

        enemy = Enemy.from_combat_dict(combat_data)

        assert enemy.name == 'Goblin'
        assert enemy.health == 50
        assert enemy.max_health == 50
        assert enemy._stats.attack == 8
        assert enemy._stats.defense == 5

    def test_from_combat_dict_with_color(self):
        """Test creating enemy with color from combat dict."""
        combat_data = {
            'name': 'Fire Spirit',
            'health': 30,
            'attack': 12,
            'defense': 3,
            'color': 'red'
        }

        enemy = Enemy.from_combat_dict(combat_data)

        assert enemy.color == 'red'

    def test_from_combat_dict_defaults(self):
        """Test from_combat_dict with missing values."""
        combat_data = {}

        enemy = Enemy.from_combat_dict(combat_data)

        assert enemy.name == 'Enemy'
        assert enemy.health == 50
        assert enemy._stats.attack == 8
        assert enemy._stats.defense == 5


class TestEnemyInheritance:
    """Test suite for inheritance from BaseCharacter."""

    def test_take_damage(self):
        """Test that enemy can take damage."""
        enemy = Enemy("Goblin")
        actual = enemy.take_damage(15)

        assert actual == 10  # 15 - 5 defense
        assert enemy.health == 40

    def test_heal(self):
        """Test that enemy can heal."""
        enemy = Enemy("Goblin")
        enemy.health = 30
        healed = enemy.heal(15)

        assert healed == 15
        assert enemy.health == 45

    def test_roll_dice(self):
        """Test that enemy can roll dice."""
        enemy = Enemy("Goblin")
        for _ in range(50):
            roll = enemy.roll_dice()
            assert 1 <= roll <= 20

    def test_status_effects(self):
        """Test that enemy supports status effects."""
        from game.entities.base import StatusEffect, StatusEffectType

        enemy = Enemy("Goblin")
        enemy.add_status_effect(StatusEffect(StatusEffectType.POISON, value=5))

        assert enemy.has_status_effect(StatusEffectType.POISON)

