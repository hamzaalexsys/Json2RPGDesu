"""
Context Distributor - Ensures agents receive ALL relevant book content.

This is the main interface that agents use to get context.
Unlike vector store search with top-k limits, this provides
comprehensive coverage of all relevant content.
"""

import logging
from typing import Dict, List, Any, Optional, Set, Tuple
from dataclasses import dataclass, field

from .chunk_index import ChunkIndex, ChunkMatch
from compiler.quest.spine import QuestSpine, QuestContext

logger = logging.getLogger(__name__)


@dataclass
class EntityContext:
    """Context for a specific entity."""
    entity_id: str
    entity_type: str
    entity_name: str
    
    # All chunks related to this entity
    chunks: List[Dict[str, Any]] = field(default_factory=list)
    
    # Combined text content
    full_context: str = ""
    
    # Summary if context was too large
    summary: Optional[str] = None
    
    # Quest context
    quest_context: Optional[QuestContext] = None
    
    # Stats
    chunk_count: int = 0
    total_chars: int = 0


@dataclass
class LocationContext(EntityContext):
    """Context for a location with additional linking info."""
    connected_locations: List[str] = field(default_factory=list)
    npcs_here: List[str] = field(default_factory=list)
    enemies_here: List[str] = field(default_factory=list)
    items_here: List[str] = field(default_factory=list)


@dataclass
class CharacterContext(EntityContext):
    """Context for a character/NPC."""
    relationships: List[Dict[str, Any]] = field(default_factory=list)
    location_id: Optional[str] = None
    return_scene_id: Optional[str] = None


@dataclass
class EnemyContext(EntityContext):
    """Context for an enemy."""
    location_id: Optional[str] = None
    trigger_scene_id: Optional[str] = None
    difficulty: str = "medium"


