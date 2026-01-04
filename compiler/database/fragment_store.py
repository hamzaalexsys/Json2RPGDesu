"""
Fragment store for managing scene and choice fragments.

Provides CRUD operations for scenes, choices, and related data.
"""

import uuid
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime
from sqlalchemy.orm import Session

from .models import (
    Scene, Choice, Combat, Effect, VotingSystemModel, SceneRef,
    ChoiceType, RefType, SceneType, get_session
)

logger = logging.getLogger(__name__)


class FragmentStore:
    """
    Manages scene and choice fragments in the database.
    
    Example:
        store = FragmentStore()
        
        # Create a scene
        scene = store.create_scene(
            scene_id="intro_scene",
            title="Introduction",
            description_text="Welcome to the adventure!",
            description_color="dialogue"
        )
        
        # Add a choice
        store.add_choice(
            scene_id="intro_scene",
            text="Begin the journey",
            next_scene="chapter_1_start"
        )
    """
    
    def __init__(self, session: Optional[Session] = None):
        """
        Initialize the fragment store.
        
        Args:
            session: Optional SQLAlchemy session. Creates new one if not provided.
        """
        self._session = session
        self._owns_session = session is None
    
    @property
    def session(self) -> Session:
        """Get the database session."""
        if self._session is None:
            self._session = get_session()
        return self._session
    
    def close(self) -> None:
        """Close the session if we own it."""
        if self._owns_session and self._session:
            self._session.close()
            self._session = None
    
    def __enter__(self) -> "FragmentStore":
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if exc_type is None:
            self.session.commit()
        else:
            self.session.rollback()
        self.close()
    
    # =========================================================================
    # SCENE OPERATIONS
    # =========================================================================
    
    def create_scene(
        self,
        scene_id: str,
        description_text: str,
        title: Optional[str] = None,
        description_color: str = "dialogue",
        scene_type: SceneType = SceneType.NARRATIVE,
        chapter: Optional[str] = None,
        sequence_order: int = 0,
        is_terminal: bool = False,
        metadata: Optional[Dict[str, Any]] = None,
        raw_llm_output: Optional[Dict[str, Any]] = None
    ) -> Scene:
        """
        Create a new scene (upsert: update if exists).
        
        Args:
            scene_id: Unique scene identifier
            description_text: Scene description text
            title: Optional scene title
            description_color: Color for the description
            scene_type: Type of scene
            chapter: Chapter this scene belongs to
            sequence_order: Order within chapter
            is_terminal: Whether this is an ending scene
            metadata: Additional metadata
            raw_llm_output: Raw LLM response that generated this
            
        Returns:
            Created or updated Scene object
        """
        # Check if scene already exists
        existing = self.session.query(Scene).filter(Scene.id == scene_id).first()
        
        if existing:
            # Update existing scene
            logger.debug(f"Updating existing scene: {scene_id}")
            existing.title = title or existing.title
            existing.description_text = description_text
            existing.description_color = description_color
            existing.scene_type = scene_type
            existing.chapter = chapter or existing.chapter
            existing.sequence_order = sequence_order
            existing.is_terminal = is_terminal
            if metadata:
                existing_meta = existing.extra_metadata or {}
                existing_meta.update(metadata)
                existing.extra_metadata = existing_meta
            if raw_llm_output:
                existing.raw_llm_output = raw_llm_output
            self.session.flush()
            return existing
        
        # Create new scene
        scene = Scene(
            id=scene_id,
            title=title,
            description_text=description_text,
            description_color=description_color,
            scene_type=scene_type,
            chapter=chapter,
            sequence_order=sequence_order,
            is_terminal=is_terminal,
            extra_metadata=metadata or {},
            raw_llm_output=raw_llm_output
        )
        self.session.add(scene)
        self.session.flush()
        logger.debug(f"Created new scene: {scene_id}")
        return scene
    
    def get_scene(self, scene_id: str) -> Optional[Scene]:
        """Get a scene by ID."""
        return self.session.query(Scene).filter(Scene.id == scene_id).first()
    
    def scene_exists(self, scene_id: str) -> bool:
        """Check if a scene exists."""
        return self.session.query(Scene).filter(Scene.id == scene_id).count() > 0
    
    def get_all_scenes(self) -> List[Scene]:
        """Get all scenes."""
        return self.session.query(Scene).all()
    
    def get_scenes_by_chapter(self, chapter: str) -> List[Scene]:
        """Get all scenes in a chapter."""
        return self.session.query(Scene).filter(Scene.chapter == chapter).order_by(Scene.sequence_order).all()
    
    def update_scene(self, scene_id: str, **kwargs) -> Optional[Scene]:
        """Update a scene's attributes."""
        scene = self.get_scene(scene_id)
        if scene:
            for key, value in kwargs.items():
                if hasattr(scene, key):
                    setattr(scene, key, value)
            scene.updated_at = datetime.utcnow()
            self.session.flush()
        return scene
    
    def delete_scene(self, scene_id: str) -> bool:
        """Delete a scene and its choices."""
        scene = self.get_scene(scene_id)
        if scene:
            self.session.delete(scene)
            self.session.flush()
            return True
        return False
    
    def get_all_scene_ids(self) -> List[str]:
        """Get all scene IDs."""
        return [s.id for s in self.session.query(Scene.id).all()]
    
    # =========================================================================
    # CHOICE OPERATIONS
    # =========================================================================
    
    def add_choice(
        self,
        scene_id: str,
        text: str,
        choice_type: ChoiceType = ChoiceType.SIMPLE,
        next_scene: Optional[str] = None,
        success_scene: Optional[str] = None,
        failure_scene: Optional[str] = None,
        effect: Optional[Dict[str, Any]] = None,
        combat: Optional[Dict[str, Any]] = None,
        voting_system: Optional[Dict[str, Any]] = None,
        requires_vote: Optional[Dict[str, Any]] = None
    ) -> Choice:
        """
        Add a choice to a scene.
        
        Args:
            scene_id: Scene to add choice to
            text: Choice text
            choice_type: Type of choice
            next_scene: Target scene for simple choices
            success_scene: Target scene on combat victory
            failure_scene: Target scene on combat defeat
            effect: Effect to apply
            combat: Combat encounter data
            voting_system: Voting system data
            requires_vote: Requires vote data
            
        Returns:
            Created Choice object
        """
        # Get current choice count for index
        existing_count = self.session.query(Choice).filter(Choice.scene_id == scene_id).count()
        
        choice_id = f"{scene_id}_choice_{existing_count}"
        
        # Create effect if provided
        effect_id = None
        if effect:
            effect_obj = self._create_effect(effect)
            effect_id = effect_obj.id
        
        # Create combat if provided
        combat_id = None
        if combat:
            combat_obj = self._create_combat(combat)
            combat_id = combat_obj.id
        
        # Create voting system if provided
        voting_id = None
        if voting_system:
            voting_obj = self._create_voting_system(voting_system)
            voting_id = voting_obj.id
        
        choice = Choice(
            id=choice_id,
            scene_id=scene_id,
            choice_index=existing_count,
            text=text,
            choice_type=choice_type,
            next_scene_id=next_scene,
            success_scene_id=success_scene,
            failure_scene_id=failure_scene,
            effect_id=effect_id,
            combat_id=combat_id,
            voting_id=voting_id,
            requires_vote_data=requires_vote
        )
        self.session.add(choice)
        
        # Track scene references
        self._track_choice_refs(choice)
        
        self.session.flush()
        logger.debug(f"Added choice {choice_id} to scene {scene_id}")
        return choice
    
    def get_choices(self, scene_id: str) -> List[Choice]:
        """Get all choices for a scene."""
        return self.session.query(Choice).filter(
            Choice.scene_id == scene_id
        ).order_by(Choice.choice_index).all()
    
    def update_choice(self, choice_id: str, **kwargs) -> Optional[Choice]:
        """Update a choice's attributes."""
        choice = self.session.query(Choice).filter(Choice.id == choice_id).first()
        if choice:
            for key, value in kwargs.items():
                if hasattr(choice, key):
                    setattr(choice, key, value)
            self.session.flush()
        return choice
    
    def delete_choice(self, choice_id: str) -> bool:
        """Delete a choice."""
        choice = self.session.query(Choice).filter(Choice.id == choice_id).first()
        if choice:
            self.session.delete(choice)
            self.session.flush()
            return True
        return False
    
    # =========================================================================
    # HELPER METHODS
    # =========================================================================
    
    def _create_effect(self, effect_data: Dict[str, Any]) -> Effect:
        """Create an effect from dictionary data."""
        effect_id = str(uuid.uuid4())[:16]
        
        poison = effect_data.get("poison", {})
        burn = effect_data.get("burn", {})
        
        effect = Effect(
            id=effect_id,
            heal=effect_data.get("heal"),
            buff_attack=effect_data.get("buff_attack"),
            buff_defense=effect_data.get("buff_defense"),
            damage=effect_data.get("damage"),
            poison_duration=poison.get("duration") if isinstance(poison, dict) else None,
            poison_damage=poison.get("damage") if isinstance(poison, dict) else None,
            burn_duration=burn.get("duration") if isinstance(burn, dict) else None,
            burn_damage=burn.get("damage") if isinstance(burn, dict) else None
        )
        self.session.add(effect)
        return effect
    
    def _create_combat(self, combat_data: Dict[str, Any]) -> Combat:
        """Create a combat from dictionary data."""
        combat_id = str(uuid.uuid4())[:16]
        
        combat = Combat(
            id=combat_id,
            name=combat_data.get("name", "Unknown Enemy"),
            health=combat_data.get("health", 50),
            attack=combat_data.get("attack", 10),
            defense=combat_data.get("defense", 5),
            color=combat_data.get("color", "red"),
            behavior_patterns=combat_data.get("behavior_patterns", {}),
            loot_table=combat_data.get("loot_table", [])
        )
        self.session.add(combat)
        return combat
    
    def _create_voting_system(self, voting_data: Dict[str, Any]) -> VotingSystemModel:
        """Create a voting system from dictionary data."""
        voting_id = str(uuid.uuid4())[:16]
        
        voting = VotingSystemModel(
            id=voting_id,
            vote_type=voting_data.get("type", "majority"),
            tie_breaker=voting_data.get("tie_breaker", "random"),
            options=voting_data.get("options", [])
        )
        self.session.add(voting)
        return voting
    
    def _track_choice_refs(self, choice: Choice) -> None:
        """Track scene references from a choice."""
        refs_to_add = []
        
        if choice.next_scene_id:
            refs_to_add.append((choice.next_scene_id, RefType.NEXT))
        
        if choice.success_scene_id:
            refs_to_add.append((choice.success_scene_id, RefType.SUCCESS))
        
        if choice.failure_scene_id:
            refs_to_add.append((choice.failure_scene_id, RefType.FAILURE))
        
        if choice.voting_id:
            voting = self.session.query(VotingSystemModel).filter(
                VotingSystemModel.id == choice.voting_id
            ).first()
            if voting and voting.options:
                for option in voting.options:
                    if "scene" in option:
                        refs_to_add.append((option["scene"], RefType.VOTING_OPTION))
        
        if choice.requires_vote_data:
            if "success_scene" in choice.requires_vote_data:
                refs_to_add.append((choice.requires_vote_data["success_scene"], RefType.SUCCESS))
            if "failure_scene" in choice.requires_vote_data:
                refs_to_add.append((choice.requires_vote_data["failure_scene"], RefType.FAILURE))
        
        for target_name, ref_type in refs_to_add:
            ref_id = str(uuid.uuid4())[:16]
            ref = SceneRef(
                id=ref_id,
                source_scene_id=choice.scene_id,
                target_scene_name=target_name,
                ref_type=ref_type,
                is_resolved=self.scene_exists(target_name) or target_name == "end"
            )
            # Try to link to actual scene
            if self.scene_exists(target_name):
                ref.target_scene_id = target_name
            self.session.add(ref)
    
    # =========================================================================
    # BULK OPERATIONS
    # =========================================================================
    
    def create_scene_from_dict(self, data: Dict[str, Any], scene_id: str) -> Scene:
        """
        Create a scene and its choices from a dictionary.
        
        Args:
            data: Scene data in game engine format
            scene_id: ID for the scene
            
        Returns:
            Created Scene object
        """
        description = data.get("description", {})
        if isinstance(description, str):
            description_text = description
            description_color = "dialogue"
        else:
            description_text = description.get("text", "")
            description_color = description.get("color", "dialogue")
        
        scene = self.create_scene(
            scene_id=scene_id,
            title=data.get("title"),
            description_text=description_text,
            description_color=description_color,
            metadata=data.get("metadata", {})
        )
        
        # Add choices
        for choice_data in data.get("choices", []):
            self._add_choice_from_dict(scene_id, choice_data)
        
        return scene
    
    def _add_choice_from_dict(self, scene_id: str, choice_data: Dict[str, Any]) -> Choice:
        """Add a choice from dictionary data."""
        choice_type = ChoiceType.SIMPLE
        
        if "combat" in choice_data:
            choice_type = ChoiceType.COMBAT
        elif "voting_system" in choice_data:
            choice_type = ChoiceType.VOTING
        elif "requires_vote" in choice_data:
            choice_type = ChoiceType.REQUIRES_VOTE
        
        return self.add_choice(
            scene_id=scene_id,
            text=choice_data.get("text", "Continue"),
            choice_type=choice_type,
            next_scene=choice_data.get("next_scene"),
            success_scene=choice_data.get("success"),
            failure_scene=choice_data.get("failure"),
            effect=choice_data.get("effect"),
            combat=choice_data.get("combat"),
            voting_system=choice_data.get("voting_system"),
            requires_vote=choice_data.get("requires_vote")
        )
    
    def import_story_json(self, story_data: Dict[str, Any]) -> int:
        """
        Import a complete story.json file.
        
        Args:
            story_data: Full story data with config and scenes
            
        Returns:
            Number of scenes imported
        """
        count = 0
        for scene_id, scene_data in story_data.items():
            if scene_id == "config":
                continue
            if isinstance(scene_data, dict):
                self.create_scene_from_dict(scene_data, scene_id)
                count += 1
        
        self.session.commit()
        logger.info(f"Imported {count} scenes from story JSON")
        return count
    
    def export_to_story_json(self) -> Dict[str, Any]:
        """
        Export all scenes to story.json format.
        
        Returns:
            Dictionary in game engine format
        """
        result = {
            "config": {
                "colors": {
                    "dialogue": "cyan",
                    "combat": "red",
                    "choices": "green",
                    "effects": "yellow",
                    "system": "white",
                    "error": "red",
                    "success": "green",
                    "spooky": "magenta",
                    "treasure": "yellow"
                }
            }
        }
        
        for scene in self.get_all_scenes():
            result[scene.id] = scene.to_game_format()
        
        return result

