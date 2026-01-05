"""
Kawaii theme system for the terminal UI.

This module defines color palettes, styles, and visual themes
for creating a beautiful, kawaii aesthetic in the terminal.
"""

from dataclasses import dataclass
from typing import Dict, Optional
from rich.style import Style
from rich.theme import Theme


@dataclass
class KawaiiColors:
    """Kawaii color palette with pastel and vibrant colors."""
    
    # Primary colors
    sakura_pink: str = "#FF69B4"      # Hot pink - main accent
    sky_blue: str = "#87CEEB"          # Sky blue - secondary
    golden_star: str = "#FFD700"       # Gold - highlights
    mint_green: str = "#98FB98"        # Pale green - success
    coral_red: str = "#FF6B6B"         # Coral - danger/damage
    lavender: str = "#E6E6FA"          # Lavender - subtle
    peach: str = "#FFDAB9"             # Peach - warm accent
    
    # Deep colors
    deep_purple: str = "#4B0082"       # Indigo - backgrounds
    midnight_blue: str = "#191970"     # Dark blue - contrast
    
    # Text colors
    cream_white: str = "#FFFDD0"       # Cream - main text
    soft_white: str = "#F5F5F5"        # Off-white - secondary text
    
    # Combat colors
    attack_orange: str = "#FF8C00"     # Dark orange - attack
    heal_green: str = "#00FA9A"        # Medium spring green - healing
    defend_blue: str = "#4169E1"       # Royal blue - defense
    special_purple: str = "#9932CC"    # Dark orchid - special
    
    # Status colors
    poison_green: str = "#32CD32"      # Lime green - poison
    frozen_cyan: str = "#00CED1"       # Dark turquoise - frozen
    burn_red: str = "#DC143C"          # Crimson - burn
    
    # UI element colors
    border_pink: str = "#FF1493"       # Deep pink - borders
    panel_bg: str = "#1a1a2e"          # Dark purple-blue - panel backgrounds
    highlight: str = "#FFB6C1"         # Light pink - highlights


@dataclass
class KawaiiEmoticons:
    """Collection of kawaii emoticons for various game states."""
    
    # Happy/Success
    happy: str = "(◕‿◕)"
    excited: str = "(★^O^★)"
    sparkle: str = "(ﾉ◕ヮ◕)ﾉ*:･ﾟ✧"
    love: str = "(♥‿♥)"
    victory: str = "٩(◕‿◕｡)۶"
    celebrate: str = "✧･ﾟ: *✧･ﾟ:*"
    
    # Neutral/Info
    thinking: str = "(◕‿◕✿)"
    curious: str = "(⁀ᗢ⁀)"
    waiting: str = "(｡･ω･｡)"
    peaceful: str = "(✿◠‿◠)"
    
    # Sad/Warning
    sad: str = "(｡•́︿•̀｡)"
    worried: str = "(｡╯︵╰｡)"
    confused: str = "(；・∀・)"
    nervous: str = "(｡•̀ᴗ-)✧"
    
    # Angry/Combat
    angry: str = "(ง •̀ω•́)ง"
    battle: str = "⚔(ง •̀_•́)ง⚔"
    attack: str = "(ﾉ*ΦωΦ)ﾉ✧"
    defend: str = "(｀・ω・´)"
    
    # Defeat/Error
    defeated: str = "(╥﹏╥)"
    error: str = "(>_<)"
    fallen: str = "(×_×;)"
    
    # Decorative
    flower: str = "✿"
    star: str = "★"
    heart: str = "♥"
    sparkles: str = "✧"
    ribbon: str = "✿~"
    divider: str = "━━━✧･ﾟ✧━━━"


class KawaiiBoxChars:
    """Box drawing characters for kawaii UI frames."""
    
    # Single line - cute style
    top_left: str = "╭"
    top_right: str = "╮"
    bottom_left: str = "╰"
    bottom_right: str = "╯"
    horizontal: str = "─"
    vertical: str = "│"
    
    # Double line - fancy style
    d_top_left: str = "╔"
    d_top_right: str = "╗"
    d_bottom_left: str = "╚"
    d_bottom_right: str = "╝"
    d_horizontal: str = "═"
    d_vertical: str = "║"
    d_cross: str = "╬"
    d_t_down: str = "╦"
    d_t_up: str = "╩"
    d_t_right: str = "╠"
    d_t_left: str = "╣"
    
    # Heavy line - bold style
    h_top_left: str = "┏"
    h_top_right: str = "┓"
    h_bottom_left: str = "┗"
    h_bottom_right: str = "┛"
    h_horizontal: str = "━"
    h_vertical: str = "┃"
    h_cross: str = "╋"
    h_t_down: str = "┳"
    h_t_up: str = "┻"
    h_t_right: str = "┣"
    h_t_left: str = "┫"


