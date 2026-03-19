"""
Unit tests for image and sound providers.

Tests:
- PlaceholderSoundProvider returns success without API calls
- GoogleGeminiImageProvider structure and configuration
- Factory functions with placeholder mode
"""

import base64
import pytest
import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, patch, MagicMock

from compiler.providers.sound_providers import (
    PlaceholderSoundProvider,
    SoundGenerationResult,
    MusicMood,
    get_sound_provider,
    get_music_provider,
)
from compiler.providers.image_providers import (
    GoogleGeminiImageProvider,
    ImageGenerationResult,
    ImageReference,
    ImageStyle,
    OpenRouterImageProvider,
    get_image_provider,
)


_TINY_PNG_BYTES = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010804000000b51c0c02"
    "0000000b49444154789c6360000002000154a24f5d0000000049454e44ae426082"
)


class _FakeResponse:
    def __init__(self, status=200, payload=None, text=""):
        self.status = status
        self._payload = payload or {}
        self._text = text

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def json(self):
        return self._payload

    async def text(self):
        return self._text

    def raise_for_status(self):
        if self.status >= 400:
            raise RuntimeError(self._text or f"HTTP {self.status}")


class _FakeOpenRouterSession:
    def __init__(self, response_payload):
        self.response_payload = response_payload
        self.closed = False
        self.last_json = None

    def post(self, url, headers=None, json=None, timeout=None):
        self.last_json = json
        return _FakeResponse(status=200, payload=self.response_payload)

    def get(self, url, headers=None):
        raise AssertionError("OpenRouter provider should not fetch a data URL")


class TestPlaceholderSoundProvider:
    """Tests for PlaceholderSoundProvider."""
    
    @pytest.fixture
    def provider(self, tmp_path):
        """Create a placeholder provider for testing."""
        return PlaceholderSoundProvider(output_dir=tmp_path)
    
    def test_provider_name(self, provider):
        """Test provider name is 'placeholder'."""
        assert provider.provider_name == "placeholder"
    
    def test_api_key_is_placeholder(self, provider):
        """Test API key is set to 'placeholder'."""
        assert provider.api_key == "placeholder"
    
    @pytest.mark.asyncio
    async def test_generate_returns_success(self, provider):
        """Test generate always returns success."""
        result = await provider.generate(
            prompt="Test sound effect",
            duration=5.0,
            filename_prefix="test"
        )
        
        assert result.success is True
        assert result.error is None
        assert result.provider == "placeholder"
        assert result.duration_seconds == 5.0
        assert result.cost_estimate_usd == 0.0
        assert result.metadata.get("placeholder") is True
    
    @pytest.mark.asyncio
    async def test_generate_sfx_returns_success(self, provider):
        """Test generate_sfx returns success."""
        result = await provider.generate_sfx(sfx_type="click")
        
        assert result.success is True
        assert "click" in result.prompt_used
    
    @pytest.mark.asyncio
    async def test_generate_bgm_returns_success(self, provider):
        """Test generate_bgm returns success."""
        result = await provider.generate_bgm(
            mood=MusicMood.CALM,
            location_name="Forest",
            duration=120.0
        )
        
        assert result.success is True
        assert result.duration_seconds == 120.0
        assert "Forest" in result.prompt_used or "calm" in result.prompt_used.lower()
    
    @pytest.mark.asyncio
    async def test_generate_voice_returns_success(self, provider):
        """Test generate_voice returns success."""
        result = await provider.generate_voice(
            text="Hello, this is a test voice line.",
            voice_id="test_voice"
        )
        
        assert result.success is True
        assert "Hello" in result.prompt_used
    
    @pytest.mark.asyncio
    async def test_close_does_not_error(self, provider):
        """Test close() doesn't raise any errors."""
        await provider.close()  # Should not raise


class TestSoundProviderFactory:
    """Tests for get_sound_provider and get_music_provider factories."""
    
    def test_get_sound_provider_placeholder_mode(self, tmp_path):
        """Test factory returns placeholder when placeholder_mode=True."""
        provider = get_sound_provider(
            provider_name="elevenlabs",
            output_dir=tmp_path,
            placeholder_mode=True
        )
        
        assert provider.provider_name == "placeholder"
    
    def test_get_sound_provider_placeholder_name(self, tmp_path):
        """Test factory returns placeholder when provider_name='placeholder'."""
        provider = get_sound_provider(
            provider_name="placeholder",
            output_dir=tmp_path
        )
        
        assert provider.provider_name == "placeholder"
    
    def test_get_music_provider_placeholder_mode(self, tmp_path):
        """Test music factory returns placeholder when placeholder_mode=True."""
        provider = get_music_provider(
            provider_name="suno",
            output_dir=tmp_path,
            placeholder_mode=True
        )
        
        assert provider.provider_name == "placeholder"
    
    def test_get_music_provider_placeholder_name(self, tmp_path):
        """Test music factory returns placeholder when provider_name='placeholder'."""
        provider = get_music_provider(
            provider_name="placeholder",
            output_dir=tmp_path
        )
        
        assert provider.provider_name == "placeholder"


