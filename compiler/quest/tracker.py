"""
Quest Tracker - Tracks progress through the quest spine during compilation.

Ensures all quest steps are covered and provides context to agents.
"""

import logging
from typing import Dict, List, Any, Optional, Set
from dataclasses import dataclass, field

from .spine import QuestSpine, QuestStep, QuestContext, QuestStatus, Chapter

logger = logging.getLogger(__name__)


@dataclass
class GenerationProgress:
    """Tracks what has been generated for each quest element."""
    location_scenes: Dict[str, List[str]] = field(default_factory=dict)  # location_id -> scene_ids
    npc_dialogues: Dict[str, List[str]] = field(default_factory=dict)    # npc_id -> dialogue_scene_ids
    combat_encounters: Dict[str, List[str]] = field(default_factory=dict)  # enemy_id -> combat_scene_ids
    
    # Track which steps have been processed
    processed_steps: Set[str] = field(default_factory=set)
    processed_locations: Set[str] = field(default_factory=set)
    processed_npcs: Set[str] = field(default_factory=set)
    processed_enemies: Set[str] = field(default_factory=set)
    
    def mark_location_processed(self, location_id: str, scene_ids: List[str]) -> None:
        """Mark a location as processed with its generated scenes."""
        self.processed_locations.add(location_id)
        self.location_scenes[location_id] = scene_ids
    
    def mark_npc_processed(self, npc_id: str, dialogue_ids: List[str]) -> None:
        """Mark an NPC as processed with its dialogue scenes."""
        self.processed_npcs.add(npc_id)
        self.npc_dialogues[npc_id] = dialogue_ids
    
    def mark_enemy_processed(self, enemy_id: str, combat_ids: List[str]) -> None:
        """Mark an enemy as processed with its combat scenes."""
        self.processed_enemies.add(enemy_id)
        self.combat_encounters[enemy_id] = combat_ids
    
    def get_first_scene_for_location(self, location_id: str) -> Optional[str]:
        """Get the first/main scene ID for a location."""
        scenes = self.location_scenes.get(location_id, [])
        return scenes[0] if scenes else None
    
    def get_dialogue_entry_for_npc(self, npc_id: str) -> Optional[str]:
        """Get the entry dialogue scene for an NPC."""
        dialogues = self.npc_dialogues.get(npc_id, [])
        return dialogues[0] if dialogues else None


