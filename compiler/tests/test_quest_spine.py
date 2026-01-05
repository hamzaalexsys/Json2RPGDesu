"""
Tests for the Quest Spine system.
"""

import pytest
from compiler.quest.spine import (
    QuestSpine,
    QuestStep,
    QuestObjective,
    Chapter,
    SubQuest,
    QuestContext,
    QuestStatus
)
from compiler.quest.tracker import QuestTracker, GenerationProgress


class TestQuestObjective:
    """Tests for QuestObjective."""
    
    def test_create_objective(self):
        """Test creating a quest objective."""
        obj = QuestObjective(
            id="obj_1",
            description="Find the ancient sword",
            is_optional=False,
            required_entity_ids=["sword_ancient"],
            required_location_id="cave_entrance"
        )
        
        assert obj.id == "obj_1"
        assert obj.description == "Find the ancient sword"
        assert not obj.is_optional
        assert "sword_ancient" in obj.required_entity_ids
        assert obj.required_location_id == "cave_entrance"
    
    def test_objective_to_dict(self):
        """Test serialization to dict."""
        obj = QuestObjective(
            id="obj_1",
            description="Test objective",
            is_optional=True,
            source_chunk_ids=["chunk_1", "chunk_2"]
        )
        
        data = obj.to_dict()
        assert data["id"] == "obj_1"
        assert data["description"] == "Test objective"
        assert data["is_optional"] is True
        assert len(data["source_chunk_ids"]) == 2


class TestQuestStep:
    """Tests for QuestStep."""
    
    def test_create_step(self):
        """Test creating a quest step."""
        step = QuestStep(
            id="step_1",
            title="Enter the Cave",
            description="Begin exploring the mysterious cave",
            chapter_id="chapter_1",
            location_id="cave_entrance",
            required_npcs=["guide_marcus"],
            required_enemies=["cave_spider"]
        )
        
        assert step.id == "step_1"
        assert step.title == "Enter the Cave"
        assert step.chapter_id == "chapter_1"
        assert step.location_id == "cave_entrance"
        assert "guide_marcus" in step.required_npcs
        assert "cave_spider" in step.required_enemies
    
    def test_step_to_dict(self):
        """Test serialization."""
        step = QuestStep(
            id="step_1",
            title="Test Step",
            description="Description",
            chapter_id="ch1",
            status=QuestStatus.IN_PROGRESS
        )
        
        data = step.to_dict()
        assert data["id"] == "step_1"
        assert data["status"] == "in_progress"
    
    def test_step_from_dict(self):
        """Test deserialization."""
        data = {
            "id": "step_2",
            "title": "Step Two",
            "description": "Second step",
            "chapter_id": "ch1",
            "status": "completed",
            "required_npcs": ["npc_1"]
        }
        
        step = QuestStep.from_dict(data)
        assert step.id == "step_2"
        assert step.status == QuestStatus.COMPLETED
        assert "npc_1" in step.required_npcs


class TestChapter:
    """Tests for Chapter."""
    
    def test_create_chapter(self):
        """Test creating a chapter."""
        chapter = Chapter(
            id="chapter_1",
            title="The Beginning",
            description="Where our story starts",
            sequence_order=1,
            location_ids=["village", "forest"],
            character_ids=["hero", "mentor"],
            enemy_ids=["wolf"]
        )
        
        assert chapter.id == "chapter_1"
        assert chapter.title == "The Beginning"
        assert chapter.sequence_order == 1
        assert "village" in chapter.location_ids
        assert "hero" in chapter.character_ids
        assert "wolf" in chapter.enemy_ids
    
    def test_chapter_to_dict(self):
        """Test serialization."""
        chapter = Chapter(
            id="ch1",
            title="Test",
            description="Desc",
            sequence_order=1,
            source_chunk_ids=["c1", "c2", "c3"]
        )
        
        data = chapter.to_dict()
        assert data["id"] == "ch1"
        assert len(data["source_chunk_ids"]) == 3
    
    def test_chapter_from_dict(self):
        """Test deserialization."""
        data = {
            "id": "ch2",
            "title": "Chapter Two",
            "description": "The middle",
            "sequence_order": 2,
            "locations": ["castle"],  # Test alias
            "characters": ["king"]    # Test alias
        }
        
        chapter = Chapter.from_dict(data)
        assert chapter.id == "ch2"
        assert "castle" in chapter.location_ids
        assert "king" in chapter.character_ids


