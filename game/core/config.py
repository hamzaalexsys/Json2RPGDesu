"""
Configuration management for the game engine.

This module provides centralized configuration for game constants,
default values, and customizable settings.
"""

from dataclasses import dataclass, field
from typing import Dict, Any, Optional
from enum import Enum
import json
import os


class Difficulty(Enum):
    """Game difficulty levels."""
    EASY = "easy"
    NORMAL = "normal"
    HARD = "hard"
    NIGHTMARE = "nightmare"


@dataclass
class CombatConfig:
    """Combat-related configuration."""
    base_hit_chance: int = 10  # Roll needed to hit on d20
    critical_threshold: int = 20  # Roll needed for critical hit
    defend_bonus: int = 5  # Temporary defense bonus when defending
    special_attack_bonus: int = 10  # Extra damage for special attacks
    base_enemy_hit_chance: int = 10  # Enemy roll needed to hit
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'base_hit_chance': self.base_hit_chance,
            'critical_threshold': self.critical_threshold,
            'defend_bonus': self.defend_bonus,
            'special_attack_bonus': self.special_attack_bonus,
            'base_enemy_hit_chance': self.base_enemy_hit_chance
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'CombatConfig':
        """Create from dictionary."""
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class PlayerConfig:
    """Player-related configuration."""
    default_health: int = 100
    default_attack: int = 10
    default_defense: int = 10
    max_players: int = 1
    min_players: int = 1
    dice_sides: int = 20
    damage_dice_sides: int = 6
    base_heal_amount: int = 15
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'default_health': self.default_health,
            'default_attack': self.default_attack,
            'default_defense': self.default_defense,
            'max_players': self.max_players,
            'min_players': self.min_players,
            'dice_sides': self.dice_sides,
            'damage_dice_sides': self.damage_dice_sides,
            'base_heal_amount': self.base_heal_amount
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'PlayerConfig':
        """Create from dictionary."""
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class UIConfig:
    """UI-related configuration."""
    health_bar_width: int = 20
    status_box_width: int = 50
    combat_log_max_lines: int = 5
    animation_delay: float = 0.15
    loading_animation_delay: float = 0.2
    message_pause_duration: float = 1.0
    enable_animations: bool = True
    enable_colors: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'health_bar_width': self.health_bar_width,
            'status_box_width': self.status_box_width,
            'combat_log_max_lines': self.combat_log_max_lines,
            'animation_delay': self.animation_delay,
            'loading_animation_delay': self.loading_animation_delay,
            'message_pause_duration': self.message_pause_duration,
            'enable_animations': self.enable_animations,
            'enable_colors': self.enable_colors
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'UIConfig':
        """Create from dictionary."""
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class MultiplayerConfig:
    """Multiplayer-related configuration."""
    default_port: int = 8765
    max_players_per_room: int = 8
    min_players_per_room: int = 1
    room_code_length: int = 6
    heartbeat_interval: int = 5  # seconds
    reconnect_timeout: int = 300  # seconds (5 minutes)
    turn_timeout: Optional[int] = None  # seconds, None for no timeout
    save_room_state: bool = True
    allow_spectators: bool = False
    rooms_persistence_file: str = "saves/multiplayer_rooms.json"
    tokens_persistence_file: str = "saves/reconnection_tokens.json"
    sessions_directory: str = "saves"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'default_port': self.default_port,
            'max_players_per_room': self.max_players_per_room,
            'min_players_per_room': self.min_players_per_room,
            'room_code_length': self.room_code_length,
            'heartbeat_interval': self.heartbeat_interval,
            'reconnect_timeout': self.reconnect_timeout,
            'turn_timeout': self.turn_timeout,
            'save_room_state': self.save_room_state,
            'allow_spectators': self.allow_spectators,
            'rooms_persistence_file': self.rooms_persistence_file,
            'tokens_persistence_file': self.tokens_persistence_file,
            'sessions_directory': self.sessions_directory,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'MultiplayerConfig':
        """Create from dictionary."""
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class GameConfig:
    """Main game configuration container."""
    combat: CombatConfig = field(default_factory=CombatConfig)
    player: PlayerConfig = field(default_factory=PlayerConfig)
    ui: UIConfig = field(default_factory=UIConfig)
    multiplayer: MultiplayerConfig = field(default_factory=MultiplayerConfig)
    difficulty: Difficulty = Difficulty.NORMAL
    story_file: str = "story.json"
    start_scene: str = "start"
    end_scene: str = "end"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'combat': self.combat.to_dict(),
            'player': self.player.to_dict(),
            'ui': self.ui.to_dict(),
            'multiplayer': self.multiplayer.to_dict(),
            'difficulty': self.difficulty.value,
            'story_file': self.story_file,
            'start_scene': self.start_scene,
            'end_scene': self.end_scene
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'GameConfig':
        """Create from dictionary."""
        return cls(
            combat=CombatConfig.from_dict(data.get('combat', {})),
            player=PlayerConfig.from_dict(data.get('player', {})),
            ui=UIConfig.from_dict(data.get('ui', {})),
            multiplayer=MultiplayerConfig.from_dict(data.get('multiplayer', {})),
            difficulty=Difficulty(data.get('difficulty', 'normal')),
            story_file=data.get('story_file', 'story.json'),
            start_scene=data.get('start_scene', 'start'),
            end_scene=data.get('end_scene', 'end')
        )


