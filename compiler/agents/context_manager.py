"""
Context Manager for handling large content in LLM agents.

This module provides hybrid chunked/multi-agent context handling:
- Automatic content chunking when context exceeds limits
- Sub-agent delegation for parallel processing
- Result aggregation and deduplication
- Fallback strategies for context overflow
"""

import asyncio
import logging
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Callable, TypeVar, Generic, Awaitable
from enum import Enum
import hashlib
import json

logger = logging.getLogger(__name__)

T = TypeVar('T')


class ContextStrategy(Enum):
    """Strategy for handling context overflow."""
    CHUNKED = "chunked"           # Split content into chunks, process sequentially
    PARALLEL = "parallel"         # Split and process in parallel with sub-agents
    SUMMARIZE = "summarize"       # Summarize content first, then process
    HIERARCHICAL = "hierarchical"  # Multi-level summarization
    SLIDING_WINDOW = "sliding_window"  # Process with sliding context window


@dataclass
class ChunkResult(Generic[T]):
    """Result from processing a single chunk."""
    chunk_index: int
    chunk_id: str
    result: T
    success: bool
    error: Optional[str] = None
    token_count: int = 0


@dataclass
class AggregatedResult(Generic[T]):
    """Aggregated results from multiple chunks."""
    results: List[T]
    total_chunks: int
    successful_chunks: int
    failed_chunks: int
    total_tokens: int = 0
    strategy_used: ContextStrategy = ContextStrategy.CHUNKED
    
    @property
    def success_rate(self) -> float:
        """Get percentage of successful chunks."""
        if self.total_chunks == 0:
            return 0.0
        return self.successful_chunks / self.total_chunks


@dataclass
class ContextConfig:
    """Configuration for context management."""
    max_context_tokens: int = 28000       # Max tokens for main context
    max_chunk_tokens: int = 8000          # Max tokens per chunk
    overlap_tokens: int = 500              # Overlap between chunks
    min_chunk_tokens: int = 1000           # Minimum chunk size
    max_parallel_chunks: int = 3           # Max parallel sub-agent calls
    summarization_ratio: float = 0.3       # Target summary size ratio
    retry_on_failure: bool = True
    max_retries: int = 2
    
    # Estimation: ~4 chars per token for English
    chars_per_token: float = 4.0
    
    def estimate_tokens(self, text: str) -> int:
        """Estimate token count for text."""
        return int(len(text) / self.chars_per_token)


