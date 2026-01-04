"""
Scene graph builder for analyzing story structure.

Builds a directed graph representation of scenes and their connections.
"""

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Set, Any, Optional

logger = logging.getLogger(__name__)


@dataclass
class SceneNode:
    """Represents a node in the scene graph."""
    scene_id: str
    outgoing: Set[str] = field(default_factory=set)
    incoming: Set[str] = field(default_factory=set)
    choice_count: int = 0
    is_combat: bool = False
    is_voting: bool = False
    is_terminal: bool = False
    depth_from_start: int = -1
    reachable_from_start: bool = False
    can_reach_end: bool = False
    
    def add_outgoing(self, target: str) -> None:
        """Add an outgoing edge."""
        self.outgoing.add(target)
    
    def add_incoming(self, source: str) -> None:
        """Add an incoming edge."""
        self.incoming.add(source)


class SceneGraphBuilder:
    """
    Builds and analyzes a directed graph of scenes.
    
    Used for:
    - Detecting dead ends
    - Finding unreachable scenes
    - Validating scene references
    - Computing paths
    
    Example:
        builder = SceneGraphBuilder()
        graph = builder.build(scenes_dict)
        
        unreachable = builder.find_unreachable_scenes()
        dead_ends = builder.find_dead_ends()
    """
    
    def __init__(self):
        """Initialize the graph builder."""
        self._nodes: Dict[str, SceneNode] = {}
        self._is_built = False
    
    @property
    def nodes(self) -> Dict[str, SceneNode]:
        """Get all nodes."""
        return self._nodes.copy()
    
    def build(self, scenes: Dict[str, Any]) -> Dict[str, SceneNode]:
        """
        Build the scene graph from scene data.
        
        Args:
            scenes: Dictionary of scene_id -> scene_data
            
        Returns:
            Dictionary of scene_id -> SceneNode
        """
        self._nodes = {}
        
        # Create nodes for all scenes
        for scene_id, scene_data in scenes.items():
            node = self._create_node(scene_id, scene_data)
            self._nodes[scene_id] = node
        
        # Add 'end' as a special terminal node
        self._nodes["end"] = SceneNode(
            scene_id="end",
            is_terminal=True,
            reachable_from_start=False,
            can_reach_end=True
        )
        
        # Build edges by analyzing choices
        for scene_id, scene_data in scenes.items():
            self._build_edges(scene_id, scene_data)
        
        # Compute reachability and termination
        self._compute_reachability()
        self._compute_termination()
        
        self._is_built = True
        logger.info(f"Built scene graph with {len(self._nodes)} nodes")
        
        return self._nodes
    
    def _create_node(self, scene_id: str, scene_data: Dict[str, Any]) -> SceneNode:
        """Create a node from scene data."""
        choices = scene_data.get("choices", [])
        
        is_combat = any("combat" in c for c in choices)
        is_voting = any("voting_system" in c or "requires_vote" in c for c in choices)
        
        return SceneNode(
            scene_id=scene_id,
            choice_count=len(choices),
            is_combat=is_combat,
            is_voting=is_voting,
            is_terminal=len(choices) == 0
        )
    
    def _build_edges(self, scene_id: str, scene_data: Dict[str, Any]) -> None:
        """Build edges from a scene's choices."""
        node = self._nodes.get(scene_id)
        if not node:
            return
        
        choices = scene_data.get("choices", [])
        
        for choice in choices:
            refs = self._get_choice_refs(choice)
            for ref in refs:
                node.add_outgoing(ref)
                if ref in self._nodes:
                    self._nodes[ref].add_incoming(scene_id)
    
    def _get_choice_refs(self, choice: Dict[str, Any]) -> List[str]:
        """Extract all scene references from a choice."""
        refs = []
        
        if "next_scene" in choice:
            refs.append(choice["next_scene"])
        
        if "success" in choice:
            refs.append(choice["success"])
        
        if "failure" in choice:
            refs.append(choice["failure"])
        
        if "voting_system" in choice:
            options = choice["voting_system"].get("options", [])
            for opt in options:
                if "scene" in opt:
                    refs.append(opt["scene"])
        
        if "requires_vote" in choice:
            rv = choice["requires_vote"]
            if "success_scene" in rv:
                refs.append(rv["success_scene"])
            if "failure_scene" in rv:
                refs.append(rv["failure_scene"])
        
        return refs
    
    def _compute_reachability(self) -> None:
        """Compute which nodes are reachable from 'start'."""
        if "start" not in self._nodes:
            logger.warning("No 'start' node found")
            return
        
        # BFS from start
        visited = set()
        queue = ["start"]
        depth = {"start": 0}
        
        while queue:
            current = queue.pop(0)
            if current in visited:
                continue
            
            visited.add(current)
            
            if current in self._nodes:
                node = self._nodes[current]
                node.reachable_from_start = True
                node.depth_from_start = depth.get(current, -1)
                
                for target in node.outgoing:
                    if target not in visited:
                        queue.append(target)
                        if target not in depth:
                            depth[target] = depth[current] + 1
    
    def _compute_termination(self) -> None:
        """Compute which nodes can reach 'end'."""
        # Build reverse graph and BFS from 'end'
        visited = set()
        queue = ["end"]
        
        while queue:
            current = queue.pop(0)
            if current in visited:
                continue
            
            visited.add(current)
            
            if current in self._nodes:
                self._nodes[current].can_reach_end = True
                
                for source in self._nodes[current].incoming:
                    if source not in visited:
                        queue.append(source)
    
    def find_unreachable_scenes(self) -> List[str]:
        """Find scenes not reachable from 'start'."""
        return [
            scene_id for scene_id, node in self._nodes.items()
            if not node.reachable_from_start and scene_id not in ["end"]
        ]
    
    def find_dead_ends(self) -> List[str]:
        """Find scenes with no path to 'end'."""
        return [
            scene_id for scene_id, node in self._nodes.items()
            if node.reachable_from_start and not node.can_reach_end and scene_id != "end"
        ]
    
    def find_dangling_refs(self) -> List[tuple[str, str]]:
        """Find references to non-existent scenes."""
        dangling = []
        for scene_id, node in self._nodes.items():
            for target in node.outgoing:
                if target not in self._nodes:
                    dangling.append((scene_id, target))
        return dangling
    
    def find_scenes_without_choices(self) -> List[str]:
        """Find scenes with no choices (implicit dead ends)."""
        return [
            scene_id for scene_id, node in self._nodes.items()
            if node.choice_count == 0 and scene_id != "end"
        ]
    
    def get_path_to_end(self, scene_id: str) -> Optional[List[str]]:
        """Find a path from a scene to 'end'."""
        if scene_id not in self._nodes:
            return None
        
        if scene_id == "end":
            return ["end"]
        
        # BFS to find shortest path
        visited = set()
        queue = [(scene_id, [scene_id])]
        
        while queue:
            current, path = queue.pop(0)
            if current in visited:
                continue
            
            visited.add(current)
            
            if current == "end":
                return path
            
            if current in self._nodes:
                for target in self._nodes[current].outgoing:
                    if target not in visited:
                        queue.append((target, path + [target]))
        
        return None
    
    def get_stats(self) -> Dict[str, Any]:
        """Get statistics about the graph."""
        total = len(self._nodes) - 1  # Exclude 'end'
        reachable = sum(1 for n in self._nodes.values() if n.reachable_from_start) - 1
        reaches_end = sum(1 for n in self._nodes.values() if n.can_reach_end) - 1
        combat_scenes = sum(1 for n in self._nodes.values() if n.is_combat)
        voting_scenes = sum(1 for n in self._nodes.values() if n.is_voting)
        
        return {
            "total_scenes": total,
            "reachable_scenes": reachable,
            "scenes_reaching_end": reaches_end,
            "combat_scenes": combat_scenes,
            "voting_scenes": voting_scenes,
            "unreachable_count": total - reachable,
            "dead_end_count": len(self.find_dead_ends())
        }

