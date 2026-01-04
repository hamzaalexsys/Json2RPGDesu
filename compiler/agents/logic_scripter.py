"""
Logic Scripter Agent - Phase 4d

Creates voting systems, conditional branches, and special game logic.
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


class LogicScripterAgent(BaseAgent):
    """
    Agent for creating game logic elements.
    
    Creates:
    - Voting systems for group decisions
    - Requires_vote for agreement-based choices
    - Effect applications
    - Conditional scene branches
    
    Example:
        agent = LogicScripterAgent()
        result = await agent.execute({
            "scene_context": {...},
            "available_choices": [...],
            "key_decision": True,
            "entities_involved": [...]
        })
    """
    
    @property
    def agent_name(self) -> str:
        return "logic_scripter"
    
    def _build_user_prompt(self, context: Dict[str, Any]) -> str:
        """Build the logic scripting prompt."""
        scene_context = context.get("scene_context", {})
        available_choices = context.get("available_choices", [])
        player_count = context.get("player_count", 4)
        chapter = context.get("chapter", "")
        key_decision = context.get("key_decision", False)
        entities_involved = context.get("entities_involved", [])
        existing_scenes = context.get("existing_scenes", [])
        
        prompt = f"""SCENE CONTEXT:
Scene ID: {scene_context.get('id', 'unknown')}
Description: {scene_context.get('description', 'No description')}

AVAILABLE CHOICE POINTS: {available_choices}
PLAYER COUNT: {player_count}
CHAPTER: {chapter}
IS KEY DECISION: {key_decision}
ENTITIES INVOLVED: {', '.join(entities_involved) if entities_involved else 'None'}
EXISTING SCENES FOR REFERENCE: {existing_scenes[:20]}

LOGIC TYPES AVAILABLE:
1. voting_system - Group chooses between options (majority wins)
2. requires_vote - Group must agree (min_players needed)
3. effects - Apply buffs/damage/healing
4. conditional - Branch based on context

TASK: Design appropriate game logic for this scene.
- For key decisions, use voting to involve all players
- All voting/requires_vote targets MUST be in existing scenes or will be created
- Effects should be balanced (no more than +10 to stats)
- Every logic block must have valid targets (no dead ends)

