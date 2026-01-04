"""
Terminal animation effects.

This module provides animation functions for the terminal interface:
- Attack animations
- Loading animations
- Transition effects
"""

import sys
import time
import os
from typing import List, Optional

try:
    from colorama import Fore, Style
    HAS_COLORAMA = True
except ImportError:
    HAS_COLORAMA = False
    class Fore:
        BLACK = RED = GREEN = YELLOW = BLUE = MAGENTA = CYAN = WHITE = RESET = ''
    class Style:
        RESET_ALL = ''


def clear_screen() -> None:
    """Clear the terminal screen."""
    os.system('cls' if os.name == 'nt' else 'clear')


def animate_attack(attacker: str, defender: str, damage: int,
                  enable_animation: bool = True) -> None:
    """
    Create a kawaii animation for attack sequences.
    
    Args:
        attacker: Name of the attacking character
        defender: Name of the defending character
        damage: Amount of damage dealt (0 for miss)
        enable_animation: Whether to show animation (False for fast mode)
    """
    if not enable_animation:
        if damage > 0:
            print(f"{Fore.RED}Nyah! -{damage} HP!{Style.RESET_ALL}")
        else:
            print(f"{Fore.CYAN}UwU... Miss!{Style.RESET_ALL}")
        return
    
    # Attack animation frames
    frames = [
        f"{Fore.CYAN}{attacker}{Style.RESET_ALL} (ﾉ*ΦωΦ)ﾉ✧ {Fore.YELLOW}{defender}{Style.RESET_ALL}",
        f"{Fore.CYAN}{attacker}{Style.RESET_ALL}  ~(>_<~) {Fore.YELLOW}{defender}{Style.RESET_ALL}",
        f"{Fore.CYAN}{attacker}{Style.RESET_ALL}   ≧◉ᴥ◉≦ {Fore.YELLOW}{defender}{Style.RESET_ALL}",
    ]
    
    for frame in frames:
        clear_screen()
        print(frame)
        time.sleep(0.15)
    
    if damage > 0:
        print(f"{Fore.RED}Nyah! -{damage} HP!{Style.RESET_ALL}")
    else:
        print(f"{Fore.CYAN}UwU... Miss!{Style.RESET_ALL}")
    time.sleep(0.5)


def loading_animation(text: str = "Loading", duration: float = 2.0,
                     enable_animation: bool = True) -> None:
    """
    Display a cute loading animation.
    
    Args:
        text: Text to display during loading
        duration: Duration of the animation in seconds
        enable_animation: Whether to show animation
    """
    if not enable_animation:
        return
    
    chars = ["(o˘◡˘o)", "(✿◠‿◠)", "(｡･ω･｡)", "(uwu)", "(^•ω•^)", "(⌒‿⌒)"]
    delay = 0.2
    steps = int(duration / delay)
    
    for i in range(steps):
        char = chars[i % len(chars)]
        sys.stdout.write(f'\r{char} {Fore.MAGENTA}{text}...{Style.RESET_ALL} ')
        sys.stdout.flush()
        time.sleep(delay)
    
    # Clear the line
    sys.stdout.write('\r' + ' ' * (len(text) + 40) + '\r')
    sys.stdout.flush()


def transition_animation(text: str = "", duration: float = 0.5,
                        enable_animation: bool = True) -> None:
    """
    Display a scene transition animation.
    
    Args:
        text: Optional text to display during transition
        duration: Duration of the animation
        enable_animation: Whether to show animation
    """
    if not enable_animation:
        clear_screen()
        return
    
    # Simple fade-out effect using asterisks
    frames = [
        "✧ " * 20,
        "  ✧ " * 10,
        "    ✧ " * 5,
        "      ✧ " * 3,
        "        ✧",
    ]
    
    for frame in frames:
        clear_screen()
        print(f"\n\n{Fore.MAGENTA}{frame}{Style.RESET_ALL}")
        if text:
            print(f"\n{Fore.CYAN}{text}{Style.RESET_ALL}")
        time.sleep(duration / len(frames))
    
    clear_screen()


