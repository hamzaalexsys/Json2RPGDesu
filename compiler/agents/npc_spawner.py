"""
NPC Spawner Agent - Phase 4b

Generates NPC dialogue scenes and interactions.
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


class NPCSpawnerAgent(BaseAgent):
    """
    Agent for generating NPC dialogue and interactions.
    
    Creates:
    - Dialogue scenes with conversation options
    - NPC-specific effects (healing, buffs, etc.)
    - Quest dialogue hooks
    - Item giving interactions
    
    Example:
        agent = NPCSpawnerAgent()
        result = await agent.execute({
            "character_id": "gandalf_grey",
            "character_data": {...},
            "location_scene_id": "rivendell_entrance",
            "relationships": [...],
            "context": "Relevant text about this NPC..."
        })
    """
    
    @property
    def agent_name(self) -> str:
        return "npc_spawner"
    
    def _build_user_prompt(self, context: Dict[str, Any]) -> str:
        """Build the NPC generation prompt."""
        char_id = context.get("character_id", "unknown_npc")
        char_data = context.get("character_data", {})
        location_scene = context.get("location_scene_id", "")
        relationships = context.get("relationships", [])
        text_context = context.get("context", "")
        items_can_give = context.get("items_can_give", [])
        quests_can_give = context.get("quests_can_give", [])
        chapter = context.get("chapter", "")
        
        logger.debug(f"[NPCSpawner] Building prompt for NPC: {char_id}")
        logger.debug(f"[NPCSpawner] Character data: {char_data}")
        logger.debug(f"[NPCSpawner] Location scene: {location_scene}")
        logger.debug(f"[NPCSpawner] Relationships count: {len(relationships)}")
        
        prompt = f"""NPC: {char_id}
Name: {char_data.get('name', char_id)}
Properties: {char_data.get('properties', {})}

LOCATION SCENE: {location_scene}
CHAPTER: {chapter}

RELATIONSHIPS:
"""
        # Safely iterate relationships with proper error handling
        for i, rel in enumerate(relationships[:10]):
            try:
                rel_type = rel.get('type', 'related_to') if isinstance(rel, dict) else 'related_to'
                rel_target = rel.get('target', 'unknown') if isinstance(rel, dict) else str(rel)
                prompt += f"- {rel_type.replace('_', ' ')} {rel_target}\n"
            except Exception as e:
                logger.warning(f"[NPCSpawner] Failed to process relationship {i}: {e}")
                continue
        
        prompt += f"""
CAN GIVE ITEMS: {', '.join(items_can_give) if items_can_give else 'None'}
CAN GIVE QUESTS: {', '.join(quests_can_give) if quests_can_give else 'None'}

SOURCE CONTEXT:
{text_context[:2500] if text_context else 'No context provided'}

TASK: Generate dialogue scenes for this NPC.
- Create a greeting scene that branches into topics
- Base dialogue on character personality from source
- Include effects if NPC is a healer/buffer
- Always include option to end conversation
- Scene IDs: "dialogue_{char_id}_[topic]"
- Return scene should go to: "{location_scene}"