Output valid JSON with 'logic_blocks', 'conditional_scenes', and 'effect_applications' keys."""
        
        return prompt
    
    async def _process_response(
        self,
        response: LLMResponse,
        context: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Process and validate logic output."""
        data = extract_json(response.content)
        
        if not data:
            raise ValueError("Failed to extract JSON from response")
        
        scene_id = context.get("scene_context", {}).get("id", "unknown")
        existing_scenes = set(context.get("existing_scenes", []))
        existing_scenes.add("end")
        
        # Normalize logic blocks
        logic_blocks = data.get("logic_blocks", [])
        normalized_blocks = []
        scenes_to_create = []
        
        for block in logic_blocks:
            normalized, new_scenes = self._normalize_logic_block(block, scene_id, existing_scenes)
            if normalized:
                normalized_blocks.append(normalized)
                scenes_to_create.extend(new_scenes)
        
        # Normalize conditional scenes
        conditional_scenes = data.get("conditional_scenes", [])
        normalized_conditionals = []
        
        for scene in conditional_scenes:
            norm = self._normalize_scene(scene)
            if norm:
                normalized_conditionals.append(norm)
        
        # Normalize effect applications
        effects = data.get("effect_applications", [])
        normalized_effects = []
        
        for effect in effects:
            norm = self._normalize_effect(effect)
            if norm:
                normalized_effects.append(norm)
        
        result = {
            "logic_blocks": normalized_blocks,
            "conditional_scenes": normalized_conditionals,
            "effect_applications": normalized_effects,
            "scenes_to_create": scenes_to_create,
            "scene_id": scene_id
        }
        
        logger.info(f"Created {len(normalized_blocks)} logic blocks for {scene_id}")
        return result
    
    def _normalize_logic_block(
        self,
        block: Dict[str, Any],
        scene_id: str,
        existing_scenes: set
    ) -> tuple[Optional[Dict[str, Any]], List[Dict[str, Any]]]:
        """Normalize a logic block and identify scenes to create."""
        block_type = block.get("type", "").lower()
        scenes_to_create = []
        
        if block_type not in ["voting", "requires_vote", "conditional", "effect"]:
            return None, []
        
        normalized = {
            "type": block_type,
            "scene_id": block.get("scene_id", scene_id),
            "description": block.get("description", "")
        }
        
        choice_data = block.get("choice_data", {})
        
        if block_type == "voting":
            voting = choice_data.get("voting_system", {})
            options = voting.get("options", [])
            
            # Validate and create missing scenes
            valid_options = []
            for opt in options:
                target_scene = opt.get("scene", "end")
                if target_scene not in existing_scenes and target_scene != "end":
                    # Mark for creation
                    scenes_to_create.append({
                        "id": target_scene,
                        "reason": f"voting option from {scene_id}"
                    })
                
                valid_options.append({
                    "text": opt.get("text", "Option"),
                    "scene": target_scene,
                    "effect": opt.get("effect")
                })
            
            if len(valid_options) >= 2:
                normalized["choice_data"] = {
                    "text": choice_data.get("text", "The group must decide..."),
                    "voting_system": {
                        "type": voting.get("type", "majority"),
                        "options": valid_options,
                        "tie_breaker": voting.get("tie_breaker", "random")
                    }
                }
            else:
                return None, []
        
        elif block_type == "requires_vote":
            req_vote = choice_data.get("requires_vote", {})
            success = req_vote.get("success_scene", "end")
            failure = req_vote.get("failure_scene", "end")
            
            # Mark missing scenes for creation
            for scene in [success, failure]:
                if scene not in existing_scenes and scene != "end":
                    scenes_to_create.append({
                        "id": scene,
                        "reason": f"requires_vote from {scene_id}"
                    })
            
            normalized["choice_data"] = {
                "text": choice_data.get("text", "Everyone must agree to proceed."),
                "requires_vote": {
                    "min_players": min(req_vote.get("min_players", 2), 4),
                    "timeout": req_vote.get("timeout"),
                    "success_scene": success,
                    "failure_scene": failure
                }
            }
        
        elif block_type == "effect":
            effect = choice_data.get("effect", {})
            # Clamp effect values
            normalized["choice_data"] = {
                "text": choice_data.get("text", "Continue..."),
                "next_scene": choice_data.get("next_scene", "end"),
                "effect": self._clamp_effect(effect)
            }
        
        else:  # conditional
            normalized["choice_data"] = choice_data
        
        normalized["connected_scenes"] = block.get("connected_scenes", [])
        
        return normalized, scenes_to_create
    
    def _normalize_scene(self, scene: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Normalize a conditional scene."""
        if not scene.get("id"):
            return None
        
        description = scene.get("description", {})
        if isinstance(description, str):
            description = {"text": description, "color": "dialogue"}
        
        if not description.get("text"):
            return None
        
        choices = scene.get("choices", [{"text": "Continue...", "next_scene": "end"}])
        
        return {
            "id": scene["id"],
            "description": description,
            "choices": choices
        }
    
    def _normalize_effect(self, effect_app: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Normalize an effect application."""
        if not effect_app.get("scene_id"):
            return None
        
        return {
            "scene_id": effect_app["scene_id"],
            "choice_index": effect_app.get("choice_index", 0),
            "effect": self._clamp_effect(effect_app.get("effect", {})),
            "reason": effect_app.get("reason", "")
        }
    
    def _clamp_effect(self, effect: Dict[str, Any]) -> Dict[str, Any]:
        """Clamp effect values to reasonable ranges."""
        clamped = {}
        
        if "heal" in effect:
            clamped["heal"] = max(0, min(100, effect["heal"]))
        if "damage" in effect:
            clamped["damage"] = max(0, min(50, effect["damage"]))
        if "buff_attack" in effect:
            clamped["buff_attack"] = max(-10, min(10, effect["buff_attack"]))
        if "buff_defense" in effect:
            clamped["buff_defense"] = max(-10, min(10, effect["buff_defense"]))
        if "poison" in effect and isinstance(effect["poison"], dict):
            clamped["poison"] = {
                "duration": max(1, min(5, effect["poison"].get("duration", 2))),
                "damage": max(1, min(10, effect["poison"].get("damage", 3)))
            }
        if "burn" in effect and isinstance(effect["burn"], dict):
            clamped["burn"] = {
                "duration": max(1, min(5, effect["burn"].get("duration", 2))),
                "damage": max(1, min(10, effect["burn"].get("damage", 3)))
            }
        
        return clamped
    
    async def create_logic(
        self,
        scene_context: Dict[str, Any],
        available_choices: List[str],
        existing_scenes: List[str],
        key_decision: bool = False,
        player_count: int = 4,
        chapter: str = "",
        entities_involved: List[str] = None
    ) -> AgentResult:
        """
        Create logic elements for a scene.
        
        Main entry point for logic scripting.
        """
        return await self.execute({
            "scene_context": scene_context,
            "available_choices": available_choices,
            "existing_scenes": existing_scenes,
            "key_decision": key_decision,
            "player_count": player_count,
            "chapter": chapter,
            "entities_involved": entities_involved or []
        })

