"""
Image generation provider abstraction for Visual Novel assets.

Supports multiple AI image generation providers:
- DALL-E 3 (OpenAI)
- Stable Diffusion (via Replicate or Stability AI)
- Replicate (various models including anime-focused)

Each provider implements the same interface for consistent usage.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import mimetypes
import os
import re
import struct
import time
import zlib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Dict, Any, List, Literal
from enum import Enum

import aiohttp

# Import logging with fallback
try:
    from compiler.logging_config import get_logger
    logger = get_logger(__name__)
except ImportError:
    import logging
    logger = logging.getLogger(__name__)


class ImageStyle(Enum):
    """Supported image style presets."""
    ANIME = "anime"
    REALISTIC = "realistic"
    PAINTERLY = "painterly"
    PIXEL_ART = "pixel_art"
    WATERCOLOR = "watercolor"
    COMIC = "comic"
    CINEMATIC = "cinematic"


@dataclass
class ImageReference:
    """Provider-agnostic reference image input."""
    source: str
    kind: Literal["path", "url", "data_url"] = "path"
    mime_type: str = "image/png"
    label: Optional[str] = None

    @classmethod
    def from_value(cls, value: str | Path | "ImageReference") -> "ImageReference":
        """Create a normalized reference from a path, URL, or existing object."""
        if isinstance(value, ImageReference):
            return value

        if isinstance(value, Path):
            return cls(source=str(value), kind="path", mime_type=_guess_mime_type(value))

        if isinstance(value, str):
            if value.startswith("data:"):
                mime_type = value.split(";", 1)[0][5:] if ";" in value else "image/png"
                return cls(source=value, kind="data_url", mime_type=mime_type)
            if value.startswith(("http://", "https://")):
                return cls(source=value, kind="url", mime_type=_guess_mime_type(value))
            return cls(source=value, kind="path", mime_type=_guess_mime_type(value))

        raise TypeError(f"Unsupported reference type: {type(value)!r}")

    def as_url(self) -> str:
        """Return a URL or data URL ready for provider payloads."""
        if self.kind in ("url", "data_url"):
            return self.source

        path = Path(self.source)
        data = path.read_bytes()
        encoded = base64.b64encode(data).decode("ascii")
        return f"data:{self.mime_type};base64,{encoded}"


@dataclass
class ImageGenerationRequest:
    """Normalized image-generation request shared across providers."""
    prompt: str
    negative_prompt: str = ""
    references: List[ImageReference] = field(default_factory=list)
    size: str = "1024x1024"
    aspect_ratio: Optional[str] = None
    model: Optional[str] = None
    style: ImageStyle = ImageStyle.ANIME
    provider_options: Dict[str, Any] = field(default_factory=dict)


def _guess_mime_type(value: str | Path) -> str:
    """Best-effort MIME type guessing for image references."""
    mime_type, _ = mimetypes.guess_type(str(value))
    return mime_type or "image/png"


def _parse_size(size: str, default: tuple[int, int] = (1024, 1024)) -> tuple[int, int]:
    """Parse WIDTHxHEIGHT strings safely."""
    try:
        width, height = map(int, size.split("x", 1))
        return max(width, 1), max(height, 1)
    except Exception:
        return default


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    """Build a PNG chunk."""
    return (
        struct.pack("!I", len(data))
        + tag
        + data
        + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    )


def _build_solid_png(width: int, height: int, rgba: tuple[int, int, int, int]) -> bytes:
    """Create a simple solid-color RGBA PNG without external dependencies."""
    width = max(width, 1)
    height = max(height, 1)
    pixel = bytes(rgba)
    row = b"\x00" + (pixel * width)
    raw = row * height
    ihdr = struct.pack("!IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(raw, level=9)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )


@dataclass
class ImageGenerationResult:
    """Result from an image generation request."""
    success: bool
    image_path: Optional[str] = None  # Local path where image was saved
    image_url: Optional[str] = None   # Remote URL if applicable
    image_data: Optional[bytes] = None  # Raw image bytes
    prompt_used: str = ""
    revised_prompt: Optional[str] = None  # For DALL-E's revised prompts
    error: Optional[str] = None
    provider: str = ""
    generation_time_ms: int = 0
    cost_estimate_usd: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


class ImageProvider(ABC):
    """Abstract base class for image generation providers."""
    
    def __init__(self, api_key: str, output_dir: Path):
        """
        Initialize the provider.
        
        Args:
            api_key: API key for the provider
            output_dir: Directory to save generated images
        """
        self.api_key = api_key
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Return the provider name."""
        pass
    
    @abstractmethod
    async def generate(
        self,
        prompt: str,
        negative_prompt: str = "",
        size: str = "1024x1024",
        style: ImageStyle = ImageStyle.ANIME,
        **kwargs
    ) -> ImageGenerationResult:
        """
        Generate an image from a prompt.
        
        Args:
            prompt: Text prompt describing the image
            negative_prompt: What to avoid in the image
            size: Image size (e.g., "1024x1024")
            style: Art style preset
            **kwargs: Provider-specific options
            
        Returns:
            ImageGenerationResult with the generated image
        """
        pass

    def _build_request(
        self,
        prompt: str,
        negative_prompt: str = "",
        size: str = "1024x1024",
        style: ImageStyle = ImageStyle.ANIME,
        **kwargs
    ) -> ImageGenerationRequest:
        """Normalize kwargs into a shared request model."""
        references = [
            ImageReference.from_value(reference)
            for reference in kwargs.get("references", []) or []
        ]

        provider_options = dict(kwargs.get("provider_options", {}) or {})
        if "output_dir" in kwargs:
            provider_options.setdefault("output_dir", kwargs["output_dir"])

        return ImageGenerationRequest(
            prompt=prompt,
            negative_prompt=negative_prompt,
            references=references,
            size=size,
            aspect_ratio=kwargs.get("aspect_ratio"),
            model=kwargs.get("model"),
            style=style,
            provider_options=provider_options,
        )
    
    async def generate_character_sprite(
        self,
        character_name: str,
        character_description: str,
        expression: str = "neutral",
        style: ImageStyle = ImageStyle.ANIME,
        **kwargs
    ) -> ImageGenerationResult:
        """
        Generate a character sprite for Visual Novel.
        
        Args:
            character_name: Name of the character
            character_description: Physical description
            expression: Facial expression (neutral, happy, sad, etc.)
            style: Art style
            **kwargs: Additional options
            
        Returns:
            ImageGenerationResult with character sprite
        """
        expression_prompts = {
            "neutral": "calm, composed expression, relaxed face",
            "happy": "smiling, joyful expression, bright eyes",
            "sad": "downcast eyes, sorrowful expression, melancholic",
            "angry": "furrowed brows, intense eyes, fierce expression",
            "surprised": "wide eyes, open mouth, shocked expression",
            "thinking": "thoughtful expression, looking aside, contemplative",
            "embarrassed": "blushing, shy expression, looking away",
            "determined": "confident eyes, resolute expression, strong",
            "scared": "fearful eyes, trembling, frightened expression",
            "loving": "gentle smile, warm eyes, affectionate expression",
        }
        
        expr_detail = expression_prompts.get(expression, expression_prompts["neutral"])
        
        # Build sprite-specific prompt
        sprite_prompt = f"""Visual novel character sprite, {character_description}, {expr_detail}, 
        upper body portrait, transparent background suitable for game overlay, 
        facing slightly toward viewer, {character_name}, high quality character art"""
        
        negative = "background, scenery, multiple characters, full body, cropped, blurry, low quality"
        
        return await self.generate(
            prompt=sprite_prompt,
            negative_prompt=negative,
            size="512x768",  # Portrait orientation for sprites
            style=style,
            filename_prefix=f"char_{self._safe_filename(character_name)}_{expression}",
            **kwargs
        )
    
    async def generate_background(
        self,
        location_name: str,
        location_description: str,
        time_of_day: str = "day",
        mood: str = "neutral",
        style: ImageStyle = ImageStyle.ANIME,
        **kwargs
    ) -> ImageGenerationResult:
        """
        Generate a background image for a scene.
        
        Args:
            location_name: Name of the location
            location_description: Description of the location
            time_of_day: day, night, evening, dawn
            mood: neutral, tense, romantic, mysterious, etc.
            style: Art style
            **kwargs: Additional options
            
        Returns:
            ImageGenerationResult with background image
        """
        time_prompts = {
            "day": "bright daylight, sunny, clear sky",
            "night": "nighttime, moonlit, starry sky, dark atmosphere",
            "evening": "sunset, golden hour, warm orange light",
            "dawn": "early morning, soft light, misty",
        }
        
        mood_prompts = {
            "neutral": "",
            "tense": "ominous atmosphere, dramatic lighting",
            "romantic": "soft lighting, warm colors, dreamy",
            "mysterious": "foggy, shadowy, enigmatic atmosphere",
            "cheerful": "bright colors, vibrant, lively",
            "melancholic": "muted colors, somber, quiet",
            "action": "dynamic lighting, intense atmosphere",
        }
        
        time_detail = time_prompts.get(time_of_day, time_prompts["day"])
        mood_detail = mood_prompts.get(mood, "")
        
        bg_prompt = f"""Visual novel background, {location_description}, {time_detail}, 
        {mood_detail}, wide shot, no characters, detailed environment art, 
        {location_name}, cinematic composition, game background"""
        
        negative = "people, characters, text, watermark, signature, blurry, low quality"
        
        return await self.generate(
            prompt=bg_prompt,
            negative_prompt=negative,
            size="1920x1080",  # Wide for backgrounds
            style=style,
            filename_prefix=f"bg_{self._safe_filename(location_name)}_{time_of_day}",
            **kwargs
        )
    
    async def generate_cg(
        self,
        scene_description: str,
        characters: List[str],
        mood: str = "neutral",
        style: ImageStyle = ImageStyle.ANIME,
        **kwargs
    ) -> ImageGenerationResult:
        """
        Generate a CG (event illustration) for a special scene.
        
        Args:
            scene_description: Description of the scene
            characters: List of character names in the scene
            mood: Emotional mood of the scene
            style: Art style
            **kwargs: Additional options
            
        Returns:
            ImageGenerationResult with CG illustration
        """
        char_str = " and ".join(characters) if characters else "characters"
        
        cg_prompt = f"""Visual novel CG illustration, {scene_description}, 
        featuring {char_str}, {mood} mood, cinematic composition, 
        dramatic lighting, high detail, key visual, memorable scene"""
        
        negative = "text, watermark, low quality, blurry, bad anatomy"
        
        # Use scene hash for filename
        scene_hash = hashlib.md5(scene_description.encode()).hexdigest()[:8]
        
        return await self.generate(
            prompt=cg_prompt,
            negative_prompt=negative,
            size="1920x1080",
            style=style,
            filename_prefix=f"cg_{scene_hash}",
            **kwargs
        )
    
    def _safe_filename(self, name: str) -> str:
        """Convert a name to a safe filename."""
        # Remove special characters, replace spaces with underscores
        safe = re.sub(r'[^\w\s-]', '', name.lower())
        safe = re.sub(r'[\s]+', '_', safe)
        return safe[:50]  # Limit length
    
    def _get_output_path(
        self,
        filename_prefix: str,
        extension: str = "png",
        output_dir: Optional[Path] = None
    ) -> Path:
        """Generate a unique output path for an image."""
        timestamp = int(time.time() * 1000)
        filename = f"{filename_prefix}_{timestamp}.{extension}"
        target_dir = Path(output_dir) if output_dir else self.output_dir
        target_dir.mkdir(parents=True, exist_ok=True)
        return target_dir / filename
    
    async def _save_image(
        self,
        image_data: bytes,
        filename_prefix: str,
        extension: str = "png",
        output_dir: Optional[Path] = None
    ) -> Path:
        """Save image data to a file."""
        output_path = self._get_output_path(filename_prefix, extension, output_dir=output_dir)
        
        # Write asynchronously
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            lambda: output_path.write_bytes(image_data)
        )
        
        logger.debug(f"Saved image to {output_path}")
        return output_path


