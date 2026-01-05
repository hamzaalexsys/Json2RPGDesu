"""
Scene Transition Effects for UI.

This module provides various transition animations between scenes:
- Fade in/out
- Slide effects
- Typewriter reveal
- Combat transitions
- Chapter transitions
"""

import asyncio
import time
import sys
from enum import Enum, auto
from dataclasses import dataclass
from typing import Optional, Callable, List, Any
from abc import ABC, abstractmethod

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.text import Text
    from rich.align import Align
    from rich.live import Live
    from rich.style import Style
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False


class TransitionType(Enum):
    """Available transition types."""
    NONE = "none"
    FADE = "fade"
    SLIDE_LEFT = "slide_left"
    SLIDE_RIGHT = "slide_right"
    TYPEWRITER = "typewriter"
    WIPE = "wipe"
    CHAPTER = "chapter"
    COMBAT_IN = "combat_in"
    COMBAT_OUT = "combat_out"
    FLASH = "flash"
    DISSOLVE = "dissolve"


@dataclass
class TransitionConfig:
    """Configuration for transitions."""
    duration: float = 0.5        # Total duration in seconds
    steps: int = 10              # Animation steps
    delay_between: float = 0.05  # Delay between steps
    enable_sound: bool = False   # Future: sound effects
    chapter_pause: float = 1.5   # Extra pause for chapter transitions
    
    @property
    def step_delay(self) -> float:
        """Calculate delay per step."""
        return self.duration / max(self.steps, 1)


class TransitionEffect(ABC):
    """Base class for transition effects."""
    
    def __init__(self, console: Optional['Console'] = None, config: Optional[TransitionConfig] = None):
        self.console = console
        self.config = config or TransitionConfig()
    
    @abstractmethod
    async def play(self, from_content: str = "", to_content: str = "") -> None:
        """Play the transition effect."""
        pass
    
    def _clear_screen(self) -> None:
        """Clear the console screen."""
        if self.console:
            self.console.clear()
        else:
            print("\033[2J\033[H", end="")


class FadeTransition(TransitionEffect):
    """Fade in/out transition effect."""
    
    async def play(self, from_content: str = "", to_content: str = "") -> None:
        """Play fade transition."""
        if not RICH_AVAILABLE or not self.console:
            await asyncio.sleep(self.config.duration)
            return
        
        # Fade out
        for i in range(self.config.steps):
            brightness = 1.0 - (i / self.config.steps)
            gray_level = int(232 + brightness * 23)
            style = Style(color=f"color({gray_level})")
            
            self._clear_screen()
            self.console.print(Text(from_content, style=style))
            await asyncio.sleep(self.config.step_delay / 2)
        
        self._clear_screen()
        
        # Fade in
        for i in range(self.config.steps):
            brightness = i / self.config.steps
            gray_level = int(232 + brightness * 23)
            style = Style(color=f"color({gray_level})")
            
            self._clear_screen()
            self.console.print(Text(to_content, style=style))
            await asyncio.sleep(self.config.step_delay / 2)


class SlideTransition(TransitionEffect):
    """Slide transition effect."""
    
    def __init__(self, *args, direction: str = "left", **kwargs):
        super().__init__(*args, **kwargs)
        self.direction = direction
    
    async def play(self, from_content: str = "", to_content: str = "") -> None:
        """Play slide transition."""
        if not RICH_AVAILABLE or not self.console:
            await asyncio.sleep(self.config.duration)
            return
        
        width = self.console.width
        
        for i in range(self.config.steps + 1):
            progress = i / self.config.steps
            
            if self.direction == "left":
                offset = int((1 - progress) * width)
                padding = " " * (width - offset)
            else:  # right
                offset = int(progress * width)
                padding = " " * offset
            
            self._clear_screen()
            for line in to_content.split('\n'):
                self.console.print(padding + line[:width - len(padding)])
            
            await asyncio.sleep(self.config.step_delay)


