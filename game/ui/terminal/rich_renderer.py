"""
Rich-based terminal renderer for Json2RPGDesu.

This module provides a beautiful, production-ready terminal UI
using the Rich library with kawaii styling, animations, and
interactive elements.
"""

import os
import sys
import time
from typing import List, Dict, Any, Optional, TYPE_CHECKING

from rich.console import Console, Group
from rich.panel import Panel
from rich.text import Text
from rich.table import Table
from rich.align import Align
from rich.padding import Padding
from rich.live import Live
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.prompt import Prompt, Confirm
from rich.box import ROUNDED, DOUBLE, HEAVY

from game.ui.base import UIInterface, InputResult
from game.ui.terminal.themes import (
    KAWAII_THEME, COLORS, EMOTICONS, BOX_CHARS,
    TITLE_ART, CREDITS_ART, GAME_OVER_ART, VICTORY_ART, COMBAT_START_ART,
    get_health_color, get_emoticon_for_state
)
from game.ui.terminal.rich_components import (
    KawaiiHealthBar, KawaiiProgressBar, KawaiiPlayerCard,
    KawaiiEnemyCard, KawaiiMenu, KawaiiChoices,
    KawaiiCombatLog, KawaiiCombatActions, KawaiiScenePanel,
    KawaiiPartyStatus, KawaiiMessage, KawaiiDivider,
    create_loading_spinner
)

if TYPE_CHECKING:
    from game.entities.player import Player
    from game.story.scene import Scene
    from game.core.config import ConfigManager


