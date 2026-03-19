"""
Cross-reference validation for story structures.

Provides comprehensive validation including:
- Dangling reference detection
- Reachability analysis
- Dead-end detection
- Combat path validation
"""

from dataclasses import dataclass, field
from typing import List, Dict, Set, Any, Optional
from enum import Enum
from collections import deque
from copy import deepcopy
import logging

from .game_schema import Story, Scene, Choice

logger = logging.getLogger(__name__)


class IssueSeverity(Enum):
    """Severity level for validation issues."""
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class IssueType(Enum):
    """Types of validation issues."""
    DANGLING_REF = "dangling_ref"
    UNREACHABLE = "unreachable"
    DEAD_END = "dead_end"
    NO_PATH_TO_END = "no_path_to_end"
    MISSING_COMBAT_PATH = "missing_combat_path"
    ORPHAN_VOTING_OPTION = "orphan_voting_option"
    EMPTY_CHOICE = "empty_choice"
    INVALID_EFFECT = "invalid_effect"
    CIRCULAR_ONLY = "circular_only"


@dataclass
class ValidationIssue:
    """A single validation issue."""
    issue_type: IssueType
    severity: IssueSeverity
    scene_id: str
    message: str
    details: Dict[str, Any] = field(default_factory=dict)
    
    def __str__(self) -> str:
        return f"[{self.severity.value.upper()}] {self.scene_id}: {self.message}"


@dataclass
class ValidationResult:
    """Result of story validation."""
    is_valid: bool
    issues: List[ValidationIssue] = field(default_factory=list)
    stats: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def error_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == IssueSeverity.ERROR)
    
    @property
    def warning_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == IssueSeverity.WARNING)
    
    def get_errors(self) -> List[ValidationIssue]:
        return [i for i in self.issues if i.severity == IssueSeverity.ERROR]
    
    def get_warnings(self) -> List[ValidationIssue]:
        return [i for i in self.issues if i.severity == IssueSeverity.WARNING]
    
    def __str__(self) -> str:
        status = "VALID" if self.is_valid else "INVALID"
        return f"ValidationResult: {status} ({self.error_count} errors, {self.warning_count} warnings)"


