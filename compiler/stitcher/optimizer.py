"""
Story optimizer for improving generated content.

Provides optimization and cleanup operations.
"""

import logging
from typing import Dict, List, Any, Set, Optional
from collections import deque

logger = logging.getLogger(__name__)


class StoryOptimizer:
    """
    Optimizes story structure and content.
    
    Features:
    - Remove unreachable scenes
    - Consolidate similar scenes
    - Balance difficulty
    - Ensure consistent navigation
    
    Example:
        optimizer = StoryOptimizer()
        optimized = optimizer.optimize(story_data)
    """
    
    def __init__(self):
        """Initialize the optimizer."""
        pass
    
    def optimize(
        self,
        story: Dict[str, Any],
        remove_unreachable: bool = True,
        balance_combat: bool = True,
        ensure_return_paths: bool = True
    ) -> Dict[str, Any]:
        """
        Apply optimizations to a story.
        
        Args:
            story: Story data
            remove_unreachable: Whether to remove unreachable scenes
            balance_combat: Whether to balance combat difficulty
            ensure_return_paths: Whether to ensure all paths have returns
            
        Returns:
            Optimized story data
        """
        result = story.copy()
        
        if remove_unreachable:
            result = self._remove_unreachable(result)
        
        if balance_combat:
            result = self._balance_combat(result)
        
        if ensure_return_paths:
            result = self._ensure_return_paths(result)
        
        return result
    
    def _remove_unreachable(self, story: Dict[str, Any]) -> Dict[str, Any]:
        """Remove scenes that are not reachable from start."""
        config = story.get("config", {})
        scenes = {k: v for k, v in story.items() if k != "config"}
        
        if "start" not in scenes:
            return story
        
        # BFS to find reachable scenes
        reachable = set()
        queue = deque(["start"])
        
        while queue:
            current = queue.popleft()
            if current in reachable:
                continue
            
            reachable.add(current)
            
            if current in scenes:
                refs = self._get_all_refs(scenes[current])
                for ref in refs:
                    if ref not in reachable:
                        queue.append(ref)
        
        # Always keep "end" and "game_over" if they exist (they are terminal scenes)
        if "end" in scenes:
            reachable.add("end")
        if "game_over" in scenes:
            reachable.add("game_over")
        
        # Keep only reachable scenes
        filtered = {k: v for k, v in scenes.items() if k in reachable}
        
        removed_count = len(scenes) - len(filtered)
        if removed_count > 0:
            logger.info(f"Removed {removed_count} unreachable scenes")
        
        return {"config": config, **filtered}
    
    def _balance_combat(self, story: Dict[str, Any]) -> Dict[str, Any]:
        """Balance combat encounter difficulty."""
        result = story.copy()
        
        for scene_id, scene in result.items():
            if scene_id == "config":
                continue
            
            if not isinstance(scene, dict):
                continue
            
            for choice in scene.get("choices", []):
                if "combat" in choice:
                    combat = choice["combat"]
                    
                    # Clamp stats to reasonable ranges
                    combat["health"] = max(10, min(200, combat.get("health", 50)))
                    combat["attack"] = max(1, min(50, combat.get("attack", 10)))
                    combat["defense"] = max(0, min(30, combat.get("defense", 5)))
        
        return result
    
    def _ensure_return_paths(self, story: Dict[str, Any]) -> Dict[str, Any]:
        """Ensure all dialogue/sub-scenes have return paths."""
        result = story.copy()
        
        # Find scenes that might be sub-scenes (dialogue, etc.)
        for scene_id, scene in result.items():
            if scene_id == "config":
                continue
            
            if not isinstance(scene, dict):
                continue
            
            choices = scene.get("choices", [])
            
            # Check if this is a dialogue scene (indicated by metadata or naming)
            is_dialogue = (
                scene_id.startswith("dialogue_") or
                scene.get("metadata", {}).get("dialogue_type")
            )
            
            if is_dialogue and choices:
                # Check if there's an exit option
                has_exit = any(
                    "end conversation" in c.get("text", "").lower() or
                    "goodbye" in c.get("text", "").lower() or
                    "leave" in c.get("text", "").lower()
                    for c in choices
                )
                
                if not has_exit:
                    # Find the parent scene (location)
                    parent = scene.get("metadata", {}).get("location_scene")
                    if not parent:
                        # Try to infer from scene ID
                        parts = scene_id.split("_")
                        if len(parts) > 2:
                            parent = "_".join(parts[:-1]) + "_main"
                    
                    if parent and parent in result:
                        choices.append({
                            "text": "End conversation",
                            "next_scene": parent
                        })
        
        return result
    
    def _get_all_refs(self, scene: Dict[str, Any]) -> List[str]:
        """Get all scene references from a scene."""
        refs = []
        
        for choice in scene.get("choices", []):
            if "next_scene" in choice and choice["next_scene"]:
                refs.append(choice["next_scene"])
            if "success" in choice and choice["success"]:
                refs.append(choice["success"])
            if "failure" in choice and choice["failure"]:
                refs.append(choice["failure"])
            
            if "voting_system" in choice:
                for opt in choice["voting_system"].get("options", []):
                    if opt.get("scene"):
                        refs.append(opt["scene"])
            
            if "requires_vote" in choice:
                rv = choice["requires_vote"]
                if rv.get("success_scene"):
                    refs.append(rv["success_scene"])
                if rv.get("failure_scene"):
                    refs.append(rv["failure_scene"])
        
        return refs
    
    def analyze_difficulty(self, story: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze combat difficulty distribution.
        
        Returns:
            Analysis statistics
        """
        combats = []
        
        for scene_id, scene in story.items():
            if scene_id == "config" or not isinstance(scene, dict):
                continue
            
            for choice in scene.get("choices", []):
                if "combat" in choice:
                    combat = choice["combat"]
                    combats.append({
                        "scene": scene_id,
                        "name": combat.get("name", "Unknown"),
                        "health": combat.get("health", 0),
                        "attack": combat.get("attack", 0),
                        "defense": combat.get("defense", 0),
                        "difficulty_score": (
                            combat.get("health", 0) * 0.5 +
                            combat.get("attack", 0) * 2 +
                            combat.get("defense", 0) * 1.5
                        )
                    })
        
        if not combats:
            return {"combat_count": 0}
        
        scores = [c["difficulty_score"] for c in combats]
        
        return {
            "combat_count": len(combats),
            "avg_difficulty": sum(scores) / len(scores),
            "min_difficulty": min(scores),
            "max_difficulty": max(scores),
            "combats": combats
        }
    
    def get_story_stats(self, story: Dict[str, Any]) -> Dict[str, Any]:
        """
        Get comprehensive story statistics.
        
        Returns:
            Statistics dictionary
        """
        scenes = {k: v for k, v in story.items() if k != "config" and isinstance(v, dict)}
        
        total_choices = sum(len(s.get("choices", [])) for s in scenes.values())
        combat_scenes = sum(1 for s in scenes.values() if any("combat" in c for c in s.get("choices", [])))
        voting_scenes = sum(1 for s in scenes.values() if any("voting_system" in c or "requires_vote" in c for c in s.get("choices", [])))
        
        # Calculate average choices per scene
        avg_choices = total_choices / len(scenes) if scenes else 0
        
        # Count scene types by naming convention
        dialogue_scenes = sum(1 for k in scenes if k.startswith("dialogue_"))
        combat_result_scenes = sum(1 for k in scenes if k.startswith("victory_") or k.startswith("defeat_"))
        
        return {
            "total_scenes": len(scenes),
            "total_choices": total_choices,
            "avg_choices_per_scene": round(avg_choices, 2),
            "combat_scenes": combat_scenes,
            "voting_scenes": voting_scenes,
            "dialogue_scenes": dialogue_scenes,
            "combat_result_scenes": combat_result_scenes,
            "has_start": "start" in scenes,
            "config_colors": len(story.get("config", {}).get("colors", {}))
        }

