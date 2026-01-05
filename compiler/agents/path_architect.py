"""
Multi-Path Narrative Architect Agent.

This agent creates branching narrative structures with multiple
story paths, alternative endings, and meaningful player choices.
"""

import asyncio
import logging
import re
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Set, Tuple
from enum import Enum

from compiler.agents.base import BaseAgent
from compiler.agents.context_manager import (
    ContextManager, ContextStrategy, ContextConfig
)

logger = logging.getLogger(__name__)


class PathType(Enum):
    """Types of narrative paths."""
    MAIN = "main"           # Main story path
    ALTERNATE = "alternate"  # Major alternate path
    BRANCH = "branch"       # Minor branching
    SECRET = "secret"       # Hidden path
    ENDING = "ending"       # Path leads to ending


class ChoiceImpact(Enum):
    """Impact level of choices."""
    COSMETIC = "cosmetic"       # Just flavor, no real change
    MINOR = "minor"             # Small consequences
    MODERATE = "moderate"       # Notable consequences
    MAJOR = "major"             # Story-changing
    CRITICAL = "critical"       # Affects ending


@dataclass
class NarrativePath:
    """Represents a path through the narrative."""
    path_id: str
    path_type: PathType
    name: str
    description: str
    
    # Path structure
    entry_scene: str
    exit_scenes: List[str] = field(default_factory=list)
    scenes_in_path: List[str] = field(default_factory=list)
    
    # Requirements
    required_flags: List[str] = field(default_factory=list)
    excluded_flags: List[str] = field(default_factory=list)
    required_items: List[str] = field(default_factory=list)
    
    # Metadata
    estimated_length: int = 0  # Number of scenes
    themes: List[str] = field(default_factory=list)
    characters_involved: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "path_id": self.path_id,
            "path_type": self.path_type.value,
            "name": self.name,
            "description": self.description,
            "entry_scene": self.entry_scene,
            "exit_scenes": self.exit_scenes,
            "scenes_in_path": self.scenes_in_path,
            "required_flags": self.required_flags,
            "excluded_flags": self.excluded_flags,
            "required_items": self.required_items,
            "estimated_length": self.estimated_length,
            "themes": self.themes,
            "characters_involved": self.characters_involved
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'NarrativePath':
        return cls(
            path_id=data.get("path_id", ""),
            path_type=PathType(data.get("path_type", "main")),
            name=data.get("name", ""),
            description=data.get("description", ""),
            entry_scene=data.get("entry_scene", ""),
            exit_scenes=data.get("exit_scenes", []),
            scenes_in_path=data.get("scenes_in_path", []),
            required_flags=data.get("required_flags", []),
            excluded_flags=data.get("excluded_flags", []),
            required_items=data.get("required_items", []),
            estimated_length=data.get("estimated_length", 0),
            themes=data.get("themes", []),
            characters_involved=data.get("characters_involved", [])
        )


@dataclass
class BranchPoint:
    """A point where the narrative branches."""
    scene_id: str
    description: str
    
    # Branches
    branches: List[Dict[str, Any]] = field(default_factory=list)
    # Each branch: {choice_text, target_scene, impact, requirements, consequences}
    
    # Impact tracking
    impact_level: ChoiceImpact = ChoiceImpact.MINOR
    affects_ending: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "scene_id": self.scene_id,
            "description": self.description,
            "branches": self.branches,
            "impact_level": self.impact_level.value,
            "affects_ending": self.affects_ending
        }


@dataclass
class StoryEnding:
    """Represents a possible story ending."""
    ending_id: str
    name: str
    description: str
    ending_type: str  # good, bad, neutral, secret
    
    # Requirements to reach
    required_flags: List[str] = field(default_factory=list)
    excluded_flags: List[str] = field(default_factory=list)
    required_paths: List[str] = field(default_factory=list)
    
    # Content
    final_scene_id: str = ""
    epilogue_text: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "ending_id": self.ending_id,
            "name": self.name,
            "description": self.description,
            "ending_type": self.ending_type,
            "required_flags": self.required_flags,
            "excluded_flags": self.excluded_flags,
            "required_paths": self.required_paths,
            "final_scene_id": self.final_scene_id,
            "epilogue_text": self.epilogue_text
        }


