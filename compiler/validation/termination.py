"""
Termination checker for ensuring all paths can reach 'end'.
"""

import logging
from collections import deque
from typing import Dict, List, Set, Any, Optional

logger = logging.getLogger(__name__)


class TerminationChecker:
    """
    Checks that all scenes can eventually reach the 'end' state.
    
    Features:
    - Reverse reachability from 'end'
    - Dead-end detection
    - Infinite loop detection
    - Path existence verification
    
    Example:
        checker = TerminationChecker(scenes)
        
        dead_ends = checker.find_dead_ends()
        for scene_id in dead_ends:
            print(f"{scene_id} has no path to end")
    """
    
    def __init__(self, scenes: Optional[Dict[str, Any]] = None):
        """
        Initialize the termination checker.
        
        Args:
            scenes: Optional scenes dictionary to analyze
        """
        self._scenes = scenes or {}
        self._can_reach_end: Set[str] = set()
        self._reverse_edges: Dict[str, Set[str]] = {}
        self._analyzed = False
    
    def analyze(self, scenes: Optional[Dict[str, Any]] = None) -> None:
        """
        Perform termination analysis.
        
        Args:
            scenes: Optional scenes to analyze
        """
        if scenes:
            self._scenes = scenes
        
        self._can_reach_end = set(["end"])
        self._reverse_edges = {"end": set()}
        
        # Build reverse graph
        for scene_id, scene in self._scenes.items():
            if scene_id not in self._reverse_edges:
                self._reverse_edges[scene_id] = set()
            
            refs = self._get_all_refs(scene)
            for ref in refs:
                if ref not in self._reverse_edges:
                    self._reverse_edges[ref] = set()
                self._reverse_edges[ref].add(scene_id)
        
        # BFS backward from 'end'
        queue = deque(["end"])
        
        while queue:
            current = queue.popleft()
            
            for source in self._reverse_edges.get(current, set()):
                if source not in self._can_reach_end:
                    self._can_reach_end.add(source)
                    queue.append(source)
        
        self._analyzed = True
        logger.debug(f"Termination analysis: {len(self._can_reach_end)} scenes can reach end")
    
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
    
    def can_reach_end(self, scene_id: str) -> bool:
        """
        Check if a scene can reach 'end'.
        
        Args:
            scene_id: Scene to check
            
        Returns:
            True if scene has a path to end
        """
        if not self._analyzed:
            self.analyze()
        return scene_id in self._can_reach_end
    
    def find_dead_ends(self) -> List[str]:
        """
        Find all scenes that cannot reach 'end'.
        
        Returns:
            List of scene IDs that are dead ends
        """
        if not self._analyzed:
            self.analyze()
        
        all_scenes = set(self._scenes.keys())
        return list(all_scenes - self._can_reach_end)
    
    def get_terminating_scenes(self) -> Set[str]:
        """
        Get all scenes that can reach 'end'.
        
        Returns:
            Set of scene IDs that can terminate
        """
        if not self._analyzed:
            self.analyze()
        return self._can_reach_end.copy()
    
    def find_path_to_end(self, scene_id: str) -> Optional[List[str]]:
        """
        Find a path from a scene to 'end'.
        
        Args:
            scene_id: Starting scene
            
        Returns:
            Path to end, or None if no path exists
        """
        if scene_id not in self._scenes and scene_id != "end":
            return None
        
        if scene_id == "end":
            return ["end"]
        
        if not self.can_reach_end(scene_id):
            return None
        
        # BFS to find path
        visited = set()
        queue = deque([(scene_id, [scene_id])])
        
        while queue:
            current, path = queue.popleft()
            
            if current in visited:
                continue
            
            visited.add(current)
            
            if current == "end":
                return path
            
            if current in self._scenes:
                refs = self._get_all_refs(self._scenes[current])
                for ref in refs:
                    if ref not in visited and self.can_reach_end(ref):
                        queue.append((ref, path + [ref]))
        
        return None
    
    def detect_cycles(self) -> List[List[str]]:
        """
        Detect cycles in the scene graph.
        
        Returns:
            List of cycles (each cycle is a list of scene IDs)
        """
        cycles = []
        visited = set()
        rec_stack = set()
        
        def dfs(scene_id: str, path: List[str]) -> None:
            if scene_id in rec_stack:
                # Found a cycle
                cycle_start = path.index(scene_id)
                cycles.append(path[cycle_start:] + [scene_id])
                return
            
            if scene_id in visited or scene_id not in self._scenes:
                return
            
            visited.add(scene_id)
            rec_stack.add(scene_id)
            
            refs = self._get_all_refs(self._scenes[scene_id])
            for ref in refs:
                dfs(ref, path + [scene_id])
            
            rec_stack.remove(scene_id)
        
        for scene_id in self._scenes:
            if scene_id not in visited:
                dfs(scene_id, [])
        
        return cycles
    
    def has_valid_termination(self, reachable_scenes: Set[str]) -> bool:
        """
        Check if all reachable scenes can terminate.
        
        Args:
            reachable_scenes: Set of reachable scene IDs
            
        Returns:
            True if all reachable scenes can reach end
        """
        if not self._analyzed:
            self.analyze()
        
        for scene_id in reachable_scenes:
            if scene_id not in self._can_reach_end and scene_id != "end":
                return False
        
        return True

