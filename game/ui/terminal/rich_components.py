"""
Rich UI components for the kawaii terminal interface.

This module provides reusable Rich-based UI components:
- Health bars with animated hearts
- Status panels for players and enemies
- Progress bars with sparkle effects
- Menu boxes with kawaii styling
- Combat displays with dynamic updates
- Dialog boxes for story content
"""

from typing import List, Optional, Dict, Any, TYPE_CHECKING
from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.progress import Progress, BarColumn, TextColumn, SpinnerColumn
from rich.columns import Columns
from rich.align import Align
from rich.box import ROUNDED, DOUBLE, HEAVY, SQUARE
from rich.style import Style
from rich.padding import Padding

from game.ui.terminal.themes import (
    COLORS, EMOTICONS, BOX_CHARS, KAWAII_THEME,
    get_health_color, get_emoticon_for_state
)

if TYPE_CHECKING:
    from game.entities.player import Player


class KawaiiHealthBar:
    """
    A beautiful health bar with kawaii heart styling.
    
    Creates visual health bars using filled (♥) and empty (♡) hearts.
    """
    
    HEART_FULL = "♥"
    HEART_EMPTY = "♡"
    
    @staticmethod
    def create(current: int, maximum: int, width: int = 20,
               show_numbers: bool = True) -> Text:
        """
        Create a kawaii health bar.
        
        Args:
            current: Current health value
            maximum: Maximum health value
            width: Number of hearts to display
            show_numbers: Whether to show HP numbers
            
        Returns:
            Rich Text object with styled health bar
        """
        if maximum <= 0:
            maximum = 1
        
        ratio = min(1.0, max(0.0, current / maximum))
        filled = int(ratio * width)
        empty = width - filled
        
        # Determine color based on health ratio
        color_style = get_health_color(current, maximum)
        
        health_bar = Text()
        health_bar.append("[", style="dim white")
        health_bar.append(KawaiiHealthBar.HEART_FULL * filled, style=color_style)
        health_bar.append(KawaiiHealthBar.HEART_EMPTY * empty, style="health_empty")
        health_bar.append("]", style="dim white")
        
        if show_numbers:
            health_bar.append(f" {current}/{maximum} HP", style=color_style)
        
        return health_bar


class KawaiiProgressBar:
    """
    A kawaii progress bar with flower/sparkle styling.
    """
    
    FLOWER = "✿"
    DOT = "·"
    SPARKLE = "✧"
    
    @staticmethod
    def create(progress: float, width: int = 30,
               show_percentage: bool = True,
               style: str = "flower") -> Text:
        """
        Create a kawaii progress bar.
        
        Args:
            progress: Progress percentage (0-100)
            width: Width of the bar
            show_percentage: Whether to show percentage
            style: "flower" or "sparkle"
            
        Returns:
            Rich Text object with styled progress bar
        """
        progress = min(100.0, max(0.0, progress))
        filled = int((progress / 100) * width)
        empty = width - filled
        
        fill_char = KawaiiProgressBar.FLOWER if style == "flower" else KawaiiProgressBar.SPARKLE
        
        bar = Text()
        bar.append("Progress: ", style="primary")
        bar.append("[", style="dim white")
        bar.append(fill_char * filled, style="progress_complete")
        bar.append(KawaiiProgressBar.DOT * empty, style="progress_remaining")
        bar.append("]", style="dim white")
        
        if show_percentage:
            bar.append(f" {progress:.1f}%", style="accent")
        
        return bar


class KawaiiPlayerCard:
    """
    A beautiful player status card with all stats.
    """
    
    @staticmethod
    def create(player: 'Player', compact: bool = False) -> Panel:
        """
        Create a player status card.
        
        Args:
            player: Player object to display
            compact: Whether to use compact layout
            
        Returns:
            Rich Panel with player status
        """
        # Create health bar
        health_bar = KawaiiHealthBar.create(
            player.health, player.max_health,
            width=15 if compact else 20
        )
        
        # Build content
        content = Table.grid(padding=(0, 1))
        content.add_column(justify="left")
        
        if compact:
            # Compact mode - single row
            stats = Text()
            stats.append(health_bar)
            stats.append(" | ", style="dim")
            stats.append(f"ATK:", style="attack")
            stats.append(f"{player.attack} ", style="bold white")
            stats.append(f"DEF:", style="defend")
            stats.append(f"{player.defense}", style="bold white")
            content.add_row(stats)
        else:
            # Full mode - multiple rows
            content.add_row(health_bar)
            
            stats = Text()
            stats.append("⚔ Attack: ", style="attack")
            stats.append(f"{player.attack}", style="bold white")
            stats.append("  |  ", style="dim")
            stats.append("🛡 Defense: ", style="defend")
            stats.append(f"{player.defense}", style="bold white")
            content.add_row(stats)
            
            # Status effects
            if player.status_effects:
                effects = Text()
                effects.append("✨ Status: ", style="special")
                effects.append(", ".join(player.status_effects), style="buff")
                content.add_row(effects)
            else:
                content.add_row(Text("✨ Status: None", style="dim"))
        
        # Determine border color based on health
        if player.health <= 0:
            border_style = "bold red"
            title_style = "error"
        elif player.health < player.max_health * 0.25:
            border_style = "bold dark_orange"
            title_style = "warning"
        else:
            border_style = "bold deep_pink3"
            title_style = "player_name"
        
        return Panel(
            content,
            title=f"[{title_style}]{player.name}[/]",
            title_align="left",
            border_style=border_style,
            box=ROUNDED,
            padding=(0, 1)
        )


