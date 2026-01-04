"""
Choice handling for story decisions.

This module provides choice processing including:
- Choice representation and validation
- Effect processing
- Scene transitions based on choices
"""

from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List, TYPE_CHECKING
from game.core.events import EventSystem, EventType

if TYPE_CHECKING:
    from game.entities.player import Player


@dataclass
class Choice:
    """
    Represents a choice in a scene.
    
    Attributes:
        index: Choice index (0-based)
        text: Display text for the choice
        next_scene: Scene to transition to (if simple choice)
        effect: Effect to apply when choice is made
        combat: Combat encounter data (if combat choice)
        voting_system: Voting system data (if voting choice)
        requires_vote: Requires vote data (if agreement needed)
        success_scene: Scene after combat victory
        failure_scene: Scene after combat defeat
    """
    index: int
    text: str
    next_scene: Optional[str] = None
    effect: Optional[Dict[str, Any]] = None
    combat: Optional[Dict[str, Any]] = None
    voting_system: Optional[Dict[str, Any]] = None
    requires_vote: Optional[Dict[str, Any]] = None
    success_scene: Optional[str] = None
    failure_scene: Optional[str] = None
    
    @classmethod
    def from_dict(cls, index: int, data: Dict[str, Any]) -> 'Choice':
        """
        Create a Choice from a dictionary.
        
        Args:
            index: The choice index
            data: Choice data dictionary
            
        Returns:
            Choice instance
        """
        return cls(
            index=index,
            text=data.get('text', f'Choice {index + 1}'),
            next_scene=data.get('next_scene'),
            effect=data.get('effect'),
            combat=data.get('combat'),
            voting_system=data.get('voting_system'),
            requires_vote=data.get('requires_vote'),
            success_scene=data.get('success'),
            failure_scene=data.get('failure')
        )
    
    def is_combat(self) -> bool:
        """Check if this is a combat choice."""
        return self.combat is not None
    
    def is_voting(self) -> bool:
        """Check if this triggers a voting system."""
        return self.voting_system is not None
    
    def is_requires_vote(self) -> bool:
        """Check if this requires agreement voting."""
        return self.requires_vote is not None
    
    def is_simple(self) -> bool:
        """Check if this is a simple choice (just scene transition)."""
        return not self.is_combat() and not self.is_voting() and not self.is_requires_vote()
    
    def has_effect(self) -> bool:
        """Check if this choice has an effect."""
        return self.effect is not None


class ChoiceHandler:
    """
    Handles choice processing and scene transitions.
    
    Handles:
    - Validating choice selections
    - Processing choice effects
    - Determining next scenes
    - Placeholder replacement in choice text
    
    Example:
        handler = ChoiceHandler(event_system)
        
        choices = handler.get_choices(scene)
        if handler.validate_choice(2, choices):
            result = handler.process_choice(player, choices[2])
    """
    
    def __init__(self, event_system: Optional[EventSystem] = None):
        """
        Initialize the choice handler.
        
        Args:
            event_system: Optional event system for choice events
        """
        self._events = event_system
        self._placeholder_values: Dict[str, str] = {}
    
    def set_placeholder_values(self, values: Dict[str, str]) -> None:
        """
        Set values for placeholder replacement.
        
        Args:
            values: Dictionary of placeholder_name -> value
        """
        self._placeholder_values = values
    
    def get_choices(self, scene_data: Dict[str, Any]) -> List[Choice]:
        """
        Get all choices from a scene.
        
        Args:
            scene_data: Scene data dictionary
            
        Returns:
            List of Choice objects
        """
        choices_data = scene_data.get('choices', [])
        return [
            Choice.from_dict(i, choice_data)
            for i, choice_data in enumerate(choices_data)
        ]
    
    def validate_choice(self, choice_index: int, choices: List[Choice]) -> bool:
        """
        Validate a choice selection.
        
        Args:
            choice_index: Index of the selected choice (0-based)
            choices: List of available choices
            
        Returns:
            True if choice is valid
        """
        return 0 <= choice_index < len(choices)
    
    def replace_placeholders(self, text: str) -> str:
        """
        Replace placeholders in text with actual values.
        
        Args:
            text: Text containing placeholders like {player1}
            
        Returns:
            Text with placeholders replaced
        """
        for placeholder, value in self._placeholder_values.items():
            text = text.replace(f'{{{placeholder}}}', value)
        return text
    
    def get_choice_text(self, choice: Choice) -> str:
        """
        Get the display text for a choice with placeholders replaced.
        
        Args:
            choice: The choice object
            
        Returns:
            Processed choice text
        """
        return self.replace_placeholders(choice.text)
    
    def process_choice(self, choice: Choice, 
                       player: Optional['Player'] = None) -> Dict[str, Any]:
        """
        Process a selected choice.
        
        Args:
            choice: The selected choice
            player: Optional player to apply effects to
            
        Returns:
            Dictionary with processing result:
                - 'type': 'simple', 'combat', 'voting', 'requires_vote'
                - 'next_scene': Scene to transition to (for simple)
                - 'combat': Combat data (for combat)
                - 'voting_system': Voting data (for voting)
                - 'requires_vote': Agreement data (for requires_vote)
                - 'effect': Effect that was applied
        """
        result: Dict[str, Any] = {}
        
        # Emit choice made event
        if self._events:
            self._events.emit(EventType.CHOICE_MADE, {
                'choice_index': choice.index,
                'choice_text': choice.text
            })
        
        # Apply effect if present
        if choice.has_effect() and player is not None:
            player.apply_effect(choice.effect)
            result['effect'] = choice.effect
        
        # Determine choice type and return appropriate data
        if choice.is_combat():
            result['type'] = 'combat'
            result['combat'] = choice.combat
            result['success_scene'] = choice.success_scene
            result['failure_scene'] = choice.failure_scene
            
        elif choice.is_voting():
            result['type'] = 'voting'
            result['voting_system'] = choice.voting_system
            
        elif choice.is_requires_vote():
            result['type'] = 'requires_vote'
            result['requires_vote'] = choice.requires_vote
            
        else:
            result['type'] = 'simple'
            result['next_scene'] = choice.next_scene or 'end'
        
        return result
    
    def get_next_scene(self, choice: Choice, 
                       combat_victory: Optional[bool] = None) -> str:
        """
        Get the next scene based on choice and optional combat result.
        
        Args:
            choice: The choice that was made
            combat_victory: If combat occurred, whether player won
            
        Returns:
            ID of the next scene
        """
        if choice.is_combat() and combat_victory is not None:
            if combat_victory:
                return choice.success_scene or 'end'
            else:
                return choice.failure_scene or 'end'
        
        return choice.next_scene or 'end'
    
    def build_placeholder_dict(self, players: List['Player'],
                               current_player_index: int = 0) -> Dict[str, str]:
        """
        Build a placeholder dictionary from player list.
        
        Args:
            players: List of players
            current_player_index: Index of the current player
            
        Returns:
            Dictionary of placeholder values
        """
        placeholders = {
            'current_player': players[current_player_index].name if players else ''
        }
        
        for i, player in enumerate(players[:4], 1):
            placeholders[f'player{i}'] = player.name
        
        # Fill remaining player slots with empty strings
        for i in range(len(players) + 1, 5):
            placeholders[f'player{i}'] = ''
        
        return placeholders

