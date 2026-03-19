"""
Sound and music generation provider abstraction for Visual Novel assets.

Supports multiple AI audio generation providers:
- ElevenLabs (sound effects, voice synthesis)
- Suno AI (music generation)
- Mubert (ambient/game music)

Each provider implements the same interface for consistent usage.
"""

import asyncio
import base64
import hashlib
import os
import re
import time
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


class MusicMood(Enum):
    """Supported music mood presets."""
    CALM = "calm"
    TENSE = "tense"
    HAPPY = "happy"
    SAD = "sad"
    MYSTERIOUS = "mysterious"
    ROMANTIC = "romantic"
    ACTION = "action"
    EPIC = "epic"
    HORROR = "horror"
    PEACEFUL = "peaceful"
    MELANCHOLIC = "melancholic"
    TRIUMPHANT = "triumphant"


class SFXCategory(Enum):
    """Sound effect categories."""
    UI = "ui"
    COMBAT = "combat"
    FOOTSTEPS = "footsteps"
    DOORS = "doors"
    AMBIENT = "ambient"
    NATURE = "nature"
    MAGIC = "magic"
    ITEMS = "items"
    VOICES = "voices"
    IMPACTS = "impacts"


@dataclass
class SoundGenerationResult:
    """Result from a sound generation request."""
    success: bool
    audio_path: Optional[str] = None  # Local path where audio was saved
    audio_url: Optional[str] = None   # Remote URL if applicable
    audio_data: Optional[bytes] = None  # Raw audio bytes
    prompt_used: str = ""
    duration_seconds: float = 0.0
    error: Optional[str] = None
    provider: str = ""
    generation_time_ms: int = 0
    cost_estimate_usd: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