class TypewriterTransition(TransitionEffect):
    """Typewriter reveal effect."""
    
    async def play(self, from_content: str = "", to_content: str = "") -> None:
        """Play typewriter transition."""
        self._clear_screen()
        
        if not to_content:
            return
        
        # Character-by-character reveal
        char_delay = self.config.duration / max(len(to_content), 1)
        char_delay = min(char_delay, 0.05)  # Cap at reasonable speed
        
        displayed = ""
        for char in to_content:
            displayed += char
            
            if RICH_AVAILABLE and self.console:
                self._clear_screen()
                self.console.print(displayed, end="")
            else:
                print(char, end="", flush=True)
            
            if char not in ' \n\t':
                await asyncio.sleep(char_delay)
        
        print()  # Final newline


class WipeTransition(TransitionEffect):
    """Wipe/reveal transition effect."""
    
    async def play(self, from_content: str = "", to_content: str = "") -> None:
        """Play wipe transition."""
        if not RICH_AVAILABLE or not self.console:
            await asyncio.sleep(self.config.duration)
            return
        
        lines_to = to_content.split('\n')
        total_lines = len(lines_to)
        
        for i in range(self.config.steps + 1):
            progress = i / self.config.steps
            visible_lines = int(progress * total_lines)
            
            self._clear_screen()
            for j, line in enumerate(lines_to):
                if j < visible_lines:
                    self.console.print(line)
                else:
                    self.console.print()
            
            await asyncio.sleep(self.config.step_delay)


class ChapterTransition(TransitionEffect):
    """Special transition for chapter changes."""
    
    def __init__(self, *args, chapter_title: str = "", **kwargs):
        super().__init__(*args, **kwargs)
        self.chapter_title = chapter_title
    
    async def play(self, from_content: str = "", to_content: str = "") -> None:
        """Play chapter transition with title card."""
        if not RICH_AVAILABLE or not self.console:
            print(f"\n{'=' * 40}")
            print(f"  {self.chapter_title}")
            print(f"{'=' * 40}\n")
            await asyncio.sleep(self.config.chapter_pause)
            return
        
        # Fade to black
        self._clear_screen()
        await asyncio.sleep(0.3)
        
        # Show chapter title with animation
        title_text = Text(self.chapter_title, style="bold magenta")
        
        # Fade in chapter title
        for i in range(self.config.steps):
            brightness = i / self.config.steps
            
            self._clear_screen()
            self.console.print()
            self.console.print()
            self.console.print(
                Align.center(
                    Panel(
                        title_text,
                        border_style=Style(color=f"color({int(232 + brightness * 23)})"),
                        padding=(1, 4)
                    )
                )
            )
            await asyncio.sleep(self.config.step_delay)
        
        # Hold on title
        await asyncio.sleep(self.config.chapter_pause)
        
        # Fade out
        for i in range(self.config.steps):
            brightness = 1 - (i / self.config.steps)
            
            self._clear_screen()
            self.console.print()
            self.console.print()
            self.console.print(
                Align.center(
                    Panel(
                        title_text,
                        border_style=Style(color=f"color({int(232 + brightness * 23)})"),
                        padding=(1, 4)
                    )
                )
            )
            await asyncio.sleep(self.config.step_delay / 2)
        
        self._clear_screen()


class CombatTransition(TransitionEffect):
    """Special transition for combat start/end."""
    
    def __init__(self, *args, entering: bool = True, enemy_name: str = "", **kwargs):
        super().__init__(*args, **kwargs)
        self.entering = entering
        self.enemy_name = enemy_name
    
    async def play(self, from_content: str = "", to_content: str = "") -> None:
        """Play combat transition."""
        if not RICH_AVAILABLE or not self.console:
            if self.entering:
                print(f"\n⚔️ COMBAT! {self.enemy_name} appears!")
            else:
                print("\n✓ Combat ended")
            await asyncio.sleep(self.config.duration)
            return
        
        if self.entering:
            await self._play_enter()
        else:
            await self._play_exit()
    
    async def _play_enter(self) -> None:
        """Play combat enter animation."""
        # Flash effect
        for _ in range(3):
            self._clear_screen()
            self.console.print(
                Align.center(
                    Text("⚔️ COMBAT ⚔️", style="bold red on black")
                )
            )
            await asyncio.sleep(0.1)
            self._clear_screen()
            await asyncio.sleep(0.1)
        
        # Show enemy name
        self._clear_screen()
        self.console.print()
        self.console.print(
            Align.center(
                Panel(
                    Text(f"⚔️ {self.enemy_name} appears! ⚔️", style="bold red"),
                    border_style="red",
                    padding=(1, 4)
                )
            )
        )
        await asyncio.sleep(self.config.duration)
    
    async def _play_exit(self) -> None:
        """Play combat exit animation."""
        self._clear_screen()
        self.console.print()
        self.console.print(
            Align.center(
                Text("✓ Victory!", style="bold green")
            )
        )
        await asyncio.sleep(self.config.duration)


