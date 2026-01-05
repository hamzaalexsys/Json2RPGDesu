"""
Relationship Mapper Agent - Phase 2b

Maps relationships between entities extracted from the text.

Enhanced with:
- Batched entity processing for large books (100+ entities)
- Deduplication of relationships across batches
- Incremental relationship building to avoid truncation
"""

import traceback
from typing import Optional, Dict, Any, List, Set

from compiler.config import get_config
from compiler.llm.client import LLMResponse
from compiler.llm.response_parser import extract_json
from .base import BaseAgent, AgentResult

# Import logging with fallback
try:
    from compiler.logging_config import get_logger
    logger = get_logger(__name__)
except ImportError:
    import logging
    logger = logging.getLogger(__name__)


class RelationshipMapperAgent(BaseAgent):
    """
    Agent for mapping relationships between entities.
    
    Identifies relationships like:
    - mentor_of, friend_of, enemy_of
    - located_at, guards, owns
    - leads_to (for location connections)
    - requires, transforms_into
    
    Example:
        agent = RelationshipMapperAgent()
        result = await agent.execute({
            "entities": [...],
            "text": "source text for context",
        })
        
        if result.success:
            relationships = result.data["relationships"]
    """
    
    VALID_RELATION_TYPES = [
        "mentor_of", "friend_of", "enemy_of", "family_of",
        "located_at", "owns", "guards", "serves",
        "created_by", "leads_to", "requires", "transforms_into",
        "part_of", "knows_about", "related_to"
    ]
    
    @property
    def agent_name(self) -> str:
        return "relationship_mapper"
    
    def _build_user_prompt(self, context: Dict[str, Any]) -> str:
        """Build the relationship mapping prompt."""
        entities = context.get("entities", [])
        text = context.get("text", "")
        
        # Format entities for the prompt
        entity_list = []
        for e in entities:
            entity_list.append(f"- {e['id']} ({e['type']}): {e['name']}")
        
        prompt = f"ENTITIES:\n" + "\n".join(entity_list) + "\n\n"
        
        if text:
            # Truncate text if too long
            if len(text) > 5000:
                text = text[:5000] + "..."
            prompt += f"SOURCE TEXT:\n{text}\n\n"
        
        prompt += "TASK: Identify relationships between these entities. Output valid JSON."
        
        return prompt
    
    async def _process_response(
        self,
        response: LLMResponse,
        context: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Process and validate mapped relationships."""
        logger.debug(f"[RelationshipMapper] Processing response")
        logger.debug(f"[RelationshipMapper] Raw response length: {len(response.content)} chars")
        logger.debug(f"[RelationshipMapper] Raw response preview: {response.content[:500]}...")
        
        try:
            data = extract_json(response.content)
        except Exception as e:
            logger.error(f"[RelationshipMapper] JSON extraction failed: {e}")
            logger.error(f"[RelationshipMapper] Response content: {response.content[:1000]}")
            raise ValueError(f"Failed to extract JSON: {e}")
        
        if not data:
            logger.error(f"[RelationshipMapper] No JSON data extracted from response")
            logger.error(f"[RelationshipMapper] Response was: {response.content[:1000]}")
            raise ValueError("Failed to extract JSON from response - empty result")
        
        logger.debug(f"[RelationshipMapper] Extracted JSON keys: {list(data.keys()) if isinstance(data, dict) else 'list'}")
        
        # Ensure relationships key exists
        if "relationships" not in data:
            if isinstance(data, list):
                logger.debug(f"[RelationshipMapper] Response is a list, wrapping in dict")
                data = {"relationships": data}
            else:
                logger.error(f"[RelationshipMapper] Response missing 'relationships' key, data: {data}")
                raise ValueError("Response missing 'relationships' key")
        
        logger.debug(f"[RelationshipMapper] Found {len(data.get('relationships', []))} raw relationships")
        
        # Get valid entity IDs for validation
        entity_ids = {e.get("id") for e in context.get("entities", []) if e.get("id")}
        logger.debug(f"[RelationshipMapper] Valid entity IDs: {len(entity_ids)}")
        
        # Validate and normalize relationships
        validated_rels = []
        for i, rel in enumerate(data.get("relationships", [])):
            try:
                normalized = self._normalize_relationship(rel, entity_ids)
                if normalized:
                    validated_rels.append(normalized)
                    logger.debug(f"[RelationshipMapper] Rel {i}: {normalized.get('source')} --{normalized.get('type')}--> {normalized.get('target')}")
                else:
                    logger.warning(f"[RelationshipMapper] Rel {i} normalization returned None: {rel}")
            except Exception as e:
                logger.error(f"[RelationshipMapper] Failed to process rel {i}: {e}")
                logger.error(f"[RelationshipMapper] Rel data: {rel}")
        
        data["relationships"] = validated_rels
        
        # Log relationship type breakdown
        rel_types = {}
        for r in validated_rels:
            rtype = r.get("type", "unknown")
            rel_types[rtype] = rel_types.get(rtype, 0) + 1
        
        logger.info(f"[RelationshipMapper] Validated {len(validated_rels)} relationships")
        for rtype, count in rel_types.items():
            logger.debug(f"[RelationshipMapper]   - {rtype}: {count}")
        
        logger.info(f"Mapped {len(validated_rels)} relationships")
        return data
    
    def _normalize_relationship(
        self,
        rel: Dict[str, Any],
        valid_entity_ids: set
    ) -> Optional[Dict[str, Any]]:
        """Normalize and validate a relationship."""
        source = rel.get("source")
        target = rel.get("target")
        rel_type = rel.get("type", "related_to").lower()
        
        # Validate entities exist
        if not source or not target:
            return None
        
        if source not in valid_entity_ids or target not in valid_entity_ids:
            logger.debug(f"Skipping relationship with unknown entity: {source} -> {target}")
            return None
        
        # Normalize relation type
        if rel_type not in self.VALID_RELATION_TYPES:
            rel_type = "related_to"
        
        return {
            "id": f"{source}_{rel_type}_{target}",
            "source": source,
            "target": target,
            "type": rel_type,
            "bidirectional": rel.get("bidirectional", False),
            "strength": rel.get("strength", "moderate"),
            "metadata": rel.get("metadata", {})
        }
    
    async def map_for_ontology(
        self,
        entities: List[Dict[str, Any]],
        text_chunks: List[str]
    ) -> AgentResult:
        """
        Map relationships for a complete ontology.
        
        Enhanced with batched processing for large entity sets.
        
        Args:
            entities: All extracted entities
            text_chunks: Text chunks for context
            
        Returns:
            AgentResult with all relationships
        """
        config = get_config()
        batch_size = config.entity_batch_size
        
        # Check if we need batched processing
        if len(entities) > batch_size:
            logger.info(f"Large entity set ({len(entities)} entities > {batch_size}). "
                       f"Using batched relationship mapping.")
            return await self._map_for_ontology_batched(entities, text_chunks, batch_size)
        
        # Standard single-call mapping for smaller entity sets
        return await self._map_for_ontology_single(entities, text_chunks)
    
    async def _map_for_ontology_single(
        self,
        entities: List[Dict[str, Any]],
        text_chunks: List[str]
    ) -> AgentResult:
        """Single-call relationship mapping for smaller entity sets."""
        # Combine text chunks for context (with truncation)
        combined_text = "\n\n".join(text_chunks)
        if len(combined_text) > 10000:
            combined_text = combined_text[:10000] + "..."
        
        result = await self.execute({
            "entities": entities,
            "text": combined_text
        })
        
        return result
    
    async def _map_for_ontology_batched(
        self,
        entities: List[Dict[str, Any]],
        text_chunks: List[str],
        batch_size: int
    ) -> AgentResult:
        """
        Batched relationship mapping for large entity sets.
        
        Strategy:
        1. Group entities by type for better relationship discovery
        2. Process batches with overlap to catch cross-batch relationships
        3. Include key entities (protagonists, main locations) in every batch
        4. Deduplicate relationships across batches
        """
        logger.info(f"Starting batched relationship mapping: {len(entities)} entities, batch_size={batch_size}")
        
        # Identify key entities that should appear in every batch
        key_entities = self._identify_key_entities(entities, text_chunks)
        logger.info(f"Identified {len(key_entities)} key entities to include in all batches")
        
        # Group remaining entities
        non_key_entities = [e for e in entities if e not in key_entities]
        
        # Combine text chunks for context
        combined_text = "\n\n".join(text_chunks)
        if len(combined_text) > 8000:
            combined_text = combined_text[:8000] + "..."
        
        all_relationships: List[Dict[str, Any]] = []
        seen_relationship_ids: Set[str] = set()
        
        # Process batches
        total_batches = (len(non_key_entities) + batch_size - 1) // batch_size
        
        for i in range(0, len(non_key_entities), batch_size):
            batch_num = (i // batch_size) + 1
            batch_entities = non_key_entities[i:i + batch_size]
            
            # Add key entities to this batch
            full_batch = key_entities + batch_entities
            
            logger.info(f"Processing batch {batch_num}/{total_batches}: "
                       f"{len(batch_entities)} entities + {len(key_entities)} key entities")
            
            # Get existing relationship types for context (helps LLM avoid duplicates)
            existing_rel_summary = self._summarize_existing_relationships(all_relationships)
            
            batch_result = await self._process_entity_batch(
                full_batch, combined_text, existing_rel_summary
            )
            
            if batch_result.success:
                batch_rels = batch_result.data.get("relationships", [])
                
                # Deduplicate
                new_rels = []
                for rel in batch_rels:
                    rel_id = rel.get("id", f"{rel.get('source')}_{rel.get('type')}_{rel.get('target')}")
                    if rel_id not in seen_relationship_ids:
                        seen_relationship_ids.add(rel_id)
                        new_rels.append(rel)
                
                all_relationships.extend(new_rels)
                logger.info(f"  Batch {batch_num} added {len(new_rels)} unique relationships")
            else:
                logger.warning(f"  Batch {batch_num} failed: {batch_result.error}")
        
        # Process cross-type relationships (characters to locations, etc.)
        logger.info("Processing cross-type relationships...")
        cross_type_rels = await self._map_cross_type_relationships(
            entities, combined_text, seen_relationship_ids
        )
        all_relationships.extend(cross_type_rels)
        
        logger.info(f"Batched mapping complete: {len(all_relationships)} total relationships")
        
        return AgentResult(
            success=True,
            data={"relationships": all_relationships}
        )
    
    def _identify_key_entities(
        self,
        entities: List[Dict[str, Any]],
        text_chunks: List[str]
    ) -> List[Dict[str, Any]]:
        """
        Identify key entities that should appear in every batch.
        
        Key entities are:
        - Main protagonists/antagonists
        - Central locations
        - Entities mentioned in many chunks
        """
        combined_text = " ".join(text_chunks).lower()
        
        # Score entities by mention frequency
        scored = []
        for entity in entities:
            name = entity.get("name", "").lower()
            # Count approximate mentions
            count = combined_text.count(name)
            scored.append((entity, count))
        
        # Sort by frequency
        scored.sort(key=lambda x: x[1], reverse=True)
        
        # Take top entities (limit to avoid too large batches)
        # ~5-10 key entities is reasonable
        key_count = min(10, len(entities) // 5)
        return [e for e, _ in scored[:key_count]]
    
    def _summarize_existing_relationships(
        self,
        relationships: List[Dict[str, Any]]
    ) -> str:
        """Summarize existing relationships to avoid duplicates in next batch."""
        if not relationships:
            return ""
        
        # Group by type
        by_type: Dict[str, int] = {}
        for rel in relationships:
            rtype = rel.get("type", "related_to")
            by_type[rtype] = by_type.get(rtype, 0) + 1
        
        summary = "EXISTING RELATIONSHIPS (avoid duplicating these types):\n"
        for rtype, count in by_type.items():
            summary += f"- {rtype}: {count} relationships found\n"
        
        return summary
    
    async def _process_entity_batch(
        self,
        entities: List[Dict[str, Any]],
        text: str,
        existing_summary: str
    ) -> AgentResult:
        """Process a batch of entities for relationships."""
        context = {
            "entities": entities,
            "text": text
        }
        
        if existing_summary:
            context["existing_relationships_summary"] = existing_summary
        
        return await self.execute(context)
    
    async def _map_cross_type_relationships(
        self,
        entities: List[Dict[str, Any]],
        text: str,
        existing_ids: Set[str]
    ) -> List[Dict[str, Any]]:
        """
        Map relationships between different entity types.
        
        Focus on:
        - Characters located_at locations
        - Enemies guarding locations
        - Items owned by characters
        """
        # Group entities by type
        by_type: Dict[str, List[Dict[str, Any]]] = {}
        for e in entities:
            etype = e.get("type", "unknown")
            if etype not in by_type:
                by_type[etype] = []
            by_type[etype].append(e)
        
        # Create cross-type prompt
        characters = by_type.get("character", [])[:20]
        locations = by_type.get("location", [])[:20]
        enemies = by_type.get("enemy", [])[:15]
        items = by_type.get("item", [])[:15]
        
        if not (characters and locations):
            return []
        
        cross_prompt = f"""CROSS-TYPE RELATIONSHIP MAPPING

CHARACTERS ({len(characters)}):
{chr(10).join(f"- {c['id']}: {c['name']}" for c in characters)}

LOCATIONS ({len(locations)}):
{chr(10).join(f"- {l['id']}: {l['name']}" for l in locations)}

ENEMIES ({len(enemies)}):
{chr(10).join(f"- {e['id']}: {e['name']}" for e in enemies)}

ITEMS ({len(items)}):
{chr(10).join(f"- {i['id']}: {i['name']}" for i in items)}

RELEVANT TEXT:
{text[:4000]}

TASK: Map CROSS-TYPE relationships only:
1. Characters located_at locations
2. Enemies located_at or guards locations  
3. Characters owns items
4. Location leads_to other locations

Focus on the most important relationships. Output JSON with 'relationships' array."""
        
        try:
            response = await self.client.generate(
                system_prompt=self._build_system_prompt({}),
                user_prompt=cross_prompt,
                max_tokens=8192
            )
            
            data = extract_json(response.content)
            if data and "relationships" in data:
                # Filter out duplicates
                valid_entity_ids = {e["id"] for e in entities}
                new_rels = []
                
                for rel in data["relationships"]:
                    normalized = self._normalize_relationship(rel, valid_entity_ids)
                    if normalized:
                        rel_id = normalized["id"]
                        if rel_id not in existing_ids:
                            new_rels.append(normalized)
                
                logger.info(f"Cross-type mapping added {len(new_rels)} relationships")
                return new_rels
        except Exception as e:
            logger.warning(f"Cross-type relationship mapping failed: {e}")
        
        return []

