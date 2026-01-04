"""
Fixer Agent - Phase 6

Repairs broken references and generates missing content.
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


class FixerAgent(BaseAgent):
    """
    Agent for fixing validation issues.
    
    Handles:
    - Dangling references
    - Unreachable scenes
    - Dead ends
    - Missing combat paths
    - Orphan voting options
    
    Example:
        agent = FixerAgent()
        result = await agent.execute({
            "issue": {
                "type": "dangling_ref",
                "scene_id": "forest_path",
                "message": "References non-existent scene 'hidden_cave'"
            },
            "affected_scene": {...},
            "context": [...],
            "existing_scenes": [...]
        })
    """
    
    @property
    def agent_name(self) -> str:
        return "fixer"
    
    def _build_user_prompt(self, context: Dict[str, Any]) -> str:
        """Build the fix prompt."""
        issue = context.get("issue", {})
        affected_scene = context.get("affected_scene", {})
        surrounding_context = context.get("context", [])
        existing_scenes = context.get("existing_scenes", [])
        ontology = context.get("ontology", {})
        
        prompt = f"""ISSUE TO FIX:
Type: {issue.get('type', 'unknown')}
Scene: {issue.get('scene_id', 'unknown')}
Message: {issue.get('message', '')}
Details: {issue.get('details', {})}

AFFECTED SCENE:
{affected_scene}

SURROUNDING SCENES FOR CONTEXT:
{surrounding_context[:5]}

EXISTING VALID SCENES:
{existing_scenes[:30]}

AVAILABLE ENTITIES (for generating content):
Characters: {ontology.get('character', [])[:10]}
Locations: {ontology.get('location', [])[:10]}
Items: {ontology.get('item', [])[:10]}

FIX STRATEGIES:
1. bridge_scene - Generate a new scene to connect broken reference
2. redirect - Change the reference to point to an existing scene
3. add_choice - Add a choice to make an unreachable scene reachable
4. generate_ending - Create an ending sequence for dead ends

TASK: Fix this issue while maintaining narrative consistency.
- The fix must not create new problems
- All references must point to valid scenes or 'end'
- Generated content should fit the story context