class StoryValidator:
    """
    Comprehensive story validator.
    
    Checks for:
    1. All scene references exist
    2. All scenes reachable from 'start'
    3. All paths can reach 'end'
    4. Combat choices have both success and failure paths
    5. Voting options point to valid scenes
    
    Example:
        validator = StoryValidator()
        result = validator.validate(story)
        
        if not result.is_valid:
            for issue in result.get_errors():
                print(issue)
    """
    
    def __init__(self):
        """Initialize the validator."""
        self._scene_ids: Set[str] = set()
        self._issues: List[ValidationIssue] = []
        self._reachable: Set[str] = set()
        self._reaches_end: Set[str] = set()
    
    def validate(self, story: Story) -> ValidationResult:
        """
        Perform full validation on a story.
        
        Args:
            story: Story to validate
            
        Returns:
            ValidationResult with all issues found
        """
        self._reset()
        self._scene_ids = set(story.scenes.keys())
        self._scene_ids.add('end')
        
        # Run all validations
        self._check_dangling_refs(story)
        self._check_reachability(story)
        self._check_paths_to_end(story)
        self._check_combat_paths(story)
        self._check_voting_options(story)
        self._check_empty_choices(story)
        
        # Calculate stats
        stats = {
            "total_scenes": len(story.scenes),
            "reachable_scenes": len(self._reachable),
            "scenes_reaching_end": len(self._reaches_end),
            "combat_scenes": sum(1 for s in story.scenes.values() if s.has_combat()),
            "voting_scenes": sum(1 for s in story.scenes.values() if s.has_voting()),
            "total_choices": sum(len(s.choices) for s in story.scenes.values())
        }
        
        is_valid = all(i.severity != IssueSeverity.ERROR for i in self._issues)
        
        return ValidationResult(
            is_valid=is_valid,
            issues=self._issues.copy(),
            stats=stats
        )
    
    def validate_dict(self, story_data: Dict[str, Any]) -> ValidationResult:
        """
        Validate raw story dictionary data.
        
        Args:
            story_data: Raw story.json data
            
        Returns:
            ValidationResult
        """
        try:
            story = Story.from_story_json(self._normalize_terminal_scenes(story_data))
            return self.validate(story)
        except Exception as e:
            return ValidationResult(
                is_valid=False,
                issues=[ValidationIssue(
                    issue_type=IssueType.DANGLING_REF,
                    severity=IssueSeverity.ERROR,
                    scene_id="<root>",
                    message=f"Failed to parse story: {str(e)}"
                )]
            )

    @staticmethod
    def _normalize_terminal_scenes(story_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Allow canonical terminal scenes like `end` to validate without forcing menu choices.
        """
        normalized = deepcopy(story_data)
        terminal_scene_ids = {"end", "game_over"}

        for scene_id, scene in normalized.items():
            if scene_id == "config" or not isinstance(scene, dict):
                continue

            is_terminal = scene_id in terminal_scene_ids or bool(scene.get("is_terminal"))
            if is_terminal and not scene.get("choices"):
                scene["choices"] = [{"text": "Continue", "next_scene": "end"}]

        return normalized
    
    def _reset(self) -> None:
        """Reset validator state."""
        self._scene_ids = set()
        self._issues = []
        self._reachable = set()
        self._reaches_end = set()
    
    def _add_issue(
        self,
        issue_type: IssueType,
        severity: IssueSeverity,
        scene_id: str,
        message: str,
        **details
    ) -> None:
        """Add a validation issue."""
        self._issues.append(ValidationIssue(
            issue_type=issue_type,
            severity=severity,
            scene_id=scene_id,
            message=message,
            details=details
        ))
    
    def _check_dangling_refs(self, story: Story) -> None:
        """Check for references to non-existent scenes."""
        for scene_id, scene in story.scenes.items():
            refs = scene.get_all_scene_refs()
            for ref in refs:
                if ref not in self._scene_ids:
                    self._add_issue(
                        IssueType.DANGLING_REF,
                        IssueSeverity.ERROR,
                        scene_id,
                        f"References non-existent scene '{ref}'",
                        target_scene=ref
                    )
    
    def _check_reachability(self, story: Story) -> None:
        """Check that all scenes are reachable from 'start'."""
        if 'start' not in story.scenes:
            self._add_issue(
                IssueType.UNREACHABLE,
                IssueSeverity.ERROR,
                "start",
                "Story missing 'start' scene"
            )
            return
        
        # BFS from start
        visited = set()
        queue = deque(['start'])
        
        while queue:
            current = queue.popleft()
            if current in visited or current == 'end':
                continue
            
            visited.add(current)
            
            if current in story.scenes:
                scene = story.scenes[current]
                for ref in scene.get_all_scene_refs():
                    if ref not in visited:
                        queue.append(ref)
        
        self._reachable = visited
        
        # Find unreachable scenes
        unreachable = set(story.scenes.keys()) - visited
        for scene_id in unreachable:
            self._add_issue(
                IssueType.UNREACHABLE,
                IssueSeverity.WARNING,
                scene_id,
                "Scene is not reachable from 'start'"
            )
    
    def _check_paths_to_end(self, story: Story) -> None:
        """Check that all scenes can eventually reach 'end'."""
        # Build reverse graph
        reverse_edges: Dict[str, Set[str]] = {scene_id: set() for scene_id in story.scenes}
        reverse_edges['end'] = set()
        
        for scene_id, scene in story.scenes.items():
            for ref in scene.get_all_scene_refs():
                if ref in reverse_edges:
                    reverse_edges[ref].add(scene_id)
        
        # BFS backwards from 'end'
        reaches_end = {'end'}
        queue = deque(['end'])
        
        while queue:
            current = queue.popleft()
            for source in reverse_edges.get(current, []):
                if source not in reaches_end:
                    reaches_end.add(source)
                    queue.append(source)
        
        self._reaches_end = reaches_end
        
        # Find scenes that can't reach end
        for scene_id in story.scenes:
            if scene_id not in reaches_end and scene_id in self._reachable:
                self._add_issue(
                    IssueType.NO_PATH_TO_END,
                    IssueSeverity.ERROR,
                    scene_id,
                    "Scene has no path to 'end'"
                )
    
    def _check_combat_paths(self, story: Story) -> None:
        """Check that combat choices have both success and failure paths."""
        for scene_id, scene in story.scenes.items():
            for i, choice in enumerate(scene.choices):
                if choice.combat is not None:
                    if not choice.success:
                        self._add_issue(
                            IssueType.MISSING_COMBAT_PATH,
                            IssueSeverity.ERROR,
                            scene_id,
                            f"Combat choice {i+1} missing 'success' scene"
                        )
                    if not choice.failure:
                        self._add_issue(
                            IssueType.MISSING_COMBAT_PATH,
                            IssueSeverity.ERROR,
                            scene_id,
                            f"Combat choice {i+1} missing 'failure' scene"
                        )
    
    def _check_voting_options(self, story: Story) -> None:
        """Check that voting options point to valid scenes."""
        for scene_id, scene in story.scenes.items():
            for i, choice in enumerate(scene.choices):
                if choice.voting_system:
                    for j, option in enumerate(choice.voting_system.options):
                        if option.scene not in self._scene_ids:
                            self._add_issue(
                                IssueType.ORPHAN_VOTING_OPTION,
                                IssueSeverity.ERROR,
                                scene_id,
                                f"Voting option {j+1} in choice {i+1} points to non-existent scene '{option.scene}'"
                            )
                
                if choice.requires_vote:
                    if choice.requires_vote.success_scene not in self._scene_ids:
                        self._add_issue(
                            IssueType.ORPHAN_VOTING_OPTION,
                            IssueSeverity.ERROR,
                            scene_id,
                            f"Requires_vote success_scene '{choice.requires_vote.success_scene}' doesn't exist"
                        )
                    if choice.requires_vote.failure_scene not in self._scene_ids:
                        self._add_issue(
                            IssueType.ORPHAN_VOTING_OPTION,
                            IssueSeverity.ERROR,
                            scene_id,
                            f"Requires_vote failure_scene '{choice.requires_vote.failure_scene}' doesn't exist"
                        )
    
    def _check_empty_choices(self, story: Story) -> None:
        """Check for scenes with no choices (dead ends)."""
        for scene_id, scene in story.scenes.items():
            if len(scene.choices) == 0:
                self._add_issue(
                    IssueType.DEAD_END,
                    IssueSeverity.ERROR,
                    scene_id,
                    "Scene has no choices (dead end)"
                )


def validate_story_json(story_data: Dict[str, Any]) -> ValidationResult:
    """
    Convenience function to validate story JSON.
    
    Args:
        story_data: Raw story.json data
        
    Returns:
        ValidationResult
    """
    validator = StoryValidator()
    return validator.validate_dict(story_data)

