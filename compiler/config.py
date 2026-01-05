"""
Configuration management for the Narrative-to-Engine Compiler.

Handles API keys, database paths, and runtime settings.
"""

import os
import hashlib
from dataclasses import dataclass, field
from typing import Optional, Dict, TYPE_CHECKING
from pathlib import Path

# Import BudgetConfig - use lazy import to avoid circular imports
if TYPE_CHECKING:
    from compiler.budget import BudgetConfig as BudgetConfigType

from typing import List


# Default per-agent token budgets
# Agents that produce larger outputs get higher limits
DEFAULT_AGENT_TOKENS: Dict[str, int] = {
    "narrative_architect": 65536,  # Needs large output for full chapter structure
    "relationship_mapper": 65536,  # Many relationships for big books
    "entity_extractor": 65536,      # Per-chunk processing, smaller
    "room_builder": 65536,         # Per-location, medium
    "npc_spawner": 65536,           # Per-NPC, medium
    "combat_designer": 65536,       # Per-enemy, smaller
    "logic_scripter": 65536,        # Per-scene, smaller
    "fixer": 65536,                 # Repair operations, smaller
    "accuracy_verifier": 65536,     # Verification, smaller
    "image_generator": 32768,       # Image prompt generation
    "sound_generator": 32768,       # Sound/music prompt generation
    "asset_coherence": 32768,       # Asset coherence validation
}


@dataclass
class LLMConfig:
    """Configuration for the LLM API client."""
    api_url: str = "https://llm.chutes.ai/v1/chat/completions"
    api_token: str = field(default_factory=lambda: os.getenv(
        "CHUTES_API_TOKEN",
        "cpk_c1486f7a17a841c2b0480325443111e1.7ed0447fcd275f499079139ed385070c.ss25X7S7SM9sBFvFTFprJnRohcjp1u6R"
    ))
    model: str = "deepseek-ai/DeepSeek-V3.2-TEE"
    # Increased default - DeepSeek-V3 supports up to 64K output tokens
    max_tokens: int = 32768
    temperature: float = 0.7
    max_retries: int = 3
    retry_delay: float = 1.0
    timeout: float = 100000.0
    
    # Per-agent token budgets for optimal output sizing
    agent_tokens: Dict[str, int] = field(default_factory=lambda: DEFAULT_AGENT_TOKENS.copy())
    
    # Truncation handling settings
    enable_continuation: bool = True  # Request continuation when truncated
    max_continuations: int = 3        # Maximum continuation attempts
    
    def get_max_tokens_for_agent(self, agent_name: str) -> int:
        """Get the max_tokens setting for a specific agent."""
        return self.agent_tokens.get(agent_name, self.max_tokens)


@dataclass
class DatabaseConfig:
    """Configuration for database connections."""
    sqlite_path: Path = field(default_factory=lambda: Path("compiler/data/compiler.db"))
    chroma_path: Path = field(default_factory=lambda: Path("compiler/data/chroma"))
    
    def __post_init__(self):
        import tempfile
        
        # Check if we're in OneDrive - use temp directory to avoid sync issues
        cwd = os.getcwd()
        if "OneDrive" in cwd or os.environ.get("USE_TEMP_DB", "").lower() in ("1", "true", "yes"):
            # Use temp directory for databases to avoid OneDrive locking issues
            temp_dir = Path(tempfile.gettempdir()) / "json2rpg_compiler"
            temp_dir.mkdir(parents=True, exist_ok=True)
            self.sqlite_path = temp_dir / "compiler.db"
            self.chroma_path = temp_dir / "chroma"
        
        # Ensure directories exist
        self.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        self.chroma_path.mkdir(parents=True, exist_ok=True)


@dataclass
class ChunkingConfig:
    """Configuration for text chunking."""
    max_chunk_size: int = 2000  # tokens
    chunk_overlap: int = 200  # tokens
    min_chunk_size: int = 100  # tokens


@dataclass
class ValidationConfig:
    """Configuration for validation settings."""
    max_fix_iterations: int = 5
    require_all_paths_to_end: bool = True
    allow_loops: bool = True
    max_scene_depth: int = 100