Output valid JSON with fix details."""
        
        return prompt
    
    async def _process_response(
        self,
        response: LLMResponse,
        context: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Process and validate fix output."""
        data = extract_json(response.content)
        
        if not data:
            raise ValueError("Failed to extract JSON from response")
        
        issue = context.get("issue", {})
        existing_scenes = set(context.get("existing_scenes", []))
        existing_scenes.add("end")
        
        fix_type = data.get("fix_type", "redirect")
        
        # Validate the fix based on type
        if fix_type == "bridge_scene":
            data = self._validate_bridge_fix(data, existing_scenes)
        elif fix_type == "redirect":
            data = self._validate_redirect_fix(data, existing_scenes)
        elif fix_type == "add_choice":
            data = self._validate_add_choice_fix(data, existing_scenes)
        elif fix_type == "generate_ending":
            data = self._validate_ending_fix(data)
        
        data["issue_type"] = issue.get("type")
        data["original_scene"] = issue.get("scene_id")
        
        logger.info(f"Generated {fix_type} fix for {issue.get('scene_id')}")
        return data
    
    def _validate_bridge_fix(self, data: Dict[str, Any], existing_scenes: set) -> Dict[str, Any]:
        """Validate bridge scene fix."""
        scenes_to_add = data.get("scenes_to_add", [])
        validated_scenes = []
        
        for scene in scenes_to_add:
            if not scene.get("id"):
                continue
            
            # Ensure description exists
            description = scene.get("description", {})
            if isinstance(description, str):
                description = {"text": description, "color": "dialogue"}
            
            if not description.get("text"):
                description = {"text": "You continue onward...", "color": "dialogue"}
            
            # Ensure choices exist and are valid
            choices = scene.get("choices", [])
            valid_choices = []
            
            for choice in choices:
                if not choice.get("text"):
                    continue
                
                norm_choice = {"text": choice["text"]}
                target = choice.get("next_scene", "end")
                
                # Redirect invalid targets
                if target not in existing_scenes and target not in [s.get("id") for s in scenes_to_add]:
                    target = "end"
                
                norm_choice["next_scene"] = target
                
                if "effect" in choice:
                    norm_choice["effect"] = choice["effect"]
                
                valid_choices.append(norm_choice)
            
            if not valid_choices:
                valid_choices = [{"text": "Continue...", "next_scene": "end"}]
            
            validated_scenes.append({
                "id": scene["id"],
                "title": scene.get("title"),
                "description": description,
                "choices": valid_choices
            })
        
        data["scenes_to_add"] = validated_scenes
        return data
    
    def _validate_redirect_fix(self, data: Dict[str, Any], existing_scenes: set) -> Dict[str, Any]:
        """Validate redirect fix."""
        redirects = data.get("redirects", [])
        valid_redirects = []
        
        for redirect in redirects:
            new_target = redirect.get("new_target", "end")
            
            # Ensure target exists
            if new_target not in existing_scenes:
                new_target = "end"
            
            valid_redirects.append({
                "from_scene": redirect.get("from_scene"),
                "from_choice_index": redirect.get("from_choice_index", 0),
                "old_target": redirect.get("old_target"),
                "new_target": new_target
            })
        
        data["redirects"] = valid_redirects
        return data
    
    def _validate_add_choice_fix(self, data: Dict[str, Any], existing_scenes: set) -> Dict[str, Any]:
        """Validate add choice fix."""
        modifications = data.get("scenes_to_modify", [])
        valid_mods = []
        
        for mod in modifications:
            scene_id = mod.get("scene_id")
            if not scene_id:
                continue
            
            add_choice = mod.get("modifications", {}).get("add_choice", {})
            if not add_choice.get("text"):
                continue
            
            target = add_choice.get("next_scene", "end")
            if target not in existing_scenes:
                target = "end"
            
            valid_mods.append({
                "scene_id": scene_id,
                "modifications": {
                    "add_choice": {
                        "text": add_choice["text"],
                        "next_scene": target,
                        "effect": add_choice.get("effect")
                    }
                }
            })
        
        data["scenes_to_modify"] = valid_mods
        return data
    
    def _validate_ending_fix(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate ending generation fix."""
        scenes_to_add = data.get("scenes_to_add", [])
        
        # Ensure at least one ending scene with path to 'end'
        has_end_path = False
        
        for scene in scenes_to_add:
            for choice in scene.get("choices", []):
                if choice.get("next_scene") == "end":
                    has_end_path = True
                    break
        
        if not has_end_path and scenes_to_add:
            # Add end choice to last scene
            last_scene = scenes_to_add[-1]
            if "choices" not in last_scene:
                last_scene["choices"] = []
            last_scene["choices"].append({
                "text": "End this chapter",
                "next_scene": "end"
            })
        
        return data
    
    async def fix_issue(
        self,
        issue: Dict[str, Any],
        affected_scene: Dict[str, Any],
        surrounding_scenes: List[Dict[str, Any]],
        existing_scenes: List[str],
        ontology: Dict[str, List[Any]] = None
    ) -> AgentResult:
        """
        Fix a validation issue.
        
        Args:
            issue: The validation issue to fix
            affected_scene: The scene with the problem
            surrounding_scenes: Nearby scenes for context
            existing_scenes: List of valid scene IDs
            ontology: Entity data for generating content
            
        Returns:
            AgentResult with fix instructions
        """
        return await self.execute({
            "issue": issue,
            "affected_scene": affected_scene,
            "context": surrounding_scenes,
            "existing_scenes": existing_scenes,
            "ontology": ontology or {}
        })
    
    async def fix_all_issues(
        self,
        issues: List[Dict[str, Any]],
        scenes: Dict[str, Any],
        ontology: Dict[str, List[Any]] = None
    ) -> List[AgentResult]:
        """
        Fix multiple issues.
        
        Args:
            issues: List of validation issues
            scenes: All scenes keyed by ID
            ontology: Entity data
            
        Returns:
            List of AgentResults with fixes
        """
        results = []
        existing_scenes = list(scenes.keys())
        
        for issue in issues:
            scene_id = issue.get("scene_id")
            affected_scene = scenes.get(scene_id, {})
            
            # Get surrounding scenes for context
            surrounding = []
            if affected_scene:
                refs = []
                for choice in affected_scene.get("choices", []):
                    if choice.get("next_scene"):
                        refs.append(choice["next_scene"])
                
                for ref in refs[:3]:
                    if ref in scenes:
                        surrounding.append(scenes[ref])
            
            result = await self.fix_issue(
                issue=issue,
                affected_scene=affected_scene,
                surrounding_scenes=surrounding,
                existing_scenes=existing_scenes,
                ontology=ontology
            )
            
            results.append(result)
            
            # Add any new scenes to existing list for subsequent fixes
            if result.success and result.data:
                for new_scene in result.data.get("scenes_to_add", []):
                    if new_scene.get("id"):
                        existing_scenes.append(new_scene["id"])
        
        return results