class FlashTransition(TransitionEffect):
    """Quick flash transition."""
    
    def __init__(self, *args, color: str = "white", **kwargs):
        super().__init__(*args, **kwargs)
        self.color = color
    
    async def play(self, from_content: str = "", to_content: str = "") -> None:
        """Play flash transition."""
        if not RICH_AVAILABLE or not self.console:
            await asyncio.sleep(0.1)
            return
        
        # Quick white flash
        self._clear_screen()
        width = self.console.width
        height = self.console.height
        
        flash_text = Text(" " * width, style=f"on {self.color}")
        
        for _ in range(height):
            self.console.print(flash_text)
        
        await asyncio.sleep(0.1)
        self._clear_screen()


class TransitionManager:
    """
    Manages scene transitions throughout the game.
    
    Provides a unified interface for playing transitions
    and configuring transition behavior.
    
    Example:
        manager = TransitionManager(console)
        
        await manager.transition_to_scene(
            TransitionType.FADE,
            "New scene content here"
        )
        
        await manager.chapter_transition("Chapter 2: The Journey")
    """
    
    def __init__(
        self,
        console: Optional['Console'] = None,
        config: Optional[TransitionConfig] = None,
        enabled: bool = True
    ):
        """
        Initialize the transition manager.
        
        Args:
            console: Rich console instance
            config: Transition configuration
            enabled: Whether transitions are enabled
        """
        self.console = console
        self.config = config or TransitionConfig()
        self.enabled = enabled
        self._last_transition: Optional[TransitionType] = None
    
    def set_enabled(self, enabled: bool) -> None:
        """Enable or disable transitions."""
        self.enabled = enabled
    
    async def transition_to_scene(
        self,
        transition_type: TransitionType,
        new_content: str,
        old_content: str = "",
        **kwargs
    ) -> None:
        """
        Perform a transition to new scene content.
        
        Args:
            transition_type: Type of transition to use
            new_content: Content to display after transition
            old_content: Content currently displayed
            **kwargs: Additional arguments for specific transitions
        """
        if not self.enabled or transition_type == TransitionType.NONE:
            if self.console:
                self.console.clear()
                self.console.print(new_content)
            else:
                print(new_content)
            return
        
        effect = self._create_effect(transition_type, **kwargs)
        if effect:
            await effect.play(old_content, new_content)
        
        self._last_transition = transition_type
    
    async def chapter_transition(
        self,
        chapter_title: str,
        chapter_number: Optional[int] = None
    ) -> None:
        """
        Perform a chapter transition.
        
        Args:
            chapter_title: Title of the chapter
            chapter_number: Optional chapter number
        """
        if chapter_number is not None:
            title = f"Chapter {chapter_number}: {chapter_title}"
        else:
            title = chapter_title
        
        if not self.enabled:
            print(f"\n{'=' * 40}")
            print(f"  {title}")
            print(f"{'=' * 40}\n")
            return
        
        effect = ChapterTransition(
            console=self.console,
            config=self.config,
            chapter_title=title
        )
        await effect.play()
    
    async def combat_enter(self, enemy_name: str) -> None:
        """Play combat enter transition."""
        if not self.enabled:
            print(f"\n⚔️ Combat with {enemy_name}!")
            return
        
        effect = CombatTransition(
            console=self.console,
            config=self.config,
            entering=True,
            enemy_name=enemy_name
        )
        await effect.play()
    
    async def combat_exit(self, victory: bool = True) -> None:
        """Play combat exit transition."""
        if not self.enabled:
            print("✓ Combat ended" if victory else "✗ Defeat")
            return
        
        effect = CombatTransition(
            console=self.console,
            config=self.config,
            entering=False
        )
        await effect.play()
    
    async def flash(self, color: str = "white") -> None:
        """Play a quick flash effect."""
        if not self.enabled:
            return
        
        effect = FlashTransition(
            console=self.console,
            config=self.config,
            color=color
        )
        await effect.play()
    
    async def typewriter(self, text: str) -> None:
        """Display text with typewriter effect."""
        effect = TypewriterTransition(
            console=self.console,
            config=self.config
        )
        await effect.play("", text)
    
    def _create_effect(
        self,
        transition_type: TransitionType,
        **kwargs
    ) -> Optional[TransitionEffect]:
        """Create a transition effect instance."""
        if transition_type == TransitionType.FADE:
            return FadeTransition(self.console, self.config)
        elif transition_type == TransitionType.SLIDE_LEFT:
            return SlideTransition(self.console, self.config, direction="left")
        elif transition_type == TransitionType.SLIDE_RIGHT:
            return SlideTransition(self.console, self.config, direction="right")
        elif transition_type == TransitionType.TYPEWRITER:
            return TypewriterTransition(self.console, self.config)
        elif transition_type == TransitionType.WIPE:
            return WipeTransition(self.console, self.config)
        elif transition_type == TransitionType.CHAPTER:
            return ChapterTransition(
                self.console, 
                self.config,
                chapter_title=kwargs.get('chapter_title', '')
            )
        elif transition_type == TransitionType.COMBAT_IN:
            return CombatTransition(
                self.console,
                self.config,
                entering=True,
                enemy_name=kwargs.get('enemy_name', '')
            )
        elif transition_type == TransitionType.COMBAT_OUT:
            return CombatTransition(
                self.console,
                self.config,
                entering=False
            )
        elif transition_type == TransitionType.FLASH:
            return FlashTransition(
                self.console,
                self.config,
                color=kwargs.get('color', 'white')
            )
        else:
            return None