Output valid JSON with 'dialogue_scenes', 'npc_effects', and 'items_given' keys."""
        
        logger.debug(f"[NPCSpawner] Built prompt: {len(prompt)} chars")
        return prompt
    
    async def _process_response(
        self,
        response: LLMResponse,
        context: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Process and validate generated NPC content."""
        char_id = context.get("character_id", "unknown_npc")
        location_scene = context.get("location_scene_id", "end")
        
        logger.debug(f"[NPCSpawner] Processing response for {char_id}")
        logger.debug(f"[NPCSpawner] Raw response length: {len(response.content)} chars")
        logger.debug(f"[NPCSpawner] Raw response preview: {response.content[:500]}...")
        
        try:
            data = extract_json(response.content)
        except Exception as e:
            logger.error(f"[NPCSpawner] JSON extraction failed: {e}")
            logger.error(f"[NPCSpawner] Response content: {response.content[:1000]}")
            raise ValueError(f"Failed to extract JSON: {e}")
        
        if not data:
            logger.error(f"[NPCSpawner] No JSON data extracted from response")
            logger.error(f"[NPCSpawner] Response was: {response.content[:1000]}")
            raise ValueError("Failed to extract JSON from response - empty result")
        
        logger.debug(f"[NPCSpawner] Extracted JSON keys: {list(data.keys()) if isinstance(data, dict) else 'list'}")
        
        # Handle different response formats
        if "dialogue_scenes" not in data:
            if "scenes" in data:
                logger.debug(f"[NPCSpawner] Found 'scenes' key, renaming to 'dialogue_scenes'")
                data["dialogue_scenes"] = data.pop("scenes")
            elif isinstance(data, list):
                logger.debug(f"[NPCSpawner] Response is a list, wrapping in dict")
                data = {"dialogue_scenes": data}
            else:
                logger.warning(f"[NPCSpawner] No dialogue_scenes found, creating empty list")
                data["dialogue_scenes"] = []
        
        logger.debug(f"[NPCSpawner] Found {len(data.get('dialogue_scenes', []))} dialogue scenes to process")
        
        # Normalize dialogue scenes
        normalized_scenes = []
        for i, scene in enumerate(data.get("dialogue_scenes", [])):
            try:
                logger.debug(f"[NPCSpawner] Normalizing scene {i}: {scene.get('id', 'no_id')}")
                normalized = self._normalize_dialogue_scene(scene, char_id, location_scene)
                if normalized:
                    normalized_scenes.append(normalized)
                    logger.debug(f"[NPCSpawner] Scene {i} normalized successfully")
                else:
                    logger.warning(f"[NPCSpawner] Scene {i} normalization returned None")
            except Exception as e:
                logger.error(f"[NPCSpawner] Failed to normalize scene {i}: {e}")
                logger.error(f"[NPCSpawner] Scene data: {scene}")
                logger.error(f"[NPCSpawner] Traceback: {traceback.format_exc()}")
        
        # If no scenes generated, create a default greeting
        if not normalized_scenes:
            logger.warning(f"[NPCSpawner] No scenes normalized, creating default dialogue")
            normalized_scenes = [self._create_default_dialogue(context)]
        
        data["dialogue_scenes"] = normalized_scenes
        data["character_id"] = char_id
        
        # Ensure optional keys exist
        data.setdefault("npc_effects", [])
        data.setdefault("items_given", [])
        
        logger.info(f"[NPCSpawner] Generated {len(normalized_scenes)} dialogue scenes for {char_id}")
        return data
    
    def _normalize_dialogue_scene(
        self,
        scene: Dict[str, Any],
        char_id: str,
        return_scene: str
    ) -> Optional[Dict[str, Any]]:
        """Normalize dialogue scene data."""
        scene_id = scene.get("id", f"dialogue_{char_id}_greeting")
        
        # Get description
        description = scene.get("description", {})
        if isinstance(description, str):
            description = {"text": description, "color": "dialogue"}
        
        if not description.get("text"):
            return None
        
        # Get choices
        choices = scene.get("choices", [])
        
        # Ensure there's an exit option
        has_exit = any(
            c.get("next_scene") == return_scene or 
            "end conversation" in c.get("text", "").lower() or
            "leave" in c.get("text", "").lower()
            for c in choices
        )
        
        if not has_exit:
            choices.append({
                "text": "End conversation",
                "next_scene": return_scene
            })
        
        if not choices:
            choices = [{"text": "End conversation", "next_scene": return_scene}]
        
        # Normalize choices
        normalized_choices = []
        for choice in choices:
            if choice.get("text"):
                norm_choice = {"text": choice["text"]}
                
                if "combat" in choice:
                    norm_choice["combat"] = choice["combat"]
                    norm_choice["success"] = choice.get("success", return_scene)
                    norm_choice["failure"] = choice.get("failure", return_scene)
                elif "voting_system" in choice:
                    norm_choice["voting_system"] = choice["voting_system"]
                elif "requires_vote" in choice:
                    norm_choice["requires_vote"] = choice["requires_vote"]
                else:
                    norm_choice["next_scene"] = choice.get("next_scene", return_scene)
                
                if "effect" in choice:
                    norm_choice["effect"] = choice["effect"]
                
                normalized_choices.append(norm_choice)
        
        return {
            "id": scene_id,
            "title": scene.get("title", f"Talking to {char_id.replace('_', ' ').title()}"),
            "description": {
                "text": description.get("text", ""),
                "color": description.get("color", "dialogue")
            },
            "choices": normalized_choices,
            "metadata": scene.get("metadata", {"npc_id": char_id, "dialogue_type": "conversation"})
        }
    
    def _create_default_dialogue(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Create a default dialogue if generation fails."""
        char_id = context.get("character_id", "unknown")
        char_data = context.get("character_data", {})
        return_scene = context.get("location_scene_id", "end")
        
        name = char_data.get("name", char_id.replace("_", " ").title())
        
        return {
            "id": f"dialogue_{char_id}_greeting",
            "title": f"Talking to {name}",
            "description": {
                "text": f"{name}: 'Greetings, traveler. How may I help you?'",
                "color": "dialogue"
            },
            "choices": [
                {
                    "text": "Tell me about yourself",
                    "next_scene": f"dialogue_{char_id}_about"
                },
                {
                    "text": "Goodbye",
                    "next_scene": return_scene
                }
            ],
            "metadata": {"npc_id": char_id, "dialogue_type": "greeting", "is_fallback": True}
        }
    
    async def spawn_npc(
        self,
        character_id: str,
        character_data: Dict[str, Any],
        location_scene_id: str,
        relationships: List[Dict[str, Any]],
        text_context: str,
        items_can_give: List[str] = None,
        quests_can_give: List[str] = None,
        chapter: str = ""
    ) -> AgentResult:
        """
        Generate dialogue for a specific NPC.
        
        Main entry point for NPC dialogue generation.
        """
        return await self.execute({
            "character_id": character_id,
            "character_data": character_data,
            "location_scene_id": location_scene_id,
            "relationships": relationships,
            "context": text_context,
            "items_can_give": items_can_give or [],
            "quests_can_give": quests_can_give or [],
            "chapter": chapter
        })

