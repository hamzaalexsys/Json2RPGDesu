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