class KawaiiEnemyCard:
    """
    A enemy status display card.
    """
    
    @staticmethod
    def create(name: str, health: int, max_health: int,
               attack: int = 0, defense: int = 0) -> Panel:
        """
        Create an enemy status card.
        
        Args:
            name: Enemy name
            health: Current health
            max_health: Maximum health
            attack: Attack power
            defense: Defense power
            
        Returns:
            Rich Panel with enemy status
        """
        health_bar = KawaiiHealthBar.create(health, max_health, width=25)
        
        content = Table.grid(padding=(0, 1))
        content.add_column(justify="center")
        content.add_row(health_bar)
        
        if attack or defense:
            stats = Text()
            stats.append(f"⚔ ATK: {attack}", style="attack")
            stats.append("  |  ", style="dim")
            stats.append(f"🛡 DEF: {defense}", style="defend")
            content.add_row(Align.center(stats))
        
        return Panel(
            Align.center(content),
            title=f"[enemy_name]👾 {name} 👾[/]",
            title_align="center",
            border_style="bold red",
            box=DOUBLE,
            padding=(0, 2)
        )


class KawaiiMenu:
    """
    A kawaii styled menu component.
    """
    
    @staticmethod
    def create(title: str, options: List[Dict[str, str]],
               show_descriptions: bool = True) -> Panel:
        """
        Create a kawaii styled menu.
        
        Args:
            title: Menu title
            options: List of option dicts with 'title' and optional 'description'
            show_descriptions: Whether to show descriptions
            
        Returns:
            Rich Panel with menu
        """
        content = Table.grid(padding=(0, 2))
        content.add_column(justify="right", style="choice_number", width=4)
        content.add_column(justify="left", style="choice_text")
        
        for i, option in enumerate(options, 1):
            opt_title = option.get('title', f'Option {i}')
            opt_desc = option.get('description', '')
            
            if show_descriptions and opt_desc:
                row_text = Text()
                row_text.append(f"✿ {opt_title}\n", style="menu_highlight")
                row_text.append(f"   {opt_desc}", style="dim")
                content.add_row(f"{i}.", row_text)
            else:
                content.add_row(f"{i}.", Text(f"✿ {opt_title}", style="menu_highlight"))
        
        return Panel(
            content,
            title=f"[primary]{EMOTICONS.curious} {title} {EMOTICONS.curious}[/]",
            title_align="center",
            border_style="primary",
            box=ROUNDED,
            padding=(1, 2)
        )


class KawaiiChoices:
    """
    A styled choices display for story scenes.
    """
    
    @staticmethod
    def create(choices: List[str], title: str = "Available Choices") -> Panel:
        """
        Create a choices display.
        
        Args:
            choices: List of choice text strings
            title: Title for the choices section
            
        Returns:
            Rich Panel with choices
        """
        content = Table.grid(padding=(0, 1))
        content.add_column(justify="right", width=4)
        content.add_column(justify="left")
        
        for i, choice in enumerate(choices, 1):
            num_text = Text(f"[{i}]", style="choice_number")
            choice_text = Text(f" ➤ {choice}", style="choice_text")
            content.add_row(num_text, choice_text)
        
        return Panel(
            content,
            title=f"[success]{title}[/]",
            title_align="left",
            border_style="success",
            box=ROUNDED,
            padding=(0, 1)
        )


class KawaiiCombatLog:
    """
    A styled combat log display.
    """
    
    @staticmethod
    def create(messages: List[str], max_lines: int = 5) -> Panel:
        """
        Create a combat log display.
        
        Args:
            messages: List of combat log messages
            max_lines: Maximum lines to show
            
        Returns:
            Rich Panel with combat log
        """
        content = Text()
        
        recent_messages = messages[-max_lines:] if len(messages) > max_lines else messages
        
        for i, msg in enumerate(recent_messages):
            if i > 0:
                content.append("\n")
            content.append("➤ ", style="dim")
            content.append(msg)
        
        if not messages:
            content.append("Waiting for action...", style="dim")
        
        return Panel(
            content,
            title=f"[primary]✿~ Combat Log ~✿[/]",
            title_align="center",
            border_style="primary",
            box=ROUNDED,
            padding=(0, 1)
        )


