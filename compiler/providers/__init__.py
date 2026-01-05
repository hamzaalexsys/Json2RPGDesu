"""
Asset generation providers for the Visual Novel compiler.

Provides abstraction layers for:
- Image generation (DALL-E, Stable Diffusion, Replicate)
- Sound generation (ElevenLabs, Suno, Mubert)
"""

from .image_providers import (
    ImageProvider,
    ImageGenerationResult,
    DALLEProvider,
    ReplicateImageProvider,
    StabilityProvider,
    get_image_provider,
)

from .sound_providers import (
    SoundProvider,
    SoundGenerationResult,
    ElevenLabsProvider,
    SunoProvider,
    MubertProvider,
    get_sound_provider,
    get_music_provider,
)

__all__ = [
    # Image providers
    "ImageProvider",
    "ImageGenerationResult",
    "DALLEProvider",
    "ReplicateImageProvider",
    "StabilityProvider",
    "get_image_provider",
    # Sound providers
    "SoundProvider",
    "SoundGenerationResult",
    "ElevenLabsProvider",
    "SunoProvider",
    "MubertProvider",
    "get_sound_provider",
    "get_music_provider",
]

