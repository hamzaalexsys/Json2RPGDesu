"""
Room Builder Agent - Phase 4a

Generates scene/room JSON fragments for locations.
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


class RoomBuilderAgent(BaseAgent):
    """
    Agent for generating room/scene JSON fragments.
    
    Creates scenes with:
    - Atmospheric descriptions based on source material
    - Choices for navigation and interaction
    - Connections to other scenes
    - NPC interaction hooks
    
    Example:
        agent = RoomBuilderAgent()
        result = await agent.execute({
            "location_id": "rivendell_entrance",
            "location_data": {...},
            "context": "Relevant text...",
            "connected_locations": ["rivendell_hall", "rivendell_garden"],
            "characters_present": ["elrond"],
            "items_available": ["healing_potion"]
        })
    """
    
    @property
    def agent_name(self) -> str:
        return "room_builder"
    
    def _build_user_prompt(self, context: Dict[str, Any]) -> str:
        """Build the room generation prompt."""
        location_id = context.get("location_id", "unknown_location")
        location_data = context.get("location_data", {})
        text_context = context.get("context", "")
        connected = context.get("connected_locations", [])
        characters = context.get("characters_present", [])
        items = context.get("items_available", [])
        chapter = context.get("chapter", "")
        
        logger.debug(f"[RoomBuilder] Building prompt for location: {location_id}")
        logger.debug(f"[RoomBuilder] Location data: {location_data}")
        logger.debug(f"[RoomBuilder] Connected locations: {connected}")
        logger.debug(f"[RoomBuilder] Characters present: {characters}")
        logger.debug(f"[RoomBuilder] Context length: {len(text_context)} chars")
        
        prompt = f"""LOCATION: {location_id}
Name: {location_data.get('name', location_id)}
Properties: {location_data.get('properties', {})}

CONNECTED LOCATIONS: {', '.join(connected) if connected else 'None specified'}
CHARACTERS PRESENT: {', '.join(characters) if characters else 'None'}
ITEMS AVAILABLE: {', '.join(items) if items else 'None'}
CHAPTER: {chapter}

SOURCE CONTEXT:
{text_context[:3000] if text_context else 'No context provided'}

TASK: Generate scene(s) for this location. 
- Every scene MUST have at least one choice
- Include navigation choices to connected locations
- Add interaction choices for NPCs/items if present
- Use atmospheric descriptions based on the source
- Scene IDs should be descriptive (e.g., "{location_id}_entrance")

