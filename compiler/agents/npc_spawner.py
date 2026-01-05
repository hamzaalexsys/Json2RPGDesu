"""
NPC Spawner Agent - Phase 4b

Generates NPC dialogue scenes and interactions.

Enhanced to:
- Accept FULL context from all relevant chunks
- Include quest context for narrative coherence
- Properly link return scenes to correct locations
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
    
    Enhanced to:
    - Accept ALL relevant chunks for the NPC
    - Include quest context for narrative coherence
    - Properly link return scenes to location scenes
    
    Creates:
    - Dialogue scenes with conversation options
    - NPC-specific effects (healing, buffs, etc.)
    - Quest dialogue hooks
    - Item giving interactions
    
    Example:
        agent = NPCSpawnerAgent()
        result = await agent.spawn_npc(
            character_id="gandalf_grey",
            character_data={...},
            return_scene_id="rivendell_entrance_main",
            full_context="All relevant text about Gandalf...",
            quest_context=quest_context_obj
        )
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._max_context_chars = 12000  # Maximum context for prompt
    
    @property
    def agent_name(self) -> str:
        return "npc_spawner"
    
    def _build_user_prompt(self, context: Dict[str, Any]) -> str:
        """Build the NPC generation prompt."""
        char_id = context.get("character_id", "unknown_npc")
        char_data = context.get("character_data", {})
        
        # The scene to return to after conversation
        return_scene_id = context.get("return_scene_id", context.get("location_scene_id", "end"))
        
        relationships = context.get("relationships", [])
        
        # Full context from all chunks
        full_context = context.get("full_context", context.get("context", ""))
        
        items_can_give = context.get("items_can_give", [])
        quests_can_give = context.get("quests_can_give", [])
        chapter = context.get("chapter", "")
        
        # Quest context for narrative coherence
        quest_context = context.get("quest_context", {})
        quest_section = ""
        if quest_context:
            if hasattr(quest_context, 'to_prompt_section'):
                quest_section = quest_context.to_prompt_section()
            elif isinstance(quest_context, dict):
                quest_section = f"""QUEST CONTEXT:
Chapter: {quest_context.get('chapter_title', 'Unknown')}
Objectives: {', '.join(quest_context.get('objectives', []))}
This NPC's role: {quest_context.get('npc_role', 'Supporting character')}
"""
        
        logger.debug(f"[NPCSpawner] Building prompt for NPC: {char_id}")
        logger.debug(f"[NPCSpawner] Full context length: {len(full_context)} chars")
        logger.debug(f"[NPCSpawner] Return scene: {return_scene_id}")
        
        # Truncate context if needed
        if len(full_context) > self._max_context_chars:
            full_context = full_context[:self._max_context_chars] + "\n[...additional context truncated...]"
        
        prompt = f"""NPC: {char_id}
Name: {char_data.get('name', char_id)}
Properties: {char_data.get('properties', {})}

RETURN SCENE (after conversation ends): {return_scene_id}
CHAPTER: {chapter}

{quest_section}

