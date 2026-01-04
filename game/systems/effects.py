"""
Effect system for managing status effects and buffs.

This module provides the effect management including:
- Applying effects to characters
- Processing effect ticks
- Removing expired effects
"""

from dataclasses import dataclass
from typing import List, Dict, Any, Optional, TYPE_CHECKING
from enum import Enum

from game.core.events import EventSystem, EventType
from game.entities.base import StatusEffect, StatusEffectType

if TYPE_CHECKING:
    from game.entities.base import BaseCharacter


@dataclass
class EffectApplication:
    """Result of applying an effect."""
    effect_type: str
    target_name: str
    success: bool
    value: int = 0
    message: str = ""


class EffectSystem:
    """
    Manages status effects across characters.
    
    Handles:
    - Applying effects from various sources
    - Processing effect duration and ticks
    - Removing expired effects
    - Effect stacking rules
    
    Example:
        effects = EffectSystem(event_system)
        
        # Apply poison to target
        effects.apply_status_effect(target, StatusEffectType.POISON, duration=3, value=5)
        
        # At end of turn, process all effects
        results = effects.tick_all_effects([player1, player2])
    """
    
    def __init__(self, event_system: Optional[EventSystem] = None):
        """
        Initialize the effect system.
        
        Args:
            event_system: Optional event system for emitting effect events
        """
        self._events = event_system
    
    def apply_status_effect(self, target: 'BaseCharacter',
                           effect_type: StatusEffectType,
                           duration: int = 1,
                           value: int = 0,
                           source: str = "") -> EffectApplication:
        """
        Apply a status effect to a character.
        
        Args:
            target: Character to apply effect to
            effect_type: Type of effect to apply
            duration: Number of turns the effect lasts
            value: Magnitude of the effect
            source: What caused this effect
            
        Returns:
            EffectApplication result
        """
        effect = StatusEffect(
            effect_type=effect_type,
            duration=duration,
            value=value,
            source=source
        )
        
        target.add_status_effect(effect)
        
        msg = f"{effect_type.name} applied to {target.name} for {duration} turns"
        
        if self._events:
            self._events.emit(EventType.EFFECT_APPLIED, {
                'target': target.name,
                'effect_type': effect_type.name,
                'duration': duration,
                'value': value
            })
        
        return EffectApplication(
            effect_type=effect_type.name,
            target_name=target.name,
            success=True,
            value=value,
            message=msg
        )
    
    def remove_status_effect(self, target: 'BaseCharacter',
                            effect_type: StatusEffectType) -> bool:
        """
        Remove a status effect from a character.
        
        Args:
            target: Character to remove effect from
            effect_type: Type of effect to remove
            
        Returns:
            True if effect was removed
        """
        result = target.remove_status_effect(effect_type)
        
        if result and self._events:
            self._events.emit(EventType.EFFECT_REMOVED, {
                'target': target.name,
                'effect_type': effect_type.name
            })
        
        return result
    
    def apply_dict_effect(self, target: 'BaseCharacter',
                         effect_dict: Dict[str, Any]) -> List[EffectApplication]:
        """
        Apply effects from a dictionary (for story compatibility).
        
        Args:
            target: Character to apply effects to
            effect_dict: Dictionary of effects like {'heal': 20, 'buff_attack': 5}
            
        Returns:
            List of EffectApplication results
        """
        results = []
        
        if "heal" in effect_dict:
            healed = target.heal(effect_dict["heal"])
            results.append(EffectApplication(
                effect_type="heal",
                target_name=target.name,
                success=True,
                value=healed,
                message=f"{target.name} healed for {healed} HP"
            ))
            
            if self._events:
                self._events.emit(EventType.PLAYER_HEALED, {
                    'player': target.name,
                    'amount': healed
                })
        
        if "buff_attack" in effect_dict:
            amount = effect_dict["buff_attack"]
            target._stats.attack += amount
            results.append(EffectApplication(
                effect_type="buff_attack",
                target_name=target.name,
                success=True,
                value=amount,
                message=f"{target.name}'s attack increased by {amount}"
            ))
        
        if "buff_defense" in effect_dict:
            amount = effect_dict["buff_defense"]
            target._stats.defense += amount
            results.append(EffectApplication(
                effect_type="buff_defense",
                target_name=target.name,
                success=True,
                value=amount,
                message=f"{target.name}'s defense increased by {amount}"
            ))
        
        if "damage" in effect_dict:
            damage = target.take_damage(effect_dict["damage"])
            results.append(EffectApplication(
                effect_type="damage",
                target_name=target.name,
                success=True,
                value=damage,
                message=f"{target.name} took {damage} damage"
            ))
            
            if self._events:
                self._events.emit(EventType.PLAYER_DAMAGED, {
                    'player': target.name,
                    'damage': damage
                })
        
        if "poison" in effect_dict:
            poison_data = effect_dict["poison"]
            if isinstance(poison_data, dict):
                duration = poison_data.get("duration", 3)
                value = poison_data.get("damage", 5)
            else:
                duration = 3
                value = poison_data
            
            result = self.apply_status_effect(
                target, StatusEffectType.POISON, duration, value
            )
            results.append(result)
        
        if "burn" in effect_dict:
            burn_data = effect_dict["burn"]
            if isinstance(burn_data, dict):
                duration = burn_data.get("duration", 2)
                value = burn_data.get("damage", 3)
            else:
                duration = 2
                value = burn_data
            
            result = self.apply_status_effect(
                target, StatusEffectType.BURN, duration, value
            )
            results.append(result)
        
        return results
    
    def tick_character_effects(self, character: 'BaseCharacter') -> List[Dict[str, Any]]:
        """
        Process status effects for a single character.
        
        Args:
            character: Character to process effects for
            
        Returns:
            List of effect results
        """
        results = character.tick_status_effects()
        
        for result in results:
            if result.get('expired') and self._events:
                self._events.emit(EventType.EFFECT_REMOVED, {
                    'target': character.name,
                    'effect_type': result['effect_type']
                })
            
            if 'damage' in result and self._events:
                self._events.emit(EventType.PLAYER_DAMAGED, {
                    'player': character.name,
                    'damage': result['damage'],
                    'source': result['effect_type']
                })
        
        return results
    
    def tick_all_effects(self, characters: List['BaseCharacter']) -> Dict[str, List[Dict[str, Any]]]:
        """
        Process status effects for all characters.
        
        Args:
            characters: List of characters to process
            
        Returns:
            Dictionary mapping character names to their effect results
        """
        all_results = {}
        
        for character in characters:
            if character.is_alive:
                results = self.tick_character_effects(character)
                if results:
                    all_results[character.name] = results
        
        return all_results
    
    def get_character_effects(self, character: 'BaseCharacter') -> List[StatusEffect]:
        """
        Get all active effects on a character.
        
        Args:
            character: Character to check
            
        Returns:
            List of active StatusEffect objects
        """
        return character.get_status_effects()
    
    def clear_all_effects(self, character: 'BaseCharacter') -> int:
        """
        Remove all status effects from a character.
        
        Args:
            character: Character to clear effects from
            
        Returns:
            Number of effects removed
        """
        effects = character.get_status_effects()
        count = len(effects)
        
        for effect in effects:
            character.remove_status_effect(effect.effect_type)
            
            if self._events:
                self._events.emit(EventType.EFFECT_REMOVED, {
                    'target': character.name,
                    'effect_type': effect.effect_type.name
                })
        
        return count
    
    def has_effect(self, character: 'BaseCharacter',
                  effect_type: StatusEffectType) -> bool:
        """
        Check if a character has a specific effect.
        
        Args:
            character: Character to check
            effect_type: Effect type to look for
            
        Returns:
            True if character has the effect
        """
        return character.has_status_effect(effect_type)

