"""
Combat Designer Agent - Phase 4c

Designs combat encounters with appropriate difficulty and rewards.

Enhanced to:
- Accept FULL context from all relevant chunks
- Use actual trigger scenes (not hardcoded)
- Properly link victory/defeat scenes to story continuation
- Include quest context for narrative coherence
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
    
    Enhanced to:
    - Accept ALL relevant chunks about the enemy
    - Use actual trigger scenes (from room builder)
    - Properly link victory/defeat to story continuation
    - Include quest context for narrative coherence
    
    Creates:
    - Enemy stats based on difficulty
    - Victory and defeat scenes
    - Combat rewards and effects
    - Story continuation links
    
    Example:
        agent = CombatDesignerAgent()
        result = await agent.design_combat(
            enemy_id="goblin_scout",
            enemy_data={...},
            trigger_scene_id="forest_path_main",  # Actual scene ID
            continuation_scene_id="forest_path_main",  # Where to go after
            full_context="All text about the goblin...",
            quest_context=quest_context_obj
        )
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._max_context_chars = 8000  # Maximum context for prompt
    
    @property
    def agent_name(self) -> str:
        return "combat_designer"
    
    def _build_user_prompt(self, context: Dict[str, Any]) -> str:
        """Build the combat design prompt."""
        enemy_id = context.get("enemy_id", "unknown_enemy")
        enemy_data = context.get("enemy_data", {})
        
        # Actual trigger scene from room builder
        trigger_scene = context.get("trigger_scene_id", "")
        
        # Scene to continue to after combat
        continuation_scene = context.get("continuation_scene_id", trigger_scene)
        
        difficulty = context.get("difficulty", "medium")
        
        # Full context from all chunks
        full_context = context.get("full_context", context.get("context", ""))
        
        chapter = context.get("chapter", "")
        victory_rewards = context.get("victory_rewards", [])
        defeat_consequences = context.get("defeat_consequences", "")
        
        # Quest context
        quest_context = context.get("quest_context", {})
        quest_section = ""
        if quest_context:
            if hasattr(quest_context, 'to_prompt_section'):
                quest_section = quest_context.to_prompt_section()
            elif isinstance(quest_context, dict):
                quest_section = f"""QUEST CONTEXT:
Chapter: {quest_context.get('chapter_title', 'Unknown')}
This combat's role: {quest_context.get('combat_role', 'Challenge encounter')}
"""
        
        # Get stat ranges for difficulty
        stats = DIFFICULTY_STATS.get(difficulty, DIFFICULTY_STATS["medium"])
        
        # Truncate context if needed
        if len(full_context) > self._max_context_chars:
            full_context = full_context[:self._max_context_chars] + "\n[...additional context truncated...]"
        
        logger.debug(f"[CombatDesigner] Building prompt for enemy: {enemy_id}")
        logger.debug(f"[CombatDesigner] Trigger scene: {trigger_scene}")
        logger.debug(f"[CombatDesigner] Continuation scene: {continuation_scene}")
        logger.debug(f"[CombatDesigner] Full context length: {len(full_context)} chars")
        
        prompt = f"""ENEMY: {enemy_id}
Name: {enemy_data.get('name', enemy_id)}
Properties: {enemy_data.get('properties', {})}

TRIGGER SCENE: {trigger_scene}
AFTER VICTORY, CONTINUE TO: {continuation_scene}
AFTER DEFEAT, RETRY FROM: {trigger_scene}

DIFFICULTY: {difficulty}
STAT RANGES:
- Health: {stats['health'][0]}-{stats['health'][1]}
- Attack: {stats['attack'][0]}-{stats['attack'][1]}
- Defense: {stats['defense'][0]}-{stats['defense'][1]}

CHAPTER: {chapter}

{quest_section}

VICTORY REWARDS: {', '.join(victory_rewards) if victory_rewards else 'Standard XP'}
DEFEAT CONSEQUENCES: {defeat_consequences or 'Retry the battle'}

SOURCE CONTEXT (ALL RELEVANT CONTENT ABOUT THIS ENEMY):
{full_context if full_context else 'No context provided'}