@dataclass
class CheckpointConfig:
    """Configuration for checkpointing and resume functionality.
    
    Checkpoints are now source-aware: each source file gets its own checkpoint
    identified by a hash of the filename and content. Auto-resume is disabled
    by default and requires explicit --resume flag.
    """
    enabled: bool = True
    checkpoint_dir: Path = field(default_factory=lambda: Path("output/checkpoints"))
    auto_resume: bool = False  # Disabled by default - requires explicit --resume flag
    save_after_phases: bool = True  # Save checkpoint after each major phase
    
    # Runtime fields (set by CLI, not config file)
    explicit_resume: bool = False  # Set by --resume flag
    explicit_checkpoint_file: Optional[Path] = None  # Set by --checkpoint-file flag
    _source_hash: Optional[str] = field(default=None, repr=False)  # Computed from source
    
    def __post_init__(self):
        if self.enabled:
            self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
    
    @staticmethod
    def generate_source_hash(source_filename: str, source_content: str) -> str:
        """
        Generate a unique hash for a source file.
        
        Uses filename + first 10KB of content to create a stable identifier.
        This ensures:
        - Same file always gets same hash
        - Different editions/versions of same book get different hashes
        - Hash is short enough for filenames (8 chars)
        
        Args:
            source_filename: Name of the source file (e.g., "animal.pdf")
            source_content: Full text content of the source
            
        Returns:
            8-character hex hash string
        """
        # Use first 10KB of content to identify unique editions
        content_sample = source_content[:10240] if source_content else ""
        hash_input = f"{source_filename}:{content_sample}"
        return hashlib.sha256(hash_input.encode('utf-8')).hexdigest()[:8]
    
    def set_source(self, source_filename: str, source_content: str) -> None:
        """Set the source for checkpoint naming."""
        self._source_hash = self.generate_source_hash(source_filename, source_content)
    
    @property
    def source_hash(self) -> Optional[str]:
        """Get the current source hash."""
        return self._source_hash
    
    @property
    def checkpoint_filename(self) -> str:
        """Get the checkpoint filename for the current source."""
        if self._source_hash:
            return f"checkpoint_{self._source_hash}.json"
        return "checkpoint.json"  # Fallback for backward compatibility
    
    @property
    def checkpoint_path(self) -> Path:
        """Get the full path to the checkpoint file for current source."""
        if self.explicit_checkpoint_file:
            return self.explicit_checkpoint_file
        return self.checkpoint_dir / self.checkpoint_filename
    
    def should_resume(self) -> bool:
        """Check if we should attempt to resume from checkpoint.
        
        Returns True if:
        - explicit_resume flag is set (--resume)
        - OR explicit_checkpoint_file is provided (--checkpoint-file)
        - OR auto_resume is enabled (legacy behavior, disabled by default)
        """
        return self.explicit_resume or self.explicit_checkpoint_file is not None or self.auto_resume
    
    def list_checkpoints(self) -> list:
        """List all checkpoint files in the checkpoint directory."""
        if not self.checkpoint_dir.exists():
            return []
        return sorted(self.checkpoint_dir.glob("checkpoint_*.json"))


@dataclass
class AccuracyConfig:
    """Configuration for source accuracy verification."""
    enabled: bool = True
    verify_dialogues: bool = True      # Verify NPC dialogue against source
    verify_scenes: bool = True         # Verify scene descriptions
    verify_relationships: bool = True  # Verify relationship accuracy
    min_accuracy_score: float = 0.6    # Minimum acceptable accuracy (0-1)
    sample_rate: float = 0.3           # Sample rate for verification (0-1)
    max_verification_chunks: int = 10  # Max chunks to verify per entity


