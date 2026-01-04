"""
Abstract UI interface for game rendering.

This module defines the abstract base class for all UI implementations,
allowing the game engine to support multiple frontends (terminal, web, GUI).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Dict, Any, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from game.entities.player import Player
    from game.story.scene import Scene


@dataclass
class InputResult:
    """Result of a user input request."""
    value: str
    index: int = -1  # For choice selections
    cancelled: bool = False


class UIInterface(ABC):
    """
    Abstract base class for UI implementations.
    
    All UI renderers (terminal, web, GUI) must implement this interface
    to ensure consistent interaction with the game engine.
    """
    
    @abstractmethod
    def clear_screen(self) -> None:
        """Clear the display."""
        pass
    
    @abstractmethod
    def display_title_screen(self) -> None:
        """Display the game's title screen."""
        pass
    
    @abstractmethod
    def display_main_menu(self, options: List[Dict[str, str]]) -> None:
        """
        Display the main menu.
        
        Args:
            options: List of menu options with 'title' and 'description'
        """
        pass
    
    @abstractmethod
    def display_scene(self, scene: 'Scene', players: List['Player']) -> None:
        """
        Display a story scene.
        
        Args:
            scene: The scene to display
            players: List of players for status display
        """
        pass
    
    @abstractmethod
    def display_choices(self, choices: List[str]) -> None:
        """
        Display available choices.
        
        Args:
            choices: List of choice texts
        """
        pass
    
    @abstractmethod
    def display_player_status(self, player: 'Player') -> None:
        """
        Display a player's status.
        
        Args:
            player: Player to display status for
        """
        pass
    
    @abstractmethod
    def display_all_players_status(self, players: List['Player']) -> None:
        """
        Display status for all players.
        
        Args:
            players: List of players
        """
        pass
    
    @abstractmethod
    def display_combat_state(self, enemy_name: str, enemy_health: int,
                            enemy_max_health: int, players: List['Player'],
                            combat_log: List[str]) -> None:
        """
        Display the current combat state.
        
        Args:
            enemy_name: Name of the enemy
            enemy_health: Current enemy health
            enemy_max_health: Maximum enemy health
            players: List of players
            combat_log: List of combat messages
        """
        pass
    
    @abstractmethod
    def display_combat_log(self, messages: List[str], max_lines: int = 5) -> None:
        """
        Display the combat log.
        
        Args:
            messages: List of combat messages
            max_lines: Maximum number of lines to show
        """
        pass
    
    @abstractmethod
    def display_progress_bar(self, progress: float) -> None:
        """
        Display a progress bar.
        
        Args:
            progress: Progress percentage (0.0 to 100.0)
        """
        pass
    
    @abstractmethod
    def display_message(self, message: str, message_type: str = "info") -> None:
        """
        Display a message to the user.
        
        Args:
            message: The message text
            message_type: Type of message ('info', 'success', 'error', 'warning')
        """
        pass
    
    @abstractmethod
    def display_credits(self) -> None:
        """Display the game credits."""
        pass
    
    @abstractmethod
    def get_text_input(self, prompt: str) -> InputResult:
        """
        Get text input from the user.
        
        Args:
            prompt: The prompt to display
            
        Returns:
            InputResult with the entered text
        """
        pass
    
    @abstractmethod
    def get_choice_input(self, prompt: str, num_choices: int) -> InputResult:
        """
        Get a numbered choice from the user.
        
        Args:
            prompt: The prompt to display
            num_choices: Number of valid choices
            
        Returns:
            InputResult with the choice index (0-based)
        """
        pass
    
    @abstractmethod
    def get_yes_no_input(self, prompt: str) -> bool:
        """
        Get a yes/no response from the user.
        
        Args:
            prompt: The prompt to display
            
        Returns:
            True for yes, False for no
        """
        pass
    
    @abstractmethod
    def get_combat_action(self, player_name: str, 
                         actions: List[Dict[str, str]]) -> InputResult:
        """
        Get a combat action from the player.
        
        Args:
            player_name: Name of the acting player
            actions: List of available actions with 'name' and 'description'
            
        Returns:
            InputResult with the selected action
        """
        pass
    
    @abstractmethod
    def animate_attack(self, attacker: str, defender: str, damage: int) -> None:
        """
        Animate an attack sequence.
        
        Args:
            attacker: Name of the attacker
            defender: Name of the defender
            damage: Damage dealt (0 for miss)
        """
        pass
    
    @abstractmethod
    def loading_animation(self, text: str, duration: float) -> None:
        """
        Display a loading animation.
        
        Args:
            text: Text to display during loading
            duration: Duration in seconds
        """
        pass
    
    @abstractmethod
    def wait_for_continue(self, prompt: str = "Press Enter to continue...") -> None:
        """
        Wait for user to acknowledge.
        
        Args:
            prompt: The prompt to display
        """
        pass
    
    @abstractmethod
    def pause(self, duration: float) -> None:
        """
        Pause for a specified duration.
        
        Args:
            duration: Duration in seconds
        """
        pass

