"""
Base character class for all game entities.

This module provides the foundation for players and enemies,
with common stats, damage handling, and status effects.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from enum import Enum, auto
import random


class StatusEffectType(Enum):
    """Types of status effects that can be applied to characters."""
    POISON = auto()
    BURN = auto()
    FREEZE = auto()
    STUN = auto()
    BLESSED = auto()
    SHIELDED = auto()
    WEAKENED = auto()
    STRENGTHENED = auto()


@dataclass
class StatusEffect:
    """
    Represents a status effect on a character.
    
    Attributes:
        effect_type: The type of status effect
        duration: Number of turns remaining
        value: Effect magnitude (damage per turn, stat modifier, etc.)
        source: What caused this effect
    """
    effect_type: StatusEffectType
    duration: int = 1
    value: int = 0
    source: str = ""
    
    def tick(self) -> bool:
        """
        Decrease duration by 1.
        
        Returns:
            True if effect is still active, False if expired
        """
        self.duration -= 1
        return self.duration > 0


@dataclass
class CharacterStats:
    """
    Container for character statistics.
    
    Attributes:
        health: Current health points
        max_health: Maximum health points
        attack: Base attack power
        defense: Base defense power
        speed: Turn order priority (higher = faster)
    """
    health: int = 100
    max_health: int = 100
    attack: int = 10
    defense: int = 10
    speed: int = 10
    
    def clone(self) -> 'CharacterStats':
        """Create a copy of these stats."""
        return CharacterStats(
            health=self.health,
            max_health=self.max_health,
            attack=self.attack,
            defense=self.defense,
            speed=self.speed
        )


class BaseCharacter:
    """
    Base class for all characters (players and enemies).
    
    Provides common functionality for:
    - Health and damage management
    - Status effects
    - Stat modifications
    - Dice rolling
    
    Attributes:
        name: Character's name
        stats: CharacterStats instance
        status_effects: List of active status effects
        is_alive: Whether the character is alive
    """
    
    def __init__(self, name: str, stats: Optional[CharacterStats] = None):
        """
        Initialize a new character.
        
        Args:
            name: The character's name
            stats: Optional CharacterStats, uses defaults if not provided
        """
        self.name = name
        self._stats = stats or CharacterStats()
        self._status_effects: List[StatusEffect] = []
        self._is_alive = True
        self._temp_modifiers: Dict[str, int] = {
            'attack': 0,
            'defense': 0,
            'speed': 0
        }
    
    # Property accessors for stats
    @property
    def health(self) -> int:
        """Get current health."""
        return self._stats.health
    
    @health.setter
    def health(self, value: int) -> None:
        """Set current health, clamped between 0 and max_health."""
        self._stats.health = max(0, min(value, self._stats.max_health))
        self._is_alive = self._stats.health > 0
    
    @property
    def max_health(self) -> int:
        """Get maximum health."""
        return self._stats.max_health
    
    @max_health.setter
    def max_health(self, value: int) -> None:
        """Set maximum health."""
        self._stats.max_health = max(1, value)
        # Ensure current health doesn't exceed new max
        if self._stats.health > self._stats.max_health:
            self._stats.health = self._stats.max_health
    
    @property
    def attack(self) -> int:
        """Get effective attack (base + modifiers)."""
        return self._stats.attack + self._temp_modifiers['attack']
    
    @attack.setter
    def attack(self, value: int) -> None:
        """Set base attack."""
        self._stats.attack = max(0, value)
    
    @property
    def defense(self) -> int:
        """Get effective defense (base + modifiers)."""
        return self._stats.defense + self._temp_modifiers['defense']
    
    @defense.setter
    def defense(self, value: int) -> None:
        """Set base defense."""
        self._stats.defense = max(0, value)
    
    @property
    def speed(self) -> int:
        """Get effective speed (base + modifiers)."""
        return self._stats.speed + self._temp_modifiers['speed']
    
    @speed.setter
    def speed(self, value: int) -> None:
        """Set base speed."""
        self._stats.speed = max(0, value)
    
    @property
    def is_alive(self) -> bool:
        """Check if character is alive."""
        return self._is_alive
    
    @is_alive.setter
    def is_alive(self, value: bool) -> None:
        """Set alive status."""
        self._is_alive = value
    
    @property
    def status_effects(self) -> List[str]:
        """Get list of active status effect names (for compatibility)."""
        return [effect.effect_type.name for effect in self._status_effects]
    
    def get_status_effects(self) -> List[StatusEffect]:
        """Get the full list of active status effects."""
        return self._status_effects.copy()
    
    def roll_dice(self, sides: int = 20) -> int:
        """
        Roll a dice with specified number of sides.
        
        Args:
            sides: Number of sides on the dice (default: 20)
            
        Returns:
            Random number between 1 and sides
        """
        return random.randint(1, sides)
    
    def take_damage(self, damage: int) -> int:
        """
        Apply damage to the character, accounting for defense.
        
        Args:
            damage: Amount of raw damage to apply
            
        Returns:
            Actual damage dealt after defense reduction
        """
        actual_damage = max(0, damage - self.defense)
        self.health = self.health - actual_damage
        return actual_damage
    
    def take_raw_damage(self, damage: int) -> int:
        """
        Apply damage directly without defense reduction.
        
        Args:
            damage: Amount of damage to apply
            
        Returns:
            Actual damage dealt
        """
        actual_damage = max(0, damage)
        self.health = self.health - actual_damage
        return actual_damage
    
    def heal(self, amount: int) -> int:
        """
        Heal the character for a specified amount.
        
        Args:
            amount: Amount to heal
            
        Returns:
            Actual amount healed
        """
        if amount <= 0 or not self._is_alive:
            return 0
        
        old_health = self.health
        self.health = self.health + amount
        return self.health - old_health
    
    def add_status_effect(self, effect: StatusEffect) -> None:
        """
        Add a status effect to the character.
        
        Args:
            effect: The status effect to add
        """
        # Check if effect of same type already exists
        for existing in self._status_effects:
            if existing.effect_type == effect.effect_type:
                # Refresh duration and update value
                existing.duration = max(existing.duration, effect.duration)
                existing.value = effect.value
                return
        
        self._status_effects.append(effect)
    
    def remove_status_effect(self, effect_type: StatusEffectType) -> bool:
        """
        Remove a status effect from the character.
        
        Args:
            effect_type: The type of effect to remove
            
        Returns:
            True if effect was found and removed, False otherwise
        """
        for i, effect in enumerate(self._status_effects):
            if effect.effect_type == effect_type:
                self._status_effects.pop(i)
                return True
        return False
    
    def has_status_effect(self, effect_type: StatusEffectType) -> bool:
        """
        Check if character has a specific status effect.
        
        Args:
            effect_type: The type of effect to check for
            
        Returns:
            True if effect is active, False otherwise
        """
        return any(e.effect_type == effect_type for e in self._status_effects)
    
    def tick_status_effects(self) -> List[Dict[str, Any]]:
        """
        Process all status effects for one turn.
        
        Returns:
            List of effect results (damage dealt, effects expired, etc.)
        """
        results = []
        expired = []
        
        for effect in self._status_effects:
            result = {'effect_type': effect.effect_type.name, 'expired': False}
            
            # Apply effect based on type
            if effect.effect_type == StatusEffectType.POISON:
                damage = self.take_raw_damage(effect.value)
                result['damage'] = damage
            elif effect.effect_type == StatusEffectType.BURN:
                damage = self.take_raw_damage(effect.value)
                result['damage'] = damage
            
            # Tick duration
            if not effect.tick():
                expired.append(effect)
                result['expired'] = True
            
            results.append(result)
        
        # Remove expired effects
        for effect in expired:
            self._status_effects.remove(effect)
        
        return results
    
    def add_temp_modifier(self, stat: str, value: int) -> None:
        """
        Add a temporary modifier to a stat.
        
        Args:
            stat: The stat to modify ('attack', 'defense', or 'speed')
            value: The modifier value (can be negative)
        """
        if stat in self._temp_modifiers:
            self._temp_modifiers[stat] += value
    
    def remove_temp_modifier(self, stat: str, value: int) -> None:
        """
        Remove a temporary modifier from a stat.
        
        Args:
            stat: The stat to modify
            value: The modifier value to remove
        """
        if stat in self._temp_modifiers:
            self._temp_modifiers[stat] -= value
    
    def clear_temp_modifiers(self) -> None:
        """Clear all temporary modifiers."""
        self._temp_modifiers = {'attack': 0, 'defense': 0, 'speed': 0}
    
    def apply_effect(self, effect: Dict[str, Any]) -> Dict[str, Any]:
        """
        Apply various effects from a dictionary (for story/choice compatibility).
        
        Args:
            effect: Dictionary containing effect types and values
            
        Returns:
            Dictionary containing results of applied effects
        """
        results = {}
        
        if "heal" in effect:
            healed = self.heal(effect["heal"])
            results['healed'] = healed
        
        if "buff_attack" in effect:
            self._stats.attack += effect["buff_attack"]
            results['attack_buffed'] = effect["buff_attack"]
        
        if "buff_defense" in effect:
            self._stats.defense += effect["buff_defense"]
            results['defense_buffed'] = effect["buff_defense"]
        
        if "damage" in effect:
            damage = self.take_damage(effect["damage"])
            results['damage_taken'] = damage
        
        return results
    
    def get_stats_dict(self) -> Dict[str, Any]:
        """
        Get character stats as a dictionary.
        
        Returns:
            Dictionary with all character stats
        """
        return {
            'name': self.name,
            'health': self.health,
            'max_health': self.max_health,
            'attack': self.attack,
            'defense': self.defense,
            'speed': self.speed,
            'is_alive': self.is_alive,
            'status_effects': self.status_effects
        }
    
    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(name='{self.name}', health={self.health}/{self.max_health})"

