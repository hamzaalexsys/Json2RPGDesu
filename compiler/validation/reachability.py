"""
Reachability checker for scene graph analysis.
"""

import logging
from collections import deque
from typing import Dict, List, Set, Any, Optional

logger = logging.getLogger(__name__)


class ReachabilityChecker:
    """
    Checks reachability of scenes from the start node.
    
    Features:
    - BFS-based reachability analysis
    - Depth calculation from start
    - Path finding to any scene
    - Unreachable scene detection
    
    Example:
        checker = ReachabilityChecker(scenes)
        
        if not checker.is_reachable("secret_room"):
            print("secret_room is not reachable from start")
        
        path = checker.find_path("start", "boss_fight")
    """
    
    def __init__(self, scenes: Optional[Dict[str, Any]] = None):
        """
        Initialize the reachability checker.
        
        Args:
            scenes: Optional scenes dictionary to analyze
        """
        self._scenes = scenes or {}
        self._reachable: Set[str] = set()
        self._depth: Dict[str, int] = {}
        self._analyzed = False
    
    def analyze(self, scenes: Optional[Dict[str, Any]] = None) -> None:
        """
        Perform reachability analysis.
        
        Args:
            scenes: Optional scenes to analyze (uses stored if not provided)
        """
        if scenes:
            self._scenes = scenes
        
        self._reachable = set()
        self._depth = {}
        
        if "start" not in self._scenes:
            logger.warning("No 'start' scene found")
            self._analyzed = True
            return
        
        # BFS from start
        queue = deque([("start", 0)])
        
        while queue:
            scene_id, depth = queue.popleft()
            
            if scene_id in self._reachable:
                continue
            
            self._reachable.add(scene_id)
            self._depth[scene_id] = depth
            
            # Handle 'end' specially
            if scene_id == "end":
                continue
            
            # Get outgoing references
            if scene_id in self._scenes:
                scene = self._scenes[scene_id]
                refs = self._get_all_refs(scene)
                
                for ref in refs:
                    if ref not in self._reachable:
                        queue.append((ref, depth + 1))
        
        self._analyzed = True
        logger.debug(f"Reachability analysis: {len(self._reachable)} reachable scenes")
    
    def _get_all_refs(self, scene: Dict[str, Any]) -> List[str]:
        """Get all scene references from a scene."""
        refs = []
        
        for choice in scene.get("choices", []):
            if "next_scene" in choice:
                refs.append(choice["next_scene"])
            if "success" in choice:
                refs.append(choice["success"])
            if "failure" in choice:
                refs.append(choice["failure"])
            
            if "voting_system" in choice:
                for opt in choice["voting_system"].get("options", []):
                    if "scene" in opt:
                        refs.append(opt["scene"])
            
            if "requires_vote" in choice:
                rv = choice["requires_vote"]
                refs.extend([
                    rv.get("success_scene", ""),
                    rv.get("failure_scene", "")
                ])
        
        return [r for r in refs if r]
    
    def is_reachable(self, scene_id: str) -> bool:
        """
        Check if a scene is reachable from start.
        
        Args:
            scene_id: Scene to check
            
        Returns:
            True if reachable
        """
        if not self._analyzed:
            self.analyze()
        return scene_id in self._reachable
    
    def get_depth(self, scene_id: str) -> int:
        """
        Get the minimum depth (distance) from start.
        
        Args:
            scene_id: Scene to check
            
        Returns:
            Depth from start, or -1 if unreachable
        """
        if not self._analyzed:
            self.analyze()
        return self._depth.get(scene_id, -1)
    
    def get_unreachable(self) -> List[str]:
        """
        Get all unreachable scenes.
        
        Returns:
            List of unreachable scene IDs
        """
        if not self._analyzed:
            self.analyze()
        
        all_scenes = set(self._scenes.keys())
        return list(all_scenes - self._reachable)
    
    def get_reachable(self) -> Set[str]:
        """
        Get all reachable scenes.
        
        Returns:
            Set of reachable scene IDs
        """
        if not self._analyzed:
            self.analyze()
        return self._reachable.copy()
    
    def find_path(self, from_scene: str, to_scene: str) -> Optional[List[str]]:
        """
        Find a path between two scenes.
        
        Args:
            from_scene: Starting scene
            to_scene: Target scene
            
        Returns:
            List of scene IDs representing the path, or None if no path exists
        """
        if from_scene not in self._scenes and from_scene != "end":
            return None
        
        if from_scene == to_scene:
            return [from_scene]
        
        # BFS to find path
        visited = set()
        queue = deque([(from_scene, [from_scene])])
        
        while queue:
            current, path = queue.popleft()
            
            if current in visited:
                continue
            
            visited.add(current)
            
            if current == to_scene:
                return path
            
            if current == "end":
                continue
            
            if current in self._scenes:
                refs = self._get_all_refs(self._scenes[current])
                for ref in refs:
                    if ref not in visited:
                        queue.append((ref, path + [ref]))
        
        return None
    
    def get_all_paths_to(self, target: str, max_paths: int = 10) -> List[List[str]]:
        """
        Find all paths from start to a target scene.
        
        Args:
            target: Target scene
            max_paths: Maximum number of paths to return
            
        Returns:
            List of paths (each path is a list of scene IDs)
        """
        if "start" not in self._scenes:
            return []
        
        paths = []
        stack = [("start", ["start"])]
        
        while stack and len(paths) < max_paths:
            current, path = stack.pop()
            
            if current == target:
                paths.append(path)
                continue
            
            if current == "end" or current not in self._scenes:
                continue
            
            # Avoid cycles
            if len(path) > 50:
                continue
            
            refs = self._get_all_refs(self._scenes[current])
            for ref in refs:
                if ref not in path:  # Avoid cycles
                    stack.append((ref, path + [ref]))
        
        return paths