class TestGoogleGeminiImageProvider:
    """Tests for GoogleGeminiImageProvider."""
    
    @pytest.fixture
    def provider(self, tmp_path):
        """Create a Google provider for testing."""
        return GoogleGeminiImageProvider(
            api_key="test_api_key",
            output_dir=tmp_path
        )
    
    def test_provider_name(self, provider):
        """Test provider name is 'google'."""
        assert provider.provider_name == "google"
    
    def test_default_model(self, provider):
        """Test default model is set."""
        assert provider.model == "imagen-3.0-generate-002"
    
    def test_custom_model(self, tmp_path):
        """Test custom model can be set."""
        provider = GoogleGeminiImageProvider(
            api_key="test",
            output_dir=tmp_path,
            model="custom-model"
        )
        assert provider.model == "custom-model"
    
    def test_build_style_prompt_anime(self, provider):
        """Test style prompt building for anime."""
        result = provider._build_style_prompt("A character", ImageStyle.ANIME)
        
        assert "A character" in result
        assert "anime" in result.lower()
    
    def test_build_style_prompt_realistic(self, provider):
        """Test style prompt building for realistic."""
        result = provider._build_style_prompt("A landscape", ImageStyle.REALISTIC)
        
        assert "A landscape" in result
        assert "photorealistic" in result.lower() or "realistic" in result.lower()
    
    @pytest.mark.asyncio
    async def test_generate_without_api_key_returns_error(self, tmp_path):
        """Test generate returns error when no API key."""
        provider = GoogleGeminiImageProvider(
            api_key="",
            output_dir=tmp_path
        )
        
        result = await provider.generate(prompt="Test image")
        
        assert result.success is False
        assert "API key" in result.error
    
    @pytest.mark.asyncio
    async def test_close_does_not_error(self, provider):
        """Test close() doesn't raise any errors."""
        await provider.close()  # Should not raise


class TestImageProviderFactory:
    """Tests for get_image_provider factory."""
    
    def test_get_google_provider(self, tmp_path):
        """Test factory returns Google provider."""
        provider = get_image_provider(
            provider_name="google",
            output_dir=tmp_path,
            api_key="test_key"
        )
        
        assert provider.provider_name == "google"
    
    def test_get_gemini_alias(self, tmp_path):
        """Test factory accepts 'gemini' as alias."""
        provider = get_image_provider(
            provider_name="gemini",
            output_dir=tmp_path,
            api_key="test_key"
        )
        
        assert provider.provider_name == "google"
    
    def test_get_imagen_alias(self, tmp_path):
        """Test factory accepts 'imagen' as alias."""
        provider = get_image_provider(
            provider_name="imagen",
            output_dir=tmp_path,
            api_key="test_key"
        )
        
        assert provider.provider_name == "google"

    def test_get_openrouter_provider(self, tmp_path):
        """Test factory returns OpenRouter provider."""
        provider = get_image_provider(
            provider_name="openrouter",
            output_dir=tmp_path,
            api_key="test_key"
        )

        assert provider.provider_name == "openrouter"
    
    def test_invalid_provider_raises_error(self, tmp_path):
        """Test factory raises error for invalid provider."""
        with pytest.raises(ValueError, match="Unknown image provider"):
            get_image_provider(
                provider_name="invalid_provider",
                output_dir=tmp_path
            )


class TestProviderConfig:
    """Tests for provider configuration integration."""
    
    def test_sound_gen_config_placeholder_default(self):
        """Test SoundGenConfig defaults to placeholder mode."""
        from compiler.config import SoundGenConfig
        
        config = SoundGenConfig()
        
        assert config.placeholder_mode is True
        assert config.sfx_provider == "placeholder"
        assert config.music_provider == "placeholder"
    
    def test_image_gen_config_openrouter_default(self):
        """Test ImageGenConfig defaults to OpenRouter provider."""
        from compiler.config import ImageGenConfig
        
        config = ImageGenConfig()
        
        assert config.provider == "openrouter"
        assert config.openrouter_image_model == "google/gemini-3.1-flash-image-preview"
        assert config.require_live_images is False
    
    def test_image_gen_config_get_api_key(self):
        """Test ImageGenConfig returns correct API key for providers."""
        from compiler.config import ImageGenConfig
        
        config = ImageGenConfig()
        
        # OpenRouter key
        assert config.get_provider_api_key("openrouter") == config.openrouter_api_key

        # Google API key
        assert config.get_provider_api_key("google") == config.google_api_key
        assert config.get_provider_api_key("gemini") == config.google_api_key
        assert config.get_provider_api_key("imagen") == config.google_api_key