class ContextDistributor:
    """
    Distributes context to agents ensuring full book coverage.
    
    Features:
    - Gets ALL chunks for an entity, not just top-k
    - Tracks which chunks have been used
    - Provides quest context alongside book content
    - Handles large contexts (batching/summarization)
    - Coverage reporting
    
    Example:
        distributor = ContextDistributor(chunks, entities, quest_spine)
        
        # Get full context for a location
        loc_context = distributor.get_location_context("ancient_forest")
        
        # Get full context for an NPC
        npc_context = distributor.get_character_context("marcus_adventurer")
        
        # Check coverage
        report = distributor.get_coverage_report()
    """
    
    def __init__(
        self,
        chunks: List[Dict[str, Any]],
        entities: List[Dict[str, Any]],
        quest_spine: Optional[QuestSpine] = None,
        relationships: Optional[List[Dict[str, Any]]] = None
    ):
        """
        Initialize the context distributor.
        
        Args:
            chunks: All text chunks from the book
            entities: All extracted entities
            quest_spine: Optional quest spine for quest context
            relationships: Optional entity relationships
        """
        self.chunks = {c.get("id", ""): c for c in chunks if c.get("id")}
        self.entities = {e.get("id", ""): e for e in entities if e.get("id")}
        self.quest_spine = quest_spine
        self.relationships = relationships or []
        
        # Build the chunk index
        self.chunk_index = ChunkIndex()
        self.chunk_index.build_index(chunks, entities)
        
        # Entity lookups
        self.entities_by_type: Dict[str, List[Dict[str, Any]]] = {}
        for entity in entities:
            etype = entity.get("type", "concept")
            if etype not in self.entities_by_type:
                self.entities_by_type[etype] = []
            self.entities_by_type[etype].append(entity)
        
        # Track usage
        self.used_chunks: Set[str] = set()
        self.entity_chunk_usage: Dict[str, Set[str]] = {}
        
        # Cache for contexts
        self._context_cache: Dict[str, EntityContext] = {}
        
        logger.info(f"ContextDistributor initialized with {len(chunks)} chunks, "
                   f"{len(entities)} entities")
    
    def get_entity_context(
        self,
        entity_id: str,
        include_quest_context: bool = True,
        max_context_chars: Optional[int] = None
    ) -> EntityContext:
        """
        Get full context for any entity.
        
        Args:
            entity_id: The entity ID
            include_quest_context: Whether to include quest context
            max_context_chars: Optional limit on context size
            
        Returns:
            EntityContext with all relevant information
        """
        # Check cache
        cache_key = f"{entity_id}_{include_quest_context}_{max_context_chars}"
        if cache_key in self._context_cache:
            return self._context_cache[cache_key]
        
        entity = self.entities.get(entity_id)
        if not entity:
            logger.warning(f"Entity not found: {entity_id}")
            return EntityContext(
                entity_id=entity_id,
                entity_type="unknown",
                entity_name=entity_id
            )
        
        entity_type = entity.get("type", "concept")
        entity_name = entity.get("name", entity_id)
        
        # Get ALL chunks for this entity
        chunks = self.chunk_index.get_chunks_for_entity(entity_id)
        
        # Track usage
        chunk_ids = [c.get("id", "") for c in chunks]
        self.used_chunks.update(chunk_ids)
        self.entity_chunk_usage[entity_id] = set(chunk_ids)
        
        # Combine content
        contents = [c.get("content", "") for c in chunks]
        full_context = "\n\n---\n\n".join(contents)
        
        # Handle large contexts
        summary = None
        if max_context_chars and len(full_context) > max_context_chars:
            # Truncate but keep most relevant (highest scoring) chunks
            truncated_contents = []
            char_count = 0
            for content in contents:
                if char_count + len(content) > max_context_chars:
                    break
                truncated_contents.append(content)
                char_count += len(content)
            full_context = "\n\n---\n\n".join(truncated_contents)
            summary = f"Context truncated from {len(contents)} chunks to {len(truncated_contents)} chunks"
        
        # Get quest context
        quest_context = None
        if include_quest_context and self.quest_spine:
            if entity_type == "location":
                quest_context = self.quest_spine.get_context_for_location(entity_id)
            elif entity_type == "character":
                quest_context = self.quest_spine.get_context_for_character(entity_id)
        
        context = EntityContext(
            entity_id=entity_id,
            entity_type=entity_type,
            entity_name=entity_name,
            chunks=chunks,
            full_context=full_context,
            summary=summary,
            quest_context=quest_context,
            chunk_count=len(chunks),
            total_chars=len(full_context)
        )
        
        self._context_cache[cache_key] = context
        return context
    
    def get_location_context(
        self,
        location_id: str,
        include_quest_context: bool = True,
        max_context_chars: Optional[int] = None
    ) -> LocationContext:
        """
        Get full context for a location with linking information.
        
        Args:
            location_id: The location entity ID
            include_quest_context: Whether to include quest context
            max_context_chars: Optional limit on context size
            
        Returns:
            LocationContext with all relevant information
        """
        base_context = self.get_entity_context(
            location_id, include_quest_context, max_context_chars
        )
        
        # Get connected locations from relationships
        connected = self._get_connected_locations(location_id)
        
        # Get NPCs at this location
        npcs = self._get_entities_at_location(location_id, "character")
        
        # Get enemies at this location
        enemies = self._get_entities_at_location(location_id, "enemy")
        
        # Get items at this location
        items = self._get_entities_at_location(location_id, "item")
        
        return LocationContext(
            entity_id=base_context.entity_id,
            entity_type="location",
            entity_name=base_context.entity_name,
            chunks=base_context.chunks,
            full_context=base_context.full_context,
            summary=base_context.summary,
            quest_context=base_context.quest_context,
            chunk_count=base_context.chunk_count,
            total_chars=base_context.total_chars,
            connected_locations=connected,
            npcs_here=npcs,
            enemies_here=enemies,
            items_here=items
        )
    
    def get_character_context(
        self,
        character_id: str,
        location_scene_id: Optional[str] = None,
        include_quest_context: bool = True,
        max_context_chars: Optional[int] = None
    ) -> CharacterContext:
        """
        Get full context for a character/NPC.
        
        Args:
            character_id: The character entity ID
            location_scene_id: Scene ID where character is located
            include_quest_context: Whether to include quest context
            max_context_chars: Optional limit on context size
            
        Returns:
            CharacterContext with all relevant information
        """
        base_context = self.get_entity_context(
            character_id, include_quest_context, max_context_chars
        )
        
        # Get relationships for this character
        char_relationships = [
            r for r in self.relationships
            if r.get("source") == character_id or r.get("target") == character_id
        ]
        
        # Get location
        location_id = self._get_entity_location(character_id)
        
        return CharacterContext(
            entity_id=base_context.entity_id,
            entity_type="character",
            entity_name=base_context.entity_name,
            chunks=base_context.chunks,
            full_context=base_context.full_context,
            summary=base_context.summary,
            quest_context=base_context.quest_context,
            chunk_count=base_context.chunk_count,
            total_chars=base_context.total_chars,
            relationships=char_relationships,
            location_id=location_id,
            return_scene_id=location_scene_id
        )
    
    def get_enemy_context(
        self,
        enemy_id: str,
        trigger_scene_id: Optional[str] = None,
        difficulty: str = "medium",
        include_quest_context: bool = True,
        max_context_chars: Optional[int] = None
    ) -> EnemyContext:
        """
        Get full context for an enemy.
        
        Args:
            enemy_id: The enemy entity ID
            trigger_scene_id: Scene ID where combat triggers
            difficulty: Combat difficulty
            include_quest_context: Whether to include quest context
            max_context_chars: Optional limit on context size
            
        Returns:
            EnemyContext with all relevant information
        """
        base_context = self.get_entity_context(
            enemy_id, include_quest_context, max_context_chars
        )
        
        # Get location
        location_id = self._get_entity_location(enemy_id)
        
        return EnemyContext(
            entity_id=base_context.entity_id,
            entity_type="enemy",
            entity_name=base_context.entity_name,
            chunks=base_context.chunks,
            full_context=base_context.full_context,
            summary=base_context.summary,
            quest_context=base_context.quest_context,
            chunk_count=base_context.chunk_count,
            total_chars=base_context.total_chars,
            location_id=location_id,
            trigger_scene_id=trigger_scene_id,
            difficulty=difficulty
        )
    
    def _get_connected_locations(self, location_id: str) -> List[str]:
        """Get locations connected to this one."""
        connected = []
        for rel in self.relationships:
            if rel.get("type") == "leads_to":
                if rel.get("source") == location_id:
                    connected.append(rel.get("target", ""))
                elif rel.get("bidirectional") and rel.get("target") == location_id:
                    connected.append(rel.get("source", ""))
        return [c for c in connected if c]
    
    def _get_entities_at_location(self, location_id: str, entity_type: str) -> List[str]:
        """Get entities of a type located at a location."""
        entities = []
        for rel in self.relationships:
            if rel.get("type") == "located_at" and rel.get("target") == location_id:
                source_id = rel.get("source", "")
                source_entity = self.entities.get(source_id)
                if source_entity and source_entity.get("type") == entity_type:
                    entities.append(source_id)
        return entities
    
    def _get_entity_location(self, entity_id: str) -> Optional[str]:
        """Get the location of an entity."""
        for rel in self.relationships:
            if rel.get("type") == "located_at" and rel.get("source") == entity_id:
                return rel.get("target")
        return None
    
    def get_all_chunks_for_entities(
        self,
        entity_ids: List[str],
        deduplicate: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Get all chunks for multiple entities.
        
        Args:
            entity_ids: List of entity IDs
            deduplicate: Whether to remove duplicate chunks
            
        Returns:
            List of chunk dictionaries
        """
        all_chunks = []
        seen_ids = set()
        
        for entity_id in entity_ids:
            chunks = self.chunk_index.get_chunks_for_entity(entity_id)
            for chunk in chunks:
                chunk_id = chunk.get("id", "")
                if deduplicate:
                    if chunk_id not in seen_ids:
                        all_chunks.append(chunk)
                        seen_ids.add(chunk_id)
                else:
                    all_chunks.append(chunk)
        
        # Track usage
        self.used_chunks.update(seen_ids)
        
        return all_chunks
    
    def get_context_for_chapter(
        self,
        chapter_id: str
    ) -> Tuple[str, List[str]]:
        """
        Get combined context for an entire chapter.
        
        Args:
            chapter_id: The chapter ID
            
        Returns:
            Tuple of (combined context string, list of chunk IDs used)
        """
        if not self.quest_spine:
            return "", []
        
        chapter = self.quest_spine.get_chapter(chapter_id)
        if not chapter:
            return "", []
        
        # Get all entities in this chapter
        entity_ids = (
            chapter.location_ids +
            chapter.character_ids +
            chapter.enemy_ids +
            chapter.key_item_ids
        )
        
        chunks = self.get_all_chunks_for_entities(entity_ids)
        chunk_ids = [c.get("id", "") for c in chunks]
        
        context = "\n\n---\n\n".join(c.get("content", "") for c in chunks)
        
        return context, chunk_ids
    
    def get_unprocessed_chunks(self) -> List[Dict[str, Any]]:
        """Get chunks that haven't been used yet."""
        unused_ids = set(self.chunks.keys()) - self.used_chunks
        return [self.chunks[cid] for cid in unused_ids]
    
    def get_coverage_report(self) -> Dict[str, Any]:
        """
        Get a comprehensive coverage report.
        
        Returns:
            Dictionary with coverage statistics
        """
        total_chunks = len(self.chunks)
        used_chunks = len(self.used_chunks)
        
        # Coverage by entity type
        type_coverage = {}
        for entity_type, entities in self.entities_by_type.items():
            type_used = 0
            type_total = 0
            for entity in entities:
                entity_id = entity.get("id", "")
                entity_chunks = self.chunk_index.get_chunk_count_for_entity(entity_id)
                type_total += entity_chunks
                if entity_id in self.entity_chunk_usage:
                    type_used += len(self.entity_chunk_usage[entity_id])
            type_coverage[entity_type] = {
                "entities": len(entities),
                "chunks_total": type_total,
                "chunks_used": type_used
            }
        
        # Index coverage
        index_report = self.chunk_index.get_coverage_report()
        
        return {
            "total_chunks": total_chunks,
            "used_chunks": used_chunks,
            "unused_chunks": total_chunks - used_chunks,
            "coverage_percent": (used_chunks / total_chunks * 100) if total_chunks > 0 else 0,
            "total_entities": len(self.entities),
            "entities_with_context": len(self.entity_chunk_usage),
            "type_coverage": type_coverage,
            "index_report": index_report
        }
    
    def mark_chunks_used(self, chunk_ids: List[str], entity_id: Optional[str] = None) -> None:
        """
        Manually mark chunks as used.
        
        Args:
            chunk_ids: List of chunk IDs to mark
            entity_id: Optional entity ID to associate with
        """
        self.used_chunks.update(chunk_ids)
        if entity_id:
            if entity_id not in self.entity_chunk_usage:
                self.entity_chunk_usage[entity_id] = set()
            self.entity_chunk_usage[entity_id].update(chunk_ids)
    
    def get_summary_for_large_context(
        self,
        chunks: List[Dict[str, Any]],
        max_chars: int = 10000
    ) -> str:
        """
        Create a summary for large context that exceeds limits.
        
        This is a simple truncation - in production you might want
        to use an LLM to summarize.
        
        Args:
            chunks: List of chunks to summarize
            max_chars: Maximum characters in output
            
        Returns:
            Summarized/truncated context
        """
        if not chunks:
            return ""
        
        # Sort by some relevance criteria (here just by index)
        # In production, could use match scores
        
        result_parts = []
        char_count = 0
        
        for chunk in chunks:
            content = chunk.get("content", "")
            if char_count + len(content) > max_chars:
                # Add truncation notice
                remaining = len(chunks) - len(result_parts)
                if remaining > 0:
                    result_parts.append(f"\n[... {remaining} more chunks truncated ...]")
                break
            result_parts.append(content)
            char_count += len(content)
        
        return "\n\n---\n\n".join(result_parts)


