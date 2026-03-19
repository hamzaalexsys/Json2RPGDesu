"""
Logging configuration for the Narrative-to-Engine Compiler.

Provides structured, colorful logging for tracking compilation progress.
"""

import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional


class SafeStreamHandler(logging.StreamHandler):
    """Stream handler that degrades safely on narrow console encodings."""

    def emit(self, record):
        try:
            msg = self.format(record)
            stream = self.stream
            try:
                stream.write(msg + self.terminator)
            except UnicodeEncodeError:
                encoding = getattr(stream, "encoding", None) or "utf-8"
                safe_text = (msg + self.terminator).encode(
                    encoding,
                    errors="backslashreplace",
                ).decode(encoding, errors="ignore")
                stream.write(safe_text)
            self.flush()
        except Exception:
            self.handleError(record)


class ColoredFormatter(logging.Formatter):
    """Custom formatter with colors for terminal output."""
    
    # ANSI color codes
    COLORS = {
        'DEBUG': '\033[36m',     # Cyan
        'INFO': '\033[32m',      # Green
        'WARNING': '\033[33m',   # Yellow
        'ERROR': '\033[31m',     # Red
        'CRITICAL': '\033[35m',  # Magenta
        'RESET': '\033[0m'       # Reset
    }
    
    # Phase indicators
    PHASE_ICONS = {
        'INIT': '[INIT]',
        'INGESTION': '[INGEST]',
        'ONTOLOGY': '[ONTOLOGY]',
        'NARRATIVE': '[NARRATIVE]',
        'CONSTRUCTION': '[BUILD]',
        'VALIDATION': '[VALIDATE]',
        'REPAIR': '[REPAIR]',
        'ASSEMBLY': '[ASSEMBLE]',
        'COMPLETE': '[DONE]',
        'ERROR': '[ERROR]'
    }
    
    def format(self, record):
        # Add color based on level
        color = self.COLORS.get(record.levelname, self.COLORS['RESET'])
        reset = self.COLORS['RESET']
        
        # Format timestamp
        timestamp = datetime.fromtimestamp(record.created).strftime('%H:%M:%S')
        
        # Get module name (shortened)
        module = record.name.split('.')[-1][:12].ljust(12)
        
        # Build message
        level = record.levelname[0]  # First letter only
        message = record.getMessage()
        
        # Format the final output
        formatted = f"{color}[{timestamp}] {level} {module} | {message}{reset}"
        
        return formatted


class FileFormatter(logging.Formatter):
    """Detailed formatter for file logging."""
    
    def format(self, record):
        timestamp = datetime.fromtimestamp(record.created).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
        return f"[{timestamp}] {record.levelname:8} {record.name:30} | {record.getMessage()}"


def setup_logging(
    level: str = "INFO",
    log_file: Optional[Path] = None,
    verbose: bool = False
) -> logging.Logger:
    """
    Configure logging for the compiler.
    
    Args:
        level: Logging level (DEBUG, INFO, WARNING, ERROR)
        log_file: Optional file to write logs to
        verbose: If True, use DEBUG level
        
    Returns:
        Root logger for the compiler
    """
    if verbose:
        level = "DEBUG"
    
    # Get compiler logger
    logger = logging.getLogger("compiler")
    logger.setLevel(getattr(logging, level.upper()))
    
    # Remove existing handlers
    logger.handlers.clear()
    
    # Console handler with colors
    console_handler = SafeStreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, level.upper()))
    console_handler.setFormatter(ColoredFormatter())
    logger.addHandler(console_handler)
    
    # File handler if specified
    if log_file:
        log_file = Path(log_file)
        log_file.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)  # Always log everything to file
        file_handler.setFormatter(FileFormatter())
        logger.addHandler(file_handler)
    
    # Suppress noisy third-party loggers
    logging.getLogger("chromadb").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("aiohttp").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    
    return logger


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger for a specific module.
    
    Args:
        name: Module name (e.g., 'compiler.orchestrator')
        
    Returns:
        Logger instance
    """
    return logging.getLogger(name)


# Progress bar helper for long operations
class ProgressLogger:
    """Helper for logging progress of long operations."""
    
    def __init__(self, logger: logging.Logger, task_name: str, total: int):
        self.logger = logger
        self.task_name = task_name
        self.total = total
        self.current = 0
        self.start_time = datetime.now()
    
    def update(self, increment: int = 1, message: str = ""):
        """Update progress."""
        self.current += increment
        pct = (self.current / self.total * 100) if self.total > 0 else 0
        
        elapsed = (datetime.now() - self.start_time).total_seconds()
        rate = self.current / elapsed if elapsed > 0 else 0
        eta = (self.total - self.current) / rate if rate > 0 else 0
        
        status = f"{self.task_name}: {self.current}/{self.total} ({pct:.1f}%)"
        if message:
            status += f" - {message}"
        if eta > 0:
            status += f" [ETA: {eta:.0f}s]"
        
        self.logger.info(status)
    
    def done(self, message: str = "Complete"):
        """Mark task as complete."""
        elapsed = (datetime.now() - self.start_time).total_seconds()
        self.logger.info(f"{self.task_name}: {message} (took {elapsed:.1f}s)")