class TestOpenRouterImageProvider:
    """Tests for the OpenRouter image provider and reference normalization."""

    def test_local_reference_path_becomes_data_url(self, tmp_path):
        """Local reference images should be normalized to base64 data URLs."""
        image_path = tmp_path / "reference.png"
        image_path.write_bytes(_TINY_PNG_BYTES)

        reference = ImageReference.from_value(image_path)

        assert reference.kind == "path"
        assert reference.as_url().startswith("data:image/png;base64,")

    @pytest.mark.asyncio
    async def test_generate_parses_images_usage_and_references(self, tmp_path):
        """OpenRouter provider should normalize references and parse image responses."""
        provider = OpenRouterImageProvider(
            api_key="test_key",
            output_dir=tmp_path,
            pricing={
                "input_per_million_tokens_usd": 10.0,
                "output_per_million_tokens_usd": 20.0,
                "image_usd": 0.5,
            },
        )

        local_reference = tmp_path / "character_ref.png"
        local_reference.write_bytes(_TINY_PNG_BYTES)
        # Replace the hex data URL with valid base64 for the generated image payload.
        generated_data_url = "data:image/png;base64," + base64.b64encode(_TINY_PNG_BYTES).decode("ascii")

        fake_session = _FakeOpenRouterSession(
            {
                "id": "resp_123",
                "choices": [
                    {
                        "message": {
                            "images": [
                                {"image_url": {"url": generated_data_url}}
                            ]
                        }
                    }
                ],
                "usage": {
                    "prompt_tokens": 1000,
                    "completion_tokens": 500,
                },
            }
        )
        provider._session = fake_session

        result = await provider.generate(
            prompt="Generate Luna in a forest",
            references=[local_reference, "https://example.com/reference.png"],
            filename_prefix="openrouter_test",
        )

        assert result.success is True
        assert result.provider == "openrouter"
        assert Path(result.image_path).exists()
        assert result.metadata["usage"]["prompt_tokens"] == 1000
        assert result.cost_estimate_usd == pytest.approx(0.52)

        content = fake_session.last_json["messages"][0]["content"]
        assert content[0]["type"] == "text"
        assert content[1]["type"] == "image_url"
        assert content[1]["image_url"]["url"].startswith("data:image/png;base64,")
        assert content[2]["image_url"]["url"] == "https://example.com/reference.png"


class TestStoryAssemblerVNConfig:
    """Tests for StoryAssembler VN config generation."""
    
    def test_assembler_includes_vn_fields(self):
        """Test assembler includes Visual Novel config fields."""
        from compiler.stitcher.assembler import StoryAssembler
        
        assembler = StoryAssembler()
        
        # Minimal valid story with just start and end scenes
        scenes = {
            "start": {
                "title": "Start",
                "description": {"text": "The beginning"},
                "choices": [{"text": "Continue", "next_scene": "end"}]
            }
        }
        
        result = assembler.assemble(scenes)
        
        config = result["story"]["config"]
        
        # Check VN-specific fields exist
        assert "visual_novel_mode" in config
        assert config["visual_novel_mode"] is True
        
        assert "title" in config
        assert "author" in config
        assert "version" in config
        
        assert "text_speed" in config
        assert "auto_advance" in config
        assert "auto_advance_delay" in config
        
        assert "character_assets" in config
        assert "location_assets" in config
        assert "style_guide" in config
        assert "asset_manifest_path" in config
        
        assert "menu_music" in config
        assert "title_background" in config
        
        assert "default_transition" in config
        assert "enable_gallery" in config
    
    def test_assembler_preserves_provided_config(self):
        """Test assembler preserves user-provided config values."""
        from compiler.stitcher.assembler import StoryAssembler
        
        assembler = StoryAssembler()
        
        scenes = {
            "config": {
                "title": "My Custom Story",
                "author": "Test Author",
                "text_speed": 50,
                "visual_novel_mode": False,  # Override default
            },
            "start": {
                "title": "Start",
                "description": {"text": "The beginning"},
                "choices": [{"text": "Continue", "next_scene": "end"}]
            }
        }
        
        result = assembler.assemble(scenes)
        
        config = result["story"]["config"]
        
        # User values should be preserved
        assert config["title"] == "My Custom Story"
        assert config["author"] == "Test Author"
        assert config["text_speed"] == 50
        assert config["visual_novel_mode"] is False
        
        # Default values should still be present for unspecified fields
        assert "character_assets" in config
        assert "default_transition" in config
        assert "style_guide" in config
        assert "asset_manifest_path" in config