@dataclass
class NarrativeStructure:
    """Complete narrative structure with paths and branches."""
    paths: List[NarrativePath] = field(default_factory=list)
    branch_points: List[BranchPoint] = field(default_factory=list)
    endings: List[StoryEnding] = field(default_factory=list)
    
    # Graph data
    scene_graph: Dict[str, List[str]] = field(default_factory=dict)  # scene -> connected scenes
    path_intersections: Dict[str, List[str]] = field(default_factory=dict)  # scene -> paths it belongs to
    
    def get_path(self, path_id: str) -> Optional[NarrativePath]:
        for path in self.paths:
            if path.path_id == path_id:
                return path
        return None
    
    def get_branch_point(self, scene_id: str) -> Optional[BranchPoint]:
        for bp in self.branch_points:
            if bp.scene_id == scene_id:
                return bp
        return None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "paths": [p.to_dict() for p in self.paths],
            "branch_points": [b.to_dict() for b in self.branch_points],
            "endings": [e.to_dict() for e in self.endings],
            "scene_graph": self.scene_graph,
            "path_intersections": self.path_intersections
        }


class PathArchitectAgent(BaseAgent):
    """
    LLM agent that designs multi-path narrative structures.
    
    Creates:
    - Multiple story paths with different themes
    - Meaningful branching choices
    - Alternative endings
    - Path requirements and consequences
    
    Uses chunked processing for large narratives.
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._context_manager = ContextManager(
            ContextConfig(
                max_context_tokens=24000,
                max_chunk_tokens=8000,
                overlap_tokens=400
            ),
            self._client
        )
    
    @property
    def agent_name(self) -> str:
        return "path_architect"
    
    async def design_narrative_structure(
        self,
        source_text: str,
        chapter_outline: Dict[str, Any],
        entity_names: Dict[str, str],
        target_paths: int = 3,
        target_endings: int = 4
    ) -> NarrativeStructure:
        """
        Design a multi-path narrative structure.
        
        Args:
            source_text: Source material
            chapter_outline: Chapter structure from narrative architect
            entity_names: Map of entity IDs to names
            target_paths: Number of distinct paths to create
            target_endings: Number of endings to create
            
        Returns:
            Complete narrative structure
        """
        logger.info(f"Designing narrative with {target_paths} paths and {target_endings} endings")
        
        # Step 1: Identify key decision points from chapters
        decision_points = await self._identify_decision_points(
            source_text, chapter_outline, entity_names
        )
        
        # Step 2: Design distinct paths
        paths = await self._design_paths(
            decision_points, chapter_outline, entity_names, target_paths
        )
        
        # Step 3: Create branch points
        branch_points = await self._create_branch_points(
            paths, decision_points, entity_names
        )
        
        # Step 4: Design endings
        endings = await self._design_endings(
            paths, branch_points, entity_names, target_endings
        )
        
        # Build complete structure
        structure = NarrativeStructure(
            paths=paths,
            branch_points=branch_points,
            endings=endings
        )
        
        # Build graph data
        self._build_scene_graph(structure)
        
        logger.info(f"Created narrative structure: {len(paths)} paths, {len(branch_points)} branches, {len(endings)} endings")
        
        return structure
    
    async def _identify_decision_points(
        self,
        source_text: str,
        chapter_outline: Dict[str, Any],
        entity_names: Dict[str, str]
    ) -> List[Dict[str, Any]]:
        """Identify key moments where decisions could branch the story."""
        
        system_prompt = """You are a narrative designer identifying key decision points in a story.
Find moments where player choices could meaningfully affect the story direction.
Focus on:
- Moral dilemmas
- Character relationship decisions
- Path/destination choices
- Combat vs diplomacy options
- Secret discoveries"""
        
        chapters_summary = self._summarize_chapters(chapter_outline)
        
        user_prompt = f"""Analyze this story outline and identify 8-12 key decision points where the narrative could branch.

STORY CHAPTERS:
{chapters_summary}

KEY CHARACTERS:
{', '.join(entity_names.values())}

For each decision point, provide:
1. chapter: Which chapter it occurs in
2. description: What decision is being made
3. options: 2-4 possible choices
4. impact: How this affects the story (minor, moderate, major, critical)
5. themes: What themes this choice explores

Return JSON array of decision points:
[
  {{
    "chapter": "chapter_id",
    "description": "The hero must choose...",
    "options": ["Option A", "Option B", "Option C"],
    "impact": "major",
    "themes": ["loyalty", "sacrifice"]
  }}
]

Return ONLY the JSON array."""
        
        try:
            response = await self._generate(system_prompt, user_prompt)
            decisions = self._extract_json_from_response(response)
            
            if isinstance(decisions, list):
                return decisions
            return []
        except Exception as e:
            logger.error(f"Error identifying decision points: {e}")
            return []
    
    async def _design_paths(
        self,
        decision_points: List[Dict[str, Any]],
        chapter_outline: Dict[str, Any],
        entity_names: Dict[str, str],
        target_paths: int
    ) -> List[NarrativePath]:
        """Design distinct narrative paths."""
        
        system_prompt = """You are a narrative designer creating distinct story paths.
