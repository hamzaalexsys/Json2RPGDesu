"""
Terminal UI module for console-based rendering.

Contains:
- RichRenderer: Beautiful kawaii Rich-based UI implementation (default)
- TerminalRenderer: Legacy terminal UI implementation
- Components: Terminal UI components (health bars, status boxes)
- Animations: Terminal animation effects
- Themes: Kawaii color themes and styles
"""

from game.ui.terminal.renderer import TerminalRenderer
from game.ui.terminal.rich_renderer import RichRenderer
from game.ui.terminal.components import create_health_bar, create_status_box
from game.ui.terminal.animations import animate_attack, loading_animation
from game.ui.terminal.themes import KAWAII_THEME, COLORS, EMOTICONS

__all__ = [
    'RichRenderer',
    'TerminalRenderer',
    'create_health_bar',
    'create_status_box',
    'animate_attack',
    'loading_animation',
    'KAWAII_THEME',
    'COLORS',
    'EMOTICONS'
]