class QuestTracker:
    """
    Tracks quest progression during compilation.
    
    Provides:
    - Current quest context for agents
    - Progress tracking
    - Coverage verification
    - Scene-to-quest mapping
    """
    
    def __init__(self, quest_spine: QuestSpine):
        """
        Initialize the tracker with a quest spine.
        
        Args:
            quest_spine: The quest spine to track
        """
        self.spine = quest_spine
        self.progress = GenerationProgress()
        
        # Current state
        self._current_chapter_idx = 0
        self._current_step_idx = 0
        
        # Mapping from scenes to quest elements
        self.scene_to_location: Dict[str, str] = {}
        self.scene_to_npc: Dict[str, str] = {}
        self.scene_to_enemy: Dict[str, str] = {}
        self.scene_to_step: Dict[str, str] = {}
        
        logger.info(f"QuestTracker initialized with {len(quest_spine.chapters)} chapters, "
                   f"{len(quest_spine.main_quest_steps)} quest steps")
    
    @property
    def current_chapter(self) -> Optional[Chapter]:
        """Get the current chapter being processed."""
        if self._current_chapter_idx < len(self.spine.chapters):
            return self.spine.chapters[self._current_chapter_idx]
        return None
    
    @property
    def current_step(self) -> Optional[QuestStep]:
        """Get the current quest step being processed."""
        if self._current_step_idx < len(self.spine.main_quest_steps):
            return self.spine.main_quest_steps[self._current_step_idx]
        return None
    
    def advance_chapter(self) -> bool:
        """
        Move to the next chapter.
        
        Returns:
            True if advanced, False if at end
        """
        if self._current_chapter_idx < len(self.spine.chapters) - 1:
            self._current_chapter_idx += 1
            logger.info(f"Advanced to chapter {self._current_chapter_idx + 1}: "
                       f"{self.current_chapter.title if self.current_chapter else 'END'}")
            return True
        return False
    
    def advance_step(self) -> bool:
        """
        Move to the next quest step.
        
        Returns:
            True if advanced, False if at end
        """
        if self._current_step_idx < len(self.spine.main_quest_steps) - 1:
            self._current_step_idx += 1
            current = self.current_step
            if current:
                logger.info(f"Advanced to quest step {self._current_step_idx + 1}: {current.title}")
            return True
        return False
    
    def get_context_for_current_step(self) -> QuestContext:
        """Get quest context for the current step."""
        step = self.current_step
        if step and step.location_id:
            return self.spine.get_context_for_location(step.location_id)
        elif self.current_chapter:
            return QuestContext(
                chapter_id=self.current_chapter.id,
                chapter_title=self.current_chapter.title,
                chapter_description=self.current_chapter.description
            )
        return QuestContext(
            chapter_id="unknown",
            chapter_title="Unknown",
            chapter_description=""
        )
    
    def get_locations_for_current_chapter(self) -> List[str]:
        """Get all location IDs for the current chapter."""
        if self.current_chapter:
            return self.current_chapter.location_ids
        return []
    
    def get_npcs_for_current_chapter(self) -> List[str]:
        """Get all NPC IDs for the current chapter."""
        if self.current_chapter:
            return self.current_chapter.character_ids
        return []
    
    def get_enemies_for_current_chapter(self) -> List[str]:
        """Get all enemy IDs for the current chapter."""
        if self.current_chapter:
            return self.current_chapter.enemy_ids
        return []
    
    def get_npcs_at_location(self, location_id: str) -> List[str]:
        """Get NPCs that should appear at a location."""
        npcs = []
        
        # Check current step
        step = self.spine.get_quest_step_for_location(location_id)
        if step:
            npcs.extend(step.required_npcs)
        
        # Check chapter
        chapter = self.spine.get_chapter_for_location(location_id)
        if chapter:
            for npc_id in chapter.character_ids:
                if npc_id not in npcs:
                    npcs.append(npc_id)
        
        return npcs
    
    def get_enemies_at_location(self, location_id: str) -> List[str]:
        """Get enemies that should appear at a location."""
        enemies = []
        
        # Check current step
        step = self.spine.get_quest_step_for_location(location_id)
        if step:
            enemies.extend(step.required_enemies)
        
        # Check chapter
        chapter = self.spine.get_chapter_for_location(location_id)
        if chapter:
            for enemy_id in chapter.enemy_ids:
                if enemy_id not in enemies:
                    enemies.append(enemy_id)
        
        return enemies
    
    def register_location_scenes(
        self,
        location_id: str,
        scene_ids: List[str],
        step_id: Optional[str] = None
    ) -> None:
        """
        Register generated scenes for a location.
        
        Args:
            location_id: The location these scenes are for
            scene_ids: List of generated scene IDs
            step_id: Optional quest step ID
        """
        self.progress.mark_location_processed(location_id, scene_ids)
        
        for scene_id in scene_ids:
            self.scene_to_location[scene_id] = location_id
            if step_id:
                self.scene_to_step[scene_id] = step_id
        
        logger.debug(f"Registered {len(scene_ids)} scenes for location {location_id}")
    
    def register_npc_dialogues(
        self,
        npc_id: str,
        dialogue_ids: List[str],
        location_id: Optional[str] = None
    ) -> None:
        """
        Register generated dialogue scenes for an NPC.
        
        Args:
            npc_id: The NPC these dialogues are for
            dialogue_ids: List of generated dialogue scene IDs
            location_id: Optional location where the NPC is
        """
        self.progress.mark_npc_processed(npc_id, dialogue_ids)
        
        for scene_id in dialogue_ids:
            self.scene_to_npc[scene_id] = npc_id
        
        logger.debug(f"Registered {len(dialogue_ids)} dialogues for NPC {npc_id}")
    
    def register_combat_encounters(
        self,
        enemy_id: str,
        combat_ids: List[str],
        location_id: Optional[str] = None
    ) -> None:
        """
        Register generated combat scenes for an enemy.
        
        Args:
            enemy_id: The enemy these combats are for
            combat_ids: List of generated combat scene IDs
            location_id: Optional location where combat occurs
        """
        self.progress.mark_enemy_processed(enemy_id, combat_ids)
        
        for scene_id in combat_ids:
            self.scene_to_enemy[scene_id] = enemy_id
        
        logger.debug(f"Registered {len(combat_ids)} combats for enemy {enemy_id}")
    
    def get_unprocessed_locations(self) -> List[str]:
        """Get locations that haven't been processed yet."""
        all_locations = self.spine.all_location_ids
        return [loc for loc in all_locations if loc not in self.progress.processed_locations]
    
    def get_unprocessed_npcs(self) -> List[str]:
        """Get NPCs that haven't been processed yet."""
        all_npcs = self.spine.all_character_ids
        return [npc for npc in all_npcs if npc not in self.progress.processed_npcs]
    
    def get_unprocessed_enemies(self) -> List[str]:
        """Get enemies that haven't been processed yet."""
        all_enemies = self.spine.all_enemy_ids
        return [enemy for enemy in all_enemies if enemy not in self.progress.processed_enemies]
    
    def get_progress_report(self) -> Dict[str, Any]:
        """Get a progress report for logging."""
        return {
            "current_chapter": self.current_chapter.title if self.current_chapter else "None",
            "current_step": self.current_step.title if self.current_step else "None",
            "chapters_total": len(self.spine.chapters),
            "steps_total": len(self.spine.main_quest_steps),
            "locations_processed": len(self.progress.processed_locations),
            "locations_total": len(self.spine.all_location_ids),
            "npcs_processed": len(self.progress.processed_npcs),
            "npcs_total": len(self.spine.all_character_ids),
            "enemies_processed": len(self.progress.processed_enemies),
            "enemies_total": len(self.spine.all_enemy_ids),
            "scenes_generated": (
                sum(len(v) for v in self.progress.location_scenes.values()) +
                sum(len(v) for v in self.progress.npc_dialogues.values()) +
                sum(len(v) for v in self.progress.combat_encounters.values())
            )
        }
    
    def is_complete(self) -> bool:
        """Check if all quest elements have been processed."""
        return (
            len(self.get_unprocessed_locations()) == 0 and
            len(self.get_unprocessed_npcs()) == 0 and
            len(self.get_unprocessed_enemies()) == 0
        )
    
    def get_linking_info(self) -> Dict[str, Any]:
        """
        Get information needed to link scenes together.
        
        Returns dict with:
        - location_to_first_scene: Map of location_id -> first scene ID
        - npc_to_entry_dialogue: Map of npc_id -> entry dialogue scene ID
        - enemy_to_combat_scene: Map of enemy_id -> combat scene ID
        - location_npcs: Map of location_id -> list of NPC IDs
        - location_enemies: Map of location_id -> list of enemy IDs
        """
        location_to_first_scene = {}
        for loc_id, scenes in self.progress.location_scenes.items():
            if scenes:
                location_to_first_scene[loc_id] = scenes[0]
        
        npc_to_entry_dialogue = {}
        for npc_id, dialogues in self.progress.npc_dialogues.items():
            if dialogues:
                npc_to_entry_dialogue[npc_id] = dialogues[0]
        
        enemy_to_combat_scene = {}
        for enemy_id, combats in self.progress.combat_encounters.items():
            if combats:
                enemy_to_combat_scene[enemy_id] = combats[0]
        
        # Build location -> NPCs mapping
        location_npcs = {}
        location_enemies = {}
        for chapter in self.spine.chapters:
            for loc_id in chapter.location_ids:
                if loc_id not in location_npcs:
                    location_npcs[loc_id] = []
                    location_enemies[loc_id] = []
                
                for npc_id in chapter.character_ids:
                    if npc_id not in location_npcs[loc_id]:
                        location_npcs[loc_id].append(npc_id)
                
                for enemy_id in chapter.enemy_ids:
                    if enemy_id not in location_enemies[loc_id]:
                        location_enemies[loc_id].append(enemy_id)
        
        return {
            "location_to_first_scene": location_to_first_scene,
            "npc_to_entry_dialogue": npc_to_entry_dialogue,
            "enemy_to_combat_scene": enemy_to_combat_scene,
            "location_npcs": location_npcs,
            "location_enemies": location_enemies
        }