TASK: Design a combat encounter for this enemy.
CRITICAL REQUIREMENTS:
1. Enemy stats within difficulty range
2. Victory scene with rewards and continuation to "{continuation_scene}"
3. Defeat scene with retry option returning to "{trigger_scene}"
4. NO DEAD ENDS - both paths must continue the story
5. Victory scene ID MUST be: "victory_{enemy_id}"
6. Defeat scene ID MUST be: "defeat_{enemy_id}"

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
        continuation_scene = context.get("continuation_scene_id", trigger_scene)
        difficulty = context.get("difficulty", "medium")
        
        logger.debug(f"[CombatDesigner] Processing response for {enemy_id}")
        logger.debug(f"[CombatDesigner] Continuation: {continuation_scene}")
        
        # Normalize combat encounters
        encounters = data.get("combat_encounters", [])
        if not encounters:
            encounters = [self._create_default_encounter(context)]
        
        normalized_encounters = []
        for enc in encounters:
            normalized = self._normalize_encounter(
                enc, enemy_id, trigger_scene, continuation_scene, difficulty
            )
            normalized_encounters.append(normalized)
        
        # Normalize victory scenes
        victory_scenes = data.get("victory_scenes", [])
        if not victory_scenes:
            victory_scenes = [self._create_victory_scene(context, normalized_encounters[0])]
        
        normalized_victory = []
        for scene in victory_scenes:
            norm = self._normalize_scene(scene, "victory", enemy_id, continuation_scene)
            if norm:
                normalized_victory.append(norm)
        
        # Ensure victory scene exists with correct ID
        if not any(s["id"] == f"victory_{enemy_id}" for s in normalized_victory):
            if normalized_victory:
                normalized_victory[0]["id"] = f"victory_{enemy_id}"
        
        # Normalize defeat scenes
        defeat_scenes = data.get("defeat_scenes", [])
        if not defeat_scenes:
            defeat_scenes = [self._create_defeat_scene(context, normalized_encounters[0])]
        
        normalized_defeat = []
        for scene in defeat_scenes:
            norm = self._normalize_scene(scene, "defeat", enemy_id, trigger_scene)
            if norm:
                normalized_defeat.append(norm)
        
        # Ensure defeat scene exists with correct ID
        if not any(s["id"] == f"defeat_{enemy_id}" for s in normalized_defeat):
            if normalized_defeat:
                normalized_defeat[0]["id"] = f"defeat_{enemy_id}"
        
        result = {
            "combat_encounters": normalized_encounters,
            "victory_scenes": normalized_victory,
            "defeat_scenes": normalized_defeat,
            "enemy_id": enemy_id,
            "trigger_scene_id": trigger_scene,
            "continuation_scene_id": continuation_scene
        }
        
        logger.info(f"[CombatDesigner] Designed {len(normalized_encounters)} combat encounters for {enemy_id}")
        return result
    
    def _normalize_encounter(
        self,
        encounter: Dict[str, Any],
        enemy_id: str,
        trigger_scene: str,
        continuation_scene: str,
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
        
        encounter_id = encounter.get("id", f"combat_{enemy_id}")
        
        return {
            "id": encounter_id,
            "enemy": {
                "name": enemy.get("name", enemy_id.replace("_", " ").title()),
                "health": health,
                "attack": attack,
                "defense": defense,
                "color": enemy.get("color", "red")
            },
            "trigger_scene": trigger_scene,
            "trigger_choice_text": encounter.get("trigger_choice_text", f"Fight the {enemy_id.replace('_', ' ')}!"),
            "success_scene": f"victory_{enemy_id}",  # Standardized naming
            "failure_scene": f"defeat_{enemy_id}",   # Standardized naming
            "continuation_scene": continuation_scene,
            "pre_combat_effect": encounter.get("pre_combat_effect"),
            "victory_effect": encounter.get("victory_effect", {"heal": 10})
        }
    
    def _normalize_scene(
        self,
        scene: Dict[str, Any],
        scene_type: str,
        enemy_id: str,
        target_scene: str
    ) -> Optional[Dict[str, Any]]:
        """Normalize a victory or defeat scene."""
        # Use standardized scene ID
        default_id = f"{scene_type}_{enemy_id}"
        scene_id = scene.get("id", default_id)
        
        # Ensure ID follows convention
        if not scene_id.startswith(f"{scene_type}_"):
            scene_id = default_id
        
        description = scene.get("description", {})
        if isinstance(description, str):
            description = {"text": description, "color": "success" if scene_type == "victory" else "combat"}
        
        if not description.get("text"):
            return None
        
        choices = scene.get("choices", [])
        if not choices:
            choices = [{"text": "Continue...", "next_scene": target_scene}]
        
        # Normalize choices and ensure proper linking
        normalized_choices = []
        has_continuation = False
        
        for choice in choices:
            if choice.get("text"):
                norm = {"text": choice["text"]}
                
                next_scene = choice.get("next_scene", target_scene)
                
                # Fix "end" references to actual continuation
                if next_scene == "end" or not next_scene:
                    next_scene = target_scene
                    has_continuation = True
                
                norm["next_scene"] = next_scene
                
                if "effect" in choice:
                    norm["effect"] = choice["effect"]
                
                normalized_choices.append(norm)
                
                if next_scene == target_scene:
                    has_continuation = True
        
        # Ensure at least one choice continues the story
        if not has_continuation and normalized_choices:
            normalized_choices[0]["next_scene"] = target_scene
        
        if not normalized_choices:
            normalized_choices = [{"text": "Continue...", "next_scene": target_scene}]
        
        return {
            "id": scene_id,
            "description": {
                "text": description.get("text", ""),
                "color": description.get("color", "success" if scene_type == "victory" else "combat")
            },
            "choices": normalized_choices,
            "metadata": {
                "scene_type": scene_type,
                "enemy_id": enemy_id,
                "target_scene": target_scene
            }
        }
    
    def _create_default_encounter(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Create a default encounter if generation fails."""
        enemy_id = context.get("enemy_id", "unknown")
        enemy_data = context.get("enemy_data", {})
        trigger_scene = context.get("trigger_scene_id", "end")
        continuation_scene = context.get("continuation_scene_id", trigger_scene)
        difficulty = context.get("difficulty", "medium")
        stats = DIFFICULTY_STATS.get(difficulty, DIFFICULTY_STATS["medium"])
        
        return {
            "id": f"combat_{enemy_id}",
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
            "continuation_scene": continuation_scene,
            "victory_effect": {"heal": 10}
        }
    
    def _create_victory_scene(self, context: Dict[str, Any], encounter: Dict[str, Any]) -> Dict[str, Any]:
        """Create a default victory scene."""
        enemy_id = context.get("enemy_id", "unknown")
        enemy_name = encounter["enemy"]["name"]
        continuation_scene = context.get("continuation_scene_id", context.get("trigger_scene_id", "end"))
        
        return {
            "id": f"victory_{enemy_id}",
            "description": {
                "text": f"Victory! You have defeated {enemy_name}! The path ahead is now clear.",
                "color": "success"
            },
            "choices": [
                {
                    "text": "Continue your journey",
                    "next_scene": continuation_scene,
                    "effect": {"heal": 20}
                }
            ],
            "metadata": {
                "scene_type": "victory",
                "enemy_id": enemy_id
            }
        }
    
    def _create_defeat_scene(self, context: Dict[str, Any], encounter: Dict[str, Any]) -> Dict[str, Any]:
        """Create a default defeat scene."""
        enemy_id = context.get("enemy_id", "unknown")
        enemy_name = encounter["enemy"]["name"]
        trigger_scene = context.get("trigger_scene_id", "end")
        
        return {
            "id": f"defeat_{enemy_id}",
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
                    "text": "Retreat and prepare",
                    "next_scene": trigger_scene
                }
            ],
            "metadata": {
                "scene_type": "defeat",
                "enemy_id": enemy_id
            }
        }
    
    async def design_combat(
        self,
        enemy_id: str,
        enemy_data: Dict[str, Any],
        trigger_scene_id: str,
        full_context: str,
        continuation_scene_id: str = None,
        difficulty: str = "medium",
        chapter: str = "",
        victory_rewards: List[str] = None,
        defeat_consequences: str = "",
        quest_context: Any = None
    ) -> AgentResult:
        """
        Design a combat encounter.
        
        Enhanced to accept:
        - trigger_scene_id: Actual scene where combat starts
        - continuation_scene_id: Where to go after victory
        - full_context: ALL relevant text about the enemy
        - quest_context: Quest context for narrative coherence
        
        Args:
            enemy_id: Unique enemy identifier
            enemy_data: Enemy entity data
            trigger_scene_id: Scene where combat is triggered
            full_context: All relevant text content
            continuation_scene_id: Scene to continue to after victory
            difficulty: Combat difficulty
            chapter: Current chapter name
            victory_rewards: Rewards for victory
            defeat_consequences: Description of defeat consequences
            quest_context: QuestContext object
            
        Returns:
            AgentResult with combat encounters and victory/defeat scenes
        """
        return await self.execute({
            "enemy_id": enemy_id,
            "enemy_data": enemy_data,
            "trigger_scene_id": trigger_scene_id,
            "continuation_scene_id": continuation_scene_id or trigger_scene_id,
            "full_context": full_context,
            "context": full_context,  # Backward compat
            "difficulty": difficulty,
            "chapter": chapter,
            "victory_rewards": victory_rewards or [],
            "defeat_consequences": defeat_consequences,
            "quest_context": quest_context
        })
    
    # Backward compatibility
    async def design_combat_simple(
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
        """Backward compatible method."""
        return await self.design_combat(
            enemy_id=enemy_id,
            enemy_data=enemy_data,
            trigger_scene_id=trigger_scene_id,
            full_context=text_context,
            difficulty=difficulty,
            chapter=chapter,
            victory_rewards=victory_rewards,
            defeat_consequences=defeat_consequences
        )
