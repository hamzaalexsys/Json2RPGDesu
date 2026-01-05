"""
Chunk Index - Indexes chunks by entity mentions for fast retrieval.

This enables finding ALL chunks related to a specific entity
(location, character, enemy, item) rather than just a top-k sample.
"""

import re
import logging
from typing import Dict, List, Any, Set, Optional
from dataclasses import dataclass, field
from collections import defaultdict

logger = logging.getLogger(__name__)


@dataclass
class ChunkMatch:
    """A chunk that matches an entity search."""
    chunk_id: str
    content: str
    match_score: float  # 0-1, how well it matches
    match_type: str  # "exact", "alias", "semantic"
    matched_terms: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "content": self.content,
            "match_score": self.match_score,
            "match_type": self.match_type,
            "matched_terms": self.matched_terms
        }


class ChunkIndex:
    """
    Indexes chunks by entity mentions for fast, comprehensive retrieval.
    
    Unlike vector store search which returns top-k results, this index
    returns ALL chunks that mention an entity, ensuring full coverage.
    
    Features:
    - Exact name matching
    - Alias matching
    - Case-insensitive search
    - Word boundary matching
    - Coverage tracking
    
    Example:
        index = ChunkIndex()
        index.build_index(chunks, entities)
        
        # Get ALL chunks about "Ancient Forest"
        forest_chunks = index.get_chunks_for_entity("ancient_forest", "location")
        
        # Get coverage report
        report = index.get_coverage_report()
    """
    
    def __init__(self):
        """Initialize the chunk index."""
        # Main indices
        self.entity_to_chunks: Dict[str, List[ChunkMatch]] = defaultdict(list)
        self.location_to_chunks: Dict[str, List[ChunkMatch]] = defaultdict(list)
        self.character_to_chunks: Dict[str, List[ChunkMatch]] = defaultdict(list)
        self.enemy_to_chunks: Dict[str, List[ChunkMatch]] = defaultdict(list)
        self.item_to_chunks: Dict[str, List[ChunkMatch]] = defaultdict(list)
        
        # Reverse index: chunk -> entities mentioned
        self.chunk_to_entities: Dict[str, Set[str]] = defaultdict(set)
        
        # All chunks for reference
        self.all_chunks: Dict[str, Dict[str, Any]] = {}
        
        # Entity metadata
        self.entity_names: Dict[str, str] = {}  # entity_id -> display name
        self.entity_aliases: Dict[str, List[str]] = {}  # entity_id -> aliases
        self.entity_types: Dict[str, str] = {}  # entity_id -> type
        
        # Coverage tracking
        self.indexed_chunk_ids: Set[str] = set()
        self.matched_chunk_ids: Set[str] = set()
        
        self._is_built = False
    
    def build_index(
        self,
        chunks: List[Dict[str, Any]],
        entities: List[Dict[str, Any]]
    ) -> None:
        """
        Build the chunk index from chunks and entities.
        
        Args:
            chunks: List of chunk dictionaries with 'id' and 'content' keys
            entities: List of entity dictionaries with 'id', 'type', 'name', 'aliases' keys
        """
        logger.info(f"Building chunk index from {len(chunks)} chunks and {len(entities)} entities")
        
        # Store all chunks
        for chunk in chunks:
            chunk_id = chunk.get("id", "")
            if chunk_id:
                self.all_chunks[chunk_id] = chunk
                self.indexed_chunk_ids.add(chunk_id)
        
        # Store entity metadata
        for entity in entities:
            entity_id = entity.get("id", "")
            if not entity_id:
                continue
            
            self.entity_names[entity_id] = entity.get("name", entity_id)
            self.entity_aliases[entity_id] = entity.get("aliases", [])
            self.entity_types[entity_id] = entity.get("type", "concept")
        
        # Build indices for each entity
        for entity in entities:
            entity_id = entity.get("id", "")
            entity_type = entity.get("type", "concept")
            entity_name = entity.get("name", "")
            aliases = entity.get("aliases", [])
            
            if not entity_id or not entity_name:
                continue
            
            # Find all chunks mentioning this entity
            matches = self._find_all_mentions(chunks, entity_name, aliases)
            
            # Store in appropriate index
            self.entity_to_chunks[entity_id] = matches
            
            if entity_type == "location":
                self.location_to_chunks[entity_id] = matches
            elif entity_type == "character":
                self.character_to_chunks[entity_id] = matches
            elif entity_type == "enemy":
                self.enemy_to_chunks[entity_id] = matches
            elif entity_type == "item":
                self.item_to_chunks[entity_id] = matches
            
            # Update reverse index
            for match in matches:
                self.chunk_to_entities[match.chunk_id].add(entity_id)
                self.matched_chunk_ids.add(match.chunk_id)
            
            if matches:
                logger.debug(f"Entity '{entity_name}' ({entity_type}): {len(matches)} chunks")
        
        self._is_built = True
        logger.info(f"Chunk index built: {len(self.matched_chunk_ids)}/{len(self.indexed_chunk_ids)} chunks matched")
    
    def _find_all_mentions(
        self,
        chunks: List[Dict[str, Any]],
        name: str,
        aliases: List[str]
    ) -> List[ChunkMatch]:
        """
        Find ALL chunks that mention an entity by name or alias.
        
        Uses multiple matching strategies:
        1. Exact word boundary match
        2. Case-insensitive match
        3. Alias matching
        """
        matches = []
        search_terms = [name] + aliases
        
        for chunk in chunks:
            chunk_id = chunk.get("id", "")
            content = chunk.get("content", "")
            
            if not content:
                continue
            
            content_lower = content.lower()
            matched_terms = []
            best_score = 0.0
            match_type = "none"
            
            for term in search_terms:
                if not term:
                    continue
                
                term_lower = term.lower()
                
                # Check for exact word boundary match (highest score)
                # Use word boundaries to avoid partial matches
                pattern = r'\b' + re.escape(term_lower) + r'\b'
                if re.search(pattern, content_lower):
                    matched_terms.append(term)
                    score = 1.0 if term == name else 0.9  # Primary name scores higher
                    if score > best_score:
                        best_score = score
                        match_type = "exact" if term == name else "alias"
                
                # Check for partial match (lower score)
                elif term_lower in content_lower:
                    matched_terms.append(term)
                    score = 0.7 if term == name else 0.6
                    if score > best_score:
                        best_score = score
                        match_type = "partial"
            
            if matched_terms:
                matches.append(ChunkMatch(
                    chunk_id=chunk_id,
                    content=content,
                    match_score=best_score,
                    match_type=match_type,
                    matched_terms=matched_terms
                ))
        
        # Sort by score
        matches.sort(key=lambda m: m.match_score, reverse=True)
        
        return matches
    
    def get_chunks_for_entity(
        self,
        entity_id: str,
        min_score: float = 0.0
    ) -> List[Dict[str, Any]]:
        """
        Get ALL chunks related to an entity.
        
        Args:
            entity_id: The entity ID to search for
            min_score: Minimum match score (0-1)
            
        Returns:
            List of chunk dictionaries with content
        """
        matches = self.entity_to_chunks.get(entity_id, [])
        
        if min_score > 0:
            matches = [m for m in matches if m.match_score >= min_score]
        
        return [self.all_chunks[m.chunk_id] for m in matches if m.chunk_id in self.all_chunks]
    
    def get_chunks_for_location(
        self,
        location_id: str,
        min_score: float = 0.0
    ) -> List[Dict[str, Any]]:
        """Get ALL chunks about a location."""
        matches = self.location_to_chunks.get(location_id, [])
        
        if min_score > 0:
            matches = [m for m in matches if m.match_score >= min_score]
        
        return [self.all_chunks[m.chunk_id] for m in matches if m.chunk_id in self.all_chunks]
    
    def get_chunks_for_character(
        self,
        character_id: str,
        min_score: float = 0.0
    ) -> List[Dict[str, Any]]:
        """Get ALL chunks about a character."""
        matches = self.character_to_chunks.get(character_id, [])
        
        if min_score > 0:
            matches = [m for m in matches if m.match_score >= min_score]
        
        return [self.all_chunks[m.chunk_id] for m in matches if m.chunk_id in self.all_chunks]
    
    def get_chunks_for_enemy(
        self,
        enemy_id: str,
        min_score: float = 0.0
    ) -> List[Dict[str, Any]]:
        """Get ALL chunks about an enemy."""
        matches = self.enemy_to_chunks.get(enemy_id, [])
        
        if min_score > 0:
            matches = [m for m in matches if m.match_score >= min_score]
        
        return [self.all_chunks[m.chunk_id] for m in matches if m.chunk_id in self.all_chunks]
    
    def get_chunks_for_item(
        self,
        item_id: str,
        min_score: float = 0.0
    ) -> List[Dict[str, Any]]:
        """Get ALL chunks about an item."""
        matches = self.item_to_chunks.get(item_id, [])
        
        if min_score > 0:
            matches = [m for m in matches if m.match_score >= min_score]
        
        return [self.all_chunks[m.chunk_id] for m in matches if m.chunk_id in self.all_chunks]
    
    def get_entities_in_chunk(self, chunk_id: str) -> Set[str]:
        """Get all entity IDs mentioned in a chunk."""
        return self.chunk_to_entities.get(chunk_id, set())
    
    def get_chunk_count_for_entity(self, entity_id: str) -> int:
        """Get the number of chunks mentioning an entity."""
        return len(self.entity_to_chunks.get(entity_id, []))
    
    def get_unmatched_chunks(self) -> List[Dict[str, Any]]:
        """Get chunks that don't match any entity."""
        unmatched_ids = self.indexed_chunk_ids - self.matched_chunk_ids
        return [self.all_chunks[cid] for cid in unmatched_ids if cid in self.all_chunks]
    
    def get_coverage_report(self) -> Dict[str, Any]:
        """
        Get a coverage report showing which entities have how many chunks.
        """
        total_chunks = len(self.indexed_chunk_ids)
        matched_chunks = len(self.matched_chunk_ids)
        
        entity_coverage = {}
        for entity_id, matches in self.entity_to_chunks.items():
            entity_type = self.entity_types.get(entity_id, "unknown")
            entity_name = self.entity_names.get(entity_id, entity_id)
            entity_coverage[entity_id] = {
                "name": entity_name,
                "type": entity_type,
                "chunk_count": len(matches),
                "avg_score": sum(m.match_score for m in matches) / len(matches) if matches else 0
            }
        
        # Sort by chunk count
        sorted_coverage = dict(sorted(
            entity_coverage.items(),
            key=lambda x: x[1]["chunk_count"],
            reverse=True
        ))
        
        return {
            "total_chunks": total_chunks,
            "matched_chunks": matched_chunks,
            "unmatched_chunks": total_chunks - matched_chunks,
            "coverage_percent": (matched_chunks / total_chunks * 100) if total_chunks > 0 else 0,
            "entity_count": len(self.entity_to_chunks),
            "location_count": len(self.location_to_chunks),
            "character_count": len(self.character_to_chunks),
            "enemy_count": len(self.enemy_to_chunks),
            "item_count": len(self.item_to_chunks),
            "entity_coverage": sorted_coverage
        }
    
    def get_combined_context(
        self,
        entity_ids: List[str],
        max_chunks: Optional[int] = None,
        separator: str = "\n\n---\n\n"
    ) -> str:
        """
        Get combined context from multiple entities.
        
        Args:
            entity_ids: List of entity IDs to get context for
            max_chunks: Maximum number of chunks to include
            separator: Text to separate chunks
            
        Returns:
            Combined context string
        """
        all_chunks = {}
        
        for entity_id in entity_ids:
            for match in self.entity_to_chunks.get(entity_id, []):
                if match.chunk_id not in all_chunks:
                    all_chunks[match.chunk_id] = match
                elif match.match_score > all_chunks[match.chunk_id].match_score:
                    all_chunks[match.chunk_id] = match
        
        # Sort by score
        sorted_matches = sorted(all_chunks.values(), key=lambda m: m.match_score, reverse=True)
        
        if max_chunks:
            sorted_matches = sorted_matches[:max_chunks]
        
        return separator.join(m.content for m in sorted_matches)
    
    def search_chunks(
        self,
        query: str,
        chunk_ids: Optional[List[str]] = None
    ) -> List[ChunkMatch]:
        """
        Search chunks by query text.
        
        Args:
            query: Search query
            chunk_ids: Optional list of chunk IDs to search within
            
        Returns:
            List of matching chunks
        """
        chunks_to_search = (
            [self.all_chunks[cid] for cid in chunk_ids if cid in self.all_chunks]
            if chunk_ids else list(self.all_chunks.values())
        )
        
        return self._find_all_mentions(chunks_to_search, query, [])