class TestQuestContext:
    """Tests for QuestContext."""
    
    def test_create_context(self):
        """Test creating quest context."""
        ctx = QuestContext(
            chapter_id="ch1",
            chapter_title="The Forest",
            chapter_description="A dark and mysterious forest",
            quest_step_id="step_1",
            quest_step_title="Find the path",
            objectives=["Locate the hidden trail", "Avoid the wolves"],
            expected_npcs=["woodsman"],
            expected_enemies=["wolf_pack"]
        )
        
        assert ctx.chapter_id == "ch1"
        assert ctx.chapter_title == "The Forest"
        assert len(ctx.objectives) == 2
        assert "woodsman" in ctx.expected_npcs
    
    def test_to_prompt_section(self):
        """Test generating prompt section."""
        ctx = QuestContext(
            chapter_id="ch1",
            chapter_title="The Forest",
            chapter_description="Dark forest",
            objectives=["Find path", "Survive"],
            expected_npcs=["guide"],
            expected_enemies=["wolf"],
            previous_location_id="village",
            next_location_id="cave"
        )
        
        prompt = ctx.to_prompt_section()
        
        assert "CHAPTER: The Forest" in prompt
        assert "OBJECTIVES:" in prompt
        assert "Find path" in prompt
        assert "EXPECTED NPCs: guide" in prompt
        assert "EXPECTED ENEMIES: wolf" in prompt
        assert "CAME FROM: village" in prompt
        assert "LEADS TO: cave" in prompt


class TestQuestSpine:
    """Tests for QuestSpine."""
    
    def test_create_empty_spine(self):
        """Test creating empty quest spine."""
        spine = QuestSpine(title="Test Story")
        
        assert spine.title == "Test Story"
        assert len(spine.chapters) == 0
        assert len(spine.main_quest_steps) == 0
    
    def test_add_chapters(self):
        """Test adding chapters."""
        spine = QuestSpine(title="Adventure")
        
        ch1 = Chapter(id="ch1", title="Start", description="", sequence_order=1,
                     location_ids=["village"])
        ch2 = Chapter(id="ch2", title="Middle", description="", sequence_order=2,
                     location_ids=["forest"])
        
        spine.chapters = [ch1, ch2]
        
        assert len(spine.chapters) == 2
    
    def test_get_chapter_for_location(self):
        """Test finding chapter by location."""
        spine = QuestSpine(title="Test")
        
        ch1 = Chapter(id="ch1", title="Start", description="", sequence_order=1,
                     location_ids=["village", "farm"])
        ch2 = Chapter(id="ch2", title="Journey", description="", sequence_order=2,
                     location_ids=["forest", "river"])
        
        spine.chapters = [ch1, ch2]
        
        result = spine.get_chapter_for_location("forest")
        assert result is not None
        assert result.id == "ch2"
        
        result = spine.get_chapter_for_location("unknown")
        assert result is None
    
    def test_get_context_for_location(self):
        """Test getting quest context for location."""
        spine = QuestSpine(title="Test")
        
        ch1 = Chapter(
            id="ch1", title="Village Life", description="A peaceful village",
            sequence_order=1, location_ids=["village"],
            character_ids=["elder"], enemy_ids=[]
        )
        
        step1 = QuestStep(
            id="main_quest_ch1", title="Village Life", description="",
            chapter_id="ch1", location_id="village",
            objectives=[QuestObjective(id="obj1", description="Talk to elder")]
        )
        
        spine.chapters = [ch1]
        spine.main_quest_steps = [step1]
        
        ctx = spine.get_context_for_location("village")
        
        assert ctx.chapter_id == "ch1"
        assert ctx.chapter_title == "Village Life"
        assert "elder" in ctx.expected_npcs
    
    def test_chunk_assignment(self):
        """Test assigning chunks to chapters."""
        spine = QuestSpine(title="Test")
        
        ch1 = Chapter(id="ch1", title="Start", description="", sequence_order=1)
        spine.chapters = [ch1]
        
        spine.assign_chunks_to_chapter(["chunk_1", "chunk_2"], "ch1")
        
        assert "chunk_1" in spine.assigned_chunk_ids
        assert spine.chunk_to_chapter["chunk_1"] == "ch1"
        assert spine.chunk_to_chapter["chunk_2"] == "ch1"
    
    def test_coverage_stats(self):
        """Test coverage statistics."""
        spine = QuestSpine(title="Test")
        
        spine.assign_chunks_to_chapter(["c1", "c2", "c3"], "ch1")
        
        all_chunks = ["c1", "c2", "c3", "c4", "c5"]
        stats = spine.get_coverage_stats(all_chunks)
        
        assert stats["total_chunks"] == 5
        assert stats["assigned_chunks"] == 3
        assert stats["unassigned_chunks"] == 2
        assert stats["coverage_percent"] == 60.0
    
    def test_to_dict_and_back(self):
        """Test serialization round-trip."""
        spine = QuestSpine(title="Adventure")
        
        ch1 = Chapter(id="ch1", title="Start", description="Beginning",
                     sequence_order=1, location_ids=["village"])
        spine.chapters = [ch1]
        spine.all_location_ids.add("village")
        
        data = spine.to_dict()
        
        restored = QuestSpine.from_dict(data)
        
        assert restored.title == "Adventure"
        assert len(restored.chapters) == 1
        assert restored.chapters[0].id == "ch1"