@dataclass
class ImageGenConfig:
    """Configuration for AI image generation (Visual Novel assets)."""
    enabled: bool = True
    
    # Provider settings - supports multiple providers with fallback
    provider: str = field(default_factory=lambda: os.getenv("IMAGE_GEN_PROVIDER", "dalle"))  # dalle, stable_diffusion, replicate
    fallback_provider: str = field(default_factory=lambda: os.getenv("IMAGE_GEN_FALLBACK", "replicate"))
    
    # Style settings
    style_preset: str = "anime"  # anime, realistic, painterly, pixel_art, watercolor
    art_style_prompt: str = "anime style, visual novel, high quality, detailed"
    negative_prompt: str = "blurry, low quality, distorted, deformed, ugly, bad anatomy"
    
    # Output settings
    output_dir: Path = field(default_factory=lambda: Path("output/assets/images"))
    image_format: str = "png"  # png, jpg, webp
    image_size: str = "1024x1024"  # Default size for generations
    
    # Character sprite settings
    character_expressions: List[str] = field(default_factory=lambda: [
        "neutral", "happy", "sad", "angry", "surprised", "thinking", "embarrassed"
    ])
    sprite_size: str = "512x768"  # Taller for character sprites
    
    # Background settings
    background_size: str = "1920x1080"  # Wide for backgrounds
    
    # API Keys (loaded from environment)
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    replicate_api_token: str = field(default_factory=lambda: os.getenv("REPLICATE_API_TOKEN", ""))
    stability_api_key: str = field(default_factory=lambda: os.getenv("STABILITY_API_KEY", ""))
    
    # Rate limiting
    max_concurrent_generations: int = 3
    retry_attempts: int = 3
    retry_delay: float = 2.0
    
    # Quality settings
    quality: str = "standard"  # standard, hd (for DALL-E)
    guidance_scale: float = 7.5  # For Stable Diffusion
    num_inference_steps: int = 30  # For Stable Diffusion
    
    def __post_init__(self):
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def get_provider_api_key(self, provider: str) -> str:
        """Get API key for a specific provider."""
        key_map = {
            "dalle": self.openai_api_key,
            "openai": self.openai_api_key,
            "replicate": self.replicate_api_token,
            "stable_diffusion": self.stability_api_key,
            "stability": self.stability_api_key,
        }
        return key_map.get(provider.lower(), "")


@dataclass
class SoundGenConfig:
    """Configuration for AI sound/music generation (Visual Novel audio assets)."""
    enabled: bool = True
    
    # Provider settings
    sfx_provider: str = field(default_factory=lambda: os.getenv("SFX_PROVIDER", "elevenlabs"))  # elevenlabs, freesound
    music_provider: str = field(default_factory=lambda: os.getenv("MUSIC_PROVIDER", "suno"))  # suno, mubert
    
    # Output settings
    output_dir: Path = field(default_factory=lambda: Path("output/assets/audio"))
    audio_format: str = "mp3"  # mp3, wav, ogg
    
    # Music settings
    bgm_duration: int = 120  # Default BGM duration in seconds (2 minutes for looping)
    bgm_genres: List[str] = field(default_factory=lambda: [
        "ambient", "orchestral", "piano", "electronic", "fantasy", "tension", "romantic"
    ])
    
    # SFX categories
    sfx_categories: List[str] = field(default_factory=lambda: [
        "footsteps", "doors", "ambient", "combat", "ui", "nature", "magic", "items"
    ])
    
    # API Keys (loaded from environment)
    elevenlabs_api_key: str = field(default_factory=lambda: os.getenv("ELEVENLABS_API_KEY", ""))
    suno_api_key: str = field(default_factory=lambda: os.getenv("SUNO_API_KEY", ""))
    mubert_api_key: str = field(default_factory=lambda: os.getenv("MUBERT_API_KEY", ""))
    
    # TTS settings (for character voices)
    tts_enabled: bool = False  # Enable text-to-speech for dialogue
    tts_provider: str = "elevenlabs"
    default_voice_id: str = ""  # Default ElevenLabs voice ID
    
    # Rate limiting
    max_concurrent_generations: int = 2
    retry_attempts: int = 3
    retry_delay: float = 3.0
    
    # Quality settings
    music_quality: str = "high"  # low, medium, high
    sfx_quality: str = "high"
    
    def __post_init__(self):
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def get_provider_api_key(self, provider: str) -> str:
        """Get API key for a specific provider."""
        key_map = {
            "elevenlabs": self.elevenlabs_api_key,
            "suno": self.suno_api_key,
            "mubert": self.mubert_api_key,
        }
        return key_map.get(provider.lower(), "")


@dataclass
class VisualNovelConfig:
    """Configuration for Visual Novel specific settings."""
    enabled: bool = True
    
    # UI Theme
    ui_theme: str = "visual_novel_dark"  # visual_novel_dark, visual_novel_light, classic, modern
    
    # Text settings
    text_speed: int = 30  # Characters per second
    auto_advance: bool = False
    auto_advance_delay: float = 2.0  # Seconds to wait before auto-advancing
    
    # Display settings
    show_character_names: bool = True
    show_scene_titles: bool = True
    enable_transitions: bool = True
    default_transition: str = "fade"  # fade, slide, dissolve, none
    transition_duration: float = 0.5  # seconds
    
    # Audio settings
    bgm_volume: float = 0.7
    sfx_volume: float = 0.8
    voice_volume: float = 1.0
    
    # Save/Load
    max_save_slots: int = 20
    enable_auto_save: bool = True
    auto_save_interval: int = 5  # Save every N scenes
    
    # Gallery (CG viewer)
    enable_gallery: bool = True
    enable_music_room: bool = True
    
    # Character display
    max_characters_on_screen: int = 3
    character_positions: List[str] = field(default_factory=lambda: ["left", "center", "right"])