def damage_flash(text: str, duration: float = 0.3,
                enable_animation: bool = True) -> None:
    """
    Display a damage flash effect.
    
    Args:
        text: Text to display during flash
        duration: Duration of the flash
        enable_animation: Whether to show animation
    """
    if not enable_animation:
        print(f"{Fore.RED}{text}{Style.RESET_ALL}")
        return
    
    colors = [Fore.RED, Fore.WHITE, Fore.RED]
    step_duration = duration / len(colors)
    
    for color in colors:
        sys.stdout.write(f'\r{color}{text}{Style.RESET_ALL}')
        sys.stdout.flush()
        time.sleep(step_duration)
    
    print()


def heal_effect(text: str, duration: float = 0.5,
               enable_animation: bool = True) -> None:
    """
    Display a healing effect animation.
    
    Args:
        text: Text to display during effect
        duration: Duration of the effect
        enable_animation: Whether to show animation
    """
    if not enable_animation:
        print(f"{Fore.GREEN}{text}{Style.RESET_ALL}")
        return
    
    sparkles = ["✨", "✧", "⭐", "✧", "✨"]
    step_duration = duration / len(sparkles)
    
    for sparkle in sparkles:
        print(f"\r{Fore.GREEN}{sparkle} {text} {sparkle}{Style.RESET_ALL}", end='')
        sys.stdout.flush()
        time.sleep(step_duration)
    
    print()


def victory_animation(enable_animation: bool = True) -> None:
    """
    Display a victory animation.
    
    Args:
        enable_animation: Whether to show animation
    """
    if not enable_animation:
        print(f"{Fore.GREEN}Victory!{Style.RESET_ALL}")
        return
    
    frames = [
        "╔══════════════════════╗",
        "║   ✧ VICTORY! ✧     ║",
        "║  (ﾉ◕ヮ◕)ﾉ*:･ﾟ✧    ║",
        "╚══════════════════════╝"
    ]
    
    clear_screen()
    for frame in frames:
        print(f"{Fore.GREEN}{frame}{Style.RESET_ALL}")
    
    # Sparkle effect
    for i in range(3):
        time.sleep(0.3)
        sys.stdout.write(f'\r{Fore.YELLOW}{"✧ " * (i + 1)}{Style.RESET_ALL}')
        sys.stdout.flush()
    
    print()


def defeat_animation(enable_animation: bool = True) -> None:
    """
    Display a defeat animation.
    
    Args:
        enable_animation: Whether to show animation
    """
    if not enable_animation:
        print(f"{Fore.RED}Defeat...{Style.RESET_ALL}")
        return
    
    frames = [
        "╔══════════════════════╗",
        "║   (╥﹏╥) DEFEAT     ║",
        "║  Game Over...       ║",
        "╚══════════════════════╝"
    ]
    
    clear_screen()
    for frame in frames:
        print(f"{Fore.RED}{frame}{Style.RESET_ALL}")
        time.sleep(0.2)


def typing_effect(text: str, delay: float = 0.03,
                 enable_animation: bool = True) -> None:
    """
    Display text with a typing effect.
    
    Args:
        text: Text to display
        delay: Delay between characters
        enable_animation: Whether to show animation
    """
    if not enable_animation:
        print(text)
        return
    
    for char in text:
        sys.stdout.write(char)
        sys.stdout.flush()
        time.sleep(delay)
    
    print()


def countdown(start: int = 3, enable_animation: bool = True) -> None:
    """
    Display a countdown animation.
    
    Args:
        start: Number to count down from
        enable_animation: Whether to show animation
    """
    if not enable_animation:
        return
    
    for i in range(start, 0, -1):
        clear_screen()
        print(f"\n\n{Fore.CYAN}   {i}...{Style.RESET_ALL}")
        time.sleep(1)
    
    clear_screen()
    print(f"\n\n{Fore.GREEN}   GO!{Style.RESET_ALL}")
    time.sleep(0.5)

