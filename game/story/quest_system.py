"""
Interactive Quest Tracking System.

Exposes the quest spine from the compiler to the game engine,
allowing players to track progress, objectives, and goals.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Set
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ObjectiveStatus(Enum):
    """Status of a quest objective."""
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class QuestObjective:
    """A single trackable objective within a quest."""
    id: str
    description: str
    is_optional: bool = False
    status: ObjectiveStatus = ObjectiveStatus.NOT_STARTED
    
    # Trigger conditions
    trigger_scene_ids: List[str] = field(default_factory=list)
    trigger_choice_ids: List[str] = field(default_factory=list)
    required_npc_id: Optional[str] = None
    required_item_id: Optional[str] = None
    
    @property
    def is_completed(self) -> bool:
        return self.status == ObjectiveStatus.COMPLETED
    
    @property
    def is_active(self) -> bool:
        return self.status == ObjectiveStatus.IN_PROGRESS
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'id': self.id,
            'description': self.description,
            'is_optional': self.is_optional,
            'status': self.status.value,
            'trigger_scene_ids': self.trigger_scene_ids,
            'trigger_choice_ids': self.trigger_choice_ids,
            'required_npc_id': self.required_npc_id,
            'required_item_id': self.required_item_id
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'QuestObjective':
        return cls(
            id=data['id'],
            description=data['description'],
            is_optional=data.get('is_optional', False),
            status=ObjectiveStatus(data.get('status', 'not_started')),
            trigger_scene_ids=data.get('trigger_scene_ids', []),
            trigger_choice_ids=data.get('trigger_choice_ids', []),
            required_npc_id=data.get('required_npc_id'),
            required_item_id=data.get('required_item_id')
        )


@dataclass
class QuestStep:
    """A step in the main quest progression."""
    id: str
    title: str
    description: str
    objectives: List[QuestObjective] = field(default_factory=list)
    is_active: bool = False
    is_completed: bool = False
    sequence_order: int = 0
    
    @property
    def completed_objectives(self) -> List[QuestObjective]:
        return [o for o in self.objectives if o.is_completed]
    
    @property
    def active_objectives(self) -> List[QuestObjective]:
        return [o for o in self.objectives if o.is_active]
    
    @property
    def progress_percent(self) -> float:
        if not self.objectives:
            return 100.0 if self.is_completed else 0.0
        required = [o for o in self.objectives if not o.is_optional]
        if not required:
            return 100.0 if self.is_completed else 0.0
        completed = len([o for o in required if o.is_completed])
        return (completed / len(required)) * 100
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'objectives': [o.to_dict() for o in self.objectives],
            'is_active': self.is_active,
            'is_completed': self.is_completed,
            'sequence_order': self.sequence_order
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'QuestStep':
        return cls(
            id=data['id'],
            title=data['title'],
            description=data['description'],
            objectives=[QuestObjective.from_dict(o) for o in data.get('objectives', [])],
            is_active=data.get('is_active', False),
            is_completed=data.get('is_completed', False),
            sequence_order=data.get('sequence_order', 0)
        )


class QuestSystem:
    """
    Interactive quest tracking system for the game engine.
    
    Tracks quest progress, triggers objective updates based on
    player actions, and provides quest log functionality.
    
    Example:
        quest_system = QuestSystem(story_data)
        
        # When player enters a scene
        messages = quest_system.on_scene_enter("forest_clearing")
        for msg in messages:
            ui.display_message(msg, "quest")
        
        # Get active objectives
        objectives = quest_system.get_active_objectives()
    """
    
    def __init__(self, story_data: Optional[Dict[str, Any]] = None):
        """
        Initialize the quest system from compiled story data.
        
        Args:
            story_data: The compiled story.json data
        """
        self._quest_steps: Dict[str, QuestStep] = {}
        self._scene_to_objectives: Dict[str, List[str]] = {}
        self._choice_to_objectives: Dict[str, List[str]] = {}
        self._completed_objective_ids: Set[str] = set()
        self._quest_title: str = "Main Quest"
        
        if story_data:
            self._load_from_story(story_data)
    
    def _load_from_story(self, story_data: Dict[str, Any]) -> None:
        """Extract quest information from compiled story data."""
        config = story_data.get('config', {})
        quest_data = config.get('quest_spine', {})
        
        if not quest_data:
            # Try to infer quests from scenes with objectives
            self._infer_quests_from_scenes(story_data)
            return
        
        self._quest_title = quest_data.get('title', 'Main Quest')
        
        # Load main quest steps
        for step_data in quest_data.get('main_quest_steps', []):
            step = QuestStep(
                id=step_data.get('id', ''),
                title=step_data.get('title', ''),
                description=step_data.get('description', ''),
                sequence_order=step_data.get('sequence_order', 0)
            )
            
            # Load objectives
            for obj_data in step_data.get('objectives', []):
                objective = QuestObjective(
                    id=obj_data.get('id', ''),
                    description=obj_data.get('description', ''),
                    is_optional=obj_data.get('is_optional', False),
                    trigger_scene_ids=obj_data.get('trigger_scene_ids', []),
                    trigger_choice_ids=obj_data.get('trigger_choice_ids', []),
                    required_npc_id=obj_data.get('required_npc_id'),
                    required_item_id=obj_data.get('required_item_id')
                )
                step.objectives.append(objective)
                
                # Build lookup indices
                for scene_id in objective.trigger_scene_ids:
                    if scene_id not in self._scene_to_objectives:
                        self._scene_to_objectives[scene_id] = []
                    self._scene_to_objectives[scene_id].append(objective.id)
                
                for choice_id in objective.trigger_choice_ids:
                    if choice_id not in self._choice_to_objectives:
                        self._choice_to_objectives[choice_id] = []
                    self._choice_to_objectives[choice_id].append(objective.id)
            
            self._quest_steps[step.id] = step
        
        # Activate first quest step
        if self._quest_steps:
            first_step = min(self._quest_steps.values(), key=lambda s: s.sequence_order)
            first_step.is_active = True
            for obj in first_step.objectives:
                obj.status = ObjectiveStatus.IN_PROGRESS
        
        logger.info(f"Loaded quest system: {len(self._quest_steps)} steps, "
                   f"{sum(len(s.objectives) for s in self._quest_steps.values())} objectives")
    
    def _infer_quests_from_scenes(self, story_data: Dict[str, Any]) -> None:
        """Infer basic quest structure from scene progression."""
        # Create a simple main quest from scene flow
        scenes = {k: v for k, v in story_data.items() if k != 'config'}
        
        if not scenes:
            return
        
        # Create a single quest step to track scene progression
        step = QuestStep(
            id="main_progression",
            title="Story Progress",
            description="Follow the story to its conclusion.",
            sequence_order=0,
            is_active=True
        )
        
        # Find ending scenes
        for scene_id, scene_data in scenes.items():
            if scene_data.get('is_terminal') or scene_data.get('type') in ['victory', 'defeat', 'ending']:
                objective = QuestObjective(
                    id=f"reach_{scene_id}",
                    description=f"Reach: {scene_data.get('title', scene_id)}",
                    trigger_scene_ids=[scene_id]
                )
                objective.status = ObjectiveStatus.IN_PROGRESS
                step.objectives.append(objective)
                self._scene_to_objectives[scene_id] = [objective.id]
        
        if step.objectives:
            self._quest_steps["main_progression"] = step
    
    def on_scene_enter(self, scene_id: str) -> List[str]:
        """
        Handle player entering a scene.
        
        Args:
            scene_id: ID of the scene entered
            
        Returns:
            List of notification messages (e.g., "Objective completed!")
        """
        messages = []
        
        objective_ids = self._scene_to_objectives.get(scene_id, [])
        for obj_id in objective_ids:
            result = self._complete_objective(obj_id)
            if result:
                messages.append(result)
        
        return messages
    
    def on_choice_made(self, choice_id: str) -> List[str]:
        """
        Handle player making a choice.
        
        Args:
            choice_id: ID of the choice made
            
        Returns:
            List of notification messages
        """
        messages = []
        
        objective_ids = self._choice_to_objectives.get(choice_id, [])
        for obj_id in objective_ids:
            result = self._complete_objective(obj_id)
            if result:
                messages.append(result)
        
        return messages
    
    def _complete_objective(self, objective_id: str) -> Optional[str]:
        """
        Mark an objective as complete.
        
        Returns:
            Notification message if objective was completed, None otherwise
        """
        if objective_id in self._completed_objective_ids:
            return None
        
        for step in self._quest_steps.values():
            for objective in step.objectives:
                if objective.id == objective_id and objective.status == ObjectiveStatus.IN_PROGRESS:
                    objective.status = ObjectiveStatus.COMPLETED
                    self._completed_objective_ids.add(objective_id)
                    
                    logger.info(f"Quest objective completed: {objective.description}")
                    
                    # Check if step is complete
                    self._check_step_completion(step)
                    
                    return f"✓ Objective Complete: {objective.description}"
        
        return None
    
    def _check_step_completion(self, step: QuestStep) -> None:
        """Check if a quest step is complete and activate next step."""
        required_objectives = [o for o in step.objectives if not o.is_optional]
        all_required_complete = all(o.is_completed for o in required_objectives)
        
        if all_required_complete and not step.is_completed:
            step.is_completed = True
            step.is_active = False
            logger.info(f"Quest step completed: {step.title}")
            
            # Activate next step
            self._activate_next_step(step)
    
    def _activate_next_step(self, completed_step: QuestStep) -> None:
        """Activate the next quest step after completing one."""
        all_steps = sorted(self._quest_steps.values(), key=lambda s: s.sequence_order)
        
        for i, step in enumerate(all_steps):
            if step.id == completed_step.id and i + 1 < len(all_steps):
                next_step = all_steps[i + 1]
                next_step.is_active = True
                for obj in next_step.objectives:
                    obj.status = ObjectiveStatus.IN_PROGRESS
                logger.info(f"Quest step activated: {next_step.title}")
                break
    
    def complete_objective(self, objective_id: str) -> Optional[str]:
        """
        Manually mark an objective as complete.
        
        Args:
            objective_id: ID of the objective to complete
            
        Returns:
            Notification message if successful
        """
        return self._complete_objective(objective_id)
    
    def get_active_quests(self) -> List[QuestStep]:
        """Get all currently active quest steps."""
        return [s for s in self._quest_steps.values() if s.is_active]
    
    def get_active_objectives(self) -> List[QuestObjective]:
        """Get all active objectives across all quest steps."""
        objectives = []
        for step in self._quest_steps.values():
            if step.is_active:
                objectives.extend(step.active_objectives)
        return objectives
    
    def get_completed_objectives(self) -> List[QuestObjective]:
        """Get all completed objectives for the quest journal."""
        objectives = []
        for step in self._quest_steps.values():
            objectives.extend(step.completed_objectives)
        return objectives
    
    def get_quest_log(self) -> Dict[str, Any]:
        """
        Get a formatted quest log for display.
        
        Returns:
            Dictionary with active and completed quest information
        """
        active_steps = self.get_active_quests()
        completed_steps = [s for s in self._quest_steps.values() if s.is_completed]
        
        return {
            'title': self._quest_title,
            'active_steps': [{
                'title': s.title,
                'description': s.description,
                'progress': s.progress_percent,
                'objectives': [{
                    'description': o.description,
                    'completed': o.is_completed,
                    'optional': o.is_optional
                } for o in s.objectives]
            } for s in active_steps],
            'completed_steps': [{
                'title': s.title,
                'objectives_completed': len(s.completed_objectives)
            } for s in completed_steps],
            'total_progress': self._calculate_total_progress()
        }
    
    def _calculate_total_progress(self) -> float:
        """Calculate overall quest progress percentage."""
        total_required = 0
        total_completed = 0
        
        for step in self._quest_steps.values():
            required = [o for o in step.objectives if not o.is_optional]
            total_required += len(required)
            total_completed += len([o for o in required if o.is_completed])
        
        if total_required == 0:
            return 0.0
        return (total_completed / total_required) * 100
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize the quest system for save games."""
        return {
            'quest_title': self._quest_title,
            'quest_steps': {k: v.to_dict() for k, v in self._quest_steps.items()},
            'completed_objective_ids': list(self._completed_objective_ids),
            'scene_to_objectives': self._scene_to_objectives,
            'choice_to_objectives': self._choice_to_objectives
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'QuestSystem':
        """Restore the quest system from save data."""
        system = cls()
        system._quest_title = data.get('quest_title', 'Main Quest')
        system._completed_objective_ids = set(data.get('completed_objective_ids', []))
        system._scene_to_objectives = data.get('scene_to_objectives', {})
        system._choice_to_objectives = data.get('choice_to_objectives', {})
        
        for step_id, step_data in data.get('quest_steps', {}).items():
            system._quest_steps[step_id] = QuestStep.from_dict(step_data)
        
        return system