class TestQuestTracker:
    """Tests for QuestTracker."""
    
    def create_sample_spine(self) -> QuestSpine:
        """Create a sample spine for testing."""
        spine = QuestSpine(title="Test")
        
        ch1 = Chapter(id="ch1", title="Chapter 1", description="",
                     sequence_order=1, location_ids=["loc1"],
                     character_ids=["npc1"], enemy_ids=["enemy1"])
        ch2 = Chapter(id="ch2", title="Chapter 2", description="",
                     sequence_order=2, location_ids=["loc2"])
        
        spine.chapters = [ch1, ch2]
        spine.all_location_ids = {"loc1", "loc2"}
        spine.all_character_ids = {"npc1"}
        spine.all_enemy_ids = {"enemy1"}
        
        step1 = QuestStep(id="step1", title="Step 1", description="",
                         chapter_id="ch1", location_id="loc1")
        step2 = QuestStep(id="step2", title="Step 2", description="",
                         chapter_id="ch2", location_id="loc2")
        
        spine.main_quest_steps = [step1, step2]
        
        return spine
    
    def test_create_tracker(self):
        """Test creating a quest tracker."""
        spine = self.create_sample_spine()
        tracker = QuestTracker(spine)
        
        assert tracker.current_chapter is not None
        assert tracker.current_chapter.id == "ch1"
        assert tracker.current_step is not None
        assert tracker.current_step.id == "step1"
    
    def test_advance_chapter(self):
        """Test advancing to next chapter."""
        spine = self.create_sample_spine()
        tracker = QuestTracker(spine)
        
        assert tracker.current_chapter.id == "ch1"
        
        advanced = tracker.advance_chapter()
        assert advanced is True
        assert tracker.current_chapter.id == "ch2"
        
        advanced = tracker.advance_chapter()
        assert advanced is False  # No more chapters
    
    def test_register_location_scenes(self):
        """Test registering generated scenes."""
        spine = self.create_sample_spine()
        tracker = QuestTracker(spine)
        
        tracker.register_location_scenes("loc1", ["loc1_main", "loc1_sub"])
        
        assert "loc1" in tracker.progress.processed_locations
        assert tracker.progress.get_first_scene_for_location("loc1") == "loc1_main"
    
    def test_register_npc_dialogues(self):
        """Test registering NPC dialogue scenes."""
        spine = self.create_sample_spine()
        tracker = QuestTracker(spine)
        
        tracker.register_npc_dialogues("npc1", ["dialogue_npc1_greeting", "dialogue_npc1_quest"])
        
        assert "npc1" in tracker.progress.processed_npcs
        assert tracker.progress.get_dialogue_entry_for_npc("npc1") == "dialogue_npc1_greeting"
    
    def test_get_unprocessed(self):
        """Test getting unprocessed entities."""
        spine = self.create_sample_spine()
        tracker = QuestTracker(spine)
        
        assert "loc1" in tracker.get_unprocessed_locations()
        assert "npc1" in tracker.get_unprocessed_npcs()
        assert "enemy1" in tracker.get_unprocessed_enemies()
        
        tracker.register_location_scenes("loc1", ["scene1"])
        assert "loc1" not in tracker.get_unprocessed_locations()
    
    def test_is_complete(self):
        """Test completion check."""
        spine = self.create_sample_spine()
        tracker = QuestTracker(spine)
        
        assert not tracker.is_complete()
        
        tracker.register_location_scenes("loc1", ["s1"])
        tracker.register_location_scenes("loc2", ["s2"])
        tracker.register_npc_dialogues("npc1", ["d1"])
        tracker.register_combat_encounters("enemy1", ["c1"])
        
        assert tracker.is_complete()
    
    def test_progress_report(self):
        """Test getting progress report."""
        spine = self.create_sample_spine()
        tracker = QuestTracker(spine)
        
        tracker.register_location_scenes("loc1", ["s1", "s2"])
        
        report = tracker.get_progress_report()
        
        assert report["current_chapter"] == "Chapter 1"
        assert report["locations_processed"] == 1
        assert report["locations_total"] == 2
        assert report["scenes_generated"] == 2
    
    def test_linking_info(self):
        """Test getting linking information."""
        spine = self.create_sample_spine()
        tracker = QuestTracker(spine)
        
        tracker.register_location_scenes("loc1", ["loc1_main"])
        tracker.register_npc_dialogues("npc1", ["dialogue_npc1_greeting"])
        tracker.register_combat_encounters("enemy1", ["combat_enemy1"])
        
        info = tracker.get_linking_info()
        
        assert info["location_to_first_scene"]["loc1"] == "loc1_main"
        assert info["npc_to_entry_dialogue"]["npc1"] == "dialogue_npc1_greeting"
        assert info["enemy_to_combat_scene"]["enemy1"] == "combat_enemy1"


class TestGenerationProgress:
    """Tests for GenerationProgress."""
    
    def test_mark_location_processed(self):
        """Test marking location as processed."""
        progress = GenerationProgress()
        
        progress.mark_location_processed("village", ["village_main", "village_shop"])
        
        assert "village" in progress.processed_locations
        assert progress.location_scenes["village"] == ["village_main", "village_shop"]
    
    def test_get_first_scene_for_location(self):
        """Test getting first scene for location."""
        progress = GenerationProgress()
        
        progress.mark_location_processed("forest", ["forest_entrance", "forest_deep"])
        
        assert progress.get_first_scene_for_location("forest") == "forest_entrance"
        assert progress.get_first_scene_for_location("unknown") is None


