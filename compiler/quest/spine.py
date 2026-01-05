"""
Quest Spine Data Structures.

Defines the quest structure extracted from the narrative,
including chapters, main quests, subquests, and objectives.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Set
from enum import Enum


class QuestStatus(Enum):
    """Status of a quest or quest step."""
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    OPTIONAL = "optional"


@dataclass
class QuestObjective:
    """A single objective within a quest."""
    id: str
    description: str
    is_optional: bool = False
    completed: bool = False
    
    # What entities/actions are needed
    required_entity_ids: List[str] = field(default_factory=list)
    required_location_id: Optional[str] = None
    required_item_ids: List[str] = field(default_factory=list)
    
    # Source tracking
    source_chunk_ids: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "description": self.description,
            "is_optional": self.is_optional,
            "completed": self.completed,
            "required_entity_ids": self.required_entity_ids,
            "required_location_id": self.required_location_id,
            "required_item_ids": self.required_item_ids,
            "source_chunk_ids": self.source_chunk_ids
        }


@dataclass
class QuestStep:
    """A single step in the quest progression."""
    id: str
    title: str
    description: str
    chapter_id: str
    
    # Objectives for this step
    objectives: List[QuestObjective] = field(default_factory=list)
    
    # Required entities for this step
    required_npcs: List[str] = field(default_factory=list)
    required_enemies: List[str] = field(default_factory=list)
    required_items: List[str] = field(default_factory=list)
    
    # Location where this step takes place
    location_id: Optional[str] = None
    
    # Source material tracking - ALL chunks relevant to this step
    source_chunk_ids: List[str] = field(default_factory=list)
    
    # Quest flow
    next_step_id: Optional[str] = None
    branch_step_ids: List[str] = field(default_factory=list)  # Subquest branches
    
    # Status
    status: QuestStatus = QuestStatus.NOT_STARTED
    sequence_order: int = 0
    is_optional: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "chapter_id": self.chapter_id,
            "objectives": [o.to_dict() for o in self.objectives],
            "required_npcs": self.required_npcs,
            "required_enemies": self.required_enemies,
            "required_items": self.required_items,
            "location_id": self.location_id,
            "source_chunk_ids": self.source_chunk_ids,
            "next_step_id": self.next_step_id,
            "branch_step_ids": self.branch_step_ids,
            "status": self.status.value,
            "sequence_order": self.sequence_order,
            "is_optional": self.is_optional
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "QuestStep":
        objectives = [
            QuestObjective(**obj) if isinstance(obj, dict) else obj
            for obj in data.get("objectives", [])
        ]
        status = QuestStatus(data.get("status", "not_started"))
        return cls(
            id=data["id"],
            title=data.get("title", ""),
            description=data.get("description", ""),
            chapter_id=data.get("chapter_id", ""),
            objectives=objectives,
            required_npcs=data.get("required_npcs", []),
            required_enemies=data.get("required_enemies", []),
            required_items=data.get("required_items", []),
            location_id=data.get("location_id"),
            source_chunk_ids=data.get("source_chunk_ids", []),
            next_step_id=data.get("next_step_id"),
            branch_step_ids=data.get("branch_step_ids", []),
            status=status,
            sequence_order=data.get("sequence_order", 0),
            is_optional=data.get("is_optional", False)
        )


@dataclass
class SubQuest:
    """A side quest or optional quest branch."""
    id: str
    title: str
    description: str
    
    # Steps in this subquest
    steps: List[QuestStep] = field(default_factory=list)
    
    # When can this be triggered
    trigger_chapter_id: Optional[str] = None
    trigger_location_id: Optional[str] = None
    trigger_npc_id: Optional[str] = None
    
    # Source tracking
    source_chunk_ids: List[str] = field(default_factory=list)
    
    # Status
    status: QuestStatus = QuestStatus.NOT_STARTED
    is_completed: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "steps": [s.to_dict() for s in self.steps],
            "trigger_chapter_id": self.trigger_chapter_id,
            "trigger_location_id": self.trigger_location_id,
            "trigger_npc_id": self.trigger_npc_id,
            "source_chunk_ids": self.source_chunk_ids,
            "status": self.status.value,
            "is_completed": self.is_completed
        }


@dataclass
class Chapter:
    """A chapter/act in the story."""
    id: str
    title: str
    description: str
    sequence_order: int
    
    # Locations in this chapter
    location_ids: List[str] = field(default_factory=list)
    
    # Characters introduced/featured
    character_ids: List[str] = field(default_factory=list)
    
    # Enemies encountered
    enemy_ids: List[str] = field(default_factory=list)
    
    # Key items
    key_item_ids: List[str] = field(default_factory=list)
    
    # Quest steps in this chapter
    quest_step_ids: List[str] = field(default_factory=list)
    
    # Subquests available in this chapter
    subquest_ids: List[str] = field(default_factory=list)
    
    # Source material - ALL chunk IDs for this chapter
    source_chunk_ids: List[str] = field(default_factory=list)
    
    # Summary generated from source
    summary: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "sequence_order": self.sequence_order,
            "location_ids": self.location_ids,
            "character_ids": self.character_ids,
            "enemy_ids": self.enemy_ids,
            "key_item_ids": self.key_item_ids,
            "quest_step_ids": self.quest_step_ids,
            "subquest_ids": self.subquest_ids,
            "source_chunk_ids": self.source_chunk_ids,
            "summary": self.summary
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Chapter":
        return cls(
            id=data["id"],
            title=data.get("title", ""),
            description=data.get("description", ""),
            sequence_order=data.get("sequence_order", 0),
            location_ids=data.get("location_ids", data.get("locations", [])),
            character_ids=data.get("character_ids", data.get("characters", [])),
            enemy_ids=data.get("enemy_ids", []),
            key_item_ids=data.get("key_item_ids", data.get("key_items", [])),
            quest_step_ids=data.get("quest_step_ids", []),
            subquest_ids=data.get("subquest_ids", []),
            source_chunk_ids=data.get("source_chunk_ids", []),
            summary=data.get("summary", "")
        )


@dataclass
class QuestContext:
    """
    Context information passed to agents about the current quest state.
    
    This is what each agent receives to understand WHERE in the story
    they are generating content for.
    """
    chapter_id: str
    chapter_title: str
    chapter_description: str
    
    # Current quest step
    quest_step_id: Optional[str] = None
    quest_step_title: Optional[str] = None
    
    # Objectives for this context
    objectives: List[str] = field(default_factory=list)
    
    # What comes before and after
    previous_location_id: Optional[str] = None
    next_location_id: Optional[str] = None
    
    # NPCs and enemies expected in this context
    expected_npcs: List[str] = field(default_factory=list)
    expected_enemies: List[str] = field(default_factory=list)
    expected_items: List[str] = field(default_factory=list)
    
    # All chunk IDs relevant to this context
    relevant_chunk_ids: List[str] = field(default_factory=list)
    
    def to_prompt_section(self) -> str:
        """Generate a prompt section describing the quest context."""
        lines = [
            f"CHAPTER: {self.chapter_title}",
            f"Chapter Description: {self.chapter_description}",
        ]
        
        if self.quest_step_title:
            lines.append(f"CURRENT QUEST: {self.quest_step_title}")
        
        if self.objectives:
            lines.append("OBJECTIVES:")
            for obj in self.objectives:
                lines.append(f"  - {obj}")
        
        if self.expected_npcs:
            lines.append(f"EXPECTED NPCs: {', '.join(self.expected_npcs)}")
        
        if self.expected_enemies:
            lines.append(f"EXPECTED ENEMIES: {', '.join(self.expected_enemies)}")
        
        if self.expected_items:
            lines.append(f"KEY ITEMS: {', '.join(self.expected_items)}")
        
        if self.previous_location_id:
            lines.append(f"CAME FROM: {self.previous_location_id}")
        
        if self.next_location_id:
            lines.append(f"LEADS TO: {self.next_location_id}")
        
        return "\n".join(lines)


@dataclass
class QuestSpine:
    """
    The complete quest structure for the story.
    
    This is the "spine" that holds the entire narrative together,
    tracking chapters, main quest progression, and side quests.
    """
    title: str
    
    # Chapter progression
    chapters: List[Chapter] = field(default_factory=list)
    
    # Main quest line (ordered list of steps)
    main_quest_steps: List[QuestStep] = field(default_factory=list)
    
    # Side quests by ID
    side_quests: Dict[str, SubQuest] = field(default_factory=dict)
    
    # Entity tracking across the spine
    all_location_ids: Set[str] = field(default_factory=set)
    all_character_ids: Set[str] = field(default_factory=set)
    all_enemy_ids: Set[str] = field(default_factory=set)
    all_item_ids: Set[str] = field(default_factory=set)
    
    # Chunk assignment tracking
    chunk_to_chapter: Dict[str, str] = field(default_factory=dict)
    chunk_to_step: Dict[str, str] = field(default_factory=dict)
    
    # Coverage tracking
    assigned_chunk_ids: Set[str] = field(default_factory=set)
    
    def get_chapter(self, chapter_id: str) -> Optional[Chapter]:
        """Get a chapter by ID."""
        for chapter in self.chapters:
            if chapter.id == chapter_id:
                return chapter
        return None
    
    def get_chapter_for_location(self, location_id: str) -> Optional[Chapter]:
        """Find which chapter a location belongs to."""
        for chapter in self.chapters:
            if location_id in chapter.location_ids:
                return chapter
        return None
    
    def get_quest_step(self, step_id: str) -> Optional[QuestStep]:
        """Get a quest step by ID."""
        for step in self.main_quest_steps:
            if step.id == step_id:
                return step
        # Also check subquests
        for subquest in self.side_quests.values():
            for step in subquest.steps:
                if step.id == step_id:
                    return step
        return None
    
    def get_quest_step_for_location(self, location_id: str) -> Optional[QuestStep]:
        """Find the main quest step for a location."""
        for step in self.main_quest_steps:
            if step.location_id == location_id:
                return step
        return None
    
    def get_context_for_location(self, location_id: str) -> QuestContext:
        """
        Generate full quest context for a location.
        
        This is the key method that agents use to understand
        WHERE in the story they are generating content.
        """
        chapter = self.get_chapter_for_location(location_id)
        quest_step = self.get_quest_step_for_location(location_id)
        
        if not chapter:
            # Default context if location not found
            return QuestContext(
                chapter_id="unknown",
                chapter_title="Unknown Chapter",
                chapter_description="No chapter context available"
            )
        
        # Find previous and next locations
        prev_loc = None
        next_loc = None
        loc_idx = chapter.location_ids.index(location_id) if location_id in chapter.location_ids else -1
        if loc_idx > 0:
            prev_loc = chapter.location_ids[loc_idx - 1]
        if loc_idx >= 0 and loc_idx < len(chapter.location_ids) - 1:
            next_loc = chapter.location_ids[loc_idx + 1]
        
        # Build objectives list
        objectives = []
        if quest_step:
            objectives = [obj.description for obj in quest_step.objectives]
        
        # Get expected entities at this location
        expected_npcs = [npc for npc in chapter.character_ids]
        expected_enemies = [enemy for enemy in chapter.enemy_ids]
        expected_items = [item for item in chapter.key_item_ids]
        
        if quest_step:
            expected_npcs = quest_step.required_npcs or expected_npcs
            expected_enemies = quest_step.required_enemies or expected_enemies
            expected_items = quest_step.required_items or expected_items
        
        # Get relevant chunk IDs
        relevant_chunks = list(chapter.source_chunk_ids)
        if quest_step:
            relevant_chunks.extend(quest_step.source_chunk_ids)
        
        return QuestContext(
            chapter_id=chapter.id,
            chapter_title=chapter.title,
            chapter_description=chapter.description,
            quest_step_id=quest_step.id if quest_step else None,
            quest_step_title=quest_step.title if quest_step else None,
            objectives=objectives,
            previous_location_id=prev_loc,
            next_location_id=next_loc,
            expected_npcs=expected_npcs,
            expected_enemies=expected_enemies,
            expected_items=expected_items,
            relevant_chunk_ids=list(set(relevant_chunks))
        )
    
    def get_context_for_character(self, character_id: str) -> QuestContext:
        """Generate quest context for an NPC."""
        # Find which chapter(s) this character appears in
        for chapter in self.chapters:
            if character_id in chapter.character_ids:
                # Find the location where this character is
                location_id = chapter.location_ids[0] if chapter.location_ids else None
                context = self.get_context_for_location(location_id) if location_id else QuestContext(
                    chapter_id=chapter.id,
                    chapter_title=chapter.title,
                    chapter_description=chapter.description
                )
                context.relevant_chunk_ids = list(chapter.source_chunk_ids)
                return context
        
        return QuestContext(
            chapter_id="unknown",
            chapter_title="Unknown",
            chapter_description=""
        )
    
    def get_chunks_for_entity(self, entity_id: str, entity_type: str) -> List[str]:
        """Get all chunk IDs related to an entity."""
        chunks = set()
        
        for chapter in self.chapters:
            if entity_type == "location" and entity_id in chapter.location_ids:
                chunks.update(chapter.source_chunk_ids)
            elif entity_type == "character" and entity_id in chapter.character_ids:
                chunks.update(chapter.source_chunk_ids)
            elif entity_type == "enemy" and entity_id in chapter.enemy_ids:
                chunks.update(chapter.source_chunk_ids)
            elif entity_type == "item" and entity_id in chapter.key_item_ids:
                chunks.update(chapter.source_chunk_ids)
        
        for step in self.main_quest_steps:
            if entity_type == "location" and step.location_id == entity_id:
                chunks.update(step.source_chunk_ids)
            elif entity_type == "character" and entity_id in step.required_npcs:
                chunks.update(step.source_chunk_ids)
            elif entity_type == "enemy" and entity_id in step.required_enemies:
                chunks.update(step.source_chunk_ids)
        
        return list(chunks)
    
    def assign_chunks_to_chapter(self, chunk_ids: List[str], chapter_id: str) -> None:
        """Assign chunks to a chapter."""
        for chunk_id in chunk_ids:
            self.chunk_to_chapter[chunk_id] = chapter_id
            self.assigned_chunk_ids.add(chunk_id)
    
    def assign_chunks_to_step(self, chunk_ids: List[str], step_id: str) -> None:
        """Assign chunks to a quest step."""
        for chunk_id in chunk_ids:
            self.chunk_to_step[chunk_id] = step_id
            self.assigned_chunk_ids.add(chunk_id)
    
    def get_unassigned_chunks(self, all_chunk_ids: List[str]) -> List[str]:
        """Get chunks that haven't been assigned to any chapter/step."""
        return [cid for cid in all_chunk_ids if cid not in self.assigned_chunk_ids]
    
    def get_coverage_stats(self, all_chunk_ids: List[str]) -> Dict[str, Any]:
        """Get coverage statistics."""
        total = len(all_chunk_ids)
        assigned = len(self.assigned_chunk_ids)
        unassigned = total - assigned
        
        return {
            "total_chunks": total,
            "assigned_chunks": assigned,
            "unassigned_chunks": unassigned,
            "coverage_percent": (assigned / total * 100) if total > 0 else 0,
            "chapters_with_chunks": sum(1 for c in self.chapters if c.source_chunk_ids),
            "steps_with_chunks": sum(1 for s in self.main_quest_steps if s.source_chunk_ids)
        }
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "title": self.title,
            "chapters": [c.to_dict() for c in self.chapters],
            "main_quest_steps": [s.to_dict() for s in self.main_quest_steps],
            "side_quests": {k: v.to_dict() for k, v in self.side_quests.items()},
            "all_location_ids": list(self.all_location_ids),
            "all_character_ids": list(self.all_character_ids),
            "all_enemy_ids": list(self.all_enemy_ids),
            "all_item_ids": list(self.all_item_ids),
            "chunk_to_chapter": self.chunk_to_chapter,
            "chunk_to_step": self.chunk_to_step
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "QuestSpine":
        """Deserialize from dictionary."""
        chapters = [Chapter.from_dict(c) for c in data.get("chapters", [])]
        main_quest_steps = [QuestStep.from_dict(s) for s in data.get("main_quest_steps", [])]
        
        return cls(
            title=data.get("title", "Unknown"),
            chapters=chapters,
            main_quest_steps=main_quest_steps,
            side_quests={},  # TODO: Deserialize side quests
            all_location_ids=set(data.get("all_location_ids", [])),
            all_character_ids=set(data.get("all_character_ids", [])),
            all_enemy_ids=set(data.get("all_enemy_ids", [])),
            all_item_ids=set(data.get("all_item_ids", [])),
            chunk_to_chapter=data.get("chunk_to_chapter", {}),
            chunk_to_step=data.get("chunk_to_step", {})
        )
    
    @classmethod
    def from_narrative_result(
        cls,
        narrative_data: Dict[str, Any],
        entities: List[Dict[str, Any]],
        chunks: List[Dict[str, Any]]
    ) -> "QuestSpine":
        """
        Create a QuestSpine from narrative architect output.
        
        This is the main factory method used by the orchestrator.
        """
        spine = cls(title=narrative_data.get("title", "Unknown Story"))
        
        # Extract all entity IDs by type
        for entity in entities:
            entity_type = entity.get("type", "concept")
            entity_id = entity.get("id", "")
            
            if entity_type == "location":
                spine.all_location_ids.add(entity_id)
            elif entity_type == "character":
                spine.all_character_ids.add(entity_id)
            elif entity_type == "enemy":
                spine.all_enemy_ids.add(entity_id)
            elif entity_type == "item":
                spine.all_item_ids.add(entity_id)
        
        # Build chapters
        for i, chapter_data in enumerate(narrative_data.get("chapters", [])):
            chapter = Chapter.from_dict({
                **chapter_data,
                "sequence_order": i + 1
            })
            spine.chapters.append(chapter)
        
        # Build main quest steps from chapters
        for i, chapter in enumerate(spine.chapters):
            step = QuestStep(
                id=f"main_quest_{chapter.id}",
                title=chapter.title,
                description=chapter.description,
                chapter_id=chapter.id,
                location_id=chapter.location_ids[0] if chapter.location_ids else None,
                required_npcs=chapter.character_ids,
                required_enemies=chapter.enemy_ids,
                required_items=chapter.key_item_ids,
                sequence_order=i + 1,
                next_step_id=f"main_quest_{spine.chapters[i+1].id}" if i < len(spine.chapters) - 1 else None
            )
            spine.main_quest_steps.append(step)
            chapter.quest_step_ids.append(step.id)
        
        # Assign chunks to chapters based on content matching
        # This is a simple assignment - the context distributor does better matching
        chunks_per_chapter = len(chunks) // max(len(spine.chapters), 1)
        for i, chapter in enumerate(spine.chapters):
            start_idx = i * chunks_per_chapter
            end_idx = start_idx + chunks_per_chapter if i < len(spine.chapters) - 1 else len(chunks)
            chapter_chunks = [c["id"] for c in chunks[start_idx:end_idx]]
            chapter.source_chunk_ids = chapter_chunks
            spine.assign_chunks_to_chapter(chapter_chunks, chapter.id)
        
        return spine