def _default_budget_config():
    """Lazy import to avoid circular dependency."""
    from compiler.budget import BudgetConfig
    return BudgetConfig()


@dataclass
class CompilerConfig:
    """Main configuration class for the compiler."""
    llm: LLMConfig = field(default_factory=LLMConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    chunking: ChunkingConfig = field(default_factory=ChunkingConfig)
    validation: ValidationConfig = field(default_factory=ValidationConfig)
    checkpoint: CheckpointConfig = field(default_factory=CheckpointConfig)
    accuracy: AccuracyConfig = field(default_factory=AccuracyConfig)
    budget: 'BudgetConfigType' = field(default_factory=_default_budget_config)
    
    # Visual Novel asset generation configs
    image_gen: ImageGenConfig = field(default_factory=ImageGenConfig)
    sound_gen: SoundGenConfig = field(default_factory=SoundGenConfig)
    visual_novel: VisualNovelConfig = field(default_factory=VisualNovelConfig)
    
    # Output settings
    output_path: Path = field(default_factory=lambda: Path("output"))
    story_filename: str = "story.json"
    assets_path: Path = field(default_factory=lambda: Path("output/assets"))
    
    # Debug settings
    debug: bool = False
    save_intermediate: bool = True
    log_level: str = "INFO"
    
    # Large book thresholds
    large_book_chunk_threshold: int = 50  # Books with more chunks use chunked generation
    entity_batch_size: int = 30           # Batch size for relationship mapping
    
    def __post_init__(self):
        self.output_path.mkdir(parents=True, exist_ok=True)
        self.assets_path.mkdir(parents=True, exist_ok=True)
    
    @classmethod
    def from_env(cls) -> "CompilerConfig":
        """Create configuration from environment variables."""
        config = cls()
        
        # Override with environment variables if present
        if os.getenv("CHUTES_API_TOKEN"):
            config.llm.api_token = os.getenv("CHUTES_API_TOKEN")
        if os.getenv("COMPILER_DEBUG"):
            config.debug = os.getenv("COMPILER_DEBUG").lower() == "true"
        if os.getenv("COMPILER_OUTPUT"):
            config.output_path = Path(os.getenv("COMPILER_OUTPUT"))
        
        # Budget configuration from environment
        if os.getenv("COMPILER_MAX_COST"):
            try:
                config.budget.max_cost_usd = float(os.getenv("COMPILER_MAX_COST"))
            except ValueError:
                pass
        if os.getenv("COMPILER_MAX_TOKENS"):
            try:
                config.budget.max_tokens_per_compilation = int(os.getenv("COMPILER_MAX_TOKENS"))
            except ValueError:
                pass
        if os.getenv("COMPILER_ENFORCE_BUDGET"):
            config.budget.enforce_limits = os.getenv("COMPILER_ENFORCE_BUDGET").lower() == "true"
        
        # Visual Novel / Asset generation configuration
        if os.getenv("ENABLE_ASSET_GENERATION"):
            enable_assets = os.getenv("ENABLE_ASSET_GENERATION").lower() == "true"
            config.image_gen.enabled = enable_assets
            config.sound_gen.enabled = enable_assets
        if os.getenv("IMAGE_GEN_STYLE"):
            config.image_gen.style_preset = os.getenv("IMAGE_GEN_STYLE")
        if os.getenv("VISUAL_NOVEL_THEME"):
            config.visual_novel.ui_theme = os.getenv("VISUAL_NOVEL_THEME")
            
        return config


# Global configuration instance
_config: Optional[CompilerConfig] = None


def get_config() -> CompilerConfig:
    """Get the global configuration instance."""
    global _config
    if _config is None:
        _config = CompilerConfig.from_env()
    return _config


def set_config(config: CompilerConfig) -> None:
    """Set the global configuration instance."""
    global _config
    _config = config