Output valid JSON with 'scenes' and 'connections' keys."""
        
        logger.debug(f"[RoomBuilder] Built prompt: {len(prompt)} chars")
        return prompt
    
    async def _process_response(
        self,
        response: LLMResponse,
        context: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Process and validate generated scenes."""
        location_id = context.get("location_id", "unknown")
        
        logger.debug(f"[RoomBuilder] Processing response for location: {location_id}")
        logger.debug(f"[RoomBuilder] Raw response length: {len(response.content)} chars")
        logger.debug(f"[RoomBuilder] Raw response preview: {response.content[:500]}...")
        
        try:
            data = extract_json(response.content)
        except Exception as e:
            logger.error(f"[RoomBuilder] JSON extraction failed: {e}")
            logger.error(f"[RoomBuilder] Response content: {response.content[:1000]}")
            raise ValueError(f"Failed to extract JSON: {e}")
        
        if not data:
            logger.error(f"[RoomBuilder] No JSON data extracted from response")
            logger.error(f"[RoomBuilder] Response was: {response.content[:1000]}")
            raise ValueError("Failed to extract JSON from response - empty result")
        
        logger.debug(f"[RoomBuilder] Extracted JSON keys: {list(data.keys()) if isinstance(data, dict) else 'list'}")
        
        # Ensure scenes key exists
        if "scenes" not in data:
            if isinstance(data, list):
                logger.debug(f"[RoomBuilder] Response is a list, wrapping in dict")
                data = {"scenes": data, "connections": []}
            elif "id" in data:
                logger.debug(f"[RoomBuilder] Single scene returned, wrapping in list")
                data = {"scenes": [data], "connections": []}
            else:
                logger.error(f"[RoomBuilder] Response missing 'scenes' key, data: {data}")
                raise ValueError("Response missing 'scenes' key")
        
        logger.debug(f"[RoomBuilder] Found {len(data.get('scenes', []))} scenes to process")
        
        # Validate and normalize scenes
        normalized_scenes = []
        
        for i, scene in enumerate(data.get("scenes", [])):
            try:
                logger.debug(f"[RoomBuilder] Normalizing scene {i}: {scene.get('id', 'no_id')}")
                normalized = self._normalize_scene(scene, location_id)
                if normalized:
                    normalized_scenes.append(normalized)
                    logger.debug(f"[RoomBuilder] Scene {i} normalized successfully: {normalized.get('id')}")
                else:
                    logger.warning(f"[RoomBuilder] Scene {i} normalization returned None")
            except Exception as e:
                logger.error(f"[RoomBuilder] Failed to normalize scene {i}: {e}")
                logger.error(f"[RoomBuilder] Scene data: {scene}")
                logger.error(f"[RoomBuilder] Traceback: {traceback.format_exc()}")
        
        # Ensure at least one scene was generated
        if not normalized_scenes:
            logger.warning(f"[RoomBuilder] No scenes normalized, creating fallback")
            normalized_scenes = [self._create_fallback_scene(context)]
        
        data["scenes"] = normalized_scenes
        data["location_id"] = location_id
        
        # Normalize connections
        connections = data.get("connections", [])
        data["connections"] = self._normalize_connections(connections, normalized_scenes)
        
        logger.info(f"[RoomBuilder] Generated {len(normalized_scenes)} scenes for {location_id}")
        return data
    
    def _normalize_scene(self, scene: Dict[str, Any], location_id: str) -> Optional[Dict[str, Any]]:
        """Normalize scene data."""
        scene_id = scene.get("id", f"{location_id}_main")
        
        # Get description
        description = scene.get("description", {})
        if isinstance(description, str):
            description = {"text": description, "color": "dialogue"}
        
        if not description.get("text"):
            return None
        
        # Get choices - REQUIRED
        choices = scene.get("choices", [])
        if not choices:
            # Add a default continue choice
            choices = [{"text": "Continue...", "next_scene": "end"}]
        
        # Normalize each choice
        normalized_choices = []
        for choice in choices:
            norm_choice = self._normalize_choice(choice)
            if norm_choice:
                normalized_choices.append(norm_choice)
        
        if not normalized_choices:
            normalized_choices = [{"text": "Continue...", "next_scene": "end"}]
        
        return {
            "id": scene_id,
            "title": scene.get("title"),
            "description": {
                "text": description.get("text", ""),
                "color": description.get("color", "dialogue")
            },
            "choices": normalized_choices,
            "metadata": scene.get("metadata", {"location_id": location_id})
        }
    
    def _normalize_choice(self, choice: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Normalize choice data."""
        if not choice.get("text"):
            return None
        
        result = {"text": choice["text"]}
        
        # Handle different choice types
        if "combat" in choice:
            result["combat"] = choice["combat"]
            result["success"] = choice.get("success", "end")
            result["failure"] = choice.get("failure", "end")
        elif "voting_system" in choice:
            result["voting_system"] = choice["voting_system"]
        elif "requires_vote" in choice:
            result["requires_vote"] = choice["requires_vote"]
        else:
            result["next_scene"] = choice.get("next_scene", "end")
        
        if "effect" in choice:
            result["effect"] = choice["effect"]
        
        return result
    
    def _normalize_connections(
        self,
        connections: List[Dict[str, Any]],
        scenes: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Normalize connection data."""
        scene_ids = {s["id"] for s in scenes}
        normalized = []
        
        for conn in connections:
            from_scene = conn.get("from_scene")
            to_scene = conn.get("to_scene")
            
            if from_scene and to_scene:
                normalized.append({
                    "from_scene": from_scene,
                    "to_scene": to_scene,
                    "bidirectional": conn.get("bidirectional", True)
                })
        
        return normalized
    
    def _create_fallback_scene(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Create a fallback scene if generation fails."""
        location_id = context.get("location_id", "unknown")
        location_data = context.get("location_data", {})
        connected = context.get("connected_locations", [])
        
        choices = []
        for conn in connected[:4]:  # Limit to 4 navigation choices
            choices.append({
                "text": f"Go to {conn.replace('_', ' ').title()}",
                "next_scene": conn
            })
        
        if not choices:
            choices = [{"text": "Continue...", "next_scene": "end"}]
        
        return {
            "id": f"{location_id}_main",
            "title": location_data.get("name", location_id.replace("_", " ").title()),
            "description": {
                "text": f"You are at {location_data.get('name', location_id)}.",
                "color": "dialogue"
            },
            "choices": choices,
            "metadata": {"location_id": location_id, "is_fallback": True}
        }
    
    async def build_for_location(
        self,
        location_id: str,
        location_data: Dict[str, Any],
        text_context: str,
        connected_locations: List[str],
        characters: List[str],
        items: List[str],
        chapter: str = ""
    ) -> AgentResult:
        """
        Build scenes for a specific location.
        
        This is the main entry point for location scene generation.
        """
        return await self.execute({
            "location_id": location_id,
            "location_data": location_data,
            "context": text_context,
            "connected_locations": connected_locations,
            "characters_present": characters,
            "items_available": items,
            "chapter": chapter
        })

