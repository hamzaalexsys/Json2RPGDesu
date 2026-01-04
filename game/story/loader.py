"""
Story loader for JSON story files.

This module provides functionality to load and validate
story data from JSON files.
"""

import json
import os
from typing import Dict, Any, Optional, List, Tuple
import logging

logger = logging.getLogger(__name__)


class StoryValidationError(Exception):
    """Exception raised when story validation fails."""
    pass


class StoryLoader:
    """
    Loads and validates story data from JSON files.
    
    Handles:
    - Loading story files with proper encoding
    - Validating story structure
    - Extracting configuration
    - Providing helpful error messages
    
    Example:
        loader = StoryLoader()
        success, story_data = loader.load("story.json")
        if success:
            config = loader.get_config()
            scenes = loader.get_scenes()
    """
    
    def __init__(self, base_path: Optional[str] = None):
        """
        Initialize the story loader.
        
        Args:
            base_path: Base directory for story files.
                      If None, uses the directory of game_engine.py
        """
        if base_path is None:
            # Default to the project root
            self._base_path = os.path.dirname(os.path.dirname(os.path.dirname(
                os.path.abspath(__file__)
            )))
        else:
            self._base_path = base_path
        
        self._story_data: Dict[str, Any] = {}
        self._config: Dict[str, Any] = {}
        self._loaded_file: Optional[str] = None
        self._validation_errors: List[str] = []
    
    @property
    def story_data(self) -> Dict[str, Any]:
        """Get the loaded story data."""
        return self._story_data.copy()
    
    @property
    def config(self) -> Dict[str, Any]:
        """Get the story configuration."""
        return self._config.copy()
    
    @property
    def validation_errors(self) -> List[str]:
        """Get any validation errors from the last load."""
        return self._validation_errors.copy()
    
    def load(self, filename: str) -> Tuple[bool, Dict[str, Any]]:
        """
        Load a story file.
        
        Args:
            filename: Name of the story file (relative to base_path or absolute)
            
        Returns:
            Tuple of (success, story_data)
        """
        self._validation_errors = []
        
        # Construct full path
        if os.path.isabs(filename):
            filepath = filename
        else:
            filepath = os.path.join(self._base_path, filename)
        
        try:
            logger.info(f"Loading story from: {filepath}")
            
            with open(filepath, 'r', encoding='utf-8') as f:
                self._story_data = json.load(f)
            
            # Extract config
            self._config = self._story_data.get('config', {})
            self._loaded_file = filename
            
            logger.info(f"Successfully loaded story file: {filename}")
            return True, self._story_data
            
        except FileNotFoundError:
            error = f"Story file not found: {filepath}"
            logger.error(error)
            self._validation_errors.append(error)
            return False, {}
            
        except json.JSONDecodeError as e:
            error = f"Invalid JSON in story file: {e}"
            logger.error(error)
            self._validation_errors.append(error)
            return False, {}
            
        except Exception as e:
            error = f"Unexpected error loading story: {e}"
            logger.error(error)
            self._validation_errors.append(error)
            return False, {}
    
    def validate(self) -> bool:
        """
        Validate the loaded story data.
        
        Returns:
            True if story is valid, False otherwise
        """
        self._validation_errors = []
        
        if not self._story_data:
            self._validation_errors.append("No story data loaded")
            return False
        
        # Check for start scene
        if 'start' not in self._story_data:
            self._validation_errors.append("Missing 'start' scene")
        
        # Validate scenes
        scene_ids = set(self._story_data.keys()) - {'config'}
        
        for scene_id, scene in self._story_data.items():
            if scene_id == 'config':
                continue
            
            if not isinstance(scene, dict):
                self._validation_errors.append(
                    f"Scene '{scene_id}' is not a dictionary"
                )
                continue
            
            # Check scene references in choices
            choices = scene.get('choices', [])
            for i, choice in enumerate(choices):
                if isinstance(choice, dict):
                    next_scene = choice.get('next_scene')
                    if next_scene and next_scene not in scene_ids and next_scene != 'end':
                        self._validation_errors.append(
                            f"Scene '{scene_id}' choice {i+1} references "
                            f"non-existent scene '{next_scene}'"
                        )
                    
                    # Check combat success/failure scenes
                    if 'combat' in choice:
                        success = choice.get('success')
                        failure = choice.get('failure')
                        if success and success not in scene_ids and success != 'end':
                            self._validation_errors.append(
                                f"Scene '{scene_id}' combat success references "
                                f"non-existent scene '{success}'"
                            )
                        if failure and failure not in scene_ids and failure != 'end':
                            self._validation_errors.append(
                                f"Scene '{scene_id}' combat failure references "
                                f"non-existent scene '{failure}'"
                            )
        
        return len(self._validation_errors) == 0
    
    def get_scenes(self) -> Dict[str, Any]:
        """
        Get all scenes (excluding config).
        
        Returns:
            Dictionary of scene_id -> scene_data
        """
        return {
            k: v for k, v in self._story_data.items()
            if k != 'config'
        }
    
    def get_scene(self, scene_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a specific scene by ID.
        
        Args:
            scene_id: The scene identifier
            
        Returns:
            Scene data dictionary, or None if not found
        """
        return self._story_data.get(scene_id)
    
    def get_scene_count(self) -> int:
        """
        Get the number of scenes (excluding config).
        
        Returns:
            Number of scenes
        """
        return len([k for k in self._story_data.keys() if k != 'config'])
    
    def get_colors_config(self) -> Dict[str, str]:
        """
        Get the colors configuration.
        
        Returns:
            Dictionary of color_name -> color_value
        """
        return self._config.get('colors', {})
    
    def get_all_scene_ids(self) -> List[str]:
        """
        Get all scene IDs.
        
        Returns:
            List of scene IDs
        """
        return [k for k in self._story_data.keys() if k != 'config']