Each path should:
- Have a unique theme or focus
- Feel meaningfully different from other paths
- Be achievable through player choices
- Lead to different experiences and outcomes"""
        
        decisions_summary = "\n".join([
            f"- {d['description']} ({d['impact']} impact)"
            for d in decision_points[:10]
        ])
        
        user_prompt = f"""Design {target_paths} distinct narrative paths through this story.

DECISION POINTS:
{decisions_summary}

CHAPTERS: {list(chapter_outline.get('chapters', {}).keys())}

Create paths that feel genuinely different. Examples:
- Hero's Path: Embrace destiny, fight evil directly
- Shadow Path: Use deception and cunning
- Redemption Path: Seek to change hearts rather than destroy
- Lone Wolf Path: Reject allies, go solo

For each path, provide:
1. path_id: unique identifier (e.g., "hero_path")
2. name: Display name
3. description: What makes this path unique
4. themes: Key themes explored
5. key_choices: Which decisions define this path
6. estimated_length: Relative length (short/medium/long)

Return JSON array:
[
  {{
    "path_id": "hero_path",
    "name": "The Hero's Journey",
    "description": "Embrace your destiny as the chosen one...",
    "themes": ["destiny", "courage", "sacrifice"],
    "key_choices": ["Accept the call", "Face the dragon"],
    "estimated_length": "long"
  }}
]

Return ONLY the JSON array."""
        
        try:
            response = await self._generate(system_prompt, user_prompt)
            paths_data = self._extract_json_from_response(response)
            
            paths = []
            if isinstance(paths_data, list):
                for i, pd in enumerate(paths_data):
                    path_type = PathType.MAIN if i == 0 else PathType.ALTERNATE
                    if "secret" in pd.get("path_id", "").lower():
                        path_type = PathType.SECRET
                    
                    length_map = {"short": 5, "medium": 10, "long": 15}
                    est_length = length_map.get(pd.get("estimated_length", "medium"), 10)
                    
                    path = NarrativePath(
                        path_id=pd.get("path_id", f"path_{i}"),
                        path_type=path_type,
                        name=pd.get("name", f"Path {i+1}"),
                        description=pd.get("description", ""),
                        entry_scene="start",
                        themes=pd.get("themes", []),
                        estimated_length=est_length
                    )
                    paths.append(path)
            
            return paths
        except Exception as e:
            logger.error(f"Error designing paths: {e}")
            return []
    
    async def _create_branch_points(
        self,
        paths: List[NarrativePath],
        decision_points: List[Dict[str, Any]],
        entity_names: Dict[str, str]
    ) -> List[BranchPoint]:
        """Create branch points connecting paths."""
        
        branch_points = []
        
        for i, decision in enumerate(decision_points):
            impact = decision.get("impact", "minor")
            impact_enum = ChoiceImpact.MINOR
            if impact == "moderate":
                impact_enum = ChoiceImpact.MODERATE
            elif impact == "major":
                impact_enum = ChoiceImpact.MAJOR
            elif impact == "critical":
                impact_enum = ChoiceImpact.CRITICAL
            
            branches = []
            for j, option in enumerate(decision.get("options", [])):
                # Assign branches to paths
                target_path = paths[j % len(paths)] if paths else None
                
                branch = {
                    "choice_text": option,
                    "target_scene": f"branch_{i}_{j}",
                    "impact": impact,
                    "target_path": target_path.path_id if target_path else None,
                    "consequences": []
                }
                branches.append(branch)
            
            bp = BranchPoint(
                scene_id=f"decision_{i}",
                description=decision.get("description", ""),
                branches=branches,
                impact_level=impact_enum,
                affects_ending=impact_enum in [ChoiceImpact.MAJOR, ChoiceImpact.CRITICAL]
            )
            branch_points.append(bp)
        
        return branch_points
    
    async def _design_endings(
        self,
        paths: List[NarrativePath],
        branch_points: List[BranchPoint],
        entity_names: Dict[str, str],
        target_endings: int
    ) -> List[StoryEnding]:
        """Design multiple story endings."""
        
        system_prompt = """You are a narrative designer creating story endings.
Create endings that:
- Feel earned based on player choices
- Are meaningfully different from each other
- Range from triumphant to bittersweet to tragic
- Include at least one secret/hidden ending"""
        
        paths_summary = "\n".join([
            f"- {p.name}: {p.description}"
            for p in paths
        ])
        
        user_prompt = f"""Design {target_endings} distinct story endings.

AVAILABLE PATHS:
{paths_summary}

