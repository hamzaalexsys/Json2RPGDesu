"""
Configuration management for the Narrative-to-Engine Compiler.

Handles API keys, database paths, and runtime settings.
"""

import os
from dataclasses import dataclass, field
from typing import Optional
from pathlib import Path


@dataclass
class LLMConfig:
    """Configuration for the LLM API client."""
    api_url: str = "https://llm.chutes.ai/v1/chat/completions"
    api_token: str = field(default_factory=lambda: os.getenv(
        "CHUTES_API_TOKEN",
        "cpk_c1486f7a17a841c2b0480325443111e1.7ed0447fcd275f499079139ed385070c.ss25X7S7SM9sBFvFTFprJnRohcjp1u6R"
    ))
    model: str = "deepseek-ai/DeepSeek-V3.2-TEE"
    max_tokens: int = 4096
    temperature: float = 0.7
    max_retries: int = 3
    retry_delay: float = 1.0
    timeout: float = 120.0


@dataclass
class DatabaseConfig:
    """Configuration for database connections."""
    sqlite_path: Path = field(default_factory=lambda: Path("compiler/data/compiler.db"))
    chroma_path: Path = field(default_factory=lambda: Path("compiler/data/chroma"))
    
    def __post_init__(self):
        # Ensure data directory exists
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
class CompilerConfig:
    """Main configuration class for the compiler."""
    llm: LLMConfig = field(default_factory=LLMConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    chunking: ChunkingConfig = field(default_factory=ChunkingConfig)
    validation: ValidationConfig = field(default_factory=ValidationConfig)
    
    # Output settings
    output_path: Path = field(default_factory=lambda: Path("output"))
    story_filename: str = "story.json"
    
    # Debug settings
    debug: bool = False
    save_intermediate: bool = True
    log_level: str = "INFO"
    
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

