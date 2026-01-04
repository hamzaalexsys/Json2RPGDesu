"""
Terminal renderer implementation.

This module provides the concrete terminal-based implementation
of the UIInterface abstract class.
"""

import os
import sys
import shutil
from typing import List, Dict, Any, Optional, TYPE_CHECKING

# Fix Windows console encoding
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except (AttributeError, OSError):
        pass

from game.ui.base import UIInterface, InputResult
from game.ui.terminal.components import (
    create_health_bar, create_status_box, create_progress_bar,
    create_menu_box, create_combat_header, create_section_header,
    get_terminal_width
)
from game.ui.terminal.animations import (
    animate_attack as _animate_attack,
    loading_animation as _loading_animation,
    clear_screen as _clear_screen,
    typing_effect
)
from game.core.config import ConfigManager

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
    from game.story.scene import Scene


class TerminalRenderer(UIInterface):
    """
    Terminal-based UI implementation.
    
    Provides a colorful, kawaii-styled terminal interface for the game
    using ASCII art, colored text, and animations.
    """
    
    def __init__(self, config_manager: Optional[ConfigManager] = None):
        """
        Initialize the terminal renderer.
        
        Args:
            config_manager: Optional config manager for UI settings
        """
        self._config = config_manager or ConfigManager()
        self._terminal_width = get_terminal_width()
        self._colors: Dict[str, str] = {}
    
    def set_colors(self, colors: Dict[str, str]) -> None:
        """
        Set custom color mappings.
        
        Args:
            colors: Dictionary of color_name -> color_value
        """
        self._colors = colors
    
    def _get_color(self, color_name: str) -> str:
        """Get a colorama color code from a color name."""
        if not HAS_COLORAMA:
            return ''
        
        color_mapping = {
            'black': Fore.BLACK,
            'red': Fore.RED,
            'green': Fore.GREEN,
            'yellow': Fore.YELLOW,
            'blue': Fore.BLUE,
            'magenta': Fore.MAGENTA,
            'cyan': Fore.CYAN,
            'white': Fore.WHITE,
            'reset': Fore.RESET
        }
        return color_mapping.get(color_name.lower(), Fore.RESET)
    
    def clear_screen(self) -> None:
        """Clear the terminal screen."""
        _clear_screen()
    
    def display_title_screen(self) -> None:
        """Display the game's title screen with decorative ASCII art."""
        self.clear_screen()
        title_art = f"""
{Fore.MAGENTA}╔══════════════════════════════════════════════════════════╗
║                                                          ║
║         (ﾉ◕ヮ◕)ﾉ*:･ﾟ✧  {Fore.CYAN}Json2RPGDesu{Fore.MAGENTA}   ✧ﾟ･: *ヽ(◕ヮ◕ヽ)    ║
║                                                          ║
║     {Fore.YELLOW}A Kawaii Interactive Anime-Inspired Adventure!{Fore.MAGENTA}    ║
║                                                          ║
╚══════════════════════════════════════════════════════════╝
{Style.RESET_ALL}"""
        print(title_art)
    
    def display_main_menu(self, options: List[Dict[str, str]]) -> None:
        """Display the main menu."""
        print(f"\n{Fore.CYAN}(⁀ᗢ⁀) {Style.RESET_ALL}Main Menu{Fore.CYAN} (⁀ᗢ⁀){Style.RESET_ALL}\n")
        
        for i, option in enumerate(options, 1):
            title = option.get('title', f'Option {i}')
            desc = option.get('description', '')
            print(f"\n{Fore.YELLOW}{i}.{Style.RESET_ALL} {Fore.MAGENTA}{title}{Style.RESET_ALL}")
            if desc:
                print(f"   {Fore.CYAN}{desc}{Style.RESET_ALL}")
    
    def display_scene(self, scene: 'Scene', players: List['Player']) -> None:
        """Display a story scene."""
        self.clear_screen()
        
        # Display title
        print(f"\n{Fore.CYAN}{'=' * 15} {scene.title} {'=' * 15}{Style.RESET_ALL}\n")
        
        # Display description
        if scene.description:
            color_code = self._get_color(scene.description.color) if scene.description.color else ''
            text = scene.description.text
            
            # Word wrap
            paragraphs = text.split('\n')
            for paragraph in paragraphs:
                if paragraph.strip() == '':
                    print('')
                    continue
                
                words = paragraph.split()
                lines = []
                current_line = []
                current_length = 0
                
                for word in words:
                    word_length = len(word)
                    if current_length + word_length + 1 <= self._terminal_width:
                        current_line.append(word)
                        current_length += word_length + 1
                    else:
                        lines.append(' '.join(current_line))
                        current_line = [word]
                        current_length = word_length
                
                if current_line:
                    lines.append(' '.join(current_line))
                
                for line in lines:
                    print(f"{color_code}{line}{Style.RESET_ALL}")
        
        # Display player status
        if players:
            self.display_all_players_status(players)
    
    def display_choices(self, choices: List[str]) -> None:
        """Display available choices."""
        print(f"\n{Fore.GREEN}Available Choices:{Style.RESET_ALL}")
        for i, choice in enumerate(choices, 1):
            print(f"{Fore.YELLOW}{i}.{Style.RESET_ALL} {choice}")
    
    def display_player_status(self, player: 'Player') -> None:
        """Display a player's status."""
        print(create_status_box(player))
    
    def display_all_players_status(self, players: List['Player']) -> None:
        """Display status for all players."""
        print(f"\n{Fore.MAGENTA}(✿ ♥‿♥) === Party Status === (♥‿♥ ✿){Style.RESET_ALL}")
        for player in players:
            print(create_status_box(player))
    
    def display_combat_state(self, enemy_name: str, enemy_health: int,
                            enemy_max_health: int, players: List['Player'],
                            combat_log: List[str]) -> None:
        """Display the current combat state."""
        self.clear_screen()
        
        print(f"\n{Fore.RED}(ง •̀ω•́)ง⚔ Combat! (ง •̀ω•́)ง{Style.RESET_ALL}")
        
        # Enemy status
        print(create_combat_header(enemy_name, enemy_health, enemy_max_health))
        
        # Party status
        self.display_all_players_status(players)
        
        # Combat log
        if combat_log:
            self.display_combat_log(combat_log)
    
    def display_combat_log(self, messages: List[str], max_lines: int = 5) -> None:
        """Display the combat log."""
        print(f"\n{Fore.MAGENTA}✿~ Combat Log ~✿{Style.RESET_ALL}")
        for msg in messages[-max_lines:]:
            print(msg)
        print(f"{Fore.MAGENTA}{'~' * 20}{Style.RESET_ALL}\n")
    
    def display_progress_bar(self, progress: float) -> None:
        """Display a progress bar."""
        print(f"\n{create_progress_bar(progress)}")
    
    def display_message(self, message: str, message_type: str = "info") -> None:
        """Display a message to the user."""
        color = {
            'info': Fore.CYAN,
            'success': Fore.GREEN,
            'error': Fore.RED,
            'warning': Fore.YELLOW
        }.get(message_type, Fore.WHITE)
        
        emoticon = {
            'info': '(◕‿◕)',
            'success': '(★^O^★)',
            'error': '(>_<)',
            'warning': '(｡•́︿•̀｡)'
        }.get(message_type, '')
        
        print(f"{color}{emoticon} {message}{Style.RESET_ALL}")
    
    def display_credits(self) -> None:
        """Display game credits."""
        self.clear_screen()
        credits = f"""
{Fore.MAGENTA}╔══════════════════════════════════╗
║          {Fore.YELLOW}(✿◠‿◠) CREDITS (◠‿◠✿){Fore.MAGENTA}       ║
╠══════════════════════════════════╣
║                                  ║
║  {Fore.WHITE}Game Design & Development{Fore.MAGENTA}      ║
║    {Fore.YELLOW}Your Name Here{Fore.MAGENTA}                ║
║                                  ║
║  {Fore.WHITE}Story & Writing{Fore.MAGENTA}                ║
║    {Fore.YELLOW}Your Name Here{Fore.MAGENTA}                ║
║                                  ║
║  {Fore.WHITE}Special Thanks{Fore.MAGENTA}                 ║
║   {Fore.YELLOW}The Python Community{Fore.MAGENTA}          ║
║                                  ║
╚══════════════════════════════════╝{Style.RESET_ALL}

{Fore.CYAN}(｡◕‿◕｡) Arigatou Gozaimasu for playing!{Style.RESET_ALL}
"""
        print(credits)
    
    def get_text_input(self, prompt: str) -> InputResult:
        """Get text input from the user."""
        try:
            value = input(f"{Fore.YELLOW}{prompt}{Style.RESET_ALL} ").strip()
            return InputResult(value=value)
        except (EOFError, KeyboardInterrupt):
            return InputResult(value="", cancelled=True)
    
    def get_choice_input(self, prompt: str, num_choices: int) -> InputResult:
        """Get a numbered choice from the user."""
        while True:
            try:
                value = input(f"{Fore.YELLOW}{prompt}{Style.RESET_ALL} ").strip()
                choice_num = int(value)
                if 1 <= choice_num <= num_choices:
                    return InputResult(value=value, index=choice_num - 1)
                print(f"{Fore.RED}(>_<) Please enter a number between 1 and {num_choices}!{Style.RESET_ALL}")
            except ValueError:
                print(f"{Fore.RED}(>_<) Please enter a valid number!{Style.RESET_ALL}")
            except (EOFError, KeyboardInterrupt):
                return InputResult(value="", cancelled=True)
    
    def get_yes_no_input(self, prompt: str) -> bool:
        """Get a yes/no response from the user."""
        while True:
            try:
                value = input(f"{Fore.YELLOW}{prompt} (yes/no): {Style.RESET_ALL}").strip().lower()
                if value in ['yes', 'y']:
                    return True
                if value in ['no', 'n']:
                    return False
                print(f"{Fore.RED}(；￣Д￣) Please enter 'yes' or 'no'.{Style.RESET_ALL}")
            except (EOFError, KeyboardInterrupt):
                return False
    
    def get_combat_action(self, player_name: str,
                         actions: List[Dict[str, str]]) -> InputResult:
        """Get a combat action from the player."""
        print(f"\n{Fore.CYAN}Choose your action, {player_name}:{Style.RESET_ALL}")
        
        for action in actions:
            name = action.get('name', 'Unknown')
            desc = action.get('description', '')
            print(f"{Fore.YELLOW}{name}{Style.RESET_ALL} - {desc}")
        
        hotkeys = {'a': 0, 'd': 1, 'h': 2, 's': 3}
        
        while True:
            try:
                choice = input(f"\n{player_name}, what will you do? (Enter letter or number): ").lower().strip()
                
                # Check hotkeys
                if choice in hotkeys and hotkeys[choice] < len(actions):
                    return InputResult(value=choice, index=hotkeys[choice])
                
                # Check number
                try:
                    num = int(choice)
                    if 1 <= num <= len(actions):
                        return InputResult(value=choice, index=num - 1)
                except ValueError:
                    pass
                
                # Check action names
                for i, action in enumerate(actions):
                    if choice == action.get('name', '').lower():
                        return InputResult(value=choice, index=i)
                
                print(f"{Fore.RED}(｡•́︿•̀｡) Invalid choice! Use hotkeys (A/D/H/S) or enter a number.{Style.RESET_ALL}")
                
            except (EOFError, KeyboardInterrupt):
                return InputResult(value="", cancelled=True)
    
    def animate_attack(self, attacker: str, defender: str, damage: int) -> None:
        """Animate an attack sequence."""
        enable = self._config.ui.enable_animations
        _animate_attack(attacker, defender, damage, enable)
    
    def loading_animation(self, text: str, duration: float) -> None:
        """Display a loading animation."""
        enable = self._config.ui.enable_animations
        _loading_animation(text, duration, enable)
    
    def wait_for_continue(self, prompt: str = "Press Enter to continue...") -> None:
        """Wait for user to acknowledge."""
        try:
            input(f"\n{Fore.CYAN}{prompt}{Style.RESET_ALL}")
        except (EOFError, KeyboardInterrupt):
            pass
    
    def pause(self, duration: float) -> None:
        """Pause for a specified duration."""
        import time
        time.sleep(duration)

