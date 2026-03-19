"""
Image Generator Agent for Visual Novel asset generation.

Generates:
- Character sprites with multiple expressions
- Scene backgrounds
- UI assets
- CG illustrations

Uses multiple AI providers with fallback support.
"""

import asyncio
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Dict, Any, List

from compiler.agents.base import BaseAgent, AgentResult
from compiler.config import get_config, CompilerConfig
from compiler.providers.image_providers import (
    ImageProvider,
    ImageGenerationResult,
    ImageStyle,
    get_image_provider,
)
from compiler.schemas.game_schema import CharacterAssets, LocationAssets, UIAssets
from compiler.utils.image_postprocessing import postprocess_character_sprite

# Import logging with fallback
try:
    from compiler.logging_config import get_logger
    logger = get_logger(__name__)
except ImportError:
    import logging
    logger = logging.getLogger(__name__)


@dataclass
class CharacterSpriteSet:
    """Complete set of sprites for a character."""
    character_id: str
    character_name: str
    expressions: Dict[str, str] = field(default_factory=dict)  # expression -> path
    generation_prompts: Dict[str, str] = field(default_factory=dict)
    generation_metadata: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    failed_expressions: List[str] = field(default_factory=list)


@dataclass
class BackgroundSet:
    """Complete set of backgrounds for a location."""
    location_id: str
    location_name: str
    variants: Dict[str, str] = field(default_factory=dict)  # variant -> path
    generation_prompts: Dict[str, str] = field(default_factory=dict)
    generation_metadata: Dict[str, Dict[str, Any]] = field(default_factory=dict)


