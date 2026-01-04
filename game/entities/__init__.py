"""
Entities module for Json2RPGDesu game engine.

Contains character entities:
- BaseCharacter: Base class for all characters
- Player: Player character class
- Enemy: Enemy character class
"""

from game.entities.base import BaseCharacter, CharacterStats
from game.entities.player import Player
from game.entities.enemy import Enemy

__all__ = ['BaseCharacter', 'CharacterStats', 'Player', 'Enemy']