class SoundProvider(ABC):
    """Abstract base class for sound/music generation providers."""
    
    def __init__(self, api_key: str, output_dir: Path):
        """
        Initialize the provider.
        
        Args:
            api_key: API key for the provider
            output_dir: Directory to save generated audio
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
        duration: float = 10.0,
        **kwargs
    ) -> SoundGenerationResult:
        """
        Generate audio from a prompt.
        
        Args:
            prompt: Text prompt describing the audio
            duration: Desired duration in seconds
            **kwargs: Provider-specific options
            
        Returns:
            SoundGenerationResult with the generated audio
        """
        pass
    
    def _safe_filename(self, name: str) -> str:
        """Convert a name to a safe filename."""
        safe = re.sub(r'[^\w\s-]', '', name.lower())
        safe = re.sub(r'[\s]+', '_', safe)
        return safe[:50]
    
    def _get_output_path(self, filename_prefix: str, extension: str = "mp3") -> Path:
        """Generate a unique output path for audio."""
        timestamp = int(time.time() * 1000)
        filename = f"{filename_prefix}_{timestamp}.{extension}"
        return self.output_dir / filename
    
    async def _save_audio(
        self,
        audio_data: bytes,
        filename_prefix: str,
        extension: str = "mp3"
    ) -> Path:
        """Save audio data to a file."""
        output_path = self._get_output_path(filename_prefix, extension)
        
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            lambda: output_path.write_bytes(audio_data)
        )
        
        logger.debug(f"Saved audio to {output_path}")
        return output_path


class ElevenLabsProvider(SoundProvider):
    """ElevenLabs provider for sound effects and voice synthesis."""
    
    API_BASE = "https://api.elevenlabs.io/v1"
    
    # ElevenLabs sound effect categories and their prompts
    SFX_PRESETS = {
        "click": "short digital button click, clean UI sound",
        "hover": "soft hover sound, subtle digital tone",
        "select": "confirmation sound, pleasant ding",
        "cancel": "cancel sound, soft negative tone",
        "text_blip": "text typing sound, single character blip",
        "page_turn": "book page turning, paper rustling",
        "attack": "sword swing, weapon attack whoosh",
        "hit": "impact sound, damage taken",
        "critical": "powerful critical hit, explosive impact",
        "miss": "miss sound, whoosh through air",
        "heal": "healing magic, sparkle restoration sound",
        "victory": "victory fanfare, triumphant jingle",
        "defeat": "defeat sound, somber game over tone",
        "door_open": "wooden door opening, creaking hinges",
        "footsteps": "footsteps on stone floor",
        "item_pickup": "item collect sound, positive chime",
    }
    
    def __init__(
        self,
        api_key: str,
        output_dir: Path,
        default_voice_id: str = ""
    ):
        """
        Initialize ElevenLabs provider.
        
        Args:
            api_key: ElevenLabs API key
            output_dir: Directory to save audio
            default_voice_id: Default voice ID for TTS
        """
        super().__init__(api_key, output_dir)
        self.default_voice_id = default_voice_id
        self._session: Optional[aiohttp.ClientSession] = None
    
    @property
    def provider_name(self) -> str:
        return "elevenlabs"
    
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
        duration: float = 5.0,
        filename_prefix: str = "sfx",
        **kwargs
    ) -> SoundGenerationResult:
        """Generate a sound effect using ElevenLabs."""
        start_time = time.time()
        
        if not self.api_key:
            return SoundGenerationResult(
                success=False,
                error="No ElevenLabs API key provided",
                provider=self.provider_name
            )
        
        try:
            session = await self._get_session()
            
            headers = {
                "xi-api-key": self.api_key,
                "Content-Type": "application/json"
            }
            
            # Use sound effects endpoint if available
            # Note: ElevenLabs sound generation API may vary
            url = f"{self.API_BASE}/sound-generation"
            
            payload = {
                "text": prompt,
                "duration_seconds": min(duration, 22),  # Max 22 seconds
                "prompt_influence": 0.3,
            }
            
            logger.info(f"[ElevenLabs] Generating SFX: {prompt[:50]}...")
            
            async with session.post(
                url,
                headers=headers,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=60)
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    logger.warning(f"[ElevenLabs] SFX API error: {response.status}")
                    return SoundGenerationResult(
                        success=False,
                        error=f"ElevenLabs API error: {response.status} - {error_text}",
                        provider=self.provider_name
                    )
                
                audio_data = await response.read()
            
            # Save audio
            output_path = await self._save_audio(audio_data, filename_prefix, "mp3")
            
            generation_time = int((time.time() - start_time) * 1000)
            
            logger.info(f"[ElevenLabs] Generated SFX in {generation_time}ms: {output_path}")
            
            return SoundGenerationResult(
                success=True,
                audio_path=str(output_path),
                audio_data=audio_data,
                prompt_used=prompt,
                duration_seconds=duration,
                provider=self.provider_name,
                generation_time_ms=generation_time,
                cost_estimate_usd=0.01,
            )
            
        except Exception as e:
            logger.error(f"[ElevenLabs] Generation failed: {e}")
            return SoundGenerationResult(
                success=False,
                error=str(e),
                provider=self.provider_name
            )
    
    async def generate_sfx(
        self,
        sfx_type: str,
        **kwargs
    ) -> SoundGenerationResult:
        """
        Generate a standard sound effect by type.
        
        Args:
            sfx_type: Type of SFX (click, hover, attack, etc.)
            **kwargs: Additional options
            
        Returns:
            SoundGenerationResult
        """
        prompt = self.SFX_PRESETS.get(sfx_type, sfx_type)
        return await self.generate(
            prompt=prompt,
            duration=2.0,  # SFX are typically short
            filename_prefix=f"sfx_{sfx_type}",
            **kwargs
        )
    
    async def generate_voice(
        self,
        text: str,
        voice_id: Optional[str] = None,
        filename_prefix: str = "voice",
        **kwargs
    ) -> SoundGenerationResult:
        """
        Generate voice synthesis using ElevenLabs TTS.
        
        Args:
            text: Text to synthesize
            voice_id: ElevenLabs voice ID (uses default if not provided)
            filename_prefix: Prefix for output file
            **kwargs: Additional options
            
        Returns:
            SoundGenerationResult with synthesized voice
        """
        start_time = time.time()
        
        if not self.api_key:
            return SoundGenerationResult(
                success=False,
                error="No ElevenLabs API key provided",
                provider=self.provider_name
            )
        
        voice_id = voice_id or self.default_voice_id
        if not voice_id:
            return SoundGenerationResult(
                success=False,
                error="No voice ID provided",
                provider=self.provider_name
            )
        
        try:
            session = await self._get_session()
            
            headers = {
                "xi-api-key": self.api_key,
                "Content-Type": "application/json"
            }
            
            url = f"{self.API_BASE}/text-to-speech/{voice_id}"
            
            payload = {
                "text": text,
                "model_id": "eleven_monolingual_v1",
                "voice_settings": {
                    "stability": 0.5,
                    "similarity_boost": 0.75,
                }
            }
            
            logger.info(f"[ElevenLabs] Generating voice: {text[:50]}...")
            
            async with session.post(
                url,
                headers=headers,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=60)
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    return SoundGenerationResult(
                        success=False,
                        error=f"ElevenLabs TTS error: {response.status} - {error_text}",
                        provider=self.provider_name
                    )
                
                audio_data = await response.read()
            
            output_path = await self._save_audio(audio_data, filename_prefix, "mp3")
            
            generation_time = int((time.time() - start_time) * 1000)
            
            # Estimate duration (rough: ~150 chars/second)
            duration_estimate = len(text) / 150
            
            return SoundGenerationResult(
                success=True,
                audio_path=str(output_path),
                audio_data=audio_data,
                prompt_used=text,
                duration_seconds=duration_estimate,
                provider=self.provider_name,
                generation_time_ms=generation_time,
                cost_estimate_usd=len(text) * 0.00003,  # Approximate
                metadata={"voice_id": voice_id}
            )
            
        except Exception as e:
            logger.error(f"[ElevenLabs] TTS failed: {e}")
            return SoundGenerationResult(
                success=False,
                error=str(e),
                provider=self.provider_name
            )


class SunoProvider(SoundProvider):
    """Suno AI provider for music generation."""
    
    # Note: Suno API access may require special access
    API_BASE = "https://api.suno.ai/v1"
    
    MOOD_PROMPTS = {
        MusicMood.CALM: "calm relaxing ambient music, peaceful atmosphere",
        MusicMood.TENSE: "tense suspenseful music, building tension, dramatic",
        MusicMood.HAPPY: "upbeat cheerful music, joyful melody, positive energy",
        MusicMood.SAD: "melancholic sad music, emotional piano, sorrowful",
        MusicMood.MYSTERIOUS: "mysterious enigmatic music, ethereal, unknown",
        MusicMood.ROMANTIC: "romantic love theme, gentle strings, heartfelt",
        MusicMood.ACTION: "action packed music, intense drums, exciting",
        MusicMood.EPIC: "epic orchestral music, grand cinematic, heroic",
        MusicMood.HORROR: "horror dark music, creepy atmosphere, unsettling",
        MusicMood.PEACEFUL: "peaceful serene music, nature sounds, tranquil",
        MusicMood.MELANCHOLIC: "bittersweet melancholic music, nostalgic, wistful",
        MusicMood.TRIUMPHANT: "triumphant victory music, fanfare, celebration",
    }
    
    def __init__(self, api_key: str, output_dir: Path):
        """
        Initialize Suno provider.
        
        Args:
            api_key: Suno API key
            output_dir: Directory to save audio
        """
        super().__init__(api_key, output_dir)
        self._session: Optional[aiohttp.ClientSession] = None
    
    @property
    def provider_name(self) -> str:
        return "suno"
    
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
        duration: float = 120.0,
        filename_prefix: str = "bgm",
        **kwargs
    ) -> SoundGenerationResult:
        """Generate music using Suno AI."""
        start_time = time.time()
        
        if not self.api_key:
            return SoundGenerationResult(
                success=False,
                error="No Suno API key provided",
                provider=self.provider_name
            )
        
        try:
            session = await self._get_session()
            
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "prompt": prompt,
                "duration": min(duration, 240),  # Max duration
                "make_instrumental": True,  # For game music, no vocals
            }
            
            logger.info(f"[Suno] Generating music: {prompt[:50]}...")
            
            # Note: Actual Suno API endpoint may differ
            url = f"{self.API_BASE}/generate"
            
            async with session.post(
                url,
                headers=headers,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=300)  # Music gen takes time
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    logger.warning(f"[Suno] API not available or error: {response.status}")
                    return SoundGenerationResult(
                        success=False,
                        error=f"Suno API error: {response.status} - {error_text}",
                        provider=self.provider_name
                    )
                
                result = await response.json()
            
            # Handle async generation (may need polling)
            audio_url = result.get("audio_url")
            if audio_url:
                async with session.get(audio_url) as audio_response:
                    audio_data = await audio_response.read()
                
                output_path = await self._save_audio(audio_data, filename_prefix, "mp3")
                
                generation_time = int((time.time() - start_time) * 1000)
                
                return SoundGenerationResult(
                    success=True,
                    audio_path=str(output_path),
                    audio_url=audio_url,
                    audio_data=audio_data,
                    prompt_used=prompt,
                    duration_seconds=duration,
                    provider=self.provider_name,
                    generation_time_ms=generation_time,
                    cost_estimate_usd=0.05,
                )
            
            return SoundGenerationResult(
                success=False,
                error="No audio URL in response",
                provider=self.provider_name
            )
            
        except Exception as e:
            logger.error(f"[Suno] Generation failed: {e}")
            return SoundGenerationResult(
                success=False,
                error=str(e),
                provider=self.provider_name
            )
    
    async def generate_bgm(
        self,
        mood: MusicMood,
        location_name: str = "",
        style: str = "orchestral",
        duration: float = 120.0,
        **kwargs
    ) -> SoundGenerationResult:
        """
        Generate background music for a location/mood.
        
        Args:
            mood: Music mood preset
            location_name: Optional location name for context
            style: Music style (orchestral, piano, electronic, etc.)
            duration: Duration in seconds
            **kwargs: Additional options
            
        Returns:
            SoundGenerationResult with generated BGM
        """
        mood_prompt = self.MOOD_PROMPTS.get(mood, self.MOOD_PROMPTS[MusicMood.CALM])
        
        prompt = f"{mood_prompt}, {style} style"
        if location_name:
            prompt = f"music for {location_name}, {prompt}"
        prompt += ", video game soundtrack, loopable"
        
        return await self.generate(
            prompt=prompt,
            duration=duration,
            filename_prefix=f"bgm_{mood.value}_{self._safe_filename(location_name)}",
            **kwargs
        )


class PlaceholderSoundProvider(SoundProvider):
    """
    Placeholder sound provider that returns success without making API calls.
    
    Used when sound generation is disabled or in placeholder mode to avoid
    API errors and validation failures. Returns mock successful results.
    """
    
    def __init__(self, api_key: str = "", output_dir: Path = None):
        """
        Initialize placeholder provider.
        
        Args:
            api_key: Ignored - no API calls are made
            output_dir: Directory for placeholder files (optional)
        """
        if output_dir is None:
            output_dir = Path("output/assets/audio/placeholder")
        super().__init__(api_key="placeholder", output_dir=output_dir)
    
    @property
    def provider_name(self) -> str:
        return "placeholder"
    
    async def generate(
        self,
        prompt: str,
        duration: float = 10.0,
        filename_prefix: str = "placeholder",
        **kwargs
    ) -> SoundGenerationResult:
        """
        Return a successful placeholder result without generating audio.
        
        Args:
            prompt: Text prompt (logged but not used)
            duration: Desired duration (stored in result)
            filename_prefix: Prefix for placeholder reference
            **kwargs: Ignored
            
        Returns:
            SoundGenerationResult with success=True and placeholder path
        """
        logger.debug(f"[Placeholder] Simulating audio generation: {prompt[:50]}...")
        
        # Create a placeholder path (no actual file created)
        placeholder_path = self.output_dir / f"{filename_prefix}_placeholder.mp3"
        
        return SoundGenerationResult(
            success=True,
            audio_path=str(placeholder_path),
            audio_url=None,
            audio_data=None,
            prompt_used=prompt,
            duration_seconds=duration,
            provider=self.provider_name,
            generation_time_ms=0,
            cost_estimate_usd=0.0,
            metadata={"placeholder": True, "reason": "Placeholder mode enabled"}
        )
    
    async def generate_sfx(
        self,
        sfx_type: str,
        **kwargs
    ) -> SoundGenerationResult:
        """Generate placeholder SFX."""
        return await self.generate(
            prompt=f"SFX: {sfx_type}",
            duration=2.0,
            filename_prefix=f"sfx_{sfx_type}",
            **kwargs
        )
    
    async def generate_bgm(
        self,
        mood: MusicMood,
        location_name: str = "",
        duration: float = 120.0,
        **kwargs
    ) -> SoundGenerationResult:
        """Generate placeholder BGM."""
        prompt = f"BGM for {location_name}, mood: {mood.value}" if location_name else f"BGM mood: {mood.value}"
        return await self.generate(
            prompt=prompt,
            duration=duration,
            filename_prefix=f"bgm_{mood.value}_{self._safe_filename(location_name)}",
            **kwargs
        )
    
    async def generate_voice(
        self,
        text: str,
        voice_id: Optional[str] = None,
        filename_prefix: str = "voice",
        **kwargs
    ) -> SoundGenerationResult:
        """Generate placeholder voice synthesis."""
        duration_estimate = len(text) / 150  # Rough estimate
        return await self.generate(
            prompt=f"Voice: {text[:100]}",
            duration=duration_estimate,
            filename_prefix=filename_prefix,
            **kwargs
        )
    
    async def close(self):
        """No cleanup needed for placeholder provider."""
        pass


class MubertProvider(SoundProvider):
    """Mubert provider for AI-generated ambient/game music."""
    
    API_BASE = "https://api.mubert.com/v2"
    
    GENRE_MAP = {
        MusicMood.CALM: "ambient,chill",
        MusicMood.TENSE: "cinematic,dark",
        MusicMood.HAPPY: "pop,upbeat",
        MusicMood.SAD: "piano,melancholic",
        MusicMood.MYSTERIOUS: "ambient,experimental",
        MusicMood.ROMANTIC: "romantic,piano",
        MusicMood.ACTION: "electronic,energetic",
        MusicMood.EPIC: "cinematic,orchestral",
        MusicMood.HORROR: "dark ambient,horror",
        MusicMood.PEACEFUL: "nature,peaceful",
        MusicMood.MELANCHOLIC: "sad,ambient",
        MusicMood.TRIUMPHANT: "epic,uplifting",
    }
    
    def __init__(self, api_key: str, output_dir: Path):
        """
        Initialize Mubert provider.
        
        Args:
            api_key: Mubert API key
            output_dir: Directory to save audio
        """
        super().__init__(api_key, output_dir)
        self._session: Optional[aiohttp.ClientSession] = None
    
    @property
    def provider_name(self) -> str:
        return "mubert"
    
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
        duration: float = 120.0,
        filename_prefix: str = "mubert",
        **kwargs
    ) -> SoundGenerationResult:
        """Generate ambient music using Mubert."""
        start_time = time.time()
        
        if not self.api_key:
            return SoundGenerationResult(
                success=False,
                error="No Mubert API key provided",
                provider=self.provider_name
            )
        
        try:
            session = await self._get_session()
            
            headers = {
                "Content-Type": "application/json"
            }
            
            payload = {
                "method": "TTMRecordTrack",
                "params": {
                    "pat": self.api_key,
                    "prompt": prompt,
                    "duration": int(min(duration, 300)),  # Max 5 minutes
                    "format": "mp3",
                    "intensity": "medium",
                }
            }
            
            logger.info(f"[Mubert] Generating music: {prompt[:50]}...")
            
            async with session.post(
                f"{self.API_BASE}/TTM",
                headers=headers,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=300)
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    return SoundGenerationResult(
                        success=False,
                        error=f"Mubert API error: {response.status} - {error_text}",
                        provider=self.provider_name
                    )
                
                result = await response.json()
            
            # Check for success
            if result.get("status") != 1:
                error = result.get("error", {}).get("text", "Unknown error")
                return SoundGenerationResult(
                    success=False,
                    error=f"Mubert generation failed: {error}",
                    provider=self.provider_name
                )
            
            audio_url = result.get("data", {}).get("track_url")
            if not audio_url:
                return SoundGenerationResult(
                    success=False,
                    error="No track URL in response",
                    provider=self.provider_name
                )
            
            # Download the audio
            async with session.get(audio_url) as audio_response:
                audio_data = await audio_response.read()
            
            output_path = await self._save_audio(audio_data, filename_prefix, "mp3")
            
            generation_time = int((time.time() - start_time) * 1000)
            
            logger.info(f"[Mubert] Generated music in {generation_time}ms: {output_path}")
            
            return SoundGenerationResult(
                success=True,
                audio_path=str(output_path),
                audio_url=audio_url,
                audio_data=audio_data,
                prompt_used=prompt,
                duration_seconds=duration,
                provider=self.provider_name,
                generation_time_ms=generation_time,
                cost_estimate_usd=0.02,
            )
            
        except Exception as e:
            logger.error(f"[Mubert] Generation failed: {e}")
            return SoundGenerationResult(
                success=False,
                error=str(e),
                provider=self.provider_name
            )
    
    async def generate_bgm(
        self,
        mood: MusicMood,
        location_name: str = "",
        duration: float = 120.0,
        **kwargs
    ) -> SoundGenerationResult:
        """
        Generate background music for a mood.
        
        Args:
            mood: Music mood preset
            location_name: Optional location name for context
            duration: Duration in seconds
            **kwargs: Additional options
            
        Returns:
            SoundGenerationResult
        """
        genres = self.GENRE_MAP.get(mood, "ambient")
        prompt = f"{genres} music"
        if location_name:
            prompt = f"{location_name} theme, {prompt}"
        
        return await self.generate(
            prompt=prompt,
            duration=duration,
            filename_prefix=f"bgm_{mood.value}",
            **kwargs
        )


def get_sound_provider(
    provider_name: str,
    output_dir: Path,
    api_key: Optional[str] = None,
    placeholder_mode: bool = False,
    **kwargs
) -> SoundProvider:
    """
    Factory function to get a sound effect provider by name.
    
    Args:
        provider_name: Name of the provider (elevenlabs, placeholder)
        output_dir: Directory to save generated audio
        api_key: API key (uses environment variable if not provided)
        placeholder_mode: If True, return placeholder provider (no API calls)
        **kwargs: Provider-specific options
        
    Returns:
        Configured SoundProvider instance
    """
    # Return placeholder if placeholder mode is enabled
    if placeholder_mode or provider_name.lower() == "placeholder":
        logger.info("[SoundProvider] Using placeholder mode - no API calls will be made")
        return PlaceholderSoundProvider(output_dir=output_dir)
    
    providers = {
        "elevenlabs": (ElevenLabsProvider, "ELEVENLABS_API_KEY"),
        "placeholder": (PlaceholderSoundProvider, None),
    }
    
    provider_name = provider_name.lower()
    if provider_name not in providers:
        raise ValueError(f"Unknown sound provider: {provider_name}. Available: {list(providers.keys())}")
    
    provider_class, env_key = providers[provider_name]
    
    if api_key is None and env_key:
        api_key = os.getenv(env_key, "")
    
    return provider_class(api_key=api_key, output_dir=output_dir, **kwargs)


def get_music_provider(
    provider_name: str,
    output_dir: Path,
    api_key: Optional[str] = None,
    placeholder_mode: bool = False,
    **kwargs
) -> SoundProvider:
    """
    Factory function to get a music generation provider by name.
    
    Args:
        provider_name: Name of the provider (suno, mubert, placeholder)
        output_dir: Directory to save generated audio
        api_key: API key (uses environment variable if not provided)
        placeholder_mode: If True, return placeholder provider (no API calls)
        **kwargs: Provider-specific options
        
    Returns:
        Configured SoundProvider instance
    """
    # Return placeholder if placeholder mode is enabled
    if placeholder_mode or provider_name.lower() == "placeholder":
        logger.info("[MusicProvider] Using placeholder mode - no API calls will be made")
        return PlaceholderSoundProvider(output_dir=output_dir)
    
    providers = {
        "suno": (SunoProvider, "SUNO_API_KEY"),
        "mubert": (MubertProvider, "MUBERT_API_KEY"),
        "placeholder": (PlaceholderSoundProvider, None),
    }
    
    provider_name = provider_name.lower()
    if provider_name not in providers:
        raise ValueError(f"Unknown music provider: {provider_name}. Available: {list(providers.keys())}")
    
    provider_class, env_key = providers[provider_name]
    
    if api_key is None and env_key:
        api_key = os.getenv(env_key, "")
    
    return provider_class(api_key=api_key, output_dir=output_dir, **kwargs)