Create endings including:
- At least 1 "good" triumphant ending
- At least 1 "bad" tragic ending
- At least 1 "neutral" bittersweet ending
- At least 1 "secret" hidden ending

For each ending:
1. ending_id: unique identifier
2. name: Display name
3. description: What happens in this ending
4. ending_type: good/bad/neutral/secret
5. requirements: What choices/paths lead here
6. epilogue: Brief epilogue text

Return JSON array:
[
  {{
    "ending_id": "true_hero",
    "name": "The True Hero",
    "description": "Having chosen the path of sacrifice...",
    "ending_type": "good",
    "requirements": ["Completed hero_path", "Saved all companions"],
    "epilogue": "And so the hero's legend lived on..."
  }}
]

Return ONLY the JSON array."""
        
        try:
            response = await self._generate(system_prompt, user_prompt)
            endings_data = self._extract_json_from_response(response)
            
            endings = []
            if isinstance(endings_data, list):
                for ed in endings_data:
                    ending = StoryEnding(
                        ending_id=ed.get("ending_id", f"ending_{len(endings)}"),
                        name=ed.get("name", "Ending"),
                        description=ed.get("description", ""),
                        ending_type=ed.get("ending_type", "neutral"),
                        epilogue_text=ed.get("epilogue", "")
                    )
                    
                    # Parse requirements into flags
                    for req in ed.get("requirements", []):
                        if isinstance(req, str):
                            flag = self._requirement_to_flag(req)
                            ending.required_flags.append(flag)
                    
                    endings.append(ending)
            
            return endings
        except Exception as e:
            logger.error(f"Error designing endings: {e}")
            return []
    
    def _build_scene_graph(self, structure: NarrativeStructure) -> None:
        """Build scene connectivity graph."""
        graph: Dict[str, List[str]] = {}
        intersections: Dict[str, List[str]] = {}
        
        # Add connections from branch points
        for bp in structure.branch_points:
            graph[bp.scene_id] = []
            for branch in bp.branches:
                target = branch.get("target_scene")
                if target:
                    graph[bp.scene_id].append(target)
        
        # Track path memberships
        for path in structure.paths:
            for scene_id in path.scenes_in_path:
                if scene_id not in intersections:
                    intersections[scene_id] = []
                intersections[scene_id].append(path.path_id)
        
        structure.scene_graph = graph
        structure.path_intersections = intersections
    
    def _summarize_chapters(self, chapter_outline: Dict[str, Any]) -> str:
        """Create a summary of chapters for prompts."""
        chapters = chapter_outline.get("chapters", {})
        summaries = []
        
        for ch_id, ch_data in chapters.items():
            title = ch_data.get("title", ch_id)
            summary = ch_data.get("summary", "")[:200]
            summaries.append(f"- {title}: {summary}")
        
        return "\n".join(summaries[:10])
    
    def _requirement_to_flag(self, requirement: str) -> str:
        """Convert a requirement description to a flag name."""
        # Simple conversion: lowercase, replace spaces with underscores
        flag = requirement.lower()
        flag = re.sub(r'[^a-z0-9\s]', '', flag)
        flag = re.sub(r'\s+', '_', flag.strip())
        return flag[:30]  # Cap length
    
    def _extract_json_from_response(self, response: str) -> Any:
        """Extract JSON from LLM response."""
        import json
        
        # Try direct parse
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            pass
        
        # Try to find JSON array
        match = re.search(r'\[[\s\S]*\]', response)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
        
        # Try to find JSON object
        match = re.search(r'\{[\s\S]*\}', response)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
        
        logger.warning("Could not extract JSON from response")
        return []


def integrate_paths_into_story(
    story_data: Dict[str, Any],
    narrative_structure: NarrativeStructure
) -> Dict[str, Any]:
    """
    Integrate multi-path structure into story data.
    
    Adds:
    - Path tracking metadata
    - Branch point choices
    - Ending conditions
    """
    # Add narrative metadata to config
    if 'config' not in story_data:
        story_data['config'] = {}
    
    story_data['config']['narrative_structure'] = {
        'paths': [p.to_dict() for p in narrative_structure.paths],
        'endings': [e.to_dict() for e in narrative_structure.endings],
        'has_multiple_paths': len(narrative_structure.paths) > 1,
        'has_multiple_endings': len(narrative_structure.endings) > 1
    }
    
    # Add branch point data to relevant scenes
    scenes = story_data.get('scenes', {})
    for bp in narrative_structure.branch_points:
        if bp.scene_id in scenes:
            scenes[bp.scene_id]['is_branch_point'] = True
            scenes[bp.scene_id]['branch_data'] = bp.to_dict()
    
    return story_data

