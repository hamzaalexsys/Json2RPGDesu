"""
Semantic text chunker for splitting documents into meaningful segments.

Uses token counting for accurate chunk sizes and semantic boundaries
for intelligent splitting.
"""

import re
import uuid
import logging
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any, Iterator

logger = logging.getLogger(__name__)

# Try to import tiktoken for accurate token counting
try:
    import tiktoken
    TIKTOKEN_AVAILABLE = True
except ImportError:
    TIKTOKEN_AVAILABLE = False
    logger.warning("tiktoken not available. Using approximate token counting.")


@dataclass
class TextChunk:
    """Represents a text chunk."""
    id: str
    content: str
    index: int
    start_char: int
    end_char: int
    token_count: int
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def preview(self) -> str:
        """Get a preview of the chunk content."""
        if len(self.content) <= 100:
            return self.content
        return self.content[:100] + "..."


class SemanticChunker:
    """
    Splits text into semantically meaningful chunks.
    
    Features:
    - Token-aware chunking using tiktoken
    - Semantic boundary detection (paragraphs, chapters, sections)
    - Configurable overlap for context preservation
    - Metadata attachment
    
    Example:
        chunker = SemanticChunker(max_chunk_size=1000, overlap=100)
        chunks = chunker.chunk(document_text)
        
        for chunk in chunks:
            print(f"Chunk {chunk.index}: {chunk.token_count} tokens")
    """
    
    # Patterns for semantic boundaries (ordered by priority)
    BOUNDARY_PATTERNS = [
        (r'\n\s*#{1,6}\s+', 'heading'),           # Markdown headings
        (r'\n\s*Chapter\s+\d+', 'chapter'),        # Chapter markers
        (r'\n\s*CHAPTER\s+\d+', 'chapter'),        # Uppercase chapter
        (r'\n\s*Part\s+\d+', 'part'),              # Part markers
        (r'\n\s*\*\s*\*\s*\*\s*\n', 'break'),      # Scene breaks
        (r'\n\s*---+\s*\n', 'break'),              # Horizontal rules
        (r'\n\n\n+', 'section'),                    # Multiple newlines
        (r'\n\n', 'paragraph'),                     # Paragraph breaks
        (r'\.\s+', 'sentence'),                     # Sentence breaks
    ]
    
    def __init__(
        self,
        max_chunk_size: int = 2000,
        min_chunk_size: int = 100,
        overlap: int = 200,
        encoding_name: str = "cl100k_base"
    ):
        """
        Initialize the chunker.
        
        Args:
            max_chunk_size: Maximum tokens per chunk
            min_chunk_size: Minimum tokens per chunk (avoids tiny chunks)
            overlap: Number of overlapping tokens between chunks
            encoding_name: Tiktoken encoding name
        """
        self.max_chunk_size = max_chunk_size
        self.min_chunk_size = min_chunk_size
        self.overlap = overlap
        self._encoding_name = encoding_name
        self._encoder = None
        
        if TIKTOKEN_AVAILABLE:
            try:
                self._encoder = tiktoken.get_encoding(encoding_name)
            except Exception as e:
                logger.warning(f"Failed to load tiktoken encoding: {e}")
    
    def count_tokens(self, text: str) -> int:
        """
        Count tokens in text.
        
        Args:
            text: Text to count tokens for
            
        Returns:
            Token count
        """
        if self._encoder:
            return len(self._encoder.encode(text))
        else:
            # Approximate: ~4 characters per token
            return len(text) // 4
    
    def chunk(
        self,
        text: str,
        source_file: Optional[str] = None,
        base_metadata: Optional[Dict[str, Any]] = None
    ) -> List[TextChunk]:
        """
        Split text into chunks.
        
        Args:
            text: Text to chunk
            source_file: Optional source file name
            base_metadata: Optional metadata to attach to all chunks
            
        Returns:
            List of TextChunk objects
        """
        if not text.strip():
            return []
        
        chunks = []
        base_metadata = base_metadata or {}
        
        # First, split by major semantic boundaries
        segments = self._split_by_semantics(text)
        
        # Then process each segment
        current_content = ""
        current_start = 0
        chunk_index = 0
        
        for segment, segment_start in segments:
            segment_tokens = self.count_tokens(segment)
            current_tokens = self.count_tokens(current_content)
            
            # If adding this segment exceeds max, finalize current chunk
            if current_content and (current_tokens + segment_tokens > self.max_chunk_size):
                chunk = self._create_chunk(
                    content=current_content,
                    index=chunk_index,
                    start_char=current_start,
                    source_file=source_file,
                    base_metadata=base_metadata
                )
                chunks.append(chunk)
                chunk_index += 1
                
                # Start new chunk with overlap
                overlap_content = self._get_overlap(current_content)
                current_content = overlap_content + segment
                current_start = segment_start - len(overlap_content)
            else:
                current_content += segment
                if not current_content.strip():
                    current_start = segment_start
        
        # Add final chunk
        if current_content.strip():
            chunk = self._create_chunk(
                content=current_content,
                index=chunk_index,
                start_char=current_start,
                source_file=source_file,
                base_metadata=base_metadata
            )
            chunks.append(chunk)
        
        logger.info(f"Created {len(chunks)} chunks from {len(text)} characters")
        return chunks
    
    def _split_by_semantics(self, text: str) -> List[tuple[str, int]]:
        """
        Split text at semantic boundaries.
        
        Returns list of (segment, start_position) tuples.
        """
        segments = []
        current_pos = 0
        remaining = text
        
        while remaining:
            # Find the best split point
            best_split = len(remaining)
            best_type = None
            
            for pattern, boundary_type in self.BOUNDARY_PATTERNS:
                match = re.search(pattern, remaining)
                if match and match.start() < best_split and match.start() > 0:
                    best_split = match.end()
                    best_type = boundary_type
                    break
            
            # If chunk would be too large, force split at token boundary
            segment = remaining[:best_split]
            if self.count_tokens(segment) > self.max_chunk_size:
                segment = self._truncate_to_tokens(remaining, self.max_chunk_size)
                best_split = len(segment)
            
            if segment.strip():
                segments.append((segment, current_pos))
            
            current_pos += best_split
            remaining = remaining[best_split:]
        
        return segments
    
    def _truncate_to_tokens(self, text: str, max_tokens: int) -> str:
        """Truncate text to approximately max_tokens."""
        if self._encoder:
            tokens = self._encoder.encode(text)
            if len(tokens) <= max_tokens:
                return text
            truncated_tokens = tokens[:max_tokens]
            return self._encoder.decode(truncated_tokens)
        else:
            # Approximate
            target_chars = max_tokens * 4
            if len(text) <= target_chars:
                return text
            # Find sentence boundary near target
            truncated = text[:target_chars]
            last_period = truncated.rfind('.')
            if last_period > target_chars // 2:
                return truncated[:last_period + 1]
            return truncated
    
    def _get_overlap(self, text: str) -> str:
        """Get the overlap portion from the end of text."""
        if self.overlap <= 0:
            return ""
        
        if self._encoder:
            tokens = self._encoder.encode(text)
            if len(tokens) <= self.overlap:
                return text
            overlap_tokens = tokens[-self.overlap:]
            return self._encoder.decode(overlap_tokens)
        else:
            # Approximate
            target_chars = self.overlap * 4
            if len(text) <= target_chars:
                return text
            return text[-target_chars:]
    
    def _create_chunk(
        self,
        content: str,
        index: int,
        start_char: int,
        source_file: Optional[str],
        base_metadata: Dict[str, Any]
    ) -> TextChunk:
        """Create a TextChunk object."""
        chunk_id = f"chunk_{uuid.uuid4().hex[:12]}"
        token_count = self.count_tokens(content)
        
        metadata = {
            **base_metadata,
            "source_file": source_file,
            "chunk_index": index
        }
        
        return TextChunk(
            id=chunk_id,
            content=content.strip(),
            index=index,
            start_char=start_char,
            end_char=start_char + len(content),
            token_count=token_count,
            metadata=metadata
        )
    
    def chunk_by_pages(
        self,
        pages: List[str],
        source_file: Optional[str] = None
    ) -> List[TextChunk]:
        """
        Chunk text that's already split by pages.
        
        Args:
            pages: List of page texts
            source_file: Optional source file name
            
        Returns:
            List of TextChunk objects
        """
        all_chunks = []
        total_index = 0
        char_offset = 0
        
        for page_num, page_text in enumerate(pages, 1):
            page_chunks = self.chunk(
                page_text,
                source_file=source_file,
                base_metadata={"page_number": page_num}
            )
            
            for chunk in page_chunks:
                chunk.index = total_index
                chunk.start_char += char_offset
                chunk.end_char += char_offset
                all_chunks.append(chunk)
                total_index += 1
            
            char_offset += len(page_text)
        
        return all_chunks
    
    def iterate_chunks(
        self,
        text: str,
        source_file: Optional[str] = None
    ) -> Iterator[TextChunk]:
        """
        Iterate over chunks without storing all in memory.
        
        Args:
            text: Text to chunk
            source_file: Optional source file name
            
        Yields:
            TextChunk objects
        """
        for chunk in self.chunk(text, source_file):
            yield chunk