class ConfigManager:
    """
    Centralized configuration manager for the game.
    
    Provides access to all game configuration values and supports
    loading/saving configuration from/to files.
    
    Example:
        config_manager = ConfigManager()
        config = config_manager.get_config()
        
        # Access specific settings
        hit_chance = config.combat.base_hit_chance
        player_health = config.player.default_health
        
        # Modify and save
        config.combat.base_hit_chance = 8
        config_manager.save_to_file("custom_config.json")
    """
    
    _instance: Optional['ConfigManager'] = None
    
    def __new__(cls) -> 'ConfigManager':
        """Singleton pattern implementation."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._config = GameConfig()
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        """Initialize the configuration manager."""
        if not self._initialized:
            self._config = GameConfig()
            self._initialized = True
    
    @classmethod
    def reset_instance(cls) -> None:
        """Reset the singleton instance (useful for testing)."""
        cls._instance = None
    
    def get_config(self) -> GameConfig:
        """
        Get the current game configuration.
        
        Returns:
            The current GameConfig instance
        """
        return self._config
    
    def set_config(self, config: GameConfig) -> None:
        """
        Set the game configuration.
        
        Args:
            config: The new GameConfig to use
        """
        self._config = config
    
    def load_from_file(self, filepath: str) -> bool:
        """
        Load configuration from a JSON file.
        
        Args:
            filepath: Path to the configuration file
            
        Returns:
            True if loaded successfully, False otherwise
        """
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self._config = GameConfig.from_dict(data)
            return True
        except FileNotFoundError:
            return False
        except (json.JSONDecodeError, KeyError, ValueError):
            return False
    
    def save_to_file(self, filepath: str) -> bool:
        """
        Save configuration to a JSON file.
        
        Args:
            filepath: Path to save the configuration file
            
        Returns:
            True if saved successfully, False otherwise
        """
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(self._config.to_dict(), f, indent=2)
            return True
        except (IOError, OSError):
            return False
    
    def apply_difficulty(self, difficulty: Difficulty) -> None:
        """
        Apply difficulty-based modifiers to configuration.
        
        Args:
            difficulty: The difficulty level to apply
        """
        self._config.difficulty = difficulty
        
        if difficulty == Difficulty.EASY:
            self._config.player.default_health = 150
            self._config.player.default_attack = 12
            self._config.player.default_defense = 12
            self._config.combat.base_hit_chance = 8
            self._config.combat.base_enemy_hit_chance = 12
        elif difficulty == Difficulty.NORMAL:
            self._config.player.default_health = 100
            self._config.player.default_attack = 10
            self._config.player.default_defense = 10
            self._config.combat.base_hit_chance = 10
            self._config.combat.base_enemy_hit_chance = 10
        elif difficulty == Difficulty.HARD:
            self._config.player.default_health = 80
            self._config.player.default_attack = 8
            self._config.player.default_defense = 8
            self._config.combat.base_hit_chance = 12
            self._config.combat.base_enemy_hit_chance = 8
        elif difficulty == Difficulty.NIGHTMARE:
            self._config.player.default_health = 50
            self._config.player.default_attack = 6
            self._config.player.default_defense = 6
            self._config.combat.base_hit_chance = 14
            self._config.combat.base_enemy_hit_chance = 6
    
    def get_color_mapping(self) -> Dict[str, str]:
        """
        Get the color name to ANSI code mapping.
        
        Returns:
            Dictionary mapping color names to their codes
        """
        # These will be used by the UI layer
        return {
            'black': 'BLACK',
            'red': 'RED',
            'green': 'GREEN',
            'yellow': 'YELLOW',
            'blue': 'BLUE',
            'magenta': 'MAGENTA',
            'cyan': 'CYAN',
            'white': 'WHITE',
            'reset': 'RESET'
        }
    
    @property
    def combat(self) -> CombatConfig:
        """Shortcut to combat configuration."""
        return self._config.combat
    
    @property
    def player(self) -> PlayerConfig:
        """Shortcut to player configuration."""
        return self._config.player
    
    @property
    def ui(self) -> UIConfig:
        """Shortcut to UI configuration."""
        return self._config.ui
    
    @property
    def multiplayer(self) -> MultiplayerConfig:
        """Shortcut to multiplayer configuration."""
        return self._config.multiplayer

