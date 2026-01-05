"""
Choice and Scene Condition Validation.

Validates that choices reference valid entities, NPCs, items,
and that target scenes are reachable under current game conditions.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Set
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ValidationSeverity(Enum):
    """Severity levels for validation issues."""
    ERROR = "error"      # Must be fixed
    WARNING = "warning"  # Should be fixed
    INFO = "info"        # Informational


@dataclass
class ValidationIssue:
    """A single validation issue."""
    message: str
    severity: ValidationSeverity
    scene_id: str
    choice_id: Optional[str] = None
    entity_id: Optional[str] = None
    suggestion: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'message': self.message,
            'severity': self.severity.value,
            'scene_id': self.scene_id,
            'choice_id': self.choice_id,
            'entity_id': self.entity_id,
            'suggestion': self.suggestion
        }


class ConditionValidator:
    """
    Validates choice conditions and scene prerequisites.
    
    Checks:
    - Choices reference existing NPCs
    - Choices reference existing items
    - Target scenes exist and are reachable
    - Scene prerequisites are satisfiable
    
    Example:
        validator = ConditionValidator(ontology, scenes, quest_spine)
        issues = validator.validate_all()
        
        for issue in issues:
            if issue.severity == ValidationSeverity.ERROR:
                print(f"ERROR: {issue.message}")
    """
    
    def __init__(
        self,
        ontology: Dict[str, Any],
        scenes: Dict[str, Any],
        quest_spine: Optional[Any] = None
    ):
        """
        Initialize the validator.
        
        Args:
            ontology: Entity ontology with characters, items, locations
            scenes: Generated scenes dictionary
            quest_spine: Optional quest spine for narrative validation
        """
        self._ontology = ontology
        self._scenes = scenes
        self._quest_spine = quest_spine
        
        # Build entity lookup caches
        self._entity_ids: Set[str] = set()
        self._character_ids: Set[str] = set()
        self._item_ids: Set[str] = set()
        self._location_ids: Set[str] = set()
        self._enemy_ids: Set[str] = set()
        
        self._build_entity_caches()
    
    def _build_entity_caches(self) -> None:
        """Build lookup caches for fast entity validation."""
        for entity in self._ontology.get('entities', []):
            entity_id = entity.get('id', '')
            entity_type = entity.get('type', '')
            
            self._entity_ids.add(entity_id)
            
            if entity_type == 'character':
                self._character_ids.add(entity_id)
            elif entity_type == 'item':
                self._item_ids.add(entity_id)
            elif entity_type == 'location':
                self._location_ids.add(entity_id)
            elif entity_type == 'enemy':
                self._enemy_ids.add(entity_id)
    
    def validate_all(self) -> List[ValidationIssue]:
        """
        Run all validation checks.
        
        Returns:
            List of all validation issues found
        """
        issues = []
        
        for scene_id, scene_data in self._scenes.items():
            issues.extend(self.validate_scene(scene_id, scene_data))
        
        return issues
    
    def validate_scene(self, scene_id: str, scene_data: Dict[str, Any]) -> List[ValidationIssue]:
        """
        Validate a single scene and its choices.
        
        Args:
            scene_id: ID of the scene
            scene_data: Scene data dictionary
            
        Returns:
            List of validation issues for this scene
        """
        issues = []
        
        # Validate scene-level NPC references
        scene_npcs = scene_data.get('npcs', [])
        for npc_ref in scene_npcs:
            npc_id = npc_ref if isinstance(npc_ref, str) else npc_ref.get('id', '')
            if npc_id and npc_id not in self._character_ids:
                issues.append(ValidationIssue(
                    message=f"Scene references non-existent NPC: {npc_id}",
                    severity=ValidationSeverity.ERROR,
                    scene_id=scene_id,
                    entity_id=npc_id,
                    suggestion=f"Add NPC '{npc_id}' to ontology or remove reference"
                ))
        
        # Validate scene-level enemy references
        scene_enemies = scene_data.get('enemies', [])
        for enemy_ref in scene_enemies:
            enemy_id = enemy_ref if isinstance(enemy_ref, str) else enemy_ref.get('id', '')
            if enemy_id and enemy_id not in self._enemy_ids and enemy_id not in self._entity_ids:
                issues.append(ValidationIssue(
                    message=f"Scene references non-existent enemy: {enemy_id}",
                    severity=ValidationSeverity.WARNING,
                    scene_id=scene_id,
                    entity_id=enemy_id,
                    suggestion=f"Add enemy '{enemy_id}' to ontology or remove reference"
                ))
        
        # Validate choices
        choices = scene_data.get('choices', [])
        for i, choice in enumerate(choices):
            choice_id = choice.get('id', f"choice_{i}")
            issues.extend(self.validate_choice(choice, scene_id, choice_id))
        
        return issues
    
    def validate_choice(
        self, 
        choice: Dict[str, Any], 
        scene_id: str,
        choice_id: str
    ) -> List[ValidationIssue]:
        """
        Validate a single choice.
        
        Args:
            choice: Choice data dictionary
            scene_id: ID of the containing scene
            choice_id: ID of the choice
            
        Returns:
            List of validation issues for this choice
        """
        issues = []
        
        # Check target scene exists
        target_scene = choice.get('next_scene') or choice.get('target')
        if target_scene and target_scene not in self._scenes:
            # Allow special scene types
            special_scenes = {'victory', 'defeat', 'game_over', 'ending', 'start'}
            if target_scene not in special_scenes:
                issues.append(ValidationIssue(
                    message=f"Choice leads to non-existent scene: {target_scene}",
                    severity=ValidationSeverity.ERROR,
                    scene_id=scene_id,
                    choice_id=choice_id,
                    suggestion=f"Create scene '{target_scene}' or update choice target"
                ))
        
        # Check NPC references in choice
        npc_id = choice.get('npc_id') or choice.get('talk_to')
        if npc_id and npc_id not in self._character_ids:
            issues.append(ValidationIssue(
                message=f"Choice references non-existent NPC: {npc_id}",
                severity=ValidationSeverity.ERROR,
                scene_id=scene_id,
                choice_id=choice_id,
                entity_id=npc_id,
                suggestion=f"Add NPC '{npc_id}' to ontology or remove from choice"
            ))
        
        # Check item requirements
        required_item = choice.get('requires_item') or choice.get('item_required')
        if required_item and required_item not in self._item_ids:
            issues.append(ValidationIssue(
                message=f"Choice requires non-existent item: {required_item}",
                severity=ValidationSeverity.ERROR,
                scene_id=scene_id,
                choice_id=choice_id,
                entity_id=required_item,
                suggestion=f"Add item '{required_item}' to ontology or remove requirement"
            ))
        
        # Check for unreachable conditional choices
        conditions = choice.get('conditions', {})
        if conditions:
            issues.extend(self._validate_conditions(conditions, scene_id, choice_id))
        
        # Check combat trigger references
        combat_trigger = choice.get('combat') or choice.get('triggers_combat')
        if combat_trigger:
            enemy_id = combat_trigger if isinstance(combat_trigger, str) else combat_trigger.get('enemy_id')
            if enemy_id and enemy_id not in self._enemy_ids and enemy_id not in self._entity_ids:
                issues.append(ValidationIssue(
                    message=f"Combat choice references non-existent enemy: {enemy_id}",
                    severity=ValidationSeverity.WARNING,
                    scene_id=scene_id,
                    choice_id=choice_id,
                    entity_id=enemy_id,
                    suggestion=f"Add enemy '{enemy_id}' or use existing enemy"
                ))
        
        return issues
    
    def _validate_conditions(
        self,
        conditions: Dict[str, Any],
        scene_id: str,
        choice_id: str
    ) -> List[ValidationIssue]:
        """Validate choice conditions are satisfiable."""
        issues = []
        
        # Check has_item conditions
        has_items = conditions.get('has_items', [])
        for item_id in has_items:
            if item_id not in self._item_ids:
                issues.append(ValidationIssue(
                    message=f"Condition requires non-existent item: {item_id}",
                    severity=ValidationSeverity.ERROR,
                    scene_id=scene_id,
                    choice_id=choice_id,
                    entity_id=item_id
                ))
        
        # Check talked_to conditions
        talked_to = conditions.get('talked_to', [])
        for npc_id in talked_to:
            if npc_id not in self._character_ids:
                issues.append(ValidationIssue(
                    message=f"Condition requires talking to non-existent NPC: {npc_id}",
                    severity=ValidationSeverity.WARNING,
                    scene_id=scene_id,
                    choice_id=choice_id,
                    entity_id=npc_id
                ))
        
        # Check visited_scene conditions
        visited_scenes = conditions.get('visited_scenes', [])
        for visited_scene_id in visited_scenes:
            if visited_scene_id not in self._scenes:
                issues.append(ValidationIssue(
                    message=f"Condition requires visiting non-existent scene: {visited_scene_id}",
                    severity=ValidationSeverity.WARNING,
                    scene_id=scene_id,
                    choice_id=choice_id
                ))
        
        return issues
    
    def validate_scene_accessibility(self, scene_id: str) -> List[ValidationIssue]:
        """
        Check if a scene can be reached from any other scene.
        
        Args:
            scene_id: ID of the scene to check
            
        Returns:
            Issues if scene is unreachable
        """
        issues = []
        
        # Skip special scenes
        if scene_id in {'start', 'victory', 'defeat', 'game_over'}:
            return issues
        
        # Check if any scene leads to this one
        has_incoming = False
        for other_id, other_data in self._scenes.items():
            if other_id == scene_id:
                continue
            
            for choice in other_data.get('choices', []):
                target = choice.get('next_scene') or choice.get('target')
                if target == scene_id:
                    has_incoming = True
                    break
            
            if has_incoming:
                break
        
        if not has_incoming and scene_id != 'start':
            issues.append(ValidationIssue(
                message=f"Scene '{scene_id}' is unreachable from any other scene",
                severity=ValidationSeverity.WARNING,
                scene_id=scene_id,
                suggestion="Add a choice leading to this scene or remove it"
            ))
        
        return issues
    
    def get_validation_summary(self, issues: List[ValidationIssue]) -> Dict[str, Any]:
        """
        Get a summary of validation results.
        
        Args:
            issues: List of validation issues
            
        Returns:
            Summary dictionary with counts and categorized issues
        """
        errors = [i for i in issues if i.severity == ValidationSeverity.ERROR]
        warnings = [i for i in issues if i.severity == ValidationSeverity.WARNING]
        infos = [i for i in issues if i.severity == ValidationSeverity.INFO]
        
        # Group by scene
        by_scene: Dict[str, List[ValidationIssue]] = {}
        for issue in issues:
            if issue.scene_id not in by_scene:
                by_scene[issue.scene_id] = []
            by_scene[issue.scene_id].append(issue)
        
        return {
            'total': len(issues),
            'errors': len(errors),
            'warnings': len(warnings),
            'info': len(infos),
            'valid': len(errors) == 0,
            'issues_by_scene': {
                scene: [i.to_dict() for i in scene_issues]
                for scene, scene_issues in by_scene.items()
            },
            'all_issues': [i.to_dict() for i in issues]
        }
