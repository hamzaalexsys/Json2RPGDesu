"""
Enemy character class.

This module provides the Enemy class that extends BaseCharacter
with enemy-specific functionality.
"""

from typing import Dict, Any, Optional, List
from enum import Enum, auto
from game.entities.base import BaseCharacter, CharacterStats


class EnemyType(Enum):
    """Types of enemies."""
    NORMAL = auto()
    ELITE = auto()
    BOSS = auto()
    MINION = auto()


class EnemyBehavior(Enum):
    """Enemy AI behavior patterns."""
    AGGRESSIVE = "aggressive"      # Always attacks, prioritizes damage
    DEFENSIVE = "defensive"        # Defends when HP low, heals if possible
    TACTICAL = "tactical"          # Targets weakest player, uses abilities wisely
    BERSERKER = "berserker"        # More aggressive at low HP
    COWARD = "coward"              # Tries to flee when HP low
    BOSS = "boss"                  # Phase-based behavior with special attacks
    SUPPORT = "support"            # Heals allies, buffs
    BALANCED = "balanced"          # Mix of attack and defense (legacy)
    RANDOM = "random"              # Original random behavior


class Enemy(BaseCharacter):
    """
    Represents an enemy character in the game.
    
    Extends BaseCharacter with:
    - Enemy type classification
    - AI behavior patterns
    - Loot/rewards system
    - Color for display
    
    Attributes:
        name: Enemy's name
        stats: Character statistics
        enemy_type: Classification of the enemy
        behavior: AI behavior pattern
        color: Display color name
        loot: Potential rewards for defeating
    """
    
    def __init__(
        self,
        name: str,
        stats: Optional[CharacterStats] = None,
        enemy_type: EnemyType = EnemyType.NORMAL,
        behavior: EnemyBehavior = EnemyBehavior.AGGRESSIVE,
        color: str = ""
    ):
        """
        Initialize a new enemy.
        
        Args:
            name: The enemy's name
            stats: Optional stats for the enemy
            enemy_type: Type classification of the enemy
            behavior: AI behavior pattern
            color: Display color name
        """
        if stats is None:
            stats = CharacterStats(
                health=50,
                max_health=50,
                attack=8,
                defense=5
            )
        
        super().__init__(name, stats)
        self._enemy_type = enemy_type
        self._behavior = behavior
        self._color = color
        self._loot: List[Dict[str, Any]] = []
        self._experience_reward: int = 10
    
    @property
    def enemy_type(self) -> EnemyType:
        """Get the enemy type."""
        return self._enemy_type
    
    @property
    def behavior(self) -> EnemyBehavior:
        """Get the enemy behavior pattern."""
        return self._behavior
    
    @property
    def color(self) -> str:
        """Get the display color name."""
        return self._color
    
    @color.setter
    def color(self, value: str) -> None:
        """Set the display color name."""
        self._color = value
    
    @property
    def loot(self) -> List[Dict[str, Any]]:
        """Get potential loot drops."""
        return self._loot.copy()
    
    @property
    def experience_reward(self) -> int:
        """Get experience reward for defeating this enemy."""
        return self._experience_reward
    
    @experience_reward.setter
    def experience_reward(self, value: int) -> None:
        """Set experience reward."""
        self._experience_reward = max(0, value)
    
    def add_loot(self, item: Dict[str, Any], drop_chance: float = 1.0) -> None:
        """
        Add a potential loot drop.
        
        Args:
            item: Item dictionary
            drop_chance: Probability of dropping (0.0 to 1.0)
        """
        loot_entry = {
            'item': item,
            'drop_chance': min(1.0, max(0.0, drop_chance))
        }
        self._loot.append(loot_entry)
    
    def get_loot_drops(self) -> List[Dict[str, Any]]:
        """
        Roll for loot drops when enemy is defeated.
        
        Returns:
            List of items that dropped
        """
        import random
        drops = []
        
        for loot_entry in self._loot:
            if random.random() <= loot_entry['drop_chance']:
                drops.append(loot_entry['item'])
        
        return drops
    
    def choose_action(self, target_health_percent: float = 1.0) -> str:
        """
        Choose an action based on AI behavior.
        
        Args:
            target_health_percent: Health percentage of primary target
            
        Returns:
            Action name ('attack', 'defend', 'heal', 'special')
        """
        import random
        
        own_health_percent = self.health / self.max_health if self.max_health > 0 else 0
        
        if self._behavior == EnemyBehavior.AGGRESSIVE:
            # Always attack, unless critical health
            if own_health_percent < 0.2:
                return random.choice(['attack', 'defend'])
            return 'attack'
        
        elif self._behavior == EnemyBehavior.DEFENSIVE:
            # Defend when low health, otherwise attack
            if own_health_percent < 0.5:
                return random.choice(['defend', 'defend', 'attack'])
            return random.choice(['attack', 'attack', 'defend'])
        
        elif self._behavior == EnemyBehavior.BALANCED:
            # Mix of actions
            if own_health_percent < 0.3:
                return random.choice(['defend', 'heal'])
            return random.choice(['attack', 'attack', 'defend'])
        
        elif self._behavior == EnemyBehavior.SUPPORT:
            # Support behavior - would normally heal allies
            if own_health_percent < 0.5:
                return 'heal'
            return random.choice(['attack', 'defend', 'heal'])
        
        else:  # RANDOM
            return random.choice(['attack', 'defend', 'heal', 'special'])
    
    def scale_to_level(self, level: int) -> None:
        """
        Scale enemy stats based on a level.
        
        Args:
            level: The level to scale to
        """
        if level <= 1:
            return
        
        multiplier = 1 + (level - 1) * 0.1  # 10% increase per level
        
        self._stats.max_health = int(self._stats.max_health * multiplier)
        self._stats.health = self._stats.max_health
        self._stats.attack = int(self._stats.attack * multiplier)
        self._stats.defense = int(self._stats.defense * multiplier)
        self._experience_reward = int(self._experience_reward * multiplier)
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Serialize enemy to a dictionary.
        
        Returns:
            Dictionary representation of the enemy
        """
        return {
            'name': self.name,
            'health': self.health,
            'max_health': self.max_health,
            'attack': self._stats.attack,
            'defense': self._stats.defense,
            'speed': self._stats.speed,
            'is_alive': self.is_alive,
            'status_effects': self.status_effects,
            'enemy_type': self._enemy_type.name,
            'behavior': self._behavior.name,
            'color': self._color,
            'loot': self._loot,
            'experience_reward': self._experience_reward
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Enemy':
        """
        Create an enemy from a dictionary.
        
        Args:
            data: Dictionary containing enemy data
            
        Returns:
            New Enemy instance
        """
        stats = CharacterStats(
            health=data.get('health', 50),
            max_health=data.get('max_health', 50),
            attack=data.get('attack', 8),
            defense=data.get('defense', 5),
            speed=data.get('speed', 10)
        )
        
        # Parse enemy type
        enemy_type = EnemyType.NORMAL
        if 'enemy_type' in data:
            try:
                enemy_type = EnemyType[data['enemy_type']]
            except KeyError:
                pass
        
        # Parse behavior
        behavior = EnemyBehavior.AGGRESSIVE
        if 'behavior' in data:
            try:
                behavior = EnemyBehavior[data['behavior']]
            except KeyError:
                pass
        
        enemy = cls(
            name=data.get('name', 'Unknown'),
            stats=stats,
            enemy_type=enemy_type,
            behavior=behavior,
            color=data.get('color', '')
        )
        
        enemy._is_alive = data.get('is_alive', True)
        enemy._loot = data.get('loot', [])
        enemy._experience_reward = data.get('experience_reward', 10)
        
        return enemy
    
    @classmethod
    def from_combat_dict(cls, combat_data: Dict[str, Any]) -> 'Enemy':
        """
        Create an enemy from a story combat dictionary.
        
        This is for compatibility with the existing story.json format
        where enemies are defined in combat encounters.
        
        Args:
            combat_data: Dictionary from story combat definition
            
        Returns:
            New Enemy instance
        """
        stats = CharacterStats(
            health=combat_data.get('health', 50),
            max_health=combat_data.get('health', 50),
            attack=combat_data.get('attack', 8),
            defense=combat_data.get('defense', 5)
        )
        
        return cls(
            name=combat_data.get('name', 'Enemy'),
            stats=stats,
            color=combat_data.get('color', '')
        )

