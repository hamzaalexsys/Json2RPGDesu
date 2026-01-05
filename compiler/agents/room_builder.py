"""
Room Builder Agent - Phase 4a

Generates scene/room JSON fragments for locations.

Enhanced to:
- Accept FULL context from all relevant chunks
- Generate NPC "Talk to" choices based on npcs_to_link
- Generate combat choices based on enemies_to_link
- Include quest context for better narrative flow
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
    
    Enhanced to:
    - Accept ALL relevant chunks (no limit)
    - Generate NPC interaction choices
    - Generate combat encounter choices
    - Include quest context for narrative coherence
    
    Creates scenes with:
    - Atmospheric descriptions based on source material
    - Choices for navigation and interaction
    - Connections to other scenes
    - NPC interaction hooks ("Talk to X")
    - Combat encounter hooks ("Fight Y!")
    
    Example:
        agent = RoomBuilderAgent()
        result = await agent.build_for_location(
            location_id="rivendell_entrance",
            location_data={...},
            full_context="All relevant text from all chunks...",
            connected_locations=["rivendell_hall", "rivendell_garden"],
            npcs_to_link=["elrond"],  # Will create "Talk to Elrond" choice
            enemies_to_link=["orc_scout"],  # Will create combat choice
            quest_context=quest_context_obj
        )
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._max_context_chars = 15000  # Maximum context for prompt
    
    @property
    def agent_name(self) -> str:
        return "room_builder"
    
    def _build_user_prompt(self, context: Dict[str, Any]) -> str:
        """Build the room generation prompt."""
        location_id = context.get("location_id", "unknown_location")
        location_data = context.get("location_data", {})
        
        # Full context from all relevant chunks
        full_context = context.get("full_context", context.get("context", ""))
        
        connected = context.get("connected_locations", [])
        
        # NPCs at this location - will be linked
        npcs_to_link = context.get("npcs_to_link", context.get("characters_present", []))
        npc_names = context.get("npc_names", {})  # Map of npc_id -> display name
        
        # Enemies at this location - will be combat linked
        enemies_to_link = context.get("enemies_to_link", [])
        enemy_names = context.get("enemy_names", {})  # Map of enemy_id -> display name
        
        items = context.get("items_available", [])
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
Expected NPCs: {', '.join(quest_context.get('expected_npcs', []))}
Expected Enemies: {', '.join(quest_context.get('expected_enemies', []))}
"""
        
        logger.debug(f"[RoomBuilder] Building prompt for location: {location_id}")
        logger.debug(f"[RoomBuilder] Full context length: {len(full_context)} chars")
        logger.debug(f"[RoomBuilder] NPCs to link: {npcs_to_link}")
        logger.debug(f"[RoomBuilder] Enemies to link: {enemies_to_link}")
        
        # Format NPC link instructions
        npc_instructions = ""
        if npcs_to_link:
            npc_lines = []
            for npc_id in npcs_to_link:
                npc_name = npc_names.get(npc_id, npc_id.replace("_", " ").title())
                dialogue_scene_id = f"dialogue_{npc_id}_greeting"
                npc_lines.append(f'  - "Talk to {npc_name}" -> next_scene: "{dialogue_scene_id}"')
            npc_instructions = f"""
NPC INTERACTION CHOICES (REQUIRED - Add these choices to the main scene):
{chr(10).join(npc_lines)}
"""
        
        # Format enemy/combat link instructions
        combat_instructions = ""
        if enemies_to_link:
            combat_lines = []
            for enemy_id in enemies_to_link:
                enemy_name = enemy_names.get(enemy_id, enemy_id.replace("_", " ").title())
                combat_lines.append(f'  - "Fight the {enemy_name}!" -> combat encounter with success/failure scenes')
            combat_instructions = f"""
COMBAT ENCOUNTER CHOICES (REQUIRED - Add these choices to the main scene):
{chr(10).join(combat_lines)}
"""
        
        # Truncate context if needed
        if len(full_context) > self._max_context_chars:
            full_context = full_context[:self._max_context_chars] + "\n[...additional context truncated...]"
        
        prompt = f"""LOCATION: {location_id}
Name: {location_data.get('name', location_id)}
Properties: {location_data.get('properties', {})}

CONNECTED LOCATIONS: {', '.join(connected) if connected else 'None specified'}
NPCS PRESENT: {', '.join(npcs_to_link) if npcs_to_link else 'None'}
ENEMIES PRESENT: {', '.join(enemies_to_link) if enemies_to_link else 'None'}
ITEMS AVAILABLE: {', '.join(items) if items else 'None'}
CHAPTER: {chapter}

{quest_section}

SOURCE CONTEXT (ALL RELEVANT CONTENT):
{full_context if full_context else 'No context provided'}
{npc_instructions}
{combat_instructions}
TASK: Generate scene(s) for this location. 
CRITICAL REQUIREMENTS:
- Every scene MUST have at least one choice
- Include navigation choices to connected locations
- If NPCs are present, MUST include "Talk to [NPC]" choices pointing to their dialogue scenes
- If enemies are present, MUST include combat encounter choices
- Use atmospheric descriptions based on the source material
- Scene IDs should be descriptive (e.g., "{location_id}_entrance")
- NO DEAD ENDS - every choice must lead somewhere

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
        npcs_to_link = context.get("npcs_to_link", context.get("characters_present", []))
        enemies_to_link = context.get("enemies_to_link", [])
        npc_names = context.get("npc_names", {})
        enemy_names = context.get("enemy_names", {})
        
        logger.debug(f"[RoomBuilder] Processing response for location: {location_id}")
        logger.debug(f"[RoomBuilder] Raw response length: {len(response.content)} chars")
        
        try:
            data = extract_json(response.content)
        except Exception as e:
            logger.error(f"[RoomBuilder] JSON extraction failed: {e}")
            logger.error(f"[RoomBuilder] Response content: {response.content[:1000]}")
            raise ValueError(f"Failed to extract JSON: {e}")
        
        if not data:
            logger.error(f"[RoomBuilder] No JSON data extracted from response")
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
            except Exception as e:
                logger.error(f"[RoomBuilder] Failed to normalize scene {i}: {e}")
                logger.error(f"[RoomBuilder] Traceback: {traceback.format_exc()}")
        
        # Ensure at least one scene was generated
        if not normalized_scenes:
            logger.warning(f"[RoomBuilder] No scenes normalized, creating fallback")
            normalized_scenes = [self._create_fallback_scene(context)]
        
        # Ensure NPC and combat choices are present in main scene
        main_scene = normalized_scenes[0]
        main_scene = self._ensure_npc_choices(main_scene, npcs_to_link, npc_names)
        main_scene = self._ensure_combat_choices(main_scene, enemies_to_link, enemy_names)
        normalized_scenes[0] = main_scene
        
        data["scenes"] = normalized_scenes
        data["location_id"] = location_id
        
        # Normalize connections
        connections = data.get("connections", [])
        data["connections"] = self._normalize_connections(connections, normalized_scenes)
        
        logger.info(f"[RoomBuilder] Generated {len(normalized_scenes)} scenes for {location_id}")
        return data
    
    def _ensure_npc_choices(
        self,
        scene: Dict[str, Any],
        npcs_to_link: List[str],
        npc_names: Dict[str, str]
    ) -> Dict[str, Any]:
        """Ensure scene has choices to talk to NPCs."""
        if not npcs_to_link:
            return scene
        
        choices = scene.get("choices", [])
        existing_npc_refs = set()
        
        # Check which NPCs already have choices
        for choice in choices:
            next_scene = choice.get("next_scene", "")
            if next_scene.startswith("dialogue_"):
                # Extract NPC ID from dialogue_npc_id_greeting
                parts = next_scene.replace("dialogue_", "").split("_")
                if len(parts) >= 1:
                    # Handle multi-word NPC IDs
                    for npc_id in npcs_to_link:
                        if next_scene.startswith(f"dialogue_{npc_id}"):
                            existing_npc_refs.add(npc_id)
        
        # Add missing NPC choices
        for npc_id in npcs_to_link:
            if npc_id not in existing_npc_refs:
                npc_name = npc_names.get(npc_id, npc_id.replace("_", " ").title())
                dialogue_scene_id = f"dialogue_{npc_id}_greeting"
                
                npc_choice = {
                    "text": f"Talk to {npc_name}",
                    "next_scene": dialogue_scene_id
                }
                
                # Insert before "continue" or navigation choices
                insert_idx = len(choices)
                for i, choice in enumerate(choices):
                    choice_text = choice.get("text", "").lower()
                    if any(word in choice_text for word in ["continue", "leave", "go ", "travel"]):
                        insert_idx = i
                        break
                
                choices.insert(insert_idx, npc_choice)
                logger.debug(f"[RoomBuilder] Injected 'Talk to {npc_name}' choice")
        
        scene["choices"] = choices
        return scene
    
    def _ensure_combat_choices(
        self,
        scene: Dict[str, Any],
        enemies_to_link: List[str],
        enemy_names: Dict[str, str]
    ) -> Dict[str, Any]:
        """Ensure scene has combat choices for enemies."""
        if not enemies_to_link:
            return scene
        
        choices = scene.get("choices", [])
        existing_combat = set()
        
        # Check which enemies already have combat choices
        for choice in choices:
            if "combat" in choice:
                combat_name = choice["combat"].get("name", "").lower()
                for enemy_id in enemies_to_link:
                    enemy_name = enemy_names.get(enemy_id, enemy_id.replace("_", " "))
                    if enemy_name.lower() in combat_name:
                        existing_combat.add(enemy_id)
        
        # Add missing combat choices
        for enemy_id in enemies_to_link:
            if enemy_id not in existing_combat:
                enemy_name = enemy_names.get(enemy_id, enemy_id.replace("_", " ").title())
                
                combat_choice = {
                    "text": f"Fight the {enemy_name}!",
                    "combat": {
                        "name": enemy_name,
                        "health": 50,
                        "attack": 10,
                        "defense": 5,
                        "color": "red"
                    },
                    "success": f"victory_{enemy_id}",
                    "failure": f"defeat_{enemy_id}"
                }
                
                # Insert combat choices near the beginning
                choices.insert(0, combat_choice)
                logger.debug(f"[RoomBuilder] Injected combat choice for {enemy_name}")
        
        scene["choices"] = choices
        return scene
    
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
        npcs_to_link = context.get("npcs_to_link", context.get("characters_present", []))
        npc_names = context.get("npc_names", {})
        
        choices = []
        
        # Add NPC choices first
        for npc_id in npcs_to_link[:3]:
            npc_name = npc_names.get(npc_id, npc_id.replace("_", " ").title())
            choices.append({
                "text": f"Talk to {npc_name}",
                "next_scene": f"dialogue_{npc_id}_greeting"
            })
        
        # Add navigation choices
        for conn in connected[:4]:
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
        full_context: str,
        connected_locations: List[str],
        npcs_to_link: List[str] = None,
        enemies_to_link: List[str] = None,
        npc_names: Dict[str, str] = None,
        enemy_names: Dict[str, str] = None,
        items: List[str] = None,
        chapter: str = "",
        quest_context: Any = None
    ) -> AgentResult:
        """
        Build scenes for a specific location.
        
        Enhanced to accept:
        - full_context: ALL relevant text from chunks
        - npcs_to_link: NPCs that need "Talk to" choices
        - enemies_to_link: Enemies that need combat choices
        - quest_context: Quest context for narrative coherence
        
        Args:
            location_id: Unique location identifier
            location_data: Location entity data
            full_context: All relevant text content (no limit)
            connected_locations: IDs of connected locations
            npcs_to_link: NPC IDs that should have dialogue choices
            enemies_to_link: Enemy IDs that should have combat choices
            npc_names: Map of npc_id -> display name
            enemy_names: Map of enemy_id -> display name
            items: Available items at location
            chapter: Current chapter name
            quest_context: QuestContext object
            
        Returns:
            AgentResult with generated scenes
        """
        return await self.execute({
            "location_id": location_id,
            "location_data": location_data,
            "full_context": full_context,
            "context": full_context,  # Backward compat
            "connected_locations": connected_locations,
            "npcs_to_link": npcs_to_link or [],
            "enemies_to_link": enemies_to_link or [],
            "npc_names": npc_names or {},
            "enemy_names": enemy_names or {},
            "characters_present": npcs_to_link or [],  # Backward compat
            "items_available": items or [],
            "chapter": chapter,
            "quest_context": quest_context
        })
    
    # Backward compatibility
    async def build_for_location_simple(
        self,
        location_id: str,
        location_data: Dict[str, Any],
        text_context: str,
        connected_locations: List[str],
        characters: List[str],
        items: List[str],
        chapter: str = ""
    ) -> AgentResult:
        """Backward compatible method."""
        return await self.build_for_location(
            location_id=location_id,
            location_data=location_data,
            full_context=text_context,
            connected_locations=connected_locations,
            npcs_to_link=characters,
            items=items,
            chapter=chapter
        )