RELATIONSHIPS:
"""
        # Safely iterate relationships with proper error handling
        for i, rel in enumerate(relationships[:15]):  # Increased limit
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

SOURCE CONTEXT (ALL RELEVANT CONTENT ABOUT THIS CHARACTER):
{full_context if full_context else 'No context provided'}

TASK: Generate dialogue scenes for this NPC.
CRITICAL REQUIREMENTS:
- Create a greeting scene that branches into topics
- Base dialogue on character personality from source material
- Include effects if NPC is a healer/buffer
- ALWAYS include option to end conversation -> return to "{return_scene_id}"
- Scene IDs: "dialogue_{char_id}_[topic]"
- Main greeting scene MUST be: "dialogue_{char_id}_greeting"
- NO DEAD ENDS - every choice must lead somewhere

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
        return_scene_id = context.get("return_scene_id", context.get("location_scene_id", "end"))
        
        logger.debug(f"[NPCSpawner] Processing response for {char_id}")
        logger.debug(f"[NPCSpawner] Raw response length: {len(response.content)} chars")
        
        try:
            data = extract_json(response.content)
        except Exception as e:
            logger.error(f"[NPCSpawner] JSON extraction failed: {e}")
            raise ValueError(f"Failed to extract JSON: {e}")
        
        if not data:
            logger.error(f"[NPCSpawner] No JSON data extracted from response")
            raise ValueError("Failed to extract JSON from response - empty result")
        
        logger.debug(f"[NPCSpawner] Extracted JSON keys: {list(data.keys()) if isinstance(data, dict) else 'list'}")
        
        # Handle different response formats
        if "dialogue_scenes" not in data:
            if "scenes" in data:
                data["dialogue_scenes"] = data.pop("scenes")
            elif isinstance(data, list):
                data = {"dialogue_scenes": data}
            else:
                data["dialogue_scenes"] = []
        
        logger.debug(f"[NPCSpawner] Found {len(data.get('dialogue_scenes', []))} dialogue scenes to process")
        
        # Normalize dialogue scenes
        normalized_scenes = []
        has_greeting = False
        
        for i, scene in enumerate(data.get("dialogue_scenes", [])):
            try:
                normalized = self._normalize_dialogue_scene(scene, char_id, return_scene_id)
                if normalized:
                    normalized_scenes.append(normalized)
                    if normalized["id"] == f"dialogue_{char_id}_greeting":
                        has_greeting = True
            except Exception as e:
                logger.error(f"[NPCSpawner] Failed to normalize scene {i}: {e}")
                logger.error(f"[NPCSpawner] Traceback: {traceback.format_exc()}")
        
        # If no scenes generated, create a default greeting
        if not normalized_scenes:
            logger.warning(f"[NPCSpawner] No scenes normalized, creating default dialogue")
            normalized_scenes = [self._create_default_dialogue(context)]
            has_greeting = True
        
        # Ensure there's a greeting scene
        if not has_greeting and normalized_scenes:
            # Rename first scene to greeting
            normalized_scenes[0]["id"] = f"dialogue_{char_id}_greeting"
        
        data["dialogue_scenes"] = normalized_scenes
        data["character_id"] = char_id
        data["return_scene_id"] = return_scene_id
        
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
        
        # Ensure scene ID starts with dialogue_{char_id}
        if not scene_id.startswith(f"dialogue_{char_id}"):
            scene_id = f"dialogue_{char_id}_{scene_id}"
        
        # Get description
        description = scene.get("description", {})
        if isinstance(description, str):
            description = {"text": description, "color": "dialogue"}
        
        if not description.get("text"):
            return None
        
        # Get choices
        choices = scene.get("choices", [])
        
        # Ensure there's an exit option that returns to correct scene
        has_exit = False
        for choice in choices:
            next_scene = choice.get("next_scene", "")
            choice_text = choice.get("text", "").lower()
            
            # Check if it's an exit choice
            if any(word in choice_text for word in ["end conversation", "goodbye", "leave", "back", "farewell"]):
                # Ensure it points to return_scene
                if next_scene != return_scene:
                    choice["next_scene"] = return_scene
                has_exit = True
        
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
                    # Ensure next_scene is set
                    next_scene = choice.get("next_scene", return_scene)
                    # Fix internal dialogue references
                    if next_scene and not next_scene.startswith(("dialogue_", "end", return_scene)):
                        # Might be a topic reference - prefix with dialogue_char_id
                        next_scene = f"dialogue_{char_id}_{next_scene}"
                    norm_choice["next_scene"] = next_scene
                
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
            "metadata": scene.get("metadata", {
                "npc_id": char_id,
                "dialogue_type": "conversation",
                "return_scene": return_scene
            })
        }
    
    def _create_default_dialogue(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Create a default dialogue if generation fails."""
        char_id = context.get("character_id", "unknown")
        char_data = context.get("character_data", {})
        return_scene = context.get("return_scene_id", context.get("location_scene_id", "end"))
        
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
                    "text": "What do you know about this place?",
                    "next_scene": f"dialogue_{char_id}_place"
                },
                {
                    "text": "Goodbye",
                    "next_scene": return_scene
                }
            ],
            "metadata": {
                "npc_id": char_id,
                "dialogue_type": "greeting",
                "is_fallback": True,
                "return_scene": return_scene
            }
        }
    
    async def spawn_npc(
        self,
        character_id: str,
        character_data: Dict[str, Any],
        return_scene_id: str,
        full_context: str,
        relationships: List[Dict[str, Any]] = None,
        items_can_give: List[str] = None,
        quests_can_give: List[str] = None,
        chapter: str = "",
        quest_context: Any = None
    ) -> AgentResult:
        """
        Generate dialogue for a specific NPC.
        
        Enhanced to accept:
        - return_scene_id: Scene to return to after conversation
        - full_context: ALL relevant text about this NPC
        - quest_context: Quest context for narrative coherence
        
        Args:
            character_id: Unique NPC identifier
            character_data: NPC entity data
            return_scene_id: Scene to return to (e.g., "village_main")
            full_context: All relevant text content
            relationships: NPC relationships
            items_can_give: Items NPC can give
            quests_can_give: Quests NPC can give
            chapter: Current chapter name
            quest_context: QuestContext object
            
        Returns:
            AgentResult with generated dialogue scenes
        """
        return await self.execute({
            "character_id": character_id,
            "character_data": character_data,
            "return_scene_id": return_scene_id,
            "location_scene_id": return_scene_id,  # Backward compat
            "full_context": full_context,
            "context": full_context,  # Backward compat
            "relationships": relationships or [],
            "items_can_give": items_can_give or [],
            "quests_can_give": quests_can_give or [],
            "chapter": chapter,
            "quest_context": quest_context
        })
    
    # Backward compatibility
    async def spawn_npc_simple(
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
        """Backward compatible method."""
        return await self.spawn_npc(
            character_id=character_id,
            character_data=character_data,
            return_scene_id=location_scene_id,
            full_context=text_context,
            relationships=relationships,
            items_can_give=items_can_give,
            quests_can_give=quests_can_give,
            chapter=chapter
        )