class KawaiiCombatActions:
    """
    A styled combat actions menu.
    """
    
    @staticmethod
    def create(player_name: str) -> Panel:
        """
        Create a combat actions display.
        
        Args:
            player_name: Name of the current player
            
        Returns:
            Rich Panel with action options
        """
        actions_table = Table.grid(padding=(0, 2), expand=True)
        actions_table.add_column(justify="center")
        actions_table.add_column(justify="center")
        actions_table.add_column(justify="center")
        actions_table.add_column(justify="center")
        
        actions_table.add_row(
            Text("[A]ttack", style="attack"),
            Text("[D]efend", style="defend"),
            Text("[H]eal", style="heal"),
            Text("[S]pecial", style="special"),
        )
        
        actions_table.add_row(
            Text("⚔ Strike!", style="dim"),
            Text("🛡 Guard", style="dim"),
            Text("💊 Restore", style="dim"),
            Text("✨ Power!", style="dim"),
        )
        
        return Panel(
            Align.center(actions_table),
            title=f"[player_name]{player_name}'s Turn[/]",
            title_align="center",
            border_style="player_name",
            box=ROUNDED,
            padding=(0, 1)
        )


class KawaiiScenePanel:
    """
    A styled panel for scene descriptions.
    """
    
    @staticmethod
    def create(title: str, description: str,
               color: Optional[str] = None) -> Panel:
        """
        Create a scene description panel.
        
        Args:
            title: Scene title
            description: Scene description text
            color: Optional color override
            
        Returns:
            Rich Panel with scene content
        """
        # Process description text
        desc_text = Text(description, style=color or "scene_description")
        
        return Panel(
            desc_text,
            title=f"[scene_title]❀ {title} ❀[/]",
            title_align="center",
            border_style="bold deep_pink3",
            box=HEAVY,
            padding=(1, 2)
        )


class KawaiiPartyStatus:
    """
    A display for the entire party's status.
    """
    
    @staticmethod
    def create(players: List['Player'], compact: bool = True) -> Panel:
        """
        Create a party status display.
        
        Args:
            players: List of Player objects
            compact: Whether to use compact cards
            
        Returns:
            Rich Panel with party status
        """
        if not players:
            return Panel(
                Text("No party members!", style="warning"),
                title="[primary]Party Status[/]",
                border_style="primary",
                box=ROUNDED
            )
        
        # Create player cards
        cards = [
            KawaiiPlayerCard.create(player, compact=compact)
            for player in players
        ]
        
        # Arrange in columns (2 per row for 4 players)
        if len(cards) <= 2:
            content = Columns(cards, equal=True, expand=True)
        else:
            # Stack in pairs
            rows = []
            for i in range(0, len(cards), 2):
                row_cards = cards[i:i+2]
                rows.append(Columns(row_cards, equal=True, expand=True))
            content = Group(*rows)
        
        return Panel(
            content,
            title=f"[primary]{EMOTICONS.love} Party Status {EMOTICONS.love}[/]",
            title_align="center",
            border_style="primary",
            box=ROUNDED,
            padding=(0, 1)
        )


class KawaiiMessage:
    """
    Styled message display with emoticons.
    """
    
    @staticmethod
    def create(message: str, message_type: str = "info") -> Text:
        """
        Create a styled message.
        
        Args:
            message: Message text
            message_type: Type (info, success, error, warning)
            
        Returns:
            Rich Text with styled message
        """
        emoticon_map = {
            "info": EMOTICONS.curious,
            "success": EMOTICONS.excited,
            "error": EMOTICONS.error,
            "warning": EMOTICONS.worried,
            "combat": EMOTICONS.battle,
        }
        
        style_map = {
            "info": "info",
            "success": "success",
            "error": "error",
            "warning": "warning",
            "combat": "attack",
        }
        
        emoticon = emoticon_map.get(message_type, EMOTICONS.peaceful)
        style = style_map.get(message_type, "default")
        
        result = Text()
        result.append(f"{emoticon} ", style=style)
        result.append(message, style=style)
        
        return result


class KawaiiDivider:
    """
    A kawaii styled divider line.
    """
    
    @staticmethod
    def create(style: str = "sparkle", width: Optional[int] = None) -> Text:
        """
        Create a divider line.
        
        Args:
            style: "sparkle", "flower", or "simple"
            width: Width of divider (auto if None)
            
        Returns:
            Rich Text divider
        """
        if width is None:
            width = 50
        
        if style == "sparkle":
            pattern = "━━✧━━"
            repetitions = width // len(pattern)
            divider = pattern * repetitions
        elif style == "flower":
            pattern = "─✿─"
            repetitions = width // len(pattern)
            divider = pattern * repetitions
        else:
            divider = "─" * width
        
        return Text(divider, style="primary")


def create_loading_spinner(text: str = "Loading") -> Progress:
    """
    Create a kawaii loading spinner.
    
    Args:
        text: Loading text to display
        
    Returns:
        Rich Progress object
    """
    return Progress(
        SpinnerColumn(spinner_name="dots12", style="primary"),
        TextColumn(f"[primary]{EMOTICONS.waiting} {text}...[/]"),
        transient=True
    )


