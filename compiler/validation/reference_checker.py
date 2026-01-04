"""
Reference checker for validating scene references.
"""

import logging
from dataclasses import dataclass
from typing import Dict, List, Set, Any, Optional, Tuple

logger = logging.getLogger(__name__)


@dataclass
class ReferenceIssue:
    """A reference validation issue."""
    source_scene: str
    target_scene: str
    reference_type: str  # next_scene, success, failure, voting_option, etc.
    choice_index: int
    message: str


class ReferenceChecker:
    """
    Validates all scene references in the story.
    
    Checks:
    - All next_scene references exist
    - Combat success/failure scenes exist
    - Voting option scenes exist
    - Requires_vote scenes exist
    
    Example:
        checker = ReferenceChecker(scenes)
        issues = checker.check_all()
        
        for issue in issues:
            print(f"{issue.source_scene}: {issue.message}")
    """
    
    def __init__(self, scenes: Optional[Dict[str, Any]] = None):
        """
        Initialize the reference checker.
        
        Args:
            scenes: Optional scenes dictionary to check
        """
        self._scenes = scenes or {}
        self._valid_targets: Set[str] = set()
    
    def check_all(self, scenes: Optional[Dict[str, Any]] = None) -> List[ReferenceIssue]:
        """
        Check all references in the story.
        
        Args:
            scenes: Optional scenes to check
            
        Returns:
            List of reference issues found
        """
        if scenes:
            self._scenes = scenes
        
        # Build set of valid targets
        self._valid_targets = set(self._scenes.keys())
        self._valid_targets.add("end")  # 'end' is always valid
        
        issues = []
        
        for scene_id, scene in self._scenes.items():
            scene_issues = self._check_scene(scene_id, scene)
            issues.extend(scene_issues)
        
        logger.info(f"Reference check found {len(issues)} issues")
        return issues
    
    def _check_scene(self, scene_id: str, scene: Dict[str, Any]) -> List[ReferenceIssue]:
        """Check references in a single scene."""
        issues = []
        choices = scene.get("choices", [])
        
        for i, choice in enumerate(choices):
            choice_issues = self._check_choice(scene_id, choice, i)
            issues.extend(choice_issues)
        
        return issues
    
    def _check_choice(
        self,
        scene_id: str,
        choice: Dict[str, Any],
        choice_index: int
    ) -> List[ReferenceIssue]:
        """Check references in a single choice."""
        issues = []
        
        # Check next_scene
        if "next_scene" in choice:
            target = choice["next_scene"]
            if target and target not in self._valid_targets:
                issues.append(ReferenceIssue(
                    source_scene=scene_id,
                    target_scene=target,
                    reference_type="next_scene",
                    choice_index=choice_index,
                    message=f"next_scene '{target}' does not exist"
                ))
        
        # Check combat success/failure
        if "combat" in choice:
            success = choice.get("success")
            failure = choice.get("failure")
            
            if success and success not in self._valid_targets:
                issues.append(ReferenceIssue(
                    source_scene=scene_id,
                    target_scene=success,
                    reference_type="combat_success",
                    choice_index=choice_index,
                    message=f"combat success scene '{success}' does not exist"
                ))
            
            if failure and failure not in self._valid_targets:
                issues.append(ReferenceIssue(
                    source_scene=scene_id,
                    target_scene=failure,
                    reference_type="combat_failure",
                    choice_index=choice_index,
                    message=f"combat failure scene '{failure}' does not exist"
                ))
            
            # Check combat has both paths
            if not success:
                issues.append(ReferenceIssue(
                    source_scene=scene_id,
                    target_scene="",
                    reference_type="combat_success",
                    choice_index=choice_index,
                    message="combat choice missing 'success' scene"
                ))
            
            if not failure:
                issues.append(ReferenceIssue(
                    source_scene=scene_id,
                    target_scene="",
                    reference_type="combat_failure",
                    choice_index=choice_index,
                    message="combat choice missing 'failure' scene"
                ))
        
        # Check voting_system
        if "voting_system" in choice:
            vs = choice["voting_system"]
            options = vs.get("options", [])
            
            for j, option in enumerate(options):
                target = option.get("scene")
                if target and target not in self._valid_targets:
                    issues.append(ReferenceIssue(
                        source_scene=scene_id,
                        target_scene=target,
                        reference_type=f"voting_option_{j}",
                        choice_index=choice_index,
                        message=f"voting option {j} scene '{target}' does not exist"
                    ))
        
        # Check requires_vote
        if "requires_vote" in choice:
            rv = choice["requires_vote"]
            
            success = rv.get("success_scene")
            failure = rv.get("failure_scene")
            
            if success and success not in self._valid_targets:
                issues.append(ReferenceIssue(
                    source_scene=scene_id,
                    target_scene=success,
                    reference_type="requires_vote_success",
                    choice_index=choice_index,
                    message=f"requires_vote success_scene '{success}' does not exist"
                ))
            
            if failure and failure not in self._valid_targets:
                issues.append(ReferenceIssue(
                    source_scene=scene_id,
                    target_scene=failure,
                    reference_type="requires_vote_failure",
                    choice_index=choice_index,
                    message=f"requires_vote failure_scene '{failure}' does not exist"
                ))
        
        return issues
    
    def get_all_references(self, scenes: Optional[Dict[str, Any]] = None) -> Dict[str, List[Tuple[str, str]]]:
        """
        Get all references organized by source scene.
        
        Args:
            scenes: Optional scenes to analyze
            
        Returns:
            Dict mapping scene_id to list of (target, ref_type) tuples
        """
        if scenes:
            self._scenes = scenes
        
        refs = {}
        
        for scene_id, scene in self._scenes.items():
            scene_refs = []
            
            for choice in scene.get("choices", []):
                if "next_scene" in choice and choice["next_scene"]:
                    scene_refs.append((choice["next_scene"], "next_scene"))
                
                if "success" in choice and choice["success"]:
                    scene_refs.append((choice["success"], "combat_success"))
                
                if "failure" in choice and choice["failure"]:
                    scene_refs.append((choice["failure"], "combat_failure"))
                
                if "voting_system" in choice:
                    for opt in choice["voting_system"].get("options", []):
                        if opt.get("scene"):
                            scene_refs.append((opt["scene"], "voting_option"))
                
                if "requires_vote" in choice:
                    rv = choice["requires_vote"]
                    if rv.get("success_scene"):
                        scene_refs.append((rv["success_scene"], "requires_vote_success"))
                    if rv.get("failure_scene"):
                        scene_refs.append((rv["failure_scene"], "requires_vote_failure"))
            
            refs[scene_id] = scene_refs
        
        return refs
    
    def get_orphan_scenes(self, scenes: Optional[Dict[str, Any]] = None) -> List[str]:
        """
        Find scenes that are not referenced by any other scene.
        
        Args:
            scenes: Optional scenes to analyze
            
        Returns:
            List of orphan scene IDs (except 'start')
        """
        if scenes:
            self._scenes = scenes
        
        # Collect all referenced scenes
        referenced = set()
        
        for scene_id, scene in self._scenes.items():
            for choice in scene.get("choices", []):
                if "next_scene" in choice:
                    referenced.add(choice["next_scene"])
                if "success" in choice:
                    referenced.add(choice["success"])
                if "failure" in choice:
                    referenced.add(choice["failure"])
                
                if "voting_system" in choice:
                    for opt in choice["voting_system"].get("options", []):
                        if opt.get("scene"):
                            referenced.add(opt["scene"])
                
                if "requires_vote" in choice:
                    rv = choice["requires_vote"]
                    referenced.add(rv.get("success_scene", ""))
                    referenced.add(rv.get("failure_scene", ""))
        
        # Find orphans (excluding 'start' which doesn't need to be referenced)
        all_scenes = set(self._scenes.keys())
        orphans = all_scenes - referenced - {"start"}
        
        return list(orphans)

