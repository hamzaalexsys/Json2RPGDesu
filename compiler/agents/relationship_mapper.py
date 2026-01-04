"""
Relationship Mapper Agent - Phase 2b

Maps relationships between entities extracted from the text.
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
        
        Args:
            entities: All extracted entities
            text_chunks: Text chunks for context
            
        Returns:
            AgentResult with all relationships
        """
        # Combine text chunks for context (with truncation)
        combined_text = "\n\n".join(text_chunks)
        if len(combined_text) > 10000:
            combined_text = combined_text[:10000] + "..."
        
        result = await self.execute({
            "entities": entities,
            "text": combined_text
        })
        
        return result