def create_kawaii_theme() -> Theme:
    """
    Create a Rich Theme with kawaii styling.
    
    Returns:
        Theme: A Rich Theme object with kawaii color styles
    """
    colors = KawaiiColors()
    
    return Theme({
        # Main text styles
        "default": Style(color=colors.cream_white),
        "dim": Style(color=colors.soft_white, dim=True),
        "bold": Style(color=colors.cream_white, bold=True),
        
        # Primary accent styles
        "primary": Style(color=colors.sakura_pink, bold=True),
        "secondary": Style(color=colors.sky_blue),
        "accent": Style(color=colors.golden_star, bold=True),
        
        # Status styles
        "success": Style(color=colors.mint_green, bold=True),
        "warning": Style(color=colors.golden_star),
        "error": Style(color=colors.coral_red, bold=True),
        "info": Style(color=colors.sky_blue),
        
        # Combat styles
        "attack": Style(color=colors.attack_orange, bold=True),
        "heal": Style(color=colors.heal_green, bold=True),
        "defend": Style(color=colors.defend_blue, bold=True),
        "special": Style(color=colors.special_purple, bold=True),
        "damage": Style(color=colors.coral_red, bold=True),
        
        # UI element styles
        "title": Style(color=colors.sakura_pink, bold=True),
        "subtitle": Style(color=colors.lavender),
        "menu_item": Style(color=colors.cream_white),
        "menu_highlight": Style(color=colors.golden_star, bold=True),
        "border": Style(color=colors.border_pink),
        "panel": Style(color=colors.lavender),
        
        # Player/Entity styles
        "player_name": Style(color=colors.sky_blue, bold=True),
        "enemy_name": Style(color=colors.coral_red, bold=True),
        "npc_name": Style(color=colors.peach, bold=True),
        
        # Health bar styles
        "health_full": Style(color=colors.mint_green),
        "health_high": Style(color=colors.golden_star),
        "health_medium": Style(color=colors.attack_orange),
        "health_low": Style(color=colors.coral_red),
        "health_empty": Style(color=colors.soft_white, dim=True),
        
        # Progress bar styles
        "progress_complete": Style(color=colors.sakura_pink),
        "progress_remaining": Style(color=colors.soft_white, dim=True),
        
        # Effect styles
        "buff": Style(color=colors.golden_star, bold=True),
        "debuff": Style(color=colors.poison_green),
        "poison": Style(color=colors.poison_green),
        "frozen": Style(color=colors.frozen_cyan),
        "burn": Style(color=colors.burn_red),
        
        # Scene styles
        "scene_title": Style(color=colors.sakura_pink, bold=True),
        "scene_description": Style(color=colors.cream_white),
        "dialogue": Style(color=colors.sky_blue),
        "narrator": Style(color=colors.lavender, italic=True),
        
        # Choice styles
        "choice_number": Style(color=colors.golden_star, bold=True),
        "choice_text": Style(color=colors.cream_white),
        "choice_selected": Style(color=colors.sakura_pink, bold=True),
        
        # Kawaii decorative
        "kawaii": Style(color=colors.sakura_pink),
        "sparkle": Style(color=colors.golden_star),
        "heart": Style(color=colors.sakura_pink),
    })


# Pre-built theme instances
KAWAII_THEME = create_kawaii_theme()
COLORS = KawaiiColors()
EMOTICONS = KawaiiEmoticons()
BOX_CHARS = KawaiiBoxChars()


# ASCII Art for title screen
TITLE_ART = """
[bold magenta]╔════════════════════════════════════════════════════════════╗[/]
[bold magenta]║[/]                                                            [bold magenta]║[/]
[bold magenta]║[/]      [bold cyan]✧･ﾟ: *✧･ﾟ:*[/]  [bold hot_pink]Json2RPGDesu[/]  [bold cyan]*:･ﾟ✧*:･ﾟ✧[/]       [bold magenta]║[/]
[bold magenta]║[/]                                                            [bold magenta]║[/]
[bold magenta]║[/]         [bold yellow](ﾉ◕ヮ◕)ﾉ*:･ﾟ✧[/]  [cyan]Adventure Awaits![/]  [bold yellow]✧･ﾟ:*(◕ヮ◕ヽ)[/]      [bold magenta]║[/]
[bold magenta]║[/]                                                            [bold magenta]║[/]
[bold magenta]║[/]    [dim white]A Kawaii Interactive Anime-Inspired RPG Experience[/]     [bold magenta]║[/]
[bold magenta]║[/]                                                            [bold magenta]║[/]
[bold magenta]╚════════════════════════════════════════════════════════════╝[/]
"""

