"""
Sound Generator Agent for Visual Novel audio asset generation.

Generates:
- Sound effects (UI, combat, ambient)
- Background music per location/mood
- Theme music
- Optional character voice synthesis

Uses multiple AI providers with fallback support.
"""

import asyncio
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Dict, Any, List

from compiler.agents.base import BaseAgent, AgentResult
from compiler.config import get_config, CompilerConfig
from compiler.providers.sound_providers import (
    SoundProvider,
    SoundGenerationResult,
    MusicMood,
    SFXCategory,
    get_sound_provider,
    get_music_provider,
)
from compiler.schemas.game_schema import SoundAssets, LocationAssets

# Import logging with fallback
try:
    from compiler.logging_config import get_logger
    logger = get_logger(__name__)
except ImportError:
    import logging
    logger = logging.getLogger(__name__)


@dataclass
class MusicTrack:
    """Generated music track metadata."""
    track_id: str
    mood: str
    location: str
    path: str
    duration_seconds: float
    prompt_used: str


@dataclass
class SFXCollection:
    """Collection of generated sound effects."""
    sfx_type: str
    variants: List[str] = field(default_factory=list)  # List of paths
    prompts: List[str] = field(default_factory=list)


class SoundGeneratorAgent(BaseAgent):
    """
    Agent for generating Visual Novel audio assets.
    
    Generates sound effects and background music using
    AI audio generation providers.
    """
    
    # Default SFX to generate for any VN
    DEFAULT_SFX = [
        "click", "hover", "select", "cancel",
        "text_blip", "page_turn",
        "attack", "hit", "critical", "miss", "heal",
        "victory", "defeat",
        "door_open", "footsteps", "item_pickup",
    ]
    
    # Default music moods to generate
    DEFAULT_MOODS = [
        MusicMood.CALM,
        MusicMood.TENSE,
        MusicMood.HAPPY,
        MusicMood.SAD,
        MusicMood.ACTION,
        MusicMood.MYSTERIOUS,
    ]
    
    def __init__(
        self,
        config: Optional[CompilerConfig] = None,
        **kwargs
    ):
        """
        Initialize the Sound Generator Agent.
        
        Args:
            config: Compiler configuration (uses global if not provided)
            **kwargs: Additional base agent options
        """
        super().__init__(**kwargs)
        self.config = config or get_config()
        self._sound_config = self.config.sound_gen
        
        # Initialize providers
        self._sfx_provider: Optional[SoundProvider] = None
        self._music_provider: Optional[SoundProvider] = None
        
        # Generation statistics
        self._stats = {
            "sfx_generated": 0,
            "music_tracks_generated": 0,
            "total_audio_files": 0,
            "failed_generations": 0,
            "estimated_cost_usd": 0.0,
            "total_duration_seconds": 0.0,
        }
    
    @property
    def agent_name(self) -> str:
        return "sound_generator"
    
    async def _get_sfx_provider(self) -> SoundProvider:
        """Get the SFX provider."""
        if self._sfx_provider is None:
            self._sfx_provider = get_sound_provider(
                self._sound_config.sfx_provider,
                self._sound_config.output_dir / "sfx",
            )
        return self._sfx_provider
    
    async def _get_music_provider(self) -> SoundProvider:
        """Get the music provider."""
        if self._music_provider is None:
            self._music_provider = get_music_provider(
                self._sound_config.music_provider,
                self._sound_config.output_dir / "music",
            )
        return self._music_provider
    
    async def close(self):
        """Close provider connections."""
        if self._sfx_provider:
            await self._sfx_provider.close()
        if self._music_provider:
            await self._music_provider.close()
        await super().close()
    
    async def generate_ui_sfx(self) -> AgentResult:
        """
        Generate standard UI sound effects.
        
        Returns:
            AgentResult with UI SFX paths
        """
        if not self._sound_config.enabled:
            return AgentResult(
                success=True,
                data=SoundAssets(),
                metadata={"skipped": True}
            )
        
        provider = await self._get_sfx_provider()
        sfx_dir = self._sound_config.output_dir / "sfx" / "ui"
        sfx_dir.mkdir(parents=True, exist_ok=True)
        
        ui_sfx = [
            ("click", "short digital button click, clean UI sound"),
            ("hover", "soft hover sound, subtle digital tone"),
            ("select", "confirmation sound, pleasant ding"),
            ("cancel", "cancel sound, soft negative tone"),
            ("text_blip", "text typing sound, single character blip"),
        ]
        
        sound_assets = SoundAssets()
        
        logger.info(f"Generating {len(ui_sfx)} UI sound effects...")
        
        for sfx_name, prompt in ui_sfx:
            try:
                result = await provider.generate(
                    prompt=prompt,
                    duration=1.0,
                    filename_prefix=f"ui_{sfx_name}",
                )
                
                if result.success:
                    setattr(sound_assets, f"sfx_{sfx_name}", result.audio_path)
                    self._stats["sfx_generated"] += 1
                    self._stats["total_audio_files"] += 1
                    self._stats["estimated_cost_usd"] += result.cost_estimate_usd
                    logger.debug(f"  Generated UI SFX: {sfx_name}")
                else:
                    self._stats["failed_generations"] += 1
                    logger.warning(f"  Failed to generate {sfx_name}: {result.error}")
                    
            except Exception as e:
                self._stats["failed_generations"] += 1
                logger.error(f"  Exception generating {sfx_name}: {e}")
        
        return AgentResult(
            success=True,
            data=sound_assets,
            metadata={"sfx_generated": self._stats["sfx_generated"]}
        )
    
    async def generate_combat_sfx(self) -> AgentResult:
        """
        Generate combat-related sound effects.
        
        Returns:
            AgentResult with combat SFX paths
        """
        if not self._sound_config.enabled:
            return AgentResult(
                success=True,
                data={},
                metadata={"skipped": True}
            )
        
        provider = await self._get_sfx_provider()
        sfx_dir = self._sound_config.output_dir / "sfx" / "combat"
        sfx_dir.mkdir(parents=True, exist_ok=True)
        
        combat_sfx = [
            ("attack", "sword swing, weapon attack whoosh", 0.5),
            ("hit", "impact sound, damage taken thud", 0.5),
            ("critical", "powerful critical hit, explosive impact", 1.0),
            ("miss", "miss sound, whoosh through air", 0.5),
            ("heal", "healing magic sound, sparkle restoration", 2.0),
            ("defend", "shield block sound, defensive stance", 0.5),
            ("magic_cast", "magic spell casting, mystical energy", 2.0),
        ]
        
        sfx_paths = {}
        
        logger.info(f"Generating {len(combat_sfx)} combat sound effects...")
        
        for sfx_name, prompt, duration in combat_sfx:
            try:
                result = await provider.generate(
                    prompt=prompt,
                    duration=duration,
                    filename_prefix=f"combat_{sfx_name}",
                )
                
                if result.success:
                    sfx_paths[sfx_name] = result.audio_path
                    self._stats["sfx_generated"] += 1
                    self._stats["total_audio_files"] += 1
                    self._stats["estimated_cost_usd"] += result.cost_estimate_usd
                else:
                    self._stats["failed_generations"] += 1
                    
            except Exception as e:
                self._stats["failed_generations"] += 1
                logger.error(f"  Exception generating combat SFX {sfx_name}: {e}")
        
        return AgentResult(
            success=len(sfx_paths) > 0,
            data=sfx_paths,
            metadata={"sfx_generated": len(sfx_paths)}
        )
    
    async def generate_ambient_sfx(
        self,
        environment_type: str = "forest"
    ) -> AgentResult:
        """
        Generate ambient/environmental sound effects.
        
        Args:
            environment_type: Type of environment (forest, city, dungeon, etc.)
            
        Returns:
            AgentResult with ambient SFX paths
        """
        if not self._sound_config.enabled:
            return AgentResult(
                success=True,
                data={},
                metadata={"skipped": True}
            )
        
        provider = await self._get_sfx_provider()
        
        # Environment-specific ambient sounds
        ambient_prompts = {
            "forest": "forest ambience, birds chirping, leaves rustling, peaceful nature",
            "city": "city ambience, distant traffic, people murmuring, urban atmosphere",
            "dungeon": "dungeon ambience, dripping water, distant echoes, cave atmosphere",
            "castle": "castle interior ambience, stone halls, distant footsteps, medieval",
            "beach": "ocean waves, seagulls, beach ambience, relaxing",
            "mountain": "mountain wind, distant wildlife, alpine atmosphere",
            "tavern": "tavern ambience, people chatting, clinking glasses, fireplace",
            "rain": "rain falling, gentle thunderstorm, atmospheric",
            "night": "nighttime ambience, crickets, owls, peaceful night",
        }
        
        prompt = ambient_prompts.get(environment_type, f"{environment_type} environment ambience")
        
        try:
            result = await provider.generate(
                prompt=prompt,
                duration=30.0,  # Longer for looping
                filename_prefix=f"ambient_{environment_type}",
            )
            
            if result.success:
                self._stats["sfx_generated"] += 1
                self._stats["total_audio_files"] += 1
                self._stats["total_duration_seconds"] += 30.0
                
                return AgentResult(
                    success=True,
                    data={"ambient_path": result.audio_path, "environment": environment_type},
                )
            else:
                return AgentResult(
                    success=False,
                    error=result.error,
                )
                
        except Exception as e:
            return AgentResult(
                success=False,
                error=str(e),
            )
    
    async def generate_bgm_for_mood(
        self,
        mood: MusicMood,
        location_name: str = "",
        duration: float = 120.0,
        style: str = "orchestral",
    ) -> AgentResult:
        """
        Generate background music for a specific mood.
        
        Args:
            mood: Music mood preset
            location_name: Optional location context
            duration: Duration in seconds
            style: Music style (orchestral, piano, electronic, etc.)
            
        Returns:
            AgentResult with BGM path
        """
        if not self._sound_config.enabled:
            return AgentResult(
                success=True,
                data={"bgm_path": ""},
                metadata={"skipped": True}
            )
        
        provider = await self._get_music_provider()
        
        logger.info(f"Generating BGM: {mood.value} mood for {location_name or 'general use'}")
        
        try:
            # Use provider's mood-based generation if available
            if hasattr(provider, 'generate_bgm'):
                result = await provider.generate_bgm(
                    mood=mood,
                    location_name=location_name,
                    duration=duration,
                )
            else:
                # Fall back to generic generation
                mood_prompts = {
                    MusicMood.CALM: "calm relaxing ambient music, peaceful",
                    MusicMood.TENSE: "tense suspenseful music, building tension",
                    MusicMood.HAPPY: "upbeat cheerful music, joyful",
                    MusicMood.SAD: "melancholic sad music, emotional",
                    MusicMood.MYSTERIOUS: "mysterious enigmatic music, ethereal",
                    MusicMood.ROMANTIC: "romantic gentle music, heartfelt",
                    MusicMood.ACTION: "action packed intense music, exciting",
                    MusicMood.EPIC: "epic orchestral music, grand heroic",
                }
                prompt = mood_prompts.get(mood, "ambient game music")
                if location_name:
                    prompt = f"music for {location_name}, {prompt}"
                prompt += f", {style} style, video game soundtrack, loopable"
                
                result = await provider.generate(
                    prompt=prompt,
                    duration=duration,
                    filename_prefix=f"bgm_{mood.value}_{provider._safe_filename(location_name)}",
                )
            
            if result.success:
                self._stats["music_tracks_generated"] += 1
                self._stats["total_audio_files"] += 1
                self._stats["total_duration_seconds"] += duration
                self._stats["estimated_cost_usd"] += result.cost_estimate_usd
                
                return AgentResult(
                    success=True,
                    data={
                        "bgm_path": result.audio_path,
                        "mood": mood.value,
                        "duration": duration,
                    },
                )
            else:
                self._stats["failed_generations"] += 1
                return AgentResult(
                    success=False,
                    error=result.error,
                )
                
        except Exception as e:
            self._stats["failed_generations"] += 1
            return AgentResult(
                success=False,
                error=str(e),
            )
    
    async def generate_location_bgm(
        self,
        location_id: str,
        location_name: str,
        mood: str = "calm",
        environment_type: str = "interior",
    ) -> AgentResult:
        """
        Generate BGM for a specific location.
        
        Args:
            location_id: Location identifier
            location_name: Location display name
            mood: Mood string
            environment_type: Environment type for style hints
            
        Returns:
            AgentResult with LocationAssets updated with BGM
        """
        try:
            music_mood = MusicMood(mood.lower())
        except ValueError:
            music_mood = MusicMood.CALM
        
        # Determine style based on environment
        style_map = {
            "interior": "ambient",
            "exterior": "orchestral",
            "dungeon": "dark ambient",
            "castle": "medieval",
            "forest": "nature inspired",
            "city": "urban electronic",
            "fantasy": "fantasy orchestral",
        }
        style = style_map.get(environment_type, "orchestral")
        
        result = await self.generate_bgm_for_mood(
            mood=music_mood,
            location_name=location_name,
            style=style,
        )
        
        if result.success:
            return AgentResult(
                success=True,
                data={
                    "location_id": location_id,
                    "bgm_path": result.data.get("bgm_path", ""),
                    "bgm_mood": mood,
                },
            )
        
        return result
    
    async def generate_all_sound_assets(
        self,
        locations: List[Dict[str, Any]],
        story_setting: str = "fantasy",
    ) -> AgentResult:
        """
        Generate all sound assets for a Visual Novel.
        
        Args:
            locations: List of location data dicts
            story_setting: Story setting for style hints
            
        Returns:
            AgentResult with all sound assets
        """
        logger.info(f"Starting bulk audio generation for {len(locations)} locations")
        
        results = {
            "ui_sfx": {},
            "combat_sfx": {},
            "location_bgm": {},
            "ambient_sfx": {},
            "theme_music": {},
        }
        
        # Generate UI sound effects
        logger.info("Generating UI sound effects...")
        ui_result = await self.generate_ui_sfx()
        if ui_result.success:
            results["ui_sfx"] = ui_result.data
        
        # Generate combat sound effects
        logger.info("Generating combat sound effects...")
        combat_result = await self.generate_combat_sfx()
        if combat_result.success:
            results["combat_sfx"] = combat_result.data
        
        # Generate theme music
        logger.info("Generating theme music...")
        theme_result = await self.generate_bgm_for_mood(
            mood=MusicMood.EPIC,
            location_name="main theme",
            duration=180.0,  # 3 minutes
        )
        if theme_result.success:
            results["theme_music"]["main"] = theme_result.data.get("bgm_path", "")
        
        # Generate menu music
        menu_result = await self.generate_bgm_for_mood(
            mood=MusicMood.CALM,
            location_name="menu",
            duration=120.0,
        )
        if menu_result.success:
            results["theme_music"]["menu"] = menu_result.data.get("bgm_path", "")
        
        # Generate battle music
        battle_result = await self.generate_bgm_for_mood(
            mood=MusicMood.ACTION,
            location_name="battle",
            duration=120.0,
        )
        if battle_result.success:
            results["theme_music"]["battle"] = battle_result.data.get("bgm_path", "")
        
        # Generate BGM for each location (with rate limiting)
        max_concurrent = self._sound_config.max_concurrent_generations
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def generate_loc_bgm_with_semaphore(loc: Dict[str, Any]):
            async with semaphore:
                return await self.generate_location_bgm(
                    location_id=loc.get("id", ""),
                    location_name=loc.get("name", ""),
                    mood=loc.get("mood", "calm"),
                    environment_type=loc.get("environment_type", "interior"),
                )
        
        logger.info(f"Generating BGM for {len(locations)} locations...")
        loc_tasks = [generate_loc_bgm_with_semaphore(loc) for loc in locations]
        loc_results = await asyncio.gather(*loc_tasks, return_exceptions=True)
        
        for loc, result in zip(locations, loc_results):
            if isinstance(result, Exception):
                logger.error(f"BGM generation failed for {loc.get('name')}: {result}")
            elif result.success:
                results["location_bgm"][loc.get("id", "")] = result.data
        
        logger.info(f"Audio generation complete. Stats: {self._stats}")
        
        return AgentResult(
            success=True,
            data=results,
            metadata={
                "stats": self._stats.copy(),
            }
        )
    
    def get_stats(self) -> Dict[str, Any]:
        """Get generation statistics."""
        return self._stats.copy()
    
    async def _process_response(self, response, context: Dict[str, Any]) -> Optional[Any]:
        """Process LLM response (not used for direct generation)."""
        return None


# Convenience function for standalone usage
async def generate_visual_novel_audio(
    locations: List[Dict[str, Any]],
    story_setting: str = "fantasy",
) -> Dict[str, Any]:
    """
    Convenience function to generate all VN audio assets.
    
    Args:
        locations: Location data list with id, name, mood, environment_type
        story_setting: Genre/setting for style hints
        
    Returns:
        Dictionary with all generated audio assets
    """
    async with SoundGeneratorAgent() as agent:
        result = await agent.generate_all_sound_assets(
            locations=locations,
            story_setting=story_setting,
        )
        return result.data if result.success else {}