class ImageGeneratorAgent(BaseAgent):
    """
    Agent for generating Visual Novel image assets.
    
    Generates consistent character sprites and backgrounds using
    AI image generation with style coherence.
    """
    
    def __init__(
        self,
        config: Optional[CompilerConfig] = None,
        **kwargs
    ):
        """
        Initialize the Image Generator Agent.
        
        Args:
            config: Compiler configuration (uses global if not provided)
            **kwargs: Additional base agent options
        """
        super().__init__(**kwargs)
        self.config = config or get_config()
        self._image_config = self.config.image_gen
        
        # Initialize providers
        self._primary_provider: Optional[ImageProvider] = None
        self._fallback_provider: Optional[ImageProvider] = None
        
        # Style guide for consistency
        self._style_guide: Dict[str, Any] = {}
        self._art_style = ImageStyle.ANIME
        
        # Generation statistics
        self._stats = {
            "characters_generated": 0,
            "backgrounds_generated": 0,
            "total_images": 0,
            "failed_generations": 0,
            "estimated_cost_usd": 0.0,
        }
    
    @property
    def agent_name(self) -> str:
        return "image_generator"
    
    async def _get_provider(self, use_fallback: bool = False) -> ImageProvider:
        """Get the appropriate image provider."""
        provider_name = self._image_config.fallback_provider if use_fallback else self._image_config.provider

        if use_fallback:
            if self._fallback_provider is None:
                self._fallback_provider = get_image_provider(
                    provider_name,
                    self._image_config.output_dir,
                    api_key=self._image_config.get_provider_api_key(provider_name),
                    placeholder_mode=self._image_config.placeholder_mode,
                    **self._get_provider_kwargs(provider_name),
                )
            return self._fallback_provider
        
        if self._primary_provider is None:
            self._primary_provider = get_image_provider(
                provider_name,
                self._image_config.output_dir,
                api_key=self._image_config.get_provider_api_key(provider_name),
                placeholder_mode=self._image_config.placeholder_mode,
                **self._get_provider_kwargs(provider_name),
            )
        return self._primary_provider

    def _get_provider_kwargs(self, provider_name: str) -> Dict[str, Any]:
        """Return provider-specific constructor kwargs from config."""
        provider_name = provider_name.lower()
        if provider_name == "openrouter":
            return {
                "model": self._image_config.openrouter_image_model,
                "app_name": self._image_config.openrouter_app_name,
                "http_referer": self._image_config.openrouter_http_referer,
                "preferred_providers": self._image_config.openrouter_preferred_providers,
                "max_price_prompt": self._image_config.openrouter_max_price_prompt,
                "max_price_completion": self._image_config.openrouter_max_price_completion,
                "max_price_image": self._image_config.openrouter_max_price_image,
                "pricing": self._image_config.get_model_pricing(
                    provider_name,
                    self._image_config.openrouter_image_model,
                ),
            }
        return {}
    
    async def close(self):
        """Close provider connections."""
        if self._primary_provider:
            await self._primary_provider.close()
        if self._fallback_provider:
            await self._fallback_provider.close()
        await super().close()
    
    def set_style_guide(
        self,
        art_style: str = "anime",
        color_palette: List[str] = None,
        style_prompt: str = "",
        **kwargs
    ) -> None:
        """
        Set the style guide for consistent generation.
        
        Args:
            art_style: Art style preset (anime, realistic, etc.)
            color_palette: List of hex colors for the palette
            style_prompt: Additional style instructions
            **kwargs: Additional style parameters
        """
        try:
            self._art_style = ImageStyle(art_style.lower())
        except ValueError:
            self._art_style = ImageStyle.ANIME
        
        self._style_guide = {
            "art_style": art_style,
            "color_palette": color_palette or [],
            "style_prompt": style_prompt or self._image_config.art_style_prompt,
            **kwargs
        }
        
        logger.info(f"Style guide set: {art_style} style")

    @staticmethod
    def _merge_references(*reference_sets: Any) -> List[Any]:
        """Merge reference lists while preserving order and avoiding duplicates."""
        merged: List[Any] = []
        seen: set[str] = set()
        for reference_set in reference_sets:
            for reference in reference_set or []:
                marker = str(reference)
                if marker in seen:
                    continue
                seen.add(marker)
                merged.append(reference)
        return merged

    @staticmethod
    def _build_asset_provenance(
        result: ImageGenerationResult,
        logical_key: str,
        asset_type: str,
        **extra: Any,
    ) -> Dict[str, Any]:
        """Normalize provider result metadata into a manifest-friendly structure."""
        metadata = dict(result.metadata or {})
        return {
            "logical_key": logical_key,
            "asset_type": asset_type,
            "path": result.image_path or "",
            "provider": result.provider,
            "placeholder": bool(metadata.get("placeholder", False)),
            "model": metadata.get("model", ""),
            "generation_time_ms": result.generation_time_ms,
            "cost_estimate_usd": result.cost_estimate_usd,
            "references_used": metadata.get("references_used", 0),
            "usage": metadata.get("usage", {}),
            **extra,
        }

    @staticmethod
    def _merge_asset_provenance(
        destination: Dict[str, Dict[str, Any]],
        records: Dict[str, Dict[str, Any]],
    ) -> None:
        """Merge provenance records using their logical keys as the canonical map key."""
        for fallback_key, metadata in (records or {}).items():
            if not isinstance(metadata, dict):
                continue
            logical_key = str(metadata.get("logical_key") or fallback_key).strip()
            if not logical_key:
                continue
            destination[logical_key] = metadata

    def _postprocess_character_result(
        self,
        result: ImageGenerationResult,
        character_id: str,
        expression: str,
    ) -> Dict[str, Any]:
        """Clean and normalize a live-generated sprite before persisting it."""
        if not result.success or not result.image_path:
            return {}

        metadata = dict(result.metadata or {})
        if metadata.get("placeholder"):
            return {}

        try:
            processed = postprocess_character_sprite(result.image_path)
            result.image_path = str(processed.output_path)
            result.metadata = {
                **metadata,
                **processed.metadata,
                "source_image_path": processed.metadata.get("source_path", result.image_path),
            }
            logger.debug(
                "Post-processed sprite for %s:%s using %s",
                character_id,
                expression,
                processed.metadata.get("removal_method", "unknown"),
            )
            return processed.metadata
        except Exception as exc:
            logger.warning(
                "Sprite post-processing failed for %s:%s: %s",
                character_id,
                expression,
                exc,
            )
            result.metadata = {
                **metadata,
                "postprocess_error": str(exc),
            }
            return {}
    
    async def generate_character_sprites(
        self,
        character_id: str,
        character_name: str,
        character_description: str,
        expressions: List[str] = None,
        **kwargs
    ) -> AgentResult:
        """
        Generate all expression sprites for a character.
        
        Args:
            character_id: Unique character identifier
            character_name: Character's display name
            character_description: Physical description of character
            expressions: List of expressions to generate (uses default if None)
            **kwargs: Additional options
            
        Returns:
            AgentResult with CharacterAssets data
        """
        if not self._image_config.enabled:
            return AgentResult(
                success=True,
                data=CharacterAssets(
                    character_id=character_id,
                    name=character_name,
                    appearance_description=character_description,
                ),
                metadata={"skipped": True, "reason": "Image generation disabled"}
            )
        
        expressions = expressions or self._image_config.character_expressions
        sprite_set = CharacterSpriteSet(
            character_id=character_id,
            character_name=character_name,
        )
        merged_references = self._merge_references(kwargs.get("story_references"), kwargs.get("references"))
        
        provider = await self._get_provider()
        
        logger.info(f"Generating {len(expressions)} sprites for character: {character_name}")
        
        # Create output directory for this character
        char_dir = self._image_config.output_dir / "characters" / character_id
        char_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate each expression
        for expression in expressions:
            try:
                result = await provider.generate_character_sprite(
                    character_name=character_name,
                    character_description=character_description,
                    expression=expression,
                    style=self._art_style,
                    output_dir=char_dir,
                    references=merged_references,
                )
                
                if result.success:
                    postprocess_metadata = self._postprocess_character_result(
                        result,
                        character_id=character_id,
                        expression=expression,
                    )
                    sprite_set.expressions[expression] = result.image_path
                    sprite_set.generation_prompts[expression] = result.prompt_used
                    sprite_set.generation_metadata[expression] = self._build_asset_provenance(
                        result,
                        logical_key=f"character:{character_id}:{expression}",
                        asset_type="character_expression",
                        expression=expression,
                        character_id=character_id,
                        **postprocess_metadata,
                    )
                    self._stats["total_images"] += 1
                    self._stats["estimated_cost_usd"] += result.cost_estimate_usd
                    logger.debug(f"  Generated {expression} expression")
                else:
                    # Try fallback provider
                    logger.warning(f"Primary failed for {expression}, trying fallback...")
                    fallback = await self._get_provider(use_fallback=True)
                    result = await fallback.generate_character_sprite(
                        character_name=character_name,
                        character_description=character_description,
                        expression=expression,
                        style=self._art_style,
                        output_dir=char_dir,
                        references=merged_references,
                    )
                    
                    if result.success:
                        postprocess_metadata = self._postprocess_character_result(
                            result,
                            character_id=character_id,
                            expression=expression,
                        )
                        sprite_set.expressions[expression] = result.image_path
                        sprite_set.generation_prompts[expression] = result.prompt_used
                        sprite_set.generation_metadata[expression] = self._build_asset_provenance(
                            result,
                            logical_key=f"character:{character_id}:{expression}",
                            asset_type="character_expression",
                            expression=expression,
                            character_id=character_id,
                            **postprocess_metadata,
                        )
                        self._stats["total_images"] += 1
                        self._stats["estimated_cost_usd"] += result.cost_estimate_usd
                    else:
                        sprite_set.failed_expressions.append(expression)
                        self._stats["failed_generations"] += 1
                        logger.error(f"  Failed to generate {expression}: {result.error}")
                
            except Exception as e:
                sprite_set.failed_expressions.append(expression)
                self._stats["failed_generations"] += 1
                logger.error(f"  Exception generating {expression}: {e}")
        
        self._stats["characters_generated"] += 1
        
        # Build CharacterAssets
        assets = CharacterAssets(
            character_id=character_id,
            name=character_name,
            portrait_neutral=sprite_set.expressions.get("neutral", ""),
            portrait_happy=sprite_set.expressions.get("happy", ""),
            portrait_sad=sprite_set.expressions.get("sad", ""),
            portrait_angry=sprite_set.expressions.get("angry", ""),
            portrait_surprised=sprite_set.expressions.get("surprised", ""),
            portrait_thinking=sprite_set.expressions.get("thinking", ""),
            portrait_embarrassed=sprite_set.expressions.get("embarrassed", ""),
            additional_expressions={
                k: v for k, v in sprite_set.expressions.items()
                if k not in ["neutral", "happy", "sad", "angry", "surprised", "thinking", "embarrassed"]
            },
            appearance_description=character_description,
        )
        
        success = len(sprite_set.failed_expressions) < len(expressions)
        
        return AgentResult(
            success=success,
            data=assets,
            error=f"Failed expressions: {sprite_set.failed_expressions}" if sprite_set.failed_expressions else None,
            metadata={
                "sprites_generated": len(sprite_set.expressions),
                "sprites_failed": len(sprite_set.failed_expressions),
                "prompts": sprite_set.generation_prompts,
                "asset_provenance": sprite_set.generation_metadata,
                "used_placeholder_images": any(
                    item.get("placeholder", False)
                    for item in sprite_set.generation_metadata.values()
                ),
            }
        )
    
    async def generate_location_backgrounds(
        self,
        location_id: str,
        location_name: str,
        location_description: str,
        variants: List[str] = None,
        moods: List[str] = None,
        **kwargs
    ) -> AgentResult:
        """
        Generate background images for a location.
        
        Args:
            location_id: Unique location identifier
            location_name: Location's display name
            location_description: Description of the location
            variants: Time-of-day variants to generate (day, night, evening, etc.)
            moods: Mood variants to generate
            **kwargs: Additional options
            
        Returns:
            AgentResult with LocationAssets data
        """
        if not self._image_config.enabled:
            return AgentResult(
                success=True,
                data=LocationAssets(
                    location_id=location_id,
                    name=location_name,
                    setting_description=location_description,
                ),
                metadata={"skipped": True, "reason": "Image generation disabled"}
            )
        
        variants = variants or ["default", "day", "night", "evening"]
        bg_set = BackgroundSet(
            location_id=location_id,
            location_name=location_name,
        )
        merged_references = self._merge_references(kwargs.get("story_references"), kwargs.get("references"))
        
        provider = await self._get_provider()
        
        logger.info(f"Generating {len(variants)} backgrounds for location: {location_name}")
        
        # Create output directory
        loc_dir = self._image_config.output_dir / "backgrounds" / location_id
        loc_dir.mkdir(parents=True, exist_ok=True)
        
        for variant in variants:
            try:
                time_of_day = variant if variant in ["day", "night", "evening", "dawn"] else "day"
                mood = kwargs.get("mood", "neutral")
                
                result = await provider.generate_background(
                    location_name=location_name,
                    location_description=location_description,
                    time_of_day=time_of_day,
                    mood=mood,
                    style=self._art_style,
                    output_dir=loc_dir,
                    references=merged_references,
                )
                
                if result.success:
                    bg_set.variants[variant] = result.image_path
                    bg_set.generation_prompts[variant] = result.prompt_used
                    bg_set.generation_metadata[variant] = self._build_asset_provenance(
                        result,
                        logical_key=f"location:{location_id}:{variant}",
                        asset_type="location_background",
                        variant=variant,
                        location_id=location_id,
                    )
                    self._stats["total_images"] += 1
                    self._stats["estimated_cost_usd"] += result.cost_estimate_usd
                    logger.debug(f"  Generated {variant} background")
                else:
                    # Try fallback
                    fallback = await self._get_provider(use_fallback=True)
                    result = await fallback.generate_background(
                        location_name=location_name,
                        location_description=location_description,
                        time_of_day=time_of_day,
                        mood=mood,
                        style=self._art_style,
                        output_dir=loc_dir,
                        references=merged_references,
                    )
                    
                    if result.success:
                        bg_set.variants[variant] = result.image_path
                        bg_set.generation_metadata[variant] = self._build_asset_provenance(
                            result,
                            logical_key=f"location:{location_id}:{variant}",
                            asset_type="location_background",
                            variant=variant,
                            location_id=location_id,
                        )
                        self._stats["total_images"] += 1
                    else:
                        self._stats["failed_generations"] += 1
                        logger.error(f"  Failed to generate {variant}: {result.error}")
                        
            except Exception as e:
                self._stats["failed_generations"] += 1
                logger.error(f"  Exception generating {variant}: {e}")
        
        self._stats["backgrounds_generated"] += 1
        
        # Build LocationAssets
        assets = LocationAssets(
            location_id=location_id,
            name=location_name,
            background_default=bg_set.variants.get("default", bg_set.variants.get("day", "")),
            background_day=bg_set.variants.get("day", ""),
            background_night=bg_set.variants.get("night", ""),
            background_evening=bg_set.variants.get("evening", ""),
            background_variants={
                k: v for k, v in bg_set.variants.items()
                if k not in ["default", "day", "night", "evening"]
            },
            setting_description=location_description,
        )
        
        return AgentResult(
            success=len(bg_set.variants) > 0,
            data=assets,
            metadata={
                "backgrounds_generated": len(bg_set.variants),
                "prompts": bg_set.generation_prompts,
                "asset_provenance": bg_set.generation_metadata,
                "used_placeholder_images": any(
                    item.get("placeholder", False)
                    for item in bg_set.generation_metadata.values()
                ),
            }
        )
    
    async def generate_ui_assets(
        self,
        story_title: str,
        story_setting: str,
        **kwargs
    ) -> AgentResult:
        """
        Generate UI assets for the Visual Novel.
        
        Args:
            story_title: Title of the story
            story_setting: Setting/genre of the story
            **kwargs: Additional options
            
        Returns:
            AgentResult with UIAssets data
        """
        if not self._image_config.enabled:
            return AgentResult(
                success=True,
                data=UIAssets(),
                metadata={"skipped": True}
            )
        
        provider = await self._get_provider()
        ui_dir = self._image_config.output_dir / "ui"
        ui_dir.mkdir(parents=True, exist_ok=True)
        
        ui_assets = UIAssets()
        title_result: Optional[ImageGenerationResult] = None
        menu_result: Optional[ImageGenerationResult] = None
        
        logger.info(f"Generating UI assets for: {story_title}")
        references = self._merge_references(kwargs.get("references"))
        
        # Generate title background
        try:
            title_result = await provider.generate(
                prompt=f"Visual novel title screen background, {story_setting} theme, "
                       f"atmospheric, dramatic lighting, no text, for game titled {story_title}",
                negative_prompt="text, words, letters, title, logo",
                size="1920x1080",
                style=self._art_style,
                filename_prefix="ui_title_bg",
                references=references,
            )
            
            if title_result.success:
                ui_assets.title_background = title_result.image_path
                self._stats["total_images"] += 1
                self._stats["estimated_cost_usd"] += title_result.cost_estimate_usd
                
        except Exception as e:
            logger.error(f"Failed to generate title background: {e}")
        
        # Generate menu background
        try:
            menu_result = await provider.generate(
                prompt=f"Visual novel menu background, {story_setting} theme, "
                       f"subtle design, blurred background, elegant",
                negative_prompt="text, characters, people",
                size="1920x1080",
                style=self._art_style,
                filename_prefix="ui_menu_bg",
                references=references,
            )
            
            if menu_result.success:
                ui_assets.menu_background = menu_result.image_path
                self._stats["total_images"] += 1
                self._stats["estimated_cost_usd"] += menu_result.cost_estimate_usd
                
        except Exception as e:
            logger.error(f"Failed to generate menu background: {e}")
        
        asset_provenance: Dict[str, Dict[str, Any]] = {}
        if title_result and title_result.success:
            asset_provenance["ui:title_background"] = self._build_asset_provenance(
                title_result,
                logical_key="ui:title_background",
                asset_type="ui_background",
            )
        if menu_result and menu_result.success:
            asset_provenance["ui:menu_background"] = self._build_asset_provenance(
                menu_result,
                logical_key="ui:menu_background",
                asset_type="ui_background",
            )

        return AgentResult(
            success=True,
            data=ui_assets,
            metadata={
                "ui_images_generated": self._stats["total_images"],
                "asset_provenance": asset_provenance,
                "used_placeholder_images": any(
                    item.get("placeholder", False)
                    for item in asset_provenance.values()
                ),
            }
        )
    
    async def generate_cg(
        self,
        scene_id: str,
        scene_description: str,
        characters: List[str],
        mood: str = "neutral",
        **kwargs
    ) -> AgentResult:
        """
        Generate a CG (event illustration) for a special scene.
        
        Args:
            scene_id: Scene identifier
            scene_description: Description of what happens in the scene
            characters: List of character names in the scene
            mood: Emotional mood
            **kwargs: Additional options
            
        Returns:
            AgentResult with CG image path
        """
        if not self._image_config.enabled:
            return AgentResult(
                success=True,
                data={"cg_path": ""},
                metadata={"skipped": True}
            )
        
        provider = await self._get_provider()
        cg_dir = self._image_config.output_dir / "cg"
        cg_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Generating CG for scene: {scene_id}")
        
        try:
            result = await provider.generate_cg(
                scene_description=scene_description,
                characters=characters,
                mood=mood,
                style=self._art_style,
                output_dir=cg_dir,
            )
            
            if result.success:
                self._stats["total_images"] += 1
                self._stats["estimated_cost_usd"] += result.cost_estimate_usd
                
                return AgentResult(
                    success=True,
                    data={"cg_path": result.image_path, "prompt": result.prompt_used},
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
    
    async def generate_all_assets(
        self,
        characters: List[Dict[str, Any]],
        locations: List[Dict[str, Any]],
        story_title: str,
        story_setting: str,
        **kwargs
    ) -> AgentResult:
        """
        Generate all Visual Novel assets for a story.
        
        Args:
            characters: List of character data dicts with id, name, description
            locations: List of location data dicts with id, name, description
            story_title: Story title
            story_setting: Story setting/genre
            **kwargs: Additional options
            
        Returns:
            AgentResult with all generated assets
        """
        logger.info(f"Starting bulk asset generation: {len(characters)} characters, {len(locations)} locations")
        
        all_character_assets: Dict[str, CharacterAssets] = {}
        all_location_assets: Dict[str, LocationAssets] = {}
        asset_provenance: Dict[str, Dict[str, Any]] = {}
        used_placeholder_images = False
        
        # Generate character sprites (can be parallelized with semaphore)
        max_concurrent = self._image_config.max_concurrent_generations
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def generate_char_with_semaphore(char: Dict[str, Any]):
            async with semaphore:
                return await self.generate_character_sprites(
                    character_id=char.get("id", ""),
                    character_name=char.get("name", ""),
                    character_description=char.get("description", ""),
                    expressions=char.get("expressions"),
                    references=char.get("references"),
                    story_references=kwargs.get("story_references"),
                )
        
        # Generate characters
        logger.info("Generating character sprites...")
        char_tasks = [generate_char_with_semaphore(char) for char in characters]
        char_results = await asyncio.gather(*char_tasks, return_exceptions=True)
        
        for char, result in zip(characters, char_results):
            if isinstance(result, Exception):
                logger.error(f"Character generation failed for {char.get('name')}: {result}")
            elif result.success:
                all_character_assets[char.get("id", "")] = result.data
                self._merge_asset_provenance(asset_provenance, result.metadata.get("asset_provenance", {}) or {})
                used_placeholder_images = used_placeholder_images or bool(result.metadata.get("used_placeholder_images"))
        
        # Generate backgrounds
        async def generate_loc_with_semaphore(loc: Dict[str, Any]):
            async with semaphore:
                return await self.generate_location_backgrounds(
                    location_id=loc.get("id", ""),
                    location_name=loc.get("name", ""),
                    location_description=loc.get("description", ""),
                    variants=loc.get("variants"),
                    mood=loc.get("mood", "neutral"),
                    references=loc.get("references"),
                    story_references=kwargs.get("story_references"),
                )
        
        logger.info("Generating location backgrounds...")
        loc_tasks = [generate_loc_with_semaphore(loc) for loc in locations]
        loc_results = await asyncio.gather(*loc_tasks, return_exceptions=True)
        
        for loc, result in zip(locations, loc_results):
            if isinstance(result, Exception):
                logger.error(f"Background generation failed for {loc.get('name')}: {result}")
            elif result.success:
                all_location_assets[loc.get("id", "")] = result.data
                self._merge_asset_provenance(asset_provenance, result.metadata.get("asset_provenance", {}) or {})
                used_placeholder_images = used_placeholder_images or bool(result.metadata.get("used_placeholder_images"))
        
        # Generate UI assets
        logger.info("Generating UI assets...")
        ui_result = await self.generate_ui_assets(
            story_title,
            story_setting,
            references=kwargs.get("story_references"),
        )
        ui_assets = ui_result.data if ui_result.success else UIAssets()
        self._merge_asset_provenance(asset_provenance, ui_result.metadata.get("asset_provenance", {}) or {})
        used_placeholder_images = used_placeholder_images or bool(ui_result.metadata.get("used_placeholder_images"))
        
        logger.info(f"Asset generation complete. Stats: {self._stats}")
        placeholder_image_count = sum(
            1 for metadata in asset_provenance.values()
            if isinstance(metadata, dict) and metadata.get("placeholder")
        )
        
        return AgentResult(
            success=True,
            data={
                "characters": all_character_assets,
                "locations": all_location_assets,
                "ui": ui_assets,
            },
            metadata={
                "stats": self._stats.copy(),
                "asset_provenance": asset_provenance,
                "used_placeholder_images": used_placeholder_images,
                "placeholder_image_count": placeholder_image_count,
                "live_image_count": max(0, len(asset_provenance) - placeholder_image_count),
                "provider": self._image_config.provider,
                "model": self._image_config.openrouter_image_model if self._image_config.provider == "openrouter" else "",
                "style_guide": dict(self._style_guide),
            }
        )
    
    def get_stats(self) -> Dict[str, Any]:
        """Get generation statistics."""
        return self._stats.copy()
    
    async def _process_response(self, response, context: Dict[str, Any]) -> Optional[Any]:
        """Process LLM response (not used for direct generation)."""
        # This agent primarily uses provider APIs, not LLM
        return None


# Convenience function for standalone usage
async def generate_visual_novel_assets(
    characters: List[Dict[str, Any]],
    locations: List[Dict[str, Any]],
    story_title: str,
    story_setting: str = "fantasy",
    art_style: str = "anime",
) -> Dict[str, Any]:
    """
    Convenience function to generate all VN assets.
    
    Args:
        characters: Character data list
        locations: Location data list
        story_title: Title of the story
        story_setting: Genre/setting
        art_style: Art style preset
        
    Returns:
        Dictionary with all generated assets
    """
    async with ImageGeneratorAgent() as agent:
        agent.set_style_guide(art_style=art_style)
        result = await agent.generate_all_assets(
            characters=characters,
            locations=locations,
            story_title=story_title,
            story_setting=story_setting,
        )
        return result.data if result.success else {}