class DALLEProvider(ImageProvider):
    """OpenAI DALL-E 3 image generation provider."""
    
    API_URL = "https://api.openai.com/v1/images/generations"
    
    def __init__(self, api_key: str, output_dir: Path, quality: str = "standard"):
        """
        Initialize DALL-E provider.
        
        Args:
            api_key: OpenAI API key
            output_dir: Directory to save images
            quality: "standard" or "hd"
        """
        super().__init__(api_key, output_dir)
        self.quality = quality
        self._session: Optional[aiohttp.ClientSession] = None
    
    @property
    def provider_name(self) -> str:
        return "dalle"
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session."""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session
    
    async def close(self):
        """Close the HTTP session."""
        if self._session and not self._session.closed:
            await self._session.close()
    
    def _build_style_prompt(self, base_prompt: str, style: ImageStyle) -> str:
        """Enhance prompt with style-specific instructions."""
        style_additions = {
            ImageStyle.ANIME: "anime art style, Japanese animation style, vibrant colors, clean lines",
            ImageStyle.REALISTIC: "photorealistic, highly detailed, 8k quality",
            ImageStyle.PAINTERLY: "digital painting, artistic brushwork, painterly style",
            ImageStyle.PIXEL_ART: "pixel art style, retro game aesthetic, 16-bit",
            ImageStyle.WATERCOLOR: "watercolor painting style, soft edges, artistic",
            ImageStyle.COMIC: "comic book art style, bold lines, dynamic",
            ImageStyle.CINEMATIC: "cinematic lighting, movie poster quality, dramatic",
        }
        
        style_text = style_additions.get(style, style_additions[ImageStyle.ANIME])
        return f"{base_prompt}, {style_text}"
    
    async def generate(
        self,
        prompt: str,
        negative_prompt: str = "",
        size: str = "1024x1024",
        style: ImageStyle = ImageStyle.ANIME,
        filename_prefix: str = "dalle_image",
        **kwargs
    ) -> ImageGenerationResult:
        """Generate an image using DALL-E 3."""
        start_time = time.time()
        
        if not self.api_key:
            return ImageGenerationResult(
                success=False,
                error="No OpenAI API key provided",
                provider=self.provider_name
            )
        
        # Build enhanced prompt
        enhanced_prompt = self._build_style_prompt(prompt, style)
        
        # DALL-E 3 supported sizes
        valid_sizes = ["1024x1024", "1792x1024", "1024x1792"]
        if size not in valid_sizes:
            # Map to closest valid size
            w, h = map(int, size.split("x"))
            if w > h:
                size = "1792x1024"
            elif h > w:
                size = "1024x1792"
            else:
                size = "1024x1024"
        
        try:
            session = await self._get_session()
            
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": "dall-e-3",
                "prompt": enhanced_prompt,
                "size": size,
                "quality": self.quality,
                "n": 1,
                "response_format": "b64_json"  # Get base64 for direct saving
            }
            
            logger.info(f"[DALL-E] Generating image: {enhanced_prompt[:100]}...")
            
            async with session.post(
                self.API_URL,
                headers=headers,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=120)
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"[DALL-E] API error: {response.status} - {error_text}")
                    return ImageGenerationResult(
                        success=False,
                        error=f"DALL-E API error: {response.status} - {error_text}",
                        provider=self.provider_name
                    )
                
                result = await response.json()
            
            # Extract image data
            image_b64 = result["data"][0]["b64_json"]
            image_data = base64.b64decode(image_b64)
            revised_prompt = result["data"][0].get("revised_prompt")
            
            # Save image
            output_path = await self._save_image(
                image_data,
                filename_prefix,
                "png",
                output_dir=kwargs.get("output_dir"),
            )
            
            generation_time = int((time.time() - start_time) * 1000)
            
            # Estimate cost (DALL-E 3 pricing)
            cost = 0.04 if self.quality == "standard" else 0.08
            if size == "1792x1024" or size == "1024x1792":
                cost *= 1.5  # Higher res costs more
            
            logger.info(f"[DALL-E] Generated image in {generation_time}ms: {output_path}")
            
            return ImageGenerationResult(
                success=True,
                image_path=str(output_path),
                image_data=image_data,
                prompt_used=enhanced_prompt,
                revised_prompt=revised_prompt,
                provider=self.provider_name,
                generation_time_ms=generation_time,
                cost_estimate_usd=cost,
                metadata={"size": size, "quality": self.quality}
            )
            
        except asyncio.TimeoutError:
            return ImageGenerationResult(
                success=False,
                error="DALL-E request timed out",
                provider=self.provider_name
            )
        except Exception as e:
            logger.error(f"[DALL-E] Generation failed: {e}")
            return ImageGenerationResult(
                success=False,
                error=str(e),
                provider=self.provider_name
            )


class ReplicateImageProvider(ImageProvider):
    """Replicate API image generation provider (supports various models including anime)."""
    
    API_URL = "https://api.replicate.com/v1/predictions"
    
    # Popular anime/illustration models on Replicate
    MODELS = {
        "anime": "cjwbw/anything-v4.0:42a996d39a96aedc57b2e0aa8105dea39c9c89d9d266caf6bb4327a1c191b061",
        "stable_diffusion_xl": "stability-ai/sdxl:39ed52f2a78e934b3ba6e2a89f5b1c712de7dfea535525255b1aa35c5565e08b",
        "realistic": "lucataco/realistic-vision-v5:8b2dcc0e1e2e20479ea22ea35c88d1bda1b87393796d27b9e8a4ee67e9a45e76",
    }
    
    def __init__(
        self,
        api_key: str,
        output_dir: Path,
        model_type: str = "anime"
    ):
        """
        Initialize Replicate provider.
        
        Args:
            api_key: Replicate API token
            output_dir: Directory to save images
            model_type: Model type to use ("anime", "stable_diffusion_xl", "realistic")
        """
        super().__init__(api_key, output_dir)
        self.model_type = model_type
        self.model = self.MODELS.get(model_type, self.MODELS["anime"])
        self._session: Optional[aiohttp.ClientSession] = None
    
    @property
    def provider_name(self) -> str:
        return "replicate"
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session."""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session
    
    async def close(self):
        """Close the HTTP session."""
        if self._session and not self._session.closed:
            await self._session.close()
    
    async def generate(
        self,
        prompt: str,
        negative_prompt: str = "",
        size: str = "1024x1024",
        style: ImageStyle = ImageStyle.ANIME,
        filename_prefix: str = "replicate_image",
        guidance_scale: float = 7.5,
        num_inference_steps: int = 30,
        **kwargs
    ) -> ImageGenerationResult:
        """Generate an image using Replicate."""
        start_time = time.time()
        
        if not self.api_key:
            return ImageGenerationResult(
                success=False,
                error="No Replicate API token provided",
                provider=self.provider_name
            )
        
        # Parse size
        try:
            width, height = map(int, size.split("x"))
        except ValueError:
            width, height = 1024, 1024
        
        # Style-specific prompt enhancement
        style_prompts = {
            ImageStyle.ANIME: "masterpiece, best quality, anime style",
            ImageStyle.REALISTIC: "highly detailed, photorealistic, 8k",
            ImageStyle.PAINTERLY: "digital painting, artistic",
        }
        style_prefix = style_prompts.get(style, style_prompts[ImageStyle.ANIME])
        enhanced_prompt = f"{style_prefix}, {prompt}"
        
        # Default negative prompt
        if not negative_prompt:
            negative_prompt = "lowres, bad anatomy, bad hands, text, error, missing fingers, extra digit, fewer digits, cropped, worst quality, low quality, normal quality, jpeg artifacts, signature, watermark"
        
        try:
            session = await self._get_session()
            
            headers = {
                "Authorization": f"Token {self.api_key}",
                "Content-Type": "application/json"
            }
            
            # Create prediction
            payload = {
                "version": self.model.split(":")[-1],
                "input": {
                    "prompt": enhanced_prompt,
                    "negative_prompt": negative_prompt,
                    "width": width,
                    "height": height,
                    "guidance_scale": guidance_scale,
                    "num_inference_steps": num_inference_steps,
                }
            }
            
            logger.info(f"[Replicate] Generating image with {self.model_type} model...")
            
            # Start prediction
            async with session.post(
                self.API_URL,
                headers=headers,
                json=payload
            ) as response:
                if response.status != 201:
                    error_text = await response.text()
                    return ImageGenerationResult(
                        success=False,
                        error=f"Replicate API error: {response.status} - {error_text}",
                        provider=self.provider_name
                    )
                
                prediction = await response.json()
            
            prediction_id = prediction["id"]
            prediction_url = prediction["urls"]["get"]
            
            # Poll for completion
            max_wait = 300  # 5 minutes
            poll_interval = 2
            waited = 0
            
            while waited < max_wait:
                async with session.get(prediction_url, headers=headers) as response:
                    status_data = await response.json()
                
                status = status_data["status"]
                
                if status == "succeeded":
                    output_urls = status_data["output"]
                    if output_urls:
                        image_url = output_urls[0] if isinstance(output_urls, list) else output_urls
                        
                        # Download image
                        async with session.get(image_url) as img_response:
                            image_data = await img_response.read()
                        
                        # Save image
                        output_path = await self._save_image(
                            image_data,
                            filename_prefix,
                            "png",
                            output_dir=kwargs.get("output_dir"),
                        )
                        
                        generation_time = int((time.time() - start_time) * 1000)
                        
                        logger.info(f"[Replicate] Generated image in {generation_time}ms: {output_path}")
                        
                        return ImageGenerationResult(
                            success=True,
                            image_path=str(output_path),
                            image_url=image_url,
                            image_data=image_data,
                            prompt_used=enhanced_prompt,
                            provider=self.provider_name,
                            generation_time_ms=generation_time,
                            cost_estimate_usd=0.01,  # Approximate
                            metadata={"model": self.model_type}
                        )
                
                elif status == "failed":
                    error = status_data.get("error", "Unknown error")
                    return ImageGenerationResult(
                        success=False,
                        error=f"Replicate generation failed: {error}",
                        provider=self.provider_name
                    )
                
                await asyncio.sleep(poll_interval)
                waited += poll_interval
            
            return ImageGenerationResult(
                success=False,
                error="Replicate generation timed out",
                provider=self.provider_name
            )
            
        except Exception as e:
            logger.error(f"[Replicate] Generation failed: {e}")
            return ImageGenerationResult(
                success=False,
                error=str(e),
                provider=self.provider_name
            )