CREDITS_ART = """
[bold magenta]╔════════════════════════════════════════════════════╗[/]
[bold magenta]║[/]              [bold yellow](✿◠‿◠) CREDITS (◠‿◠✿)[/]              [bold magenta]║[/]
[bold magenta]╠════════════════════════════════════════════════════╣[/]
[bold magenta]║[/]                                                    [bold magenta]║[/]
[bold magenta]║[/]    [bold white]Game Design & Development[/]                    [bold magenta]║[/]
[bold magenta]║[/]       [yellow]Json2RPGDesu Team[/]                          [bold magenta]║[/]
[bold magenta]║[/]                                                    [bold magenta]║[/]
[bold magenta]║[/]    [bold white]Story & Writing[/]                              [bold magenta]║[/]
[bold magenta]║[/]       [yellow]The Creative Minds[/]                         [bold magenta]║[/]
[bold magenta]║[/]                                                    [bold magenta]║[/]
[bold magenta]║[/]    [bold white]Special Thanks[/]                               [bold magenta]║[/]
[bold magenta]║[/]       [yellow]The Python & Rich Communities[/]               [bold magenta]║[/]
[bold magenta]║[/]       [yellow]All Our Amazing Players![/]                    [bold magenta]║[/]
[bold magenta]║[/]                                                    [bold magenta]║[/]
[bold magenta]╚════════════════════════════════════════════════════╝[/]

[bold cyan](｡◕‿◕｡) Arigatou Gozaimasu for playing![/]
"""

GAME_OVER_ART = """
[bold red]╔════════════════════════════════════════════════════╗[/]
[bold red]║[/]                                                    [bold red]║[/]
[bold red]║[/]           [bold red](╥﹏╥)[/] [bold white]GAME OVER[/] [bold red](╥﹏╥)[/]              [bold red]║[/]
[bold red]║[/]                                                    [bold red]║[/]
[bold red]║[/]        [dim white]All heroes have fallen...[/]                 [bold red]║[/]
[bold red]║[/]                                                    [bold red]║[/]
[bold red]╚════════════════════════════════════════════════════╝[/]
"""

VICTORY_ART = """
[bold yellow]╔════════════════════════════════════════════════════╗[/]
[bold yellow]║[/]                                                    [bold yellow]║[/]
[bold yellow]║[/]     [bold green]✧･ﾟ: *✧･ﾟ:*[/] [bold yellow]VICTORY![/] [bold green]*:･ﾟ✧*:･ﾟ✧[/]        [bold yellow]║[/]
[bold yellow]║[/]                                                    [bold yellow]║[/]
[bold yellow]║[/]        [bold cyan](ﾉ◕ヮ◕)ﾉ*:･ﾟ✧[/] [white]Adventure Complete![/]      [bold yellow]║[/]
[bold yellow]║[/]                                                    [bold yellow]║[/]
[bold yellow]╚════════════════════════════════════════════════════╝[/]
"""

COMBAT_START_ART = """
[bold red]╔════════════════════════════════════════════════════╗[/]
[bold red]║[/]                                                    [bold red]║[/]
[bold red]║[/]         [bold red](ง •̀ω•́)ง[/] [bold white]⚔ COMBAT! ⚔[/] [bold red](ง •̀ω•́)ง[/]          [bold red]║[/]
[bold red]║[/]                                                    [bold red]║[/]
[bold red]╚════════════════════════════════════════════════════╝[/]
"""


def get_health_color(current: int, maximum: int) -> str:
    """
    Get the appropriate color style for a health value.
    
    Args:
        current: Current health
        maximum: Maximum health
        
    Returns:
        Style name for the health level
    """
    if maximum <= 0:
        return "health_empty"
    
    ratio = current / maximum
    if ratio >= 0.75:
        return "health_full"
    elif ratio >= 0.5:
        return "health_high"
    elif ratio >= 0.25:
        return "health_medium"
    elif ratio > 0:
        return "health_low"
    else:
        return "health_empty"


def get_message_style(message_type: str) -> str:
    """
    Get the style for a message type.
    
    Args:
        message_type: Type of message (info, success, error, warning)
        
    Returns:
        Style name
    """
    style_map = {
        "info": "info",
        "success": "success",
        "error": "error",
        "warning": "warning",
        "combat": "attack",
        "heal": "heal",
        "damage": "damage",
    }
    return style_map.get(message_type, "default")


def get_emoticon_for_state(state: str) -> str:
    """
    Get an appropriate emoticon for a game state.
    
    Args:
        state: Game state name
        
    Returns:
        Emoticon string
    """
    emoticons = EMOTICONS
    state_map = {
        "happy": emoticons.happy,
        "success": emoticons.excited,
        "victory": emoticons.victory,
        "love": emoticons.love,
        "thinking": emoticons.thinking,
        "info": emoticons.curious,
        "waiting": emoticons.waiting,
        "sad": emoticons.sad,
        "warning": emoticons.worried,
        "confused": emoticons.confused,
        "angry": emoticons.angry,
        "combat": emoticons.battle,
        "attack": emoticons.attack,
        "defend": emoticons.defend,
        "error": emoticons.error,
        "defeat": emoticons.defeated,
        "fallen": emoticons.fallen,
    }
    return state_map.get(state, emoticons.peaceful)


