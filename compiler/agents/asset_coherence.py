"""
Asset Coherence Agent for Visual Novel style consistency.

Ensures visual and audio coherence across all generated assets:
- Maintains consistent art style
- Creates style guides from story analysis
- Validates asset quality
- Maps audio moods to scene tones
"""

import asyncio
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Dict, Any, List

from compiler.agents.base import BaseAgent, AgentResult
from compiler.config import get_config, CompilerConfig
from compiler.llm.client import LLMClient
from compiler.llm.response_parser import extract_json
from compiler.schemas.game_schema import (
    AssetManifest,
    CharacterAssets,
    LocationAssets,
    UIAssets,
    SoundAssets,
)

# Import logging with fallback
try:
    from compiler.logging_config import get_logger
    logger = get_logger(__name__)
except ImportError:
    import logging
    logger = logging.getLogger(__name__)


@dataclass
class StyleGuide:
    """Visual style guide for consistent asset generation."""
    art_style: str = "anime"
    color_palette: List[str] = field(default_factory=list)
    style_prompt: str = ""
    negative_prompt: str = ""
    
    # Character style
    character_style_tags: List[str] = field(default_factory=list)
    character_proportions: str = "standard anime proportions"
    eye_style: str = "large expressive anime eyes"
    
    # Background style
    background_style_tags: List[str] = field(default_factory=list)
    environment_detail_level: str = "detailed"
    lighting_preference: str = "dramatic anime lighting"
    
    # Audio style
    music_genre: str = "orchestral"
    sfx_style: str = "clean digital"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "art_style": self.art_style,
            "color_palette": self.color_palette,
            "style_prompt": self.style_prompt,
            "negative_prompt": self.negative_prompt,
            "character_style_tags": self.character_style_tags,
            "character_proportions": self.character_proportions,
            "eye_style": self.eye_style,
            "background_style_tags": self.background_style_tags,
            "environment_detail_level": self.environment_detail_level,
            "lighting_preference": self.lighting_preference,
            "music_genre": self.music_genre,
            "sfx_style": self.sfx_style,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StyleGuide":
        """Create from dictionary."""
        return cls(
            art_style=data.get("art_style", "anime"),
            color_palette=data.get("color_palette", []),
            style_prompt=data.get("style_prompt", ""),
            negative_prompt=data.get("negative_prompt", ""),
            character_style_tags=data.get("character_style_tags", []),
            character_proportions=data.get("character_proportions", ""),
            eye_style=data.get("eye_style", ""),
            background_style_tags=data.get("background_style_tags", []),
            environment_detail_level=data.get("environment_detail_level", ""),
            lighting_preference=data.get("lighting_preference", ""),
            music_genre=data.get("music_genre", "orchestral"),
            sfx_style=data.get("sfx_style", "clean digital"),
        )


@dataclass
class MoodMapping:
    """Mapping between scene moods and audio/visual settings."""
    scene_mood: str
    music_mood: str
    lighting: str
    color_temperature: str  # warm, cool, neutral
    intensity: float  # 0.0 to 1.0


