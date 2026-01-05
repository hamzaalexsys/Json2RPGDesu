"""
Entity Extractor Agent - Phase 2a

Extracts entities (characters, locations, items, etc.) from text chunks.
"""

import traceback
from typing import Optional, Dict, Any, List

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


class EntityExtractorAgent(BaseAgent):
    """
    Agent for extracting entities from narrative text.
    
    Identifies:
    - Characters (protagonists, antagonists, NPCs)
    - Locations (places, rooms, regions)
    - Items (objects, weapons, quest items)
    - Concepts (abilities, quests, events)
    - Enemies (hostile entities)
    
    Example:
        agent = EntityExtractorAgent()
        result = await agent.execute({
            "text": "Gandalf the Grey met Frodo at Bag End...",
            "chunk_id": "chunk_001"
        })
        
        if result.success:
            entities = result.data["entities"]
    """
    
    @property
    def agent_name(self) -> str:
        return "entity_extractor"
    
    def _build_user_prompt(self, context: Dict[str, Any]) -> str:
        """Build the extraction prompt."""
        text = context.get("text", "")
        chunk_id = context.get("chunk_id", "unknown")
        existing_entities = context.get("existing_entities", [])
        
        prompt = f"TEXT CHUNK (ID: {chunk_id}):\n{text}\n\n"
        
        if existing_entities:
            prompt += f"EXISTING ENTITIES (avoid duplicates):\n{existing_entities}\n\n"
        
        prompt += "TASK: Extract all entities from this text chunk. Output valid JSON."
        
        return prompt
    
    async def _process_response(
        self,
        response: LLMResponse,
        context: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Process and validate extracted entities."""
        chunk_id = context.get("chunk_id", "unknown")
        
        logger.debug(f"[EntityExtractor] Processing response for chunk: {chunk_id}")
        logger.debug(f"[EntityExtractor] Raw response length: {len(response.content)} chars")
        logger.debug(f"[EntityExtractor] Raw response preview: {response.content[:500]}...")
        
        try:
            data = extract_json(response.content)
        except Exception as e:
            logger.error(f"[EntityExtractor] JSON extraction failed: {e}")
            logger.error(f"[EntityExtractor] Response content: {response.content[:1000]}")
            raise ValueError(f"Failed to extract JSON: {e}")
        
        if not data:
            logger.error(f"[EntityExtractor] No JSON data extracted from response")
            logger.error(f"[EntityExtractor] Response was: {response.content[:1000]}")
            raise ValueError("Failed to extract JSON from response - empty result")
        
        logger.debug(f"[EntityExtractor] Extracted JSON keys: {list(data.keys()) if isinstance(data, dict) else 'list'}")
        
        # Ensure entities key exists
        if "entities" not in data:
            if isinstance(data, list):
                logger.debug(f"[EntityExtractor] Response is a list, wrapping in dict")
                data = {"entities": data}
            else:
                logger.error(f"[EntityExtractor] Response missing 'entities' key, data: {data}")
                raise ValueError("Response missing 'entities' key")
        
        logger.debug(f"[EntityExtractor] Found {len(data.get('entities', []))} raw entities")
        
        # Validate entity structure
        validated_entities = []
        for i, entity in enumerate(data.get("entities", [])):
            try:
                # Handle case where entity is a string (truncated response)
                if isinstance(entity, str):
                    logger.warning(f"[EntityExtractor] Entity {i} is a string (truncated?), converting: {entity}")
                    # Try to create a basic entity from the string
                    entity = {
                        "id": entity.lower().replace(" ", "_"),
                        "type": "character",  # Default assumption
                        "name": entity
                    }
                
                if not isinstance(entity, dict):
                    logger.warning(f"[EntityExtractor] Entity {i} is not a dict, skipping: {type(entity)}")
                    continue
                
                if self._validate_entity(entity):
                    normalized = self._normalize_entity(entity)
                    validated_entities.append(normalized)
                    logger.debug(f"[EntityExtractor] Entity {i} valid: {normalized.get('id')} ({normalized.get('type')})")
                else:
                    logger.warning(f"[EntityExtractor] Entity {i} validation failed: {entity}")
            except Exception as e:
                logger.error(f"[EntityExtractor] Failed to process entity {i}: {e}")
                logger.error(f"[EntityExtractor] Entity data: {entity}")
        
        data["entities"] = validated_entities
        data["chunk_id"] = chunk_id
        
        # Log entity breakdown
        entity_types = {}
        for e in validated_entities:
            etype = e.get("type", "unknown")
            entity_types[etype] = entity_types.get(etype, 0) + 1
        
        logger.info(f"[EntityExtractor] Extracted {len(validated_entities)} entities from chunk {chunk_id}")
        for etype, count in entity_types.items():
            logger.debug(f"[EntityExtractor]   - {etype}: {count}")
        
        return data
    
    def _validate_entity(self, entity: Dict[str, Any]) -> bool:
        """Validate entity has required fields."""
        required = ["id", "type", "name"]
        return all(entity.get(field) for field in required)
    
    def _normalize_entity(self, entity: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize entity data."""
        # Ensure ID is snake_case
        entity_id = entity.get("id", "unknown")
        entity_id = entity_id.lower().replace(" ", "_").replace("-", "_")
        
        # Normalize type
        entity_type = entity.get("type", "concept").lower()
        valid_types = ["character", "location", "item", "concept", "enemy"]
        if entity_type not in valid_types:
            entity_type = "concept"
        
        return {
            "id": entity_id,
            "type": entity_type,
            "name": entity.get("name", "Unknown"),
            "aliases": entity.get("aliases", []),
            "properties": entity.get("properties", {}),
            "source_quote": entity.get("source_quote", "")
        }
    
    async def extract_from_chunks(
        self,
        chunks: List[Dict[str, Any]],
        batch_size: int = 5
    ) -> AgentResult:
        """
        Extract entities from multiple chunks.
        
        Args:
            chunks: List of chunks with 'id' and 'content' keys
            batch_size: Number of chunks to process concurrently
            
        Returns:
            AgentResult with combined entities
        """
        all_entities = []
        seen_ids = set()
        errors = []
        
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i:i + batch_size]
            
            for chunk in batch:
                result = await self.execute({
                    "text": chunk.get("content", ""),
                    "chunk_id": chunk.get("id", f"chunk_{i}"),
                    "existing_entities": list(seen_ids)
                })
                
                if result.success and result.data:
                    for entity in result.data.get("entities", []):
                        if entity["id"] not in seen_ids:
                            all_entities.append(entity)
                            seen_ids.add(entity["id"])
                else:
                    errors.append(f"Chunk {chunk.get('id')}: {result.error}")
        
        logger.info(f"Total extracted: {len(all_entities)} unique entities from {len(chunks)} chunks")
        
        return AgentResult(
            success=len(errors) < len(chunks),
            data={"entities": all_entities, "errors": errors},
            metadata={"chunk_count": len(chunks)}
        )

