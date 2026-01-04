"""
Scene management for story progression.

This module provides scene handling including:
- Scene data representation
- Scene transitions
- Progress tracking
"""

from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List, Set
from game.core.events import EventSystem, EventType


@dataclass
class SceneDescription:
    """Represents a scene's description."""
    text: str
    color: str = ""


@dataclass
class Scene:
    """
    Represents a single scene in the story.
    
    Attributes:
        scene_id: Unique identifier for the scene
        title: Display title of the scene
        description: Scene description (text and optional color)
        choices: List of available choices
        is_end: Whether this is an ending scene
        metadata: Additional scene data
    """
    scene_id: str
    title: str = ""
    description: Optional[SceneDescription] = None
    choices: List[Dict[str, Any]] = field(default_factory=list)
    is_end: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @classmethod
    def from_dict(cls, scene_id: str, data: Dict[str, Any]) -> 'Scene':
        """
        Create a Scene from a dictionary.
        
        Args:
            scene_id: The scene's identifier
            data: Scene data dictionary
            
        Returns:
            Scene instance
        """
        description = None
        desc_data = data.get('description', {})
        if isinstance(desc_data, dict):
            description = SceneDescription(
                text=desc_data.get('text', ''),
                color=desc_data.get('color', '')
            )
        elif isinstance(desc_data, str):
            description = SceneDescription(text=desc_data)
        
        return cls(
            scene_id=scene_id,
            title=data.get('title', scene_id),
            description=description,
            choices=data.get('choices', []),
            is_end=scene_id == 'end' or not data.get('choices'),
            metadata={k: v for k, v in data.items() 
                     if k not in ('title', 'description', 'choices')}
        )
    
    def has_choices(self) -> bool:
        """Check if scene has any choices."""
        return len(self.choices) > 0
    
    def get_choice_count(self) -> int:
        """Get the number of choices."""
        return len(self.choices)


class SceneManager:
    """
    Manages scene transitions and state.
    
    Handles:
    - Current scene tracking
    - Scene transitions
    - Progress calculation
    - Scene history
    
    Example:
        manager = SceneManager(story_data, event_system)
        
        scene = manager.get_current_scene()
        manager.transition_to("next_scene")
        progress = manager.calculate_progress()
    """
    
    def __init__(self, story_data: Optional[Dict[str, Any]] = None,
                 event_system: Optional[EventSystem] = None,
                 start_scene: str = "start"):
        """
        Initialize the scene manager.
        
        Args:
            story_data: Loaded story data dictionary
            event_system: Optional event system for scene events
            start_scene: ID of the starting scene
        """
        self._story_data = story_data or {}
        self._events = event_system
        self._start_scene = start_scene
        self._current_scene_id = start_scene
        self._scenes_visited: Set[str] = set()
        self._scene_history: List[str] = []
        self._total_scenes = 0
        
        if story_data:
            self._calculate_total_scenes()
    
    def set_story_data(self, story_data: Dict[str, Any]) -> None:
        """
        Set or update the story data.
        
        Args:
            story_data: Story data dictionary
        """
        self._story_data = story_data
        self._calculate_total_scenes()
    
    def _calculate_total_scenes(self) -> None:
        """Calculate the total number of scenes."""
        self._total_scenes = len([
            k for k in self._story_data.keys() if k != 'config'
        ])
    
    @property
    def current_scene_id(self) -> str:
        """Get the current scene ID."""
        return self._current_scene_id
    
    @property
    def scenes_visited(self) -> Set[str]:
        """Get the set of visited scene IDs."""
        return self._scenes_visited.copy()
    
    @property
    def scene_history(self) -> List[str]:
        """Get the scene visit history."""
        return self._scene_history.copy()
    
    def get_current_scene(self) -> Optional[Scene]:
        """
        Get the current scene.
        
        Returns:
            Current Scene, or None if not found
        """
        scene_data = self._story_data.get(self._current_scene_id)
        if scene_data is None:
            return None
        return Scene.from_dict(self._current_scene_id, scene_data)
    
    def get_scene(self, scene_id: str) -> Optional[Scene]:
        """
        Get a specific scene by ID.
        
        Args:
            scene_id: The scene identifier
            
        Returns:
            Scene instance, or None if not found
        """
        scene_data = self._story_data.get(scene_id)
        if scene_data is None:
            return None
        return Scene.from_dict(scene_id, scene_data)
    
    def transition_to(self, scene_id: str) -> bool:
        """
        Transition to a new scene.
        
        Args:
            scene_id: ID of the scene to transition to
            
        Returns:
            True if transition successful, False if scene not found
        """
        # Special handling for 'end'
        if scene_id == 'end' or scene_id in self._story_data:
            old_scene = self._current_scene_id
            self._current_scene_id = scene_id
            
            # Track visited scenes
            if scene_id != 'end':
                self._scenes_visited.add(scene_id)
            self._scene_history.append(scene_id)
            
            if self._events:
                self._events.emit(EventType.SCENE_CHANGED, {
                    'previous_scene': old_scene,
                    'new_scene': scene_id
                })
            
            return True
        
        return False
    
    def mark_visited(self) -> None:
        """Mark the current scene as visited."""
        if self._current_scene_id != 'end':
            self._scenes_visited.add(self._current_scene_id)
    
    def calculate_progress(self) -> float:
        """
        Calculate the player's progress through the story.
        
        Returns:
            Progress percentage (0.0 to 100.0)
        """
        if self._total_scenes == 0:
            return 0.0
        
        progress = (len(self._scenes_visited) / self._total_scenes) * 100
        return min(100.0, progress)
    
    def is_at_end(self) -> bool:
        """
        Check if the current scene is an ending.
        
        Returns:
            True if at an ending scene
        """
        if self._current_scene_id == 'end':
            return True
        
        scene = self.get_current_scene()
        return scene is not None and scene.is_end
    
    def can_go_back(self) -> bool:
        """
        Check if it's possible to go back to a previous scene.
        
        Returns:
            True if there's scene history to go back to
        """
        return len(self._scene_history) > 1
    
    def go_back(self) -> bool:
        """
        Go back to the previous scene.
        
        Returns:
            True if successful, False if no history
        """
        if len(self._scene_history) <= 1:
            return False
        
        # Remove current scene from history
        self._scene_history.pop()
        # Get previous scene
        previous = self._scene_history[-1]
        self._current_scene_id = previous
        
        return True
    
    def reset(self) -> None:
        """Reset the scene manager to initial state."""
        self._current_scene_id = self._start_scene
        self._scenes_visited.clear()
        self._scene_history.clear()
    
    def get_scene_raw_data(self, scene_id: str) -> Dict[str, Any]:
        """
        Get raw scene data dictionary.
        
        Args:
            scene_id: Scene identifier
            
        Returns:
            Raw scene data dictionary
        """
        return self._story_data.get(scene_id, {})

