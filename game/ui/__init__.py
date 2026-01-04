"""
UI module for Json2RPGDesu game engine.

Contains UI components:
- UIInterface: Abstract interface for all UI implementations
- TerminalRenderer: Terminal/console-based UI implementation
- Components: Reusable UI components (health bars, status boxes)
- Animations: Animation effects
"""

from game.ui.base import UIInterface, InputResult
from game.ui.terminal.renderer import TerminalRenderer

__all__ = ['UIInterface', 'InputResult', 'TerminalRenderer']

