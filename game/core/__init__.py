"""
Core module for Json2RPGDesu game engine.

Contains the fundamental infrastructure:
- EventSystem: Event-driven communication between components
- GameState: Centralized state management
- ConfigManager: Game configuration and constants
- GameEngine: Main game orchestrator
"""

from game.core.events import EventSystem, EventType
from game.core.state import GameState
from game.core.config import ConfigManager
from game.core.engine import GameEngine

__all__ = ['EventSystem', 'EventType', 'GameState', 'ConfigManager', 'GameEngine']

