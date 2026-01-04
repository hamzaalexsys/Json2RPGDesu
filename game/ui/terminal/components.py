"""
Terminal UI components.

This module provides reusable UI components for the terminal interface:
- Health bars
- Status boxes
- Progress bars
- Menu boxes
"""

from typing import List, Optional, TYPE_CHECKING
import shutil

try:
    from colorama import Fore, Style, init
    init(autoreset=True)
    HAS_COLORAMA = True
except ImportError:
    HAS_COLORAMA = False
    class Fore:
        BLACK = RED = GREEN = YELLOW = BLUE = MAGENTA = CYAN = WHITE = RESET = ''
    class Style:
        RESET_ALL = ''

if TYPE_CHECKING:
    from game.entities.player import Player


def get_terminal_width() -> int:
    """Get the current terminal width."""
    return shutil.get_terminal_size().columns


def create_health_bar(current: int, maximum: int, width: int = 20) -> str:
    """
    Create a visual health bar with kawaii hearts.
    
    Args:
        current: Current health value
        maximum: Maximum health value
        width: Width of the health bar in characters
        
    Returns:
        Formatted health bar string
    """
    if maximum <= 0:
        return f"[{'?' * width}] {current}/{maximum} HP"
    
    hearts_filled = int((current / maximum) * width)
    bar = f"[{Fore.MAGENTA}{'♥' * hearts_filled}{Fore.WHITE}{'♡' * (width - hearts_filled)}{Style.RESET_ALL}]"
    return f"{bar} {current}/{maximum} HP"


def create_status_box(player: 'Player', box_width: Optional[int] = None) -> str:
    """
    Create a formatted status box displaying player information.
    
    Args:
        player: Player object containing stats to display
        box_width: Width of the box (auto-calculated if None)
        
    Returns:
        Formatted string containing the player's status in a decorative box
    """
    terminal_width = get_terminal_width()
    if box_width is None:
        box_width = min(terminal_width - 4, 50)
    
    health_bar = create_health_bar(player.health, player.max_health)
    status_effects = ', '.join(player.status_effects) if player.status_effects else 'None'
    
    # Build the box
    box = [
        f"┏{'━' * box_width}┓",
        f"┃ {Fore.CYAN}{player.name:<{box_width-2}}{Style.RESET_ALL} ┃",
        f"┃ {health_bar:<{box_width-2}} ┃",
        f"┃ {Fore.YELLOW}Attack:{Style.RESET_ALL} {player.attack} | {Fore.GREEN}Defense:{Style.RESET_ALL} {player.defense:<{box_width-20}} ┃",
        f"┃ {Fore.MAGENTA}Status:{Style.RESET_ALL} {status_effects:<{box_width-10}} ┃",
        f"┗{'━' * box_width}┛"
    ]
    return '\n'.join(box)


def create_progress_bar(progress: float, width: int = 30) -> str:
    """
    Create a kawaii-styled progress bar.
    
    Args:
        progress: Progress percentage (0.0 to 100.0)
        width: Width of the progress bar
        
    Returns:
        Formatted progress bar string
    """
    filled = int((progress / 100) * width)
    bar = f"[{Fore.GREEN}{'✿' * filled}{Fore.WHITE}{'·' * (width - filled)}{Style.RESET_ALL}]"
    return f"Progress: {bar} {progress:.1f}%"


def create_menu_box(title: str, options: List[str], width: Optional[int] = None) -> str:
    """
    Create a menu box with title and options.
    
    Args:
        title: Menu title
        options: List of menu option strings
        width: Box width (auto-calculated if None)
        
    Returns:
        Formatted menu box string
    """
    terminal_width = get_terminal_width()
    if width is None:
        max_option_len = max(len(opt) for opt in options) if options else 20
        width = min(terminal_width - 4, max(max_option_len + 10, 40))
    
    lines = [
        f"╔{'═' * width}╗",
        f"║ {Fore.CYAN}{title:^{width-2}}{Style.RESET_ALL} ║",
        f"╠{'═' * width}╣"
    ]
    
    for i, option in enumerate(options, 1):
        lines.append(f"║ {Fore.YELLOW}{i}.{Style.RESET_ALL} {option:<{width-4}} ║")
    
    lines.append(f"╚{'═' * width}╝")
    
    return '\n'.join(lines)


def create_combat_header(enemy_name: str, enemy_health: int, 
                        enemy_max_health: int, color: str = "") -> str:
    """
    Create a combat header showing enemy status.
    
    Args:
        enemy_name: Name of the enemy
        enemy_health: Current enemy health
        enemy_max_health: Maximum enemy health
        color: Optional color for the enemy name
        
    Returns:
        Formatted enemy status string
    """
    health_bar = create_health_bar(enemy_health, enemy_max_health)
    
    if color and HAS_COLORAMA:
        color_code = getattr(Fore, color.upper(), Fore.RESET)
        name_str = f"{color_code}{enemy_name}{Style.RESET_ALL}"
    else:
        name_str = enemy_name
    
    return f"\n{name_str}\n{health_bar}"


def create_divider(width: Optional[int] = None, char: str = "─") -> str:
    """
    Create a horizontal divider line.
    
    Args:
        width: Width of the divider (terminal width if None)
        char: Character to use for the divider
        
    Returns:
        Divider string
    """
    if width is None:
        width = get_terminal_width() - 2
    return char * width


def create_section_header(title: str, width: Optional[int] = None) -> str:
    """
    Create a section header with decorations.
    
    Args:
        title: Section title
        width: Total width (terminal width if None)
        
    Returns:
        Formatted section header
    """
    if width is None:
        width = get_terminal_width() - 2
    
    padding = (width - len(title) - 2) // 2
    return f"{Fore.CYAN}{'=' * padding} {title} {'=' * padding}{Style.RESET_ALL}"


def create_dialog_box(speaker: str, text: str, width: Optional[int] = None) -> str:
    """
    Create a dialog box for character speech.
    
    Args:
        speaker: Name of the speaker
        text: Dialog text
        width: Box width (auto-calculated if None)
        
    Returns:
        Formatted dialog box
    """
    if width is None:
        width = min(get_terminal_width() - 4, 60)
    
    # Word wrap the text
    words = text.split()
    lines = []
    current_line = []
    current_length = 0
    
    for word in words:
        if current_length + len(word) + 1 <= width - 4:
            current_line.append(word)
            current_length += len(word) + 1
        else:
            if current_line:
                lines.append(' '.join(current_line))
            current_line = [word]
            current_length = len(word)
    
    if current_line:
        lines.append(' '.join(current_line))
    
    # Build the box
    result = [
        f"┌{'─' * width}┐",
        f"│ {Fore.CYAN}{speaker}{Style.RESET_ALL}:{' ' * (width - len(speaker) - 3)}│"
    ]
    
    for line in lines:
        result.append(f"│ {line:<{width-2}} │")
    
    result.append(f"└{'─' * width}┘")
    
    return '\n'.join(result)

