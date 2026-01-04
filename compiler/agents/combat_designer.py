"""
Combat Designer Agent - Phase 4c

Designs combat encounters with appropriate difficulty and rewards.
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


# Difficulty presets for stat generation
DIFFICULTY_STATS = {
    "easy": {"health": (20, 40), "attack": (5, 8), "defense": (2, 5)},
    "medium": {"health": (40, 70), "attack": (8, 15), "defense": (5, 10)},
    "hard": {"health": (70, 120), "attack": (15, 25), "defense": (10, 15)},
    "boss": {"health": (100, 200), "attack": (20, 35), "defense": (12, 20)}
}


class CombatDesignerAgent(BaseAgent):
    """
    Agent for designing combat encounters.
    
    Creates:
    - Enemy stats based on difficulty
    - Victory and defeat scenes
    - Combat rewards and effects
    
    Example:
        agent = CombatDesignerAgent()
        result = await agent.execute({
            "enemy_id": "goblin_scout",
            "enemy_data": {...},
            "trigger_scene_id": "forest_path",
            "difficulty": "medium",
            "context": "Text about the goblin encounter..."
        })
    """
    
    @property
    def agent_name(self) -> str:
        return "combat_designer"
    
    def _build_user_prompt(self, context: Dict[str, Any]) -> str:
        """Build the combat design prompt."""
        enemy_id = context.get("enemy_id", "unknown_enemy")
        enemy_data = context.get("enemy_data", {})
        trigger_scene = context.get("trigger_scene_id", "")
        difficulty = context.get("difficulty", "medium")
        text_context = context.get("context", "")
        chapter = context.get("chapter", "")
        victory_rewards = context.get("victory_rewards", [])
        defeat_consequences = context.get("defeat_consequences", "")
        
        # Get stat ranges for difficulty
        stats = DIFFICULTY_STATS.get(difficulty, DIFFICULTY_STATS["medium"])
        
        prompt = f"""ENEMY: {enemy_id}
Name: {enemy_data.get('name', enemy_id)}
Properties: {enemy_data.get('properties', {})}

TRIGGER SCENE: {trigger_scene}
DIFFICULTY: {difficulty}
STAT RANGES:
- Health: {stats['health'][0]}-{stats['health'][1]}
- Attack: {stats['attack'][0]}-{stats['attack'][1]}
- Defense: {stats['defense'][0]}-{stats['defense'][1]}

CHAPTER: {chapter}
VICTORY REWARDS: {', '.join(victory_rewards) if victory_rewards else 'Standard XP'}
DEFEAT CONSEQUENCES: {defeat_consequences or 'Standard game over / retry'}

SOURCE CONTEXT:
{text_context[:2000] if text_context else 'No context provided'}

TASK: Design a combat encounter for this enemy.
Required:
1. Enemy stats within difficulty range
2. Victory scene with rewards and continuation
3. Defeat scene with retry option or alternate path
4. NO DEAD ENDS - both paths must continue the story