class StabilityProvider(ImageProvider):
    """Stability AI direct API provider."""
    
    API_URL = "https://api.stability.ai/v1/generation"
    
    def __init__(
        self,
        api_key: str,
        output_dir: Path,
        engine: str = "stable-diffusion-xl-1024-v1-0"
    ):
        """
        Initialize Stability AI provider.
        
        Args:
            api_key: Stability AI API key
            output_dir: Directory to save images
            engine: Stable Diffusion engine to use
        """
        super().__init__(api_key, output_dir)
        self.engine = engine
        self._session: Optional[aiohttp.ClientSession] = None
    
    @property
    def provider_name(self) -> str:
        return "stability"
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session."""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session
    
    async def close(self):
        """Close the HTTP session."""
        if self._session and not self._session.closed:
            await self._session.close()
    
    async def generate(
        self,
        prompt: str,
        negative_prompt: str = "",
        size: str = "1024x1024",
        style: ImageStyle = ImageStyle.ANIME,
        filename_prefix: str = "stability_image",
        cfg_scale: float = 7.0,
        steps: int = 30,
        **kwargs
    ) -> ImageGenerationResult:
        """Generate an image using Stability AI."""
        start_time = time.time()
        
        if not self.api_key:
            return ImageGenerationResult(
                success=False,
                error="No Stability AI API key provided",
                provider=self.provider_name
            )
        
        # Parse size
        try:
            width, height = map(int, size.split("x"))
        except ValueError:
            width, height = 1024, 1024
        
        # Ensure dimensions are multiples of 64
        width = (width // 64) * 64
        height = (height // 64) * 64
        
        # Style enhancement
        style_prompts = {
            ImageStyle.ANIME: "anime style, japanese animation, vibrant",
            ImageStyle.REALISTIC: "photorealistic, highly detailed",
            ImageStyle.PAINTERLY: "digital painting, artistic",
        }
        style_text = style_prompts.get(style, "")
        enhanced_prompt = f"{prompt}, {style_text}" if style_text else prompt
        
        try:
            session = await self._get_session()
            
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json"
            }
            
            payload = {
                "text_prompts": [
                    {"text": enhanced_prompt, "weight": 1.0}
                ],
                "cfg_scale": cfg_scale,
                "height": height,
                "width": width,
                "steps": steps,
                "samples": 1,
            }
            
            if negative_prompt:
                payload["text_prompts"].append({"text": negative_prompt, "weight": -1.0})
            
            url = f"{self.API_URL}/{self.engine}/text-to-image"
            
            logger.info(f"[Stability] Generating image...")
            
            async with session.post(
                url,
                headers=headers,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=120)
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    return ImageGenerationResult(
                        success=False,
                        error=f"Stability API error: {response.status} - {error_text}",
                        provider=self.provider_name
                    )
                
                result = await response.json()
            
            # Extract image
            artifacts = result.get("artifacts", [])
            if not artifacts:
                return ImageGenerationResult(
                    success=False,
                    error="No image generated",
                    provider=self.provider_name
                )
            
            image_b64 = artifacts[0]["base64"]
            image_data = base64.b64decode(image_b64)
            
            # Save image
            output_path = await self._save_image(
                image_data,
                filename_prefix,
                "png",
                output_dir=kwargs.get("output_dir"),
            )
            
            generation_time = int((time.time() - start_time) * 1000)
            
            logger.info(f"[Stability] Generated image in {generation_time}ms: {output_path}")
            
            return ImageGenerationResult(
                success=True,
                image_path=str(output_path),
                image_data=image_data,
                prompt_used=enhanced_prompt,
                provider=self.provider_name,
                generation_time_ms=generation_time,
                cost_estimate_usd=0.002 * steps / 30,  # Approximate
                metadata={"engine": self.engine}
            )
            
        except Exception as e:
            logger.error(f"[Stability] Generation failed: {e}")
            return ImageGenerationResult(
                success=False,
                error=str(e),
                provider=self.provider_name
            )


class PlaceholderImageProvider(ImageProvider):
    """Deterministic local placeholder image provider."""

    def __init__(self, output_dir: Path):
        super().__init__(api_key="placeholder", output_dir=output_dir)

    @property
    def provider_name(self) -> str:
        return "placeholder"

    async def close(self):
        """No cleanup needed for placeholder provider."""
        return None

    async def generate(
        self,
        prompt: str,
        negative_prompt: str = "",
        size: str = "1024x1024",
        style: ImageStyle = ImageStyle.ANIME,
        filename_prefix: str = "placeholder_image",
        **kwargs
    ) -> ImageGenerationResult:
        request = self._build_request(
            prompt=prompt,
            negative_prompt=negative_prompt,
            size=size,
            style=style,
            **kwargs,
        )
        width, height = _parse_size(request.size)

        # Stable per-prompt color so repeated runs create the same placeholder family.
        digest = hashlib.md5(request.prompt.encode("utf-8")).digest()
        rgba = (digest[0], digest[1], digest[2], 255)
        image_data = _build_solid_png(width, height, rgba)
        output_path = await self._save_image(
            image_data,
            filename_prefix,
            "png",
            output_dir=request.provider_options.get("output_dir"),
        )

        return ImageGenerationResult(
            success=True,
            image_path=str(output_path),
            image_data=image_data,
            prompt_used=request.prompt,
            provider=self.provider_name,
            generation_time_ms=0,
            cost_estimate_usd=0.0,
            metadata={
                "placeholder": True,
                "references_used": len(request.references),
                "size": request.size,
            },
        )


class OpenRouterImageProvider(ImageProvider):
    """OpenRouter image-generation provider via the normalized chat/completions API."""

    API_URL = "https://openrouter.ai/api/v1/chat/completions"

    def __init__(
        self,
        api_key: str,
        output_dir: Path,
        model: str = "google/gemini-3.1-flash-image-preview",
        app_name: str = "Json2RPGDesu",
        http_referer: str = "",
        preferred_providers: Optional[List[str]] = None,
        max_price_prompt: Optional[float] = None,
        max_price_completion: Optional[float] = None,
        max_price_image: Optional[float] = None,
        pricing: Optional[Dict[str, float]] = None,
    ):
        super().__init__(api_key, output_dir)
        self.model = model
        self.app_name = app_name
        self.http_referer = http_referer
        self.preferred_providers = preferred_providers or []
        self.max_price_prompt = max_price_prompt
        self.max_price_completion = max_price_completion
        self.max_price_image = max_price_image
        self.pricing = pricing or {}
        self._session: Optional[aiohttp.ClientSession] = None

    @property
    def provider_name(self) -> str:
        return "openrouter"

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()

    def _build_style_prompt(self, base_prompt: str, style: ImageStyle, request: ImageGenerationRequest) -> str:
        """Build an instruction-friendly prompt for multimodal image generation models."""
        style_additions = {
            ImageStyle.ANIME: "anime visual novel illustration, expressive faces, clean linework",
            ImageStyle.REALISTIC: "photorealistic, highly detailed, natural lighting",
            ImageStyle.PAINTERLY: "digital painting, painterly brushwork, rich texture",
            ImageStyle.PIXEL_ART: "pixel art, retro game aesthetic, crisp pixels",
            ImageStyle.WATERCOLOR: "watercolor illustration, soft gradients, traditional-media feel",
            ImageStyle.COMIC: "comic illustration, bold linework, graphic novel framing",
            ImageStyle.CINEMATIC: "cinematic composition, dramatic lighting, filmic framing",
        }
        style_text = style_additions.get(style, style_additions[ImageStyle.ANIME])
        size_instruction = f"Target canvas size: {request.size}." if request.size else ""
        reference_instruction = ""
        if request.references:
            reference_instruction = " Match the supplied reference images for identity, outfit, and style consistency."
        negative_instruction = f" Avoid: {request.negative_prompt}." if request.negative_prompt else ""
        return f"{base_prompt}. {style_text}. {size_instruction}{reference_instruction}{negative_instruction}".strip()

    def _build_provider_preferences(self) -> Optional[Dict[str, Any]]:
        """Build optional OpenRouter provider preferences."""
        provider: Dict[str, Any] = {}
        if self.preferred_providers:
            provider["order"] = self.preferred_providers

        max_price: Dict[str, float] = {}
        if self.max_price_prompt is not None:
            max_price["prompt"] = self.max_price_prompt
        if self.max_price_completion is not None:
            max_price["completion"] = self.max_price_completion
        if self.max_price_image is not None:
            max_price["image"] = self.max_price_image
        if max_price:
            provider["max_price"] = max_price

        return provider or None

    def _estimate_cost(self, usage: Dict[str, Any], image_count: int) -> float:
        """Estimate cost from configurable pricing metadata."""
        prompt_tokens = int(usage.get("prompt_tokens", 0) or 0)
        completion_tokens = int(usage.get("completion_tokens", 0) or 0)
        input_cost = (prompt_tokens / 1_000_000.0) * float(self.pricing.get("input_per_million_tokens_usd", 0.0))
        output_cost = (completion_tokens / 1_000_000.0) * float(self.pricing.get("output_per_million_tokens_usd", 0.0))
        image_cost = image_count * float(self.pricing.get("image_usd", 0.0))
        return round(input_cost + output_cost + image_cost, 6)

    async def _image_data_from_url(self, image_url: str, session: aiohttp.ClientSession) -> bytes:
        """Decode a data URL or download a remote image."""
        if image_url.startswith("data:"):
            _, encoded = image_url.split(",", 1)
            return base64.b64decode(encoded)

        async with session.get(image_url) as response:
            response.raise_for_status()
            return await response.read()

    async def generate(
        self,
        prompt: str,
        negative_prompt: str = "",
        size: str = "1024x1024",
        style: ImageStyle = ImageStyle.ANIME,
        filename_prefix: str = "openrouter_image",
        **kwargs
    ) -> ImageGenerationResult:
        start_time = time.time()

        if not self.api_key:
            return ImageGenerationResult(
                success=False,
                error="No OpenRouter API key provided",
                provider=self.provider_name,
            )

        request = self._build_request(
            prompt=prompt,
            negative_prompt=negative_prompt,
            size=size,
            style=style,
            **kwargs,
        )
        prompt_text = self._build_style_prompt(request.prompt, request.style, request)
        content: List[Dict[str, Any]] = [{"type": "text", "text": prompt_text}]
        for reference in request.references:
            content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": reference.as_url()},
                }
            )

        payload: Dict[str, Any] = {
            "model": request.model or self.model,
            "messages": [{"role": "user", "content": content}],
            "modalities": ["image", "text"],
        }
        provider_preferences = self._build_provider_preferences()
        if provider_preferences:
            payload["provider"] = provider_preferences

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        if self.http_referer:
            headers["HTTP-Referer"] = self.http_referer
        if self.app_name:
            headers["X-Title"] = self.app_name

        try:
            session = await self._get_session()
            async with session.post(
                self.API_URL,
                headers=headers,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=180),
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    return ImageGenerationResult(
                        success=False,
                        error=f"OpenRouter API error: {response.status} - {error_text}",
                        provider=self.provider_name,
                    )
                result = await response.json()

            message = result.get("choices", [{}])[0].get("message", {})
            images = message.get("images") or []
            if not images and isinstance(message.get("content"), list):
                for part in message["content"]:
                    if part.get("type") == "image_url" and part.get("image_url"):
                        images.append(part)

            if not images:
                return ImageGenerationResult(
                    success=False,
                    error="OpenRouter response did not contain any images",
                    provider=self.provider_name,
                    metadata={"response": result},
                )

            first_image = images[0]
            if isinstance(first_image, dict):
                image_url = (
                    first_image.get("image_url", {}).get("url")
                    or first_image.get("url")
                    or first_image.get("data")
                )
            else:
                image_url = str(first_image)

            if not image_url:
                return ImageGenerationResult(
                    success=False,
                    error="OpenRouter response image payload was missing a URL/data URL",
                    provider=self.provider_name,
                    metadata={"response": result},
                )

            image_data = await self._image_data_from_url(image_url, session)
            output_path = await self._save_image(
                image_data,
                filename_prefix,
                "png",
                output_dir=request.provider_options.get("output_dir"),
            )
            generation_time = int((time.time() - start_time) * 1000)
            usage = result.get("usage", {}) or {}
            estimated_cost = self._estimate_cost(usage, image_count=len(images))

            return ImageGenerationResult(
                success=True,
                image_path=str(output_path),
                image_url=image_url,
                image_data=image_data,
                prompt_used=prompt_text,
                provider=self.provider_name,
                generation_time_ms=generation_time,
                cost_estimate_usd=estimated_cost,
                metadata={
                    "model": payload["model"],
                    "usage": usage,
                    "references_used": len(request.references),
                    "response_id": result.get("id", ""),
                },
            )
        except Exception as e:
            logger.error(f"[OpenRouter] Generation failed: {e}")
            return ImageGenerationResult(
                success=False,
                error=str(e),
                provider=self.provider_name,
            )


class GoogleGeminiImageProvider(ImageProvider):
    """Google Gemini/Imagen image generation provider via AI Studio API."""
    
    # Google AI Studio API endpoint for Gemini
    API_URL = "https://generativelanguage.googleapis.com/v1beta/models"
    
    def __init__(
        self,
        api_key: str,
        output_dir: Path,
        model: str = "imagen-3.0-generate-002"
    ):
        """
        Initialize Google Gemini provider.
        
        Args:
            api_key: Google AI Studio API key
            output_dir: Directory to save images
            model: Model to use for image generation
        """
        super().__init__(api_key, output_dir)
        self.model = model
        self._session: Optional[aiohttp.ClientSession] = None
    
    @property
    def provider_name(self) -> str:
        return "google"
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session."""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session
    
    async def close(self):
        """Close the HTTP session."""
        if self._session and not self._session.closed:
            await self._session.close()
    
    def _build_style_prompt(self, base_prompt: str, style: ImageStyle) -> str:
        """Enhance prompt with style-specific instructions."""
        style_additions = {
            ImageStyle.ANIME: "anime art style, Japanese animation style, vibrant colors, clean lines, high quality anime illustration",
            ImageStyle.REALISTIC: "photorealistic, highly detailed, 8k quality, professional photography",
            ImageStyle.PAINTERLY: "digital painting, artistic brushwork, painterly style, masterpiece",
            ImageStyle.PIXEL_ART: "pixel art style, retro game aesthetic, 16-bit, clean pixels",
            ImageStyle.WATERCOLOR: "watercolor painting style, soft edges, artistic, traditional media",
            ImageStyle.COMIC: "comic book art style, bold lines, dynamic, graphic novel",
            ImageStyle.CINEMATIC: "cinematic lighting, movie poster quality, dramatic, film still",
        }
        
        style_text = style_additions.get(style, style_additions[ImageStyle.ANIME])
        return f"{base_prompt}, {style_text}"
    
    async def generate(
        self,
        prompt: str,
        negative_prompt: str = "",
        size: str = "1024x1024",
        style: ImageStyle = ImageStyle.ANIME,
        filename_prefix: str = "google_image",
        **kwargs
    ) -> ImageGenerationResult:
        """Generate an image using Google Gemini/Imagen."""
        start_time = time.time()
        
        if not self.api_key:
            return ImageGenerationResult(
                success=False,
                error="No Google API key provided",
                provider=self.provider_name
            )
        
        # Build enhanced prompt
        enhanced_prompt = self._build_style_prompt(prompt, style)
        
        # Add negative prompt as instructions
        if negative_prompt:
            enhanced_prompt += f". Avoid: {negative_prompt}"
        
        try:
            session = await self._get_session()
            
            # Google Imagen API endpoint
            url = f"{self.API_URL}/{self.model}:generateImages"
            
            # Parse size
            try:
                width, height = map(int, size.split("x"))
            except ValueError:
                width, height = 1024, 1024
            
            # Google Imagen request payload
            payload = {
                "instances": [
                    {"prompt": enhanced_prompt}
                ],
                "parameters": {
                    "sampleCount": 1,
                    "aspectRatio": f"{width}:{height}" if width != height else "1:1",
                    "personGeneration": "allow_adult",
                    "safetyFilterLevel": "block_some"
                }
            }
            
            headers = {
                "Content-Type": "application/json",
            }
            
            # Add API key as query parameter
            full_url = f"{url}?key={self.api_key}"
            
            logger.info(f"[Google] Generating image: {enhanced_prompt[:100]}...")
            
            async with session.post(
                full_url,
                headers=headers,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=120)
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"[Google] API error: {response.status} - {error_text}")
                    return ImageGenerationResult(
                        success=False,
                        error=f"Google API error: {response.status} - {error_text}",
                        provider=self.provider_name
                    )
                
                result = await response.json()
            
            # Extract image from response
            predictions = result.get("predictions", [])
            if not predictions:
                return ImageGenerationResult(
                    success=False,
                    error="No image generated in response",
                    provider=self.provider_name
                )
            
            # Get base64 image data
            image_b64 = predictions[0].get("bytesBase64Encoded")
            if not image_b64:
                return ImageGenerationResult(
                    success=False,
                    error="No image data in response",
                    provider=self.provider_name
                )
            
            image_data = base64.b64decode(image_b64)
            
            # Save image
            output_path = await self._save_image(
                image_data,
                filename_prefix,
                "png",
                output_dir=kwargs.get("output_dir"),
            )
            
            generation_time = int((time.time() - start_time) * 1000)
            
            # Google pricing (approximate)
            cost = 0.02  # Imagen pricing
            
            logger.info(f"[Google] Generated image in {generation_time}ms: {output_path}")
            
            return ImageGenerationResult(
                success=True,
                image_path=str(output_path),
                image_data=image_data,
                prompt_used=enhanced_prompt,
                provider=self.provider_name,
                generation_time_ms=generation_time,
                cost_estimate_usd=cost,
                metadata={"size": size, "model": self.model}
            )
            
        except asyncio.TimeoutError:
            return ImageGenerationResult(
                success=False,
                error="Google request timed out",
                provider=self.provider_name
            )
        except Exception as e:
            logger.error(f"[Google] Generation failed: {e}")
            return ImageGenerationResult(
                success=False,
                error=str(e),
                provider=self.provider_name
            )


