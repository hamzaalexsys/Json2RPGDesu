"""
Configuration management for the Narrative-to-Engine Compiler.

Handles API keys, database paths, and runtime settings.
"""

import os
from dataclasses import dataclass, field
from typing import Optional, Dict
from pathlib import Path


# Default per-agent token budgets
# Agents that produce larger outputs get higher limits
DEFAULT_AGENT_TOKENS: Dict[str, int] = {
    "narrative_architect": 65536,  # Needs large output for full chapter structure
    "relationship_mapper": 32768,  # Many relationships for big books
    "entity_extractor": 8192,      # Per-chunk processing, smaller
    "room_builder": 16384,         # Per-location, medium
    "npc_spawner": 8192,           # Per-NPC, medium
    "combat_designer": 8192,       # Per-enemy, smaller
    "logic_scripter": 8192,        # Per-scene, smaller
    "fixer": 8192,                 # Repair operations, smaller
    "accuracy_verifier": 8192,     # Verification, smaller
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
    """Configuration for checkpointing and resume functionality."""
    enabled: bool = True
    checkpoint_dir: Path = field(default_factory=lambda: Path("output/checkpoints"))
    checkpoint_filename: str = "checkpoint.json"
    auto_resume: bool = True  # Automatically resume from checkpoint if found
    save_after_phases: bool = True  # Save checkpoint after each major phase
    
    def __post_init__(self):
        if self.enabled:
            self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
    
    @property
    def checkpoint_path(self) -> Path:
        """Get the full path to the checkpoint file."""
        return self.checkpoint_dir / self.checkpoint_filename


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
class CompilerConfig:
    """Main configuration class for the compiler."""
    llm: LLMConfig = field(default_factory=LLMConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    chunking: ChunkingConfig = field(default_factory=ChunkingConfig)
    validation: ValidationConfig = field(default_factory=ValidationConfig)
    checkpoint: CheckpointConfig = field(default_factory=CheckpointConfig)
    accuracy: AccuracyConfig = field(default_factory=AccuracyConfig)
    
    # Output settings
    output_path: Path = field(default_factory=lambda: Path("output"))
    story_filename: str = "story.json"
    
    # Debug settings
    debug: bool = False
    save_intermediate: bool = True
    log_level: str = "INFO"
    
    # Large book thresholds
    large_book_chunk_threshold: int = 50  # Books with more chunks use chunked generation
    entity_batch_size: int = 30           # Batch size for relationship mapping
    
    def __post_init__(self):
        self.output_path.mkdir(parents=True, exist_ok=True)
    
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