class ContentChunker:
    """
    Splits content into manageable chunks for LLM processing.
    
    Features:
    - Preserves semantic boundaries (paragraphs, sections)
    - Maintains context overlap between chunks
    - Generates unique chunk IDs for tracking
    """
    
    def __init__(self, config: Optional[ContextConfig] = None):
        self.config = config or ContextConfig()
    
    def chunk_text(
        self,
        text: str,
        preserve_paragraphs: bool = True,
        metadata: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Split text into chunks.
        
        Args:
            text: Text to chunk
            preserve_paragraphs: Try to split at paragraph boundaries
            metadata: Optional metadata to include with each chunk
            
        Returns:
            List of chunk dictionaries with content and metadata
        """
        estimated_tokens = self.config.estimate_tokens(text)
        
        # If text fits in one chunk, return as-is
        if estimated_tokens <= self.config.max_chunk_tokens:
            return [{
                'chunk_index': 0,
                'chunk_id': self._generate_chunk_id(text, 0),
                'content': text,
                'start_char': 0,
                'end_char': len(text),
                'estimated_tokens': estimated_tokens,
                'total_chunks': 1,
                'metadata': metadata or {}
            }]
        
        # Split into chunks
        chunks = []
        
        if preserve_paragraphs:
            chunks = self._chunk_by_paragraphs(text, metadata)
        else:
            chunks = self._chunk_by_size(text, metadata)
        
        return chunks
    
    def _chunk_by_paragraphs(
        self,
        text: str,
        metadata: Optional[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Chunk text while trying to preserve paragraph boundaries."""
        paragraphs = text.split('\n\n')
        
        chunks = []
        current_chunk = []
        current_tokens = 0
        chunk_start = 0
        
        max_chunk = self.config.max_chunk_tokens
        overlap = self.config.overlap_tokens
        
        for i, para in enumerate(paragraphs):
            para_tokens = self.config.estimate_tokens(para)
            
            # If single paragraph exceeds max, split it
            if para_tokens > max_chunk:
                # Flush current chunk first
                if current_chunk:
                    chunk_text = '\n\n'.join(current_chunk)
                    chunks.append(self._create_chunk_entry(
                        chunk_text, len(chunks), chunk_start, metadata
                    ))
                    current_chunk = []
                    current_tokens = 0
                
                # Split large paragraph by sentences
                sentences = self._split_sentences(para)
                for sent in sentences:
                    sent_tokens = self.config.estimate_tokens(sent)
                    if current_tokens + sent_tokens > max_chunk and current_chunk:
                        chunk_text = ' '.join(current_chunk)
                        chunks.append(self._create_chunk_entry(
                            chunk_text, len(chunks), chunk_start, metadata
                        ))
                        # Add overlap from end of previous chunk
                        overlap_text = self._get_overlap_text(chunk_text, overlap)
                        current_chunk = [overlap_text] if overlap_text else []
                        current_tokens = self.config.estimate_tokens(overlap_text) if overlap_text else 0
                    
                    current_chunk.append(sent)
                    current_tokens += sent_tokens
            
            elif current_tokens + para_tokens > max_chunk:
                # Would exceed max, start new chunk
                if current_chunk:
                    chunk_text = '\n\n'.join(current_chunk)
                    chunks.append(self._create_chunk_entry(
                        chunk_text, len(chunks), chunk_start, metadata
                    ))
                    
                    # Add overlap
                    overlap_text = self._get_overlap_text(chunk_text, overlap)
                    chunk_start = chunks[-1]['end_char'] - len(overlap_text)
                    current_chunk = [overlap_text, para] if overlap_text else [para]
                    current_tokens = self.config.estimate_tokens('\n\n'.join(current_chunk))
                else:
                    current_chunk = [para]
                    current_tokens = para_tokens
            else:
                current_chunk.append(para)
                current_tokens += para_tokens
        
        # Don't forget the last chunk
        if current_chunk:
            chunk_text = '\n\n'.join(current_chunk)
            chunks.append(self._create_chunk_entry(
                chunk_text, len(chunks), chunk_start, metadata
            ))
        
        # Update total_chunks count
        for chunk in chunks:
            chunk['total_chunks'] = len(chunks)
        
        return chunks
    
    def _chunk_by_size(
        self,
        text: str,
        metadata: Optional[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Chunk text by character count (simpler approach)."""
        chars_per_chunk = int(self.config.max_chunk_tokens * self.config.chars_per_token)
        overlap_chars = int(self.config.overlap_tokens * self.config.chars_per_token)
        
        chunks = []
        start = 0
        
        while start < len(text):
            end = min(start + chars_per_chunk, len(text))
            
            # Try to end at a sentence boundary
            if end < len(text):
                for boundary in ['. ', '.\n', '! ', '? ', '\n\n']:
                    last_boundary = text.rfind(boundary, start + chars_per_chunk // 2, end)
                    if last_boundary != -1:
                        end = last_boundary + len(boundary)
                        break
            
            chunk_text = text[start:end]
            chunks.append(self._create_chunk_entry(
                chunk_text, len(chunks), start, metadata
            ))
            
            # Move start with overlap
            start = end - overlap_chars if end < len(text) else end
        
        # Update total_chunks
        for chunk in chunks:
            chunk['total_chunks'] = len(chunks)
        
        return chunks
    
    def _create_chunk_entry(
        self,
        content: str,
        index: int,
        start_char: int,
        metadata: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Create a chunk entry dictionary."""
        return {
            'chunk_index': index,
            'chunk_id': self._generate_chunk_id(content, index),
            'content': content,
            'start_char': start_char,
            'end_char': start_char + len(content),
            'estimated_tokens': self.config.estimate_tokens(content),
            'total_chunks': 0,  # Updated later
            'metadata': metadata or {}
        }
    
    def _generate_chunk_id(self, content: str, index: int) -> str:
        """Generate unique ID for a chunk."""
        hash_input = f"{index}:{content[:100]}"
        return hashlib.md5(hash_input.encode()).hexdigest()[:12]
    
    def _split_sentences(self, text: str) -> List[str]:
        """Split text into sentences."""
        import re
        sentences = re.split(r'(?<=[.!?])\s+', text)
        return [s.strip() for s in sentences if s.strip()]
    
    def _get_overlap_text(self, text: str, target_tokens: int) -> str:
        """Get the end portion of text for overlap."""
        target_chars = int(target_tokens * self.config.chars_per_token)
        if len(text) <= target_chars:
            return text
        return text[-target_chars:]


class ContextManager:
    """
    Manages context for LLM agents with overflow handling.
    
    Provides:
    - Automatic detection of context overflow
    - Strategy selection based on content type
    - Chunked processing with aggregation
    - Parallel sub-agent delegation
    
    Example:
        manager = ContextManager(llm_client)
        
        async def process_chunk(content, context):
            # Agent logic here
            return result
        
        result = await manager.process_with_fallback(
            content=large_text,
            processor=process_chunk,
            strategy=ContextStrategy.PARALLEL
        )
    """
    
    def __init__(
        self,
        config: Optional[ContextConfig] = None,
        llm_client: Optional[Any] = None
    ):
        """
        Initialize context manager.
        
        Args:
            config: Configuration for context handling
            llm_client: LLM client for summarization
        """
        self.config = config or ContextConfig()
        self._llm_client = llm_client
        self._chunker = ContentChunker(self.config)
    
    def needs_chunking(self, content: str) -> bool:
        """Check if content needs to be chunked."""
        estimated_tokens = self.config.estimate_tokens(content)
        return estimated_tokens > self.config.max_context_tokens
    
    def estimate_chunks(self, content: str) -> int:
        """Estimate how many chunks content will produce."""
        estimated_tokens = self.config.estimate_tokens(content)
        if estimated_tokens <= self.config.max_chunk_tokens:
            return 1
        return max(1, int(estimated_tokens / (self.config.max_chunk_tokens - self.config.overlap_tokens)))
    
    async def process_with_fallback(
        self,
        content: str,
        processor: Callable[[str, Dict[str, Any]], Awaitable[T]],
        context: Optional[Dict[str, Any]] = None,
        strategy: ContextStrategy = ContextStrategy.CHUNKED,
        aggregator: Optional[Callable[[List[T]], T]] = None
    ) -> AggregatedResult[T]:
        """
        Process content with automatic fallback for context overflow.
        
        Args:
            content: Content to process
            processor: Async function that processes content
            context: Additional context to pass to processor
            strategy: Strategy for handling overflow
            aggregator: Function to aggregate chunk results
            
        Returns:
            AggregatedResult with combined results
        """
        context = context or {}
        
        # Try full content first if within limits
        if not self.needs_chunking(content):
            try:
                result = await processor(content, context)
                return AggregatedResult(
                    results=[result],
                    total_chunks=1,
                    successful_chunks=1,
                    failed_chunks=0,
                    strategy_used=strategy
                )
            except Exception as e:
                if "context" in str(e).lower() or "token" in str(e).lower():
                    logger.warning(f"Context overflow detected, falling back to chunked processing: {e}")
                else:
                    raise
        
        # Use selected strategy
        if strategy == ContextStrategy.CHUNKED:
            return await self._process_chunked(content, processor, context, aggregator)
        elif strategy == ContextStrategy.PARALLEL:
            return await self._process_parallel(content, processor, context, aggregator)
        elif strategy == ContextStrategy.SUMMARIZE:
            return await self._process_with_summary(content, processor, context)
        elif strategy == ContextStrategy.SLIDING_WINDOW:
            return await self._process_sliding_window(content, processor, context, aggregator)
        else:
            # Default to chunked
            return await self._process_chunked(content, processor, context, aggregator)
    
    async def _process_chunked(
        self,
        content: str,
        processor: Callable[[str, Dict[str, Any]], Awaitable[T]],
        context: Dict[str, Any],
        aggregator: Optional[Callable[[List[T]], T]]
    ) -> AggregatedResult[T]:
        """Process content in sequential chunks."""
        chunks = self._chunker.chunk_text(content)
        results: List[ChunkResult[T]] = []
        
        logger.info(f"Processing {len(chunks)} chunks sequentially")
        
        for chunk in chunks:
            chunk_context = {
                **context,
                'chunk_index': chunk['chunk_index'],
                'chunk_id': chunk['chunk_id'],
                'total_chunks': chunk['total_chunks'],
                'is_chunked': True
            }
            
            try:
                result = await processor(chunk['content'], chunk_context)
                results.append(ChunkResult(
                    chunk_index=chunk['chunk_index'],
                    chunk_id=chunk['chunk_id'],
                    result=result,
                    success=True,
                    token_count=chunk['estimated_tokens']
                ))
            except Exception as e:
                logger.error(f"Error processing chunk {chunk['chunk_index']}: {e}")
                results.append(ChunkResult(
                    chunk_index=chunk['chunk_index'],
                    chunk_id=chunk['chunk_id'],
                    result=None,
                    success=False,
                    error=str(e)
                ))
                
                # Retry if configured
                if self.config.retry_on_failure:
                    for retry in range(self.config.max_retries):
                        try:
                            await asyncio.sleep(1 * (retry + 1))
                            result = await processor(chunk['content'], chunk_context)
                            results[-1] = ChunkResult(
                                chunk_index=chunk['chunk_index'],
                                chunk_id=chunk['chunk_id'],
                                result=result,
                                success=True,
                                token_count=chunk['estimated_tokens']
                            )
                            break
                        except Exception:
                            continue
        
        successful = [r for r in results if r.success]
        return AggregatedResult(
            results=[r.result for r in successful],
            total_chunks=len(chunks),
            successful_chunks=len(successful),
            failed_chunks=len(chunks) - len(successful),
            total_tokens=sum(r.token_count for r in results),
            strategy_used=ContextStrategy.CHUNKED
        )
    
    async def _process_parallel(
        self,
        content: str,
        processor: Callable[[str, Dict[str, Any]], Awaitable[T]],
        context: Dict[str, Any],
        aggregator: Optional[Callable[[List[T]], T]]
    ) -> AggregatedResult[T]:
        """Process chunks in parallel with limited concurrency."""
        chunks = self._chunker.chunk_text(content)
        
        logger.info(f"Processing {len(chunks)} chunks in parallel (max {self.config.max_parallel_chunks})")
        
        semaphore = asyncio.Semaphore(self.config.max_parallel_chunks)
        
        async def process_with_semaphore(chunk: Dict[str, Any]) -> ChunkResult[T]:
            async with semaphore:
                chunk_context = {
                    **context,
                    'chunk_index': chunk['chunk_index'],
                    'chunk_id': chunk['chunk_id'],
                    'total_chunks': chunk['total_chunks'],
                    'is_chunked': True
                }
                
                try:
                    result = await processor(chunk['content'], chunk_context)
                    return ChunkResult(
                        chunk_index=chunk['chunk_index'],
                        chunk_id=chunk['chunk_id'],
                        result=result,
                        success=True,
                        token_count=chunk['estimated_tokens']
                    )
                except Exception as e:
                    logger.error(f"Error processing chunk {chunk['chunk_index']}: {e}")
                    return ChunkResult(
                        chunk_index=chunk['chunk_index'],
                        chunk_id=chunk['chunk_id'],
                        result=None,
                        success=False,
                        error=str(e)
                    )
        
        tasks = [process_with_semaphore(chunk) for chunk in chunks]
        results = await asyncio.gather(*tasks)
        
        # Sort by chunk index
        results = sorted(results, key=lambda r: r.chunk_index)
        
        successful = [r for r in results if r.success]
        return AggregatedResult(
            results=[r.result for r in successful],
            total_chunks=len(chunks),
            successful_chunks=len(successful),
            failed_chunks=len(chunks) - len(successful),
            total_tokens=sum(r.token_count for r in results),
            strategy_used=ContextStrategy.PARALLEL
        )
    
    async def _process_with_summary(
        self,
        content: str,
        processor: Callable[[str, Dict[str, Any]], Awaitable[T]],
        context: Dict[str, Any]
    ) -> AggregatedResult[T]:
        """Summarize content first, then process."""
        if not self._llm_client:
            # Fall back to chunked if no LLM client
            return await self._process_chunked(content, processor, context, None)
        
        # Generate summary
        summary = await self._summarize_content(content)
        
        # Process with summary
        summary_context = {
            **context,
            'is_summarized': True,
            'original_length': len(content)
        }
        
        try:
            result = await processor(summary, summary_context)
            return AggregatedResult(
                results=[result],
                total_chunks=1,
                successful_chunks=1,
                failed_chunks=0,
                strategy_used=ContextStrategy.SUMMARIZE
            )
        except Exception as e:
            logger.error(f"Error processing summary: {e}")
            # Fall back to chunked
            return await self._process_chunked(content, processor, context, None)
    
    async def _process_sliding_window(
        self,
        content: str,
        processor: Callable[[str, Dict[str, Any]], Awaitable[T]],
        context: Dict[str, Any],
        aggregator: Optional[Callable[[List[T]], T]]
    ) -> AggregatedResult[T]:
        """Process with sliding window, maintaining running context."""
        chunks = self._chunker.chunk_text(content)
        results: List[ChunkResult[T]] = []
        running_context = ""
        
        logger.info(f"Processing {len(chunks)} chunks with sliding window")
        
        for chunk in chunks:
            # Build context with running summary
            window_content = f"{running_context}\n\n{chunk['content']}" if running_context else chunk['content']
            
            chunk_context = {
                **context,
                'chunk_index': chunk['chunk_index'],
                'chunk_id': chunk['chunk_id'],
                'total_chunks': chunk['total_chunks'],
                'is_chunked': True,
                'has_prior_context': bool(running_context)
            }
            
            try:
                result = await processor(window_content, chunk_context)
                results.append(ChunkResult(
                    chunk_index=chunk['chunk_index'],
                    chunk_id=chunk['chunk_id'],
                    result=result,
                    success=True,
                    token_count=chunk['estimated_tokens']
                ))
                
                # Update running context (keep last portion)
                if self._llm_client and chunk['chunk_index'] < chunk['total_chunks'] - 1:
                    # Summarize current chunk for context
                    running_context = await self._summarize_content(
                        chunk['content'],
                        max_length=int(self.config.overlap_tokens * self.config.chars_per_token)
                    )
                else:
                    # Simple truncation fallback
                    running_context = chunk['content'][-int(self.config.overlap_tokens * self.config.chars_per_token):]
                
            except Exception as e:
                logger.error(f"Error processing chunk {chunk['chunk_index']}: {e}")
                results.append(ChunkResult(
                    chunk_index=chunk['chunk_index'],
                    chunk_id=chunk['chunk_id'],
                    result=None,
                    success=False,
                    error=str(e)
                ))
        
        successful = [r for r in results if r.success]
        return AggregatedResult(
            results=[r.result for r in successful],
            total_chunks=len(chunks),
            successful_chunks=len(successful),
            failed_chunks=len(chunks) - len(successful),
            total_tokens=sum(r.token_count for r in results),
            strategy_used=ContextStrategy.SLIDING_WINDOW
        )
    
    async def _summarize_content(
        self,
        content: str,
        max_length: Optional[int] = None
    ) -> str:
        """Summarize content using LLM."""
        if not self._llm_client:
            # Simple truncation fallback
            target_length = max_length or int(len(content) * self.config.summarization_ratio)
            return content[:target_length]
        
        target_length = max_length or int(len(content) * self.config.summarization_ratio)
        
        prompt = f"""Summarize the following text concisely, preserving key information and names.
Target length: approximately {target_length} characters.

TEXT:
{content[:self.config.max_context_tokens * 4]}  # Limit input

SUMMARY:"""
        
        try:
            async with self._llm_client as client:
                response = await client.generate(
                    prompt,
                    max_tokens=int(target_length / self.config.chars_per_token)
                )
                return response
        except Exception as e:
            logger.error(f"Summarization failed: {e}")
            # Fallback to truncation
            return content[:target_length]


class ResultAggregator:
    """
    Utility class for aggregating results from chunked processing.
    
    Provides methods for combining different types of results:
    - Lists (concatenation with deduplication)
    - Dictionaries (deep merge)
    - Text (concatenation)
    - Entities (merge and deduplicate)
    """
    
    @staticmethod
    def merge_lists(lists: List[List[Any]], dedupe_key: Optional[str] = None) -> List[Any]:
        """Merge multiple lists, optionally deduplicating by key."""
        if not lists:
            return []
        
        result = []
        seen = set()
        
        for lst in lists:
            if not lst:
                continue
            for item in lst:
                if dedupe_key and isinstance(item, dict):
                    key = item.get(dedupe_key)
                    if key in seen:
                        continue
                    seen.add(key)
                result.append(item)
        
        return result
    
    @staticmethod
    def merge_dicts(dicts: List[Dict[str, Any]], deep: bool = True) -> Dict[str, Any]:
        """Merge multiple dictionaries."""
        if not dicts:
            return {}
        
        result = {}
        for d in dicts:
            if not d:
                continue
            if deep:
                ResultAggregator._deep_merge(result, d)
            else:
                result.update(d)
        
        return result
    
    @staticmethod
    def _deep_merge(base: Dict, update: Dict) -> None:
        """Deep merge update into base."""
        for key, value in update.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                ResultAggregator._deep_merge(base[key], value)
            elif key in base and isinstance(base[key], list) and isinstance(value, list):
                base[key].extend(value)
            else:
                base[key] = value
    
    @staticmethod
    def merge_text(texts: List[str], separator: str = "\n\n") -> str:
        """Merge multiple text segments."""
        return separator.join(t for t in texts if t)
    
    @staticmethod
    def dedupe_entities(
        entities: List[Dict[str, Any]],
        id_key: str = "id",
        merge_strategy: str = "first"  # first, last, merge
    ) -> List[Dict[str, Any]]:
        """Deduplicate entities by ID."""
        if not entities:
            return []
        
        seen: Dict[str, Dict[str, Any]] = {}
        
        for entity in entities:
            entity_id = entity.get(id_key)
            if not entity_id:
                continue
            
            if entity_id not in seen:
                seen[entity_id] = entity
            elif merge_strategy == "last":
                seen[entity_id] = entity
            elif merge_strategy == "merge":
                # Merge attributes
                for key, value in entity.items():
                    if key not in seen[entity_id] or not seen[entity_id][key]:
                        seen[entity_id][key] = value
        
        return list(seen.values())