Output valid JSON with 'combat_encounters', 'victory_scenes', and 'defeat_scenes' keys."""
        
        return prompt
    
    async def _process_response(
        self,
        response: LLMResponse,
        context: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Process and validate combat design."""
        data = extract_json(response.content)
        
        if not data:
            raise ValueError("Failed to extract JSON from response")
        
        enemy_id = context.get("enemy_id", "unknown_enemy")
        trigger_scene = context.get("trigger_scene_id", "end")
        difficulty = context.get("difficulty", "medium")
        
        # Normalize combat encounters
        encounters = data.get("combat_encounters", [])
        if not encounters:
            encounters = [self._create_default_encounter(context)]
        
        normalized_encounters = []
        for enc in encounters:
            normalized = self._normalize_encounter(enc, enemy_id, trigger_scene, difficulty)
            normalized_encounters.append(normalized)
        
        # Normalize victory scenes
        victory_scenes = data.get("victory_scenes", [])
        if not victory_scenes:
            victory_scenes = [self._create_victory_scene(context, normalized_encounters[0])]
        
        normalized_victory = []
        for scene in victory_scenes:
            norm = self._normalize_scene(scene, "victory")
            if norm:
                normalized_victory.append(norm)
        
        # Normalize defeat scenes
        defeat_scenes = data.get("defeat_scenes", [])
        if not defeat_scenes:
            defeat_scenes = [self._create_defeat_scene(context, normalized_encounters[0])]
        
        normalized_defeat = []
        for scene in defeat_scenes:
            norm = self._normalize_scene(scene, "defeat")
            if norm:
                normalized_defeat.append(norm)
        
        result = {
            "combat_encounters": normalized_encounters,
            "victory_scenes": normalized_victory,
            "defeat_scenes": normalized_defeat,
            "enemy_id": enemy_id
        }
        
        logger.info(f"Designed {len(normalized_encounters)} combat encounters for {enemy_id}")
        return result
    
    def _normalize_encounter(
        self,
        encounter: Dict[str, Any],
        enemy_id: str,
        trigger_scene: str,
        difficulty: str
    ) -> Dict[str, Any]:
        """Normalize combat encounter data."""
        stats = DIFFICULTY_STATS.get(difficulty, DIFFICULTY_STATS["medium"])
        
        enemy = encounter.get("enemy", {})
        
        # Clamp stats to difficulty range
        health = enemy.get("health", (stats["health"][0] + stats["health"][1]) // 2)
        health = max(stats["health"][0], min(stats["health"][1], health))
        
        attack = enemy.get("attack", (stats["attack"][0] + stats["attack"][1]) // 2)
        attack = max(stats["attack"][0], min(stats["attack"][1], attack))
        
        defense = enemy.get("defense", (stats["defense"][0] + stats["defense"][1]) // 2)
        defense = max(stats["defense"][0], min(stats["defense"][1], defense))
        
        encounter_id = encounter.get("id", f"combat_{enemy_id}_{trigger_scene}")
        
        return {
            "id": encounter_id,
            "enemy": {
                "name": enemy.get("name", enemy_id.replace("_", " ").title()),
                "health": health,
                "attack": attack,
                "defense": defense,
                "color": enemy.get("color", "red")
            },
            "trigger_scene": encounter.get("trigger_scene", trigger_scene),
            "trigger_choice_text": encounter.get("trigger_choice_text", f"Fight the {enemy_id.replace('_', ' ')}!"),
            "success_scene": encounter.get("success_scene", f"victory_{enemy_id}"),
            "failure_scene": encounter.get("failure_scene", f"defeat_{enemy_id}"),
            "pre_combat_effect": encounter.get("pre_combat_effect"),
            "victory_effect": encounter.get("victory_effect", {"heal": 10})
        }
    
    def _normalize_scene(self, scene: Dict[str, Any], scene_type: str) -> Optional[Dict[str, Any]]:
        """Normalize a victory or defeat scene."""
        scene_id = scene.get("id", f"{scene_type}_scene")
        
        description = scene.get("description", {})
        if isinstance(description, str):
            description = {"text": description, "color": "success" if scene_type == "victory" else "combat"}
        
        if not description.get("text"):
            return None
        
        choices = scene.get("choices", [])
        if not choices:
            choices = [{"text": "Continue...", "next_scene": "end"}]
        
        # Normalize choices
        normalized_choices = []
        for choice in choices:
            if choice.get("text"):
                norm = {"text": choice["text"]}
                norm["next_scene"] = choice.get("next_scene", "end")
                if "effect" in choice:
                    norm["effect"] = choice["effect"]
                normalized_choices.append(norm)
        
        return {
            "id": scene_id,
            "description": {
                "text": description.get("text", ""),
                "color": description.get("color", "success" if scene_type == "victory" else "combat")
            },
            "choices": normalized_choices or [{"text": "Continue...", "next_scene": "end"}]
        }
    
    def _create_default_encounter(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Create a default encounter if generation fails."""
        enemy_id = context.get("enemy_id", "unknown")
        enemy_data = context.get("enemy_data", {})
        trigger_scene = context.get("trigger_scene_id", "end")
        difficulty = context.get("difficulty", "medium")
        stats = DIFFICULTY_STATS.get(difficulty, DIFFICULTY_STATS["medium"])
        
        return {
            "id": f"combat_{enemy_id}_{trigger_scene}",
            "enemy": {
                "name": enemy_data.get("name", enemy_id.replace("_", " ").title()),
                "health": (stats["health"][0] + stats["health"][1]) // 2,
                "attack": (stats["attack"][0] + stats["attack"][1]) // 2,
                "defense": (stats["defense"][0] + stats["defense"][1]) // 2,
                "color": "red"
            },
            "trigger_scene": trigger_scene,
            "trigger_choice_text": f"Fight the {enemy_id.replace('_', ' ')}!",
            "success_scene": f"victory_{enemy_id}",
            "failure_scene": f"defeat_{enemy_id}",
            "victory_effect": {"heal": 10}
        }
    
    def _create_victory_scene(self, context: Dict[str, Any], encounter: Dict[str, Any]) -> Dict[str, Any]:
        """Create a default victory scene."""
        enemy_name = encounter["enemy"]["name"]
        
        return {
            "id": encounter["success_scene"],
            "description": {
                "text": f"Victory! You have defeated {enemy_name}!",
                "color": "success"
            },
            "choices": [
                {
                    "text": "Continue your journey",
                    "next_scene": context.get("trigger_scene_id", "end"),
                    "effect": {"heal": 20}
                }
            ]
        }
    
    def _create_defeat_scene(self, context: Dict[str, Any], encounter: Dict[str, Any]) -> Dict[str, Any]:
        """Create a default defeat scene."""
        enemy_name = encounter["enemy"]["name"]
        trigger_scene = context.get("trigger_scene_id", "end")
        
        return {
            "id": encounter["failure_scene"],
            "description": {
                "text": f"You have been defeated by {enemy_name}... But you won't give up!",
                "color": "combat"
            },
            "choices": [
                {
                    "text": "Try again",
                    "next_scene": trigger_scene
                },
                {
                    "text": "Retreat and find another way",
                    "next_scene": trigger_scene
                }
            ]
        }
    
    async def design_combat(
        self,
        enemy_id: str,
        enemy_data: Dict[str, Any],
        trigger_scene_id: str,
        difficulty: str = "medium",
        text_context: str = "",
        chapter: str = "",
        victory_rewards: List[str] = None,
        defeat_consequences: str = ""
    ) -> AgentResult:
        """
        Design a combat encounter.
        
        Main entry point for combat design.
        """
        return await self.execute({
            "enemy_id": enemy_id,
            "enemy_data": enemy_data,
            "trigger_scene_id": trigger_scene_id,
            "difficulty": difficulty,
            "context": text_context,
            "chapter": chapter,
            "victory_rewards": victory_rewards or [],
            "defeat_consequences": defeat_consequences
        })