class AssetCoherenceAgent(BaseAgent):
    """
    Agent for ensuring asset coherence across a Visual Novel.
    
    Analyzes story content to create style guides and validates
    that generated assets maintain consistency.
    """
    
    DEFAULT_MOOD_MAPPINGS = [
        MoodMapping("peaceful", "calm", "soft daylight", "warm", 0.3),
        MoodMapping("tense", "tense", "dramatic shadows", "cool", 0.8),
        MoodMapping("romantic", "romantic", "golden hour", "warm", 0.5),
        MoodMapping("mysterious", "mysterious", "dim atmospheric", "cool", 0.6),
        MoodMapping("action", "action", "dynamic contrast", "neutral", 0.9),
        MoodMapping("sad", "sad", "overcast muted", "cool", 0.4),
        MoodMapping("happy", "happy", "bright sunny", "warm", 0.5),
        MoodMapping("scary", "horror", "dark ominous", "cool", 0.8),
        MoodMapping("neutral", "calm", "natural lighting", "neutral", 0.4),
    ]
    
    # Style presets based on story settings
    SETTING_STYLES = {
        "fantasy": {
            "art_style": "anime",
            "style_prompt": "fantasy anime style, magical atmosphere, vibrant colors",
            "music_genre": "fantasy orchestral",
            "color_palette": ["#6B4C9A", "#4A8FE7", "#F4D03F", "#2ECC71", "#E74C3C"],
        },
        "sci-fi": {
            "art_style": "anime",
            "style_prompt": "sci-fi anime style, futuristic, neon lights, cyberpunk influences",
            "music_genre": "electronic cinematic",
            "color_palette": ["#00FFFF", "#FF00FF", "#1A1A2E", "#0F3460", "#E94560"],
        },
        "modern": {
            "art_style": "anime",
            "style_prompt": "modern anime style, realistic backgrounds, slice of life",
            "music_genre": "piano ambient",
            "color_palette": ["#F8F9FA", "#6C757D", "#FF6B6B", "#4ECDC4", "#45B7D1"],
        },
        "historical": {
            "art_style": "anime",
            "style_prompt": "historical anime style, period accurate, elegant",
            "music_genre": "classical orchestral",
            "color_palette": ["#8B4513", "#DEB887", "#CD853F", "#F5DEB3", "#800020"],
        },
        "horror": {
            "art_style": "anime",
            "style_prompt": "dark anime style, atmospheric horror, unsettling",
            "music_genre": "dark ambient",
            "color_palette": ["#1A1A1A", "#2D2D2D", "#8B0000", "#4A0000", "#2F4F4F"],
        },
        "romance": {
            "art_style": "anime",
            "style_prompt": "shoujo anime style, soft colors, romantic atmosphere, sparkles",
            "music_genre": "romantic piano",
            "color_palette": ["#FFB6C1", "#FFC0CB", "#FF69B4", "#DB7093", "#C71585"],
        },
    }
    
    def __init__(
        self,
        config: Optional[CompilerConfig] = None,
        llm_client: Optional[LLMClient] = None,
        **kwargs
    ):
        """
        Initialize the Asset Coherence Agent.
        
        Args:
            config: Compiler configuration
            llm_client: LLM client for analysis
            **kwargs: Additional base agent options
        """
        super().__init__(llm_client=llm_client, **kwargs)
        self.config = config or get_config()
        
        self._style_guide: Optional[StyleGuide] = None
        self._mood_mappings: Dict[str, MoodMapping] = {
            m.scene_mood: m for m in self.DEFAULT_MOOD_MAPPINGS
        }
    
    @property
    def agent_name(self) -> str:
        return "asset_coherence"
    
    def _get_default_prompt(self) -> str:
        """Get default system prompt for LLM analysis."""
        return """You are an art director for visual novels. Your role is to:
1. Analyze story content to determine appropriate visual styles
2. Create consistent style guides for character and background art
3. Map emotional tones to appropriate audio moods
4. Ensure visual coherence across all generated assets

Always respond with valid JSON containing your analysis and recommendations."""
    
    async def analyze_story_for_style(
        self,
        story_title: str,
        story_setting: str,
        story_summary: str,
        characters: List[Dict[str, Any]],
        locations: List[Dict[str, Any]],
    ) -> AgentResult:
        """
        Analyze story content to generate a cohesive style guide.
        
        Args:
            story_title: Title of the story
            story_setting: Genre/setting (fantasy, sci-fi, etc.)
            story_summary: Brief summary of the story
            characters: List of character data
            locations: List of location data
            
        Returns:
            AgentResult with StyleGuide
        """
        logger.info(f"Analyzing story for style guide: {story_title}")
        
        # Start with preset if available
        preset = self.SETTING_STYLES.get(story_setting.lower(), self.SETTING_STYLES["fantasy"])
        
        # Build style guide from preset
        style_guide = StyleGuide(
            art_style=preset["art_style"],
            style_prompt=preset["style_prompt"],
            color_palette=preset["color_palette"],
            music_genre=preset["music_genre"],
            negative_prompt="low quality, blurry, distorted, bad anatomy, text, watermark",
        )
        
        # Analyze with LLM for more specific recommendations
        try:
            char_summaries = [f"- {c.get('name', 'Unknown')}: {c.get('description', '')[:100]}" 
                           for c in characters[:10]]
            loc_summaries = [f"- {l.get('name', 'Unknown')}: {l.get('description', '')[:100]}" 
                          for l in locations[:10]]
            
            prompt = f"""Analyze this visual novel story and provide art direction:

STORY: {story_title}
SETTING: {story_setting}
SUMMARY: {story_summary[:500]}

MAIN CHARACTERS:
{chr(10).join(char_summaries)}

KEY LOCATIONS:
{chr(10).join(loc_summaries)}

Based on this content, provide a JSON response with:
{{
    "recommended_art_style": "specific anime sub-style recommendation",
    "color_palette": ["#hex1", "#hex2", "#hex3", "#hex4", "#hex5"],
    "character_style_tags": ["tag1", "tag2", "tag3"],
    "background_style_tags": ["tag1", "tag2", "tag3"],
    "lighting_preference": "description of lighting style",
    "music_genre": "recommended music genre",
    "overall_mood": "description of visual mood",
    "style_prompt_addition": "additional prompt text for consistency"
}}"""

            result = await self.execute({"prompt": prompt})
            
            if result.success and result.data:
                data = result.data
                # Update style guide with LLM recommendations
                if data.get("color_palette"):
                    style_guide.color_palette = data["color_palette"]
                if data.get("character_style_tags"):
                    style_guide.character_style_tags = data["character_style_tags"]
                if data.get("background_style_tags"):
                    style_guide.background_style_tags = data["background_style_tags"]
                if data.get("lighting_preference"):
                    style_guide.lighting_preference = data["lighting_preference"]
                if data.get("music_genre"):
                    style_guide.music_genre = data["music_genre"]
                if data.get("style_prompt_addition"):
                    style_guide.style_prompt += f", {data['style_prompt_addition']}"
                    
        except Exception as e:
            logger.warning(f"LLM analysis failed, using preset: {e}")
        
        self._style_guide = style_guide
        
        return AgentResult(
            success=True,
            data=style_guide,
            metadata={"setting": story_setting, "preset_used": story_setting.lower() in self.SETTING_STYLES}
        )
    
    def get_style_guide(self) -> Optional[StyleGuide]:
        """Get the current style guide."""
        return self._style_guide
    
    def get_character_generation_prompt(
        self,
        character_name: str,
        character_description: str,
        expression: str = "neutral",
    ) -> str:
        """
        Get a style-consistent prompt for character generation.
        
        Args:
            character_name: Character's name
            character_description: Physical description
            expression: Expression to generate
            
        Returns:
            Complete prompt string
        """
        if not self._style_guide:
            base_prompt = "anime style visual novel character sprite"
        else:
            style_tags = ", ".join(self._style_guide.character_style_tags) if self._style_guide.character_style_tags else ""
            base_prompt = f"{self._style_guide.art_style} style, {self._style_guide.style_prompt}, {style_tags}"
        
        return f"""{base_prompt}, {character_description}, {expression} expression, 
{character_name}, upper body portrait, transparent background, high quality character art"""
    
    def get_background_generation_prompt(
        self,
        location_name: str,
        location_description: str,
        time_of_day: str = "day",
        mood: str = "neutral",
    ) -> str:
        """
        Get a style-consistent prompt for background generation.
        
        Args:
            location_name: Location's name
            location_description: Description
            time_of_day: Time of day
            mood: Scene mood
            
        Returns:
            Complete prompt string
        """
        if not self._style_guide:
            base_prompt = "anime style visual novel background"
        else:
            style_tags = ", ".join(self._style_guide.background_style_tags) if self._style_guide.background_style_tags else ""
            base_prompt = f"{self._style_guide.art_style} style background, {self._style_guide.style_prompt}, {style_tags}"
        
        # Get mood mapping for lighting
        mood_map = self._mood_mappings.get(mood, self._mood_mappings["neutral"])
        
        return f"""{base_prompt}, {location_description}, {mood_map.lighting}, 
{time_of_day}, {location_name}, wide shot, no characters, detailed environment art"""
    
    def get_mood_for_scene(self, scene_mood: str) -> MoodMapping:
        """
        Get the appropriate mood mapping for a scene.
        
        Args:
            scene_mood: Scene's emotional mood
            
        Returns:
            MoodMapping with audio and visual settings
        """
        return self._mood_mappings.get(
            scene_mood.lower(),
            self._mood_mappings["neutral"]
        )
    
    def add_mood_mapping(self, mapping: MoodMapping) -> None:
        """Add a custom mood mapping."""
        self._mood_mappings[mapping.scene_mood] = mapping
    
    async def validate_asset_coherence(
        self,
        character_assets: Dict[str, CharacterAssets],
        location_assets: Dict[str, LocationAssets],
    ) -> AgentResult:
        """
        Validate that generated assets maintain style coherence.
        
        This is a placeholder for future image analysis capabilities.
        Currently returns basic validation based on file existence.
        
        Args:
            character_assets: Generated character assets
            location_assets: Generated location assets
            
        Returns:
            AgentResult with validation results
        """
        logger.info("Validating asset coherence...")
        
        issues = []
        warnings = []
        
        # Check character assets
        for char_id, assets in character_assets.items():
            if not assets.portrait_neutral:
                issues.append(f"Character {char_id} missing neutral portrait")
            
            # Check if files exist
            for expr in ["neutral", "happy", "sad", "angry"]:
                path = getattr(assets, f"portrait_{expr}", "")
                if path and not Path(path).exists():
                    warnings.append(f"Character {char_id} {expr} portrait file not found: {path}")
        
        # Check location assets
        for loc_id, assets in location_assets.items():
            if not assets.background_default and not assets.background_day:
                issues.append(f"Location {loc_id} missing default background")
            
            # Check if files exist
            for variant in ["default", "day", "night"]:
                path = getattr(assets, f"background_{variant}", "")
                if path and not Path(path).exists():
                    warnings.append(f"Location {loc_id} {variant} background file not found: {path}")
        
        success = len(issues) == 0
        
        return AgentResult(
            success=success,
            data={
                "valid": success,
                "issues": issues,
                "warnings": warnings,
                "characters_validated": len(character_assets),
                "locations_validated": len(location_assets),
            },
            error="; ".join(issues) if issues else None,
        )
    
    def create_asset_manifest(
        self,
        story_id: str,
        character_assets: Dict[str, CharacterAssets],
        location_assets: Dict[str, LocationAssets],
        ui_assets: UIAssets,
        sound_assets: SoundAssets,
        total_images: int = 0,
        total_audio: int = 0,
        generation_cost: float = 0.0,
    ) -> AssetManifest:
        """
        Create a complete asset manifest for the story.
        
        Args:
            story_id: Story identifier
            character_assets: All character assets
            location_assets: All location assets
            ui_assets: UI assets
            sound_assets: Sound assets
            total_images: Total images generated
            total_audio: Total audio files generated
            generation_cost: Estimated generation cost
            
        Returns:
            Complete AssetManifest
        """
        from datetime import datetime
        
        manifest = AssetManifest(
            story_id=story_id,
            generated_at=datetime.now().isoformat(),
            characters=character_assets,
            locations=location_assets,
            ui=ui_assets,
            sounds=sound_assets,
            art_style=self._style_guide.art_style if self._style_guide else "anime",
            style_prompt=self._style_guide.style_prompt if self._style_guide else "",
            color_palette=self._style_guide.color_palette if self._style_guide else [],
            total_images=total_images,
            total_audio=total_audio,
            generation_cost_usd=generation_cost,
        )
        
        return manifest
    
    async def _process_response(self, response, context: Dict[str, Any]) -> Optional[Any]:
        """Process LLM response."""
        if response and response.content:
            return extract_json(response.content)
        return None


# Convenience function
def create_style_guide_for_setting(setting: str) -> StyleGuide:
    """
    Create a style guide based on story setting.
    
    Args:
        setting: Story setting (fantasy, sci-fi, modern, etc.)
        
    Returns:
        StyleGuide configured for the setting
    """
    preset = AssetCoherenceAgent.SETTING_STYLES.get(
        setting.lower(),
        AssetCoherenceAgent.SETTING_STYLES["fantasy"]
    )
    
    return StyleGuide(
        art_style=preset["art_style"],
        style_prompt=preset["style_prompt"],
        color_palette=preset["color_palette"],
        music_genre=preset["music_genre"],
        negative_prompt="low quality, blurry, distorted, bad anatomy, text, watermark",
    )

