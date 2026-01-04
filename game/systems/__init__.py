"""
Systems module for Json2RPGDesu game engine.

Contains game mechanics systems:
- CombatSystem: Turn-based combat mechanics
- VotingSystem: Player voting mechanics
- EffectSystem: Status effect and buff management
"""

from game.systems.combat import CombatSystem, CombatAction, CombatResult
from game.systems.voting import VotingSystem, VoteResult
from game.systems.effects import EffectSystem

__all__ = [
    'CombatSystem', 'CombatAction', 'CombatResult',
    'VotingSystem', 'VoteResult',
    'EffectSystem'
]