class RichRenderer(UIInterface):
    """
    Rich-based UI implementation with kawaii styling.
    
    Provides a beautiful, animated terminal interface for the game
    using Rich library components with custom kawaii theming.
    """
    
    def __init__(self, config_manager: Optional['ConfigManager'] = None):
        """
        Initialize the Rich renderer.
        
        Args:
            config_manager: Optional config manager for UI settings
        """
        # Fix Windows console encoding
        if sys.platform == 'win32':
            os.system('chcp 65001 > nul 2>&1')
            try:
                sys.stdout.reconfigure(encoding='utf-8', errors='replace')
            except (AttributeError, OSError):
                pass
        
        # Initialize Rich console with kawaii theme
        self._console = Console(
            theme=KAWAII_THEME,
            force_terminal=True,
            color_system="truecolor"
        )
        
        self._config = config_manager
        self._colors: Dict[str, str] = {}
        self._enable_animations = True
        
        if config_manager:
            self._enable_animations = config_manager.ui.enable_animations
    
    def set_colors(self, colors: Dict[str, str]) -> None:
        """
        Set custom color mappings from story config.
        
        Args:
            colors: Dictionary of color_name -> color_value
        """
        self._colors = colors
    
    def clear_screen(self) -> None:
        """Clear the terminal screen."""
        self._console.clear()
    
    def display_title_screen(self) -> None:
        """Display the game's title screen with animated ASCII art."""
        self.clear_screen()
        
        # Display title art
        self._console.print(TITLE_ART)
        
        # Add animated sparkles
        if self._enable_animations:
            sparkles = Text()
            sparkles.append("    ✧ ", style="yellow")
            sparkles.append("･ﾟ: *✧ ", style="cyan")
            sparkles.append("Welcome to your adventure", style="primary")
            sparkles.append(" ✧*:･ﾟ ", style="cyan")
            sparkles.append("✧    ", style="yellow")
            self._console.print(Align.center(sparkles))
        
        self._console.print()
    
    def display_main_menu(self, options: List[Dict[str, str]]) -> None:
        """
        Display the main menu with kawaii styling.
        
        Args:
            options: List of menu options with 'title' and 'description'
        """
        menu_panel = KawaiiMenu.create("Main Menu", options)
        self._console.print()
        self._console.print(Align.center(menu_panel))
        self._console.print()
    
    def display_scene(self, scene: 'Scene', players: List['Player']) -> None:
        """
        Display a story scene with description and player status.
        
        Args:
            scene: The scene to display
            players: List of players for status display
        """
        self.clear_screen()
        
        # Get scene details
        title = scene.title if hasattr(scene, 'title') else "Current Scene"
        description = ""
        color = None
        
        if hasattr(scene, 'description') and scene.description:
            description = scene.description.text if hasattr(scene.description, 'text') else str(scene.description)
            color = scene.description.color if hasattr(scene.description, 'color') else None
        
        # Display scene panel with typing effect
        scene_panel = KawaiiScenePanel.create(title, description, color)
        self._console.print(scene_panel)
        self._console.print()
        
        # Display party status if there are players
        if players:
            party_panel = KawaiiPartyStatus.create(players, compact=True)
            self._console.print(party_panel)
            self._console.print()
    
    def display_choices(self, choices: List[str]) -> None:
        """
        Display available choices in a styled panel.
        
        Args:
            choices: List of choice texts
        """
        choices_panel = KawaiiChoices.create(choices)
        self._console.print(choices_panel)
        self._console.print()
    
    def display_player_status(self, player: 'Player') -> None:
        """
        Display a single player's status.
        
        Args:
            player: Player to display status for
        """
        card = KawaiiPlayerCard.create(player, compact=False)
        self._console.print(card)
    
    def display_all_players_status(self, players: List['Player']) -> None:
        """
        Display status for all players in a party panel.
        
        Args:
            players: List of players
        """
        party_panel = KawaiiPartyStatus.create(players, compact=True)
        self._console.print(party_panel)
    
    def display_combat_state(self, enemy_name: str, enemy_health: int,
                            enemy_max_health: int, players: List['Player'],
                            combat_log: List[str]) -> None:
        """
        Display the current combat state with all information.
        
        Args:
            enemy_name: Name of the enemy
            enemy_health: Current enemy health
            enemy_max_health: Maximum enemy health
            players: List of players
            combat_log: List of combat messages
        """
        self.clear_screen()
        
        # Combat header
        header = Text()
        header.append("⚔ ", style="attack")
        header.append("COMBAT", style="bold white")
        header.append(" ⚔", style="attack")
        header_panel = Panel(
            Align.center(header),
            border_style="bold red",
            box=DOUBLE,
            padding=(0, 2)
        )
        self._console.print(header_panel)
        self._console.print()
        
        # Enemy status
        enemy_panel = KawaiiEnemyCard.create(
            enemy_name, enemy_health, enemy_max_health
        )
        self._console.print(Align.center(enemy_panel))
        self._console.print()
        
        # Party status
        party_panel = KawaiiPartyStatus.create(players, compact=True)
        self._console.print(party_panel)
        self._console.print()
        
        # Combat log
        if combat_log:
            log_panel = KawaiiCombatLog.create(combat_log)
            self._console.print(log_panel)
            self._console.print()
    
    def display_combat_log(self, messages: List[str], max_lines: int = 5) -> None:
        """
        Display the combat log.
        
        Args:
            messages: List of combat messages
            max_lines: Maximum number of lines to show
        """
        log_panel = KawaiiCombatLog.create(messages, max_lines)
        self._console.print(log_panel)
    
    def display_progress_bar(self, progress: float) -> None:
        """
        Display a kawaii progress bar.
        
        Args:
            progress: Progress percentage (0.0 to 100.0)
        """
        progress_text = KawaiiProgressBar.create(progress)
        self._console.print(Align.center(progress_text))
    
    def display_message(self, message: str, message_type: str = "info") -> None:
        """
        Display a styled message to the user.
        
        Args:
            message: The message text
            message_type: Type of message ('info', 'success', 'error', 'warning')
        """
        styled_message = KawaiiMessage.create(message, message_type)
        self._console.print(styled_message)
    
    def display_credits(self) -> None:
        """Display the game credits with kawaii styling."""
        self.clear_screen()
        self._console.print(CREDITS_ART)
    
    def get_text_input(self, prompt: str) -> InputResult:
        """
        Get text input from the user with styled prompt.
        
        Args:
            prompt: The prompt to display
            
        Returns:
            InputResult with the entered text
        """
        try:
            prompt_text = Text()
            prompt_text.append(f"{EMOTICONS.thinking} ", style="primary")
            prompt_text.append(prompt, style="accent")
            prompt_text.append(" ", style="default")
            
            value = Prompt.ask(prompt_text, console=self._console)
            return InputResult(value=value.strip())
        except (EOFError, KeyboardInterrupt):
            return InputResult(value="", cancelled=True)
    
    def get_choice_input(self, prompt: str, num_choices: int) -> InputResult:
        """
        Get a numbered choice from the user.
        
        Args:
            prompt: The prompt to display
            num_choices: Number of valid choices
            
        Returns:
            InputResult with the choice index (0-based)
        """
        while True:
            try:
                prompt_text = Text()
                prompt_text.append(f"{EMOTICONS.thinking} ", style="primary")
                prompt_text.append(prompt, style="accent")
                
                value = Prompt.ask(prompt_text, console=self._console)
                
                # Handle empty input gracefully
                if not value or not value.strip():
                    self._console.print(
                        f"[warning]{EMOTICONS.confused} Please enter a choice![/]"
                    )
                    continue
                
                try:
                    choice_num = int(value.strip())
                    if 1 <= choice_num <= num_choices:
                        return InputResult(value=value, index=choice_num - 1)
                    
                    self._console.print(
                        f"[error]{EMOTICONS.error} Please enter a number between 1 and {num_choices}![/]"
                    )
                except ValueError:
                    self._console.print(
                        f"[error]{EMOTICONS.error} Please enter a valid number![/]"
                    )
            except (EOFError, KeyboardInterrupt):
                return InputResult(value="", cancelled=True)
    
    def get_yes_no_input(self, prompt: str) -> bool:
        """
        Get a yes/no response from the user.
        
        Args:
            prompt: The prompt to display
            
        Returns:
            True for yes, False for no
        """
        try:
            prompt_text = f"[primary]{EMOTICONS.curious}[/] [accent]{prompt}[/]"
            return Confirm.ask(prompt_text, console=self._console)
        except (EOFError, KeyboardInterrupt):
            return False
    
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
        # Display action menu
        action_panel = KawaiiCombatActions.create(player_name)
        self._console.print(action_panel)
        
        # Hotkey mappings
        hotkeys = {'a': 0, 'd': 1, 'h': 2, 's': 3}
        action_names = ['attack', 'defend', 'heal', 'special']
        
        while True:
            try:
                prompt_text = Text()
                prompt_text.append(f"{EMOTICONS.battle} ", style="attack")
                prompt_text.append(f"{player_name}, choose your action", style="player_name")
                prompt_text.append(" (A/D/H/S or 1-4)", style="dim")
                
                choice = Prompt.ask(prompt_text, console=self._console)
                choice = choice.lower().strip()
                
                # Check hotkeys
                if choice in hotkeys and hotkeys[choice] < len(actions):
                    return InputResult(value=action_names[hotkeys[choice]], index=hotkeys[choice])
                
                # Check number
                try:
                    num = int(choice)
                    if 1 <= num <= len(actions):
                        return InputResult(value=action_names[num-1], index=num - 1)
                except ValueError:
                    pass
                
                # Check full action names
                for i, action_name in enumerate(action_names):
                    if choice == action_name:
                        return InputResult(value=action_name, index=i)
                
                self._console.print(
                    f"[error]{EMOTICONS.confused} Invalid choice! Use A/D/H/S or enter 1-4[/]"
                )
                
            except (EOFError, KeyboardInterrupt):
                return InputResult(value="", cancelled=True)
    
    def animate_attack(self, attacker: str, defender: str, damage: int) -> None:
        """
        Animate an attack sequence with kawaii effects.
        
        Args:
            attacker: Name of the attacker
            defender: Name of the defender
            damage: Damage dealt (0 for miss)
        """
        if not self._enable_animations:
            if damage > 0:
                self._console.print(f"[damage]{EMOTICONS.attack} {attacker} hits {defender} for {damage} damage![/]")
            else:
                self._console.print(f"[info]{EMOTICONS.confused} {attacker} missed![/]")
            return
        
        # Animation frames
        frames = [
            f"[player_name]{attacker}[/] [attack](ﾉ*ΦωΦ)ﾉ✧[/] [enemy_name]{defender}[/]",
            f"[player_name]{attacker}[/] [attack] ~(>_<~) [/] [enemy_name]{defender}[/]",
            f"[player_name]{attacker}[/] [attack]  ≧◉ᴥ◉≦  [/] [enemy_name]{defender}[/]",
        ]
        
        for frame in frames:
            self.clear_screen()
            attack_text = Text.from_markup(frame)
            self._console.print(Align.center(attack_text))
            time.sleep(0.15)
        
        # Result
        if damage > 0:
            result = Panel(
                f"[damage]{EMOTICONS.attack} Nyah! -{damage} HP![/]",
                border_style="red",
                box=ROUNDED
            )
        else:
            result = Panel(
                f"[info]{EMOTICONS.sad} UwU... Miss![/]",
                border_style="cyan",
                box=ROUNDED
            )
        
        self._console.print(Align.center(result))
        time.sleep(0.5)
    
    def loading_animation(self, text: str, duration: float) -> None:
        """
        Display a kawaii loading animation.
        
        Args:
            text: Text to display during loading
            duration: Duration in seconds
        """
        if not self._enable_animations:
            self._console.print(f"[primary]{EMOTICONS.waiting} {text}...[/]")
            return
        
        # Kawaii loading characters
        kawaii_spinners = ["(o˘◡˘o)", "(✿◠‿◠)", "(｡･ω･｡)", "(uwu)", "(^•ω•^)", "(⌒‿⌒)"]
        
        delay = 0.2
        steps = int(duration / delay)
        
        with Live(console=self._console, refresh_per_second=5, transient=True) as live:
            for i in range(steps):
                spinner = kawaii_spinners[i % len(kawaii_spinners)]
                loading_text = Text()
                loading_text.append(f"{spinner} ", style="primary")
                loading_text.append(f"{text}...", style="accent")
                live.update(Align.center(loading_text))
                time.sleep(delay)
    
    def wait_for_continue(self, prompt: str = "Press Enter to continue...") -> None:
        """
        Wait for user to acknowledge with styled prompt.
        
        Args:
            prompt: The prompt to display
        """
        try:
            prompt_text = Text()
            prompt_text.append(f"\n{EMOTICONS.waiting} ", style="primary")
            prompt_text.append(prompt, style="dim")
            self._console.print(prompt_text)
            input()
        except (EOFError, KeyboardInterrupt):
            pass
    
    def pause(self, duration: float) -> None:
        """
        Pause for a specified duration.
        
        Args:
            duration: Duration in seconds
        """
        time.sleep(duration)
    
    # --- Additional Rich-specific methods ---
    
    def display_victory(self) -> None:
        """Display a victory screen with animation."""
        self.clear_screen()
        self._console.print(VICTORY_ART)
        
        if self._enable_animations:
            # Sparkle animation
            for i in range(3):
                sparkles = "✧ " * (i + 3)
                self._console.print(
                    Align.center(Text(sparkles, style="yellow")),
                    end="\r"
                )
                time.sleep(0.3)
        self._console.print()
    
    def display_game_over(self) -> None:
        """Display a game over screen."""
        self.clear_screen()
        self._console.print(GAME_OVER_ART)
    
    def display_divider(self, style: str = "sparkle") -> None:
        """
        Display a kawaii divider line.
        
        Args:
            style: "sparkle", "flower", or "simple"
        """
        divider = KawaiiDivider.create(style)
        self._console.print(Align.center(divider))
    
    def typing_effect(self, text: str, delay: float = 0.03) -> None:
        """
        Display text with a typing effect.
        
        Args:
            text: Text to display
            delay: Delay between characters
        """
        if not self._enable_animations:
            self._console.print(text)
            return
        
        for char in text:
            self._console.print(char, end="")
            time.sleep(delay)
        self._console.print()
    
    def display_combat_start(self, enemy_name: str) -> None:
        """
        Display combat start animation.
        
        Args:
            enemy_name: Name of the enemy
        """
        if self._enable_animations:
            self.clear_screen()
            self._console.print(COMBAT_START_ART)
            
            encounter_text = Text()
            encounter_text.append(f"\n{EMOTICONS.battle} ", style="attack")
            encounter_text.append(f"A wild ", style="white")
            encounter_text.append(f"{enemy_name}", style="enemy_name")
            encounter_text.append(f" appears!", style="white")
            encounter_text.append(f" {EMOTICONS.battle}", style="attack")
            
            self._console.print(Align.center(encounter_text))
            time.sleep(1.5)
    
    def flash_damage(self, text: str) -> None:
        """
        Display a damage flash effect.
        
        Args:
            text: Damage text to display
        """
        if not self._enable_animations:
            self._console.print(f"[damage]{text}[/]")
            return
        
        colors = ["red", "white", "red"]
        for color in colors:
            self._console.print(f"[{color}]{text}[/]", end="\r")
            time.sleep(0.1)
        self._console.print(f"[damage]{text}[/]")
    
    def flash_heal(self, text: str) -> None:
        """
        Display a healing effect animation.
        
        Args:
            text: Heal text to display
        """
        if not self._enable_animations:
            self._console.print(f"[heal]{text}[/]")
            return
        
        sparkles = ["✨", "✧", "⭐", "✧", "✨"]
        for sparkle in sparkles:
            self._console.print(f"[heal]{sparkle} {text} {sparkle}[/]", end="\r")
            time.sleep(0.1)
        self._console.print(f"[heal]✨ {text} ✨[/]")