# Synchronous wrapper for non-async contexts
class SyncTransitionManager:
    """Synchronous wrapper for TransitionManager."""
    
    def __init__(self, *args, **kwargs):
        self._manager = TransitionManager(*args, **kwargs)
        self._loop: Optional[asyncio.AbstractEventLoop] = None
    
    def _get_loop(self) -> asyncio.AbstractEventLoop:
        """Get or create event loop."""
        try:
            return asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            return loop
    
    def transition_to_scene(self, *args, **kwargs) -> None:
        """Synchronous transition to scene."""
        loop = self._get_loop()
        loop.run_until_complete(self._manager.transition_to_scene(*args, **kwargs))
    
    def chapter_transition(self, *args, **kwargs) -> None:
        """Synchronous chapter transition."""
        loop = self._get_loop()
        loop.run_until_complete(self._manager.chapter_transition(*args, **kwargs))
    
    def combat_enter(self, *args, **kwargs) -> None:
        """Synchronous combat enter."""
        loop = self._get_loop()
        loop.run_until_complete(self._manager.combat_enter(*args, **kwargs))
    
    def combat_exit(self, *args, **kwargs) -> None:
        """Synchronous combat exit."""
        loop = self._get_loop()
        loop.run_until_complete(self._manager.combat_exit(*args, **kwargs))
    
    def flash(self, *args, **kwargs) -> None:
        """Synchronous flash."""
        loop = self._get_loop()
        loop.run_until_complete(self._manager.flash(*args, **kwargs))
    
    def set_enabled(self, enabled: bool) -> None:
        """Enable or disable transitions."""
        self._manager.set_enabled(enabled)