def get_image_provider(
    provider_name: str,
    output_dir: Path,
    api_key: Optional[str] = None,
    placeholder_mode: bool = False,
    **kwargs
) -> ImageProvider:
    """
    Factory function to get an image provider by name.
    
    Args:
        provider_name: Name of the provider (openrouter, google, dalle, replicate, stability, placeholder)
        output_dir: Directory to save generated images
        api_key: API key (uses environment variable if not provided)
        placeholder_mode: If True, always return the placeholder provider
        **kwargs: Provider-specific options
        
    Returns:
        Configured ImageProvider instance
    """
    if placeholder_mode or provider_name.lower() == "placeholder":
        logger.info("[ImageProvider] Using placeholder mode - no API calls will be made")
        return PlaceholderImageProvider(output_dir=output_dir)

    providers = {
        "openrouter": (OpenRouterImageProvider, "OPENROUTER_API_KEY"),
        "google": (GoogleGeminiImageProvider, "GOOGLE_API_KEY"),
        "gemini": (GoogleGeminiImageProvider, "GOOGLE_API_KEY"),
        "imagen": (GoogleGeminiImageProvider, "GOOGLE_API_KEY"),
        "dalle": (DALLEProvider, "OPENAI_API_KEY"),
        "openai": (DALLEProvider, "OPENAI_API_KEY"),
        "replicate": (ReplicateImageProvider, "REPLICATE_API_TOKEN"),
        "stability": (StabilityProvider, "STABILITY_API_KEY"),
        "stable_diffusion": (StabilityProvider, "STABILITY_API_KEY"),
    }
    
    provider_name = provider_name.lower()
    if provider_name not in providers:
        raise ValueError(f"Unknown image provider: {provider_name}. Available: {list(providers.keys())}")
    
    provider_class, env_key = providers[provider_name]
    
    if api_key is None:
        api_key = os.getenv(env_key, "")
    
    return provider_class(api_key=api_key, output_dir=output_dir, **kwargs)
