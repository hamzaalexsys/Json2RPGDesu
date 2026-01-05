"""
Tests for the Context Distribution system.
"""

import pytest
from compiler.context.chunk_index import ChunkIndex, ChunkMatch
from compiler.context.distributor import ContextDistributor, EntityContext, LocationContext


class TestChunkIndex:
    """Tests for ChunkIndex."""
    
    def create_sample_chunks(self):
        """Create sample chunks for testing."""
        return [
            {"id": "chunk_1", "content": "The ancient forest is dark and mysterious. Marcus the guide knows every path."},
            {"id": "chunk_2", "content": "In the village, Elder Sarah speaks of the ancient curse."},
            {"id": "chunk_3", "content": "The dark wolf stalks its prey in the ancient forest."},
            {"id": "chunk_4", "content": "Marcus tells stories of the old kingdom by the fire."},
            {"id": "chunk_5", "content": "The village square is peaceful in the morning light."}
        ]
    
    def create_sample_entities(self):
        """Create sample entities for testing."""
        return [
            {"id": "ancient_forest", "name": "Ancient Forest", "type": "location", "aliases": ["dark forest"]},
            {"id": "village", "name": "Village", "type": "location", "aliases": ["town"]},
            {"id": "marcus", "name": "Marcus", "type": "character", "aliases": ["the guide"]},
            {"id": "elder_sarah", "name": "Elder Sarah", "type": "character", "aliases": ["Sarah"]},
            {"id": "dark_wolf", "name": "Dark Wolf", "type": "enemy", "aliases": ["wolf"]}
        ]
    
    def test_build_index(self):
        """Test building the chunk index."""
        index = ChunkIndex()
        chunks = self.create_sample_chunks()
        entities = self.create_sample_entities()
        
        index.build_index(chunks, entities)
        
        assert index._is_built
        assert len(index.all_chunks) == 5
        assert len(index.entity_to_chunks) > 0
    
    def test_get_chunks_for_entity(self):
        """Test getting chunks for an entity."""
        index = ChunkIndex()
        chunks = self.create_sample_chunks()
        entities = self.create_sample_entities()
        
        index.build_index(chunks, entities)
        
        # Marcus appears in chunks 1 and 4
        marcus_chunks = index.get_chunks_for_entity("marcus")
        assert len(marcus_chunks) == 2
        
        # Ancient forest appears in chunks 1 and 3
        forest_chunks = index.get_chunks_for_location("ancient_forest")
        assert len(forest_chunks) >= 2
    
    def test_get_chunks_by_type(self):
        """Test getting chunks by entity type."""
        index = ChunkIndex()
        chunks = self.create_sample_chunks()
        entities = self.create_sample_entities()
        
        index.build_index(chunks, entities)
        
        # Test location chunks
        forest_chunks = index.get_chunks_for_location("ancient_forest")
        assert len(forest_chunks) >= 2
        
        # Test character chunks
        marcus_chunks = index.get_chunks_for_character("marcus")
        assert len(marcus_chunks) == 2
        
        # Test enemy chunks
        wolf_chunks = index.get_chunks_for_enemy("dark_wolf")
        assert len(wolf_chunks) >= 1
    
    def test_alias_matching(self):
        """Test that aliases are matched."""
        index = ChunkIndex()
        chunks = [
            {"id": "c1", "content": "The guide led us through the forest."},
            {"id": "c2", "content": "Marcus is wise."}
        ]
        entities = [
            {"id": "marcus", "name": "Marcus", "type": "character", "aliases": ["the guide"]}
        ]
        
        index.build_index(chunks, entities)
        
        marcus_chunks = index.get_chunks_for_entity("marcus")
        # Should match both "Marcus" and "the guide"
        assert len(marcus_chunks) == 2
    
    def test_get_entities_in_chunk(self):
        """Test finding entities mentioned in a chunk."""
        index = ChunkIndex()
        chunks = self.create_sample_chunks()
        entities = self.create_sample_entities()
        
        index.build_index(chunks, entities)
        
        # Chunk 1 mentions ancient forest and Marcus
        entities_in_c1 = index.get_entities_in_chunk("chunk_1")
        assert "ancient_forest" in entities_in_c1
        assert "marcus" in entities_in_c1
    
    def test_get_coverage_report(self):
        """Test getting coverage report."""
        index = ChunkIndex()
        chunks = self.create_sample_chunks()
        entities = self.create_sample_entities()
        
        index.build_index(chunks, entities)
        
        report = index.get_coverage_report()
        
        assert "total_chunks" in report
        assert "matched_chunks" in report
        assert "coverage_percent" in report
        assert "entity_coverage" in report
        assert report["total_chunks"] == 5
    
    def test_get_unmatched_chunks(self):
        """Test finding chunks that don't match any entity."""
        index = ChunkIndex()
        chunks = [
            {"id": "c1", "content": "Marcus walks."},
            {"id": "c2", "content": "Nothing relevant here xyz abc."}
        ]
        entities = [
            {"id": "marcus", "name": "Marcus", "type": "character"}
        ]
        
        index.build_index(chunks, entities)
        
        unmatched = index.get_unmatched_chunks()
        # Chunk 2 doesn't mention any entity
        unmatched_ids = [c["id"] for c in unmatched]
        assert "c2" in unmatched_ids
    
    def test_min_score_filter(self):
        """Test filtering by minimum match score."""
        index = ChunkIndex()
        chunks = self.create_sample_chunks()
        entities = self.create_sample_entities()
        
        index.build_index(chunks, entities)
        
        # Get all chunks
        all_chunks = index.get_chunks_for_entity("ancient_forest", min_score=0)
        
        # Get only high-score chunks
        high_score_chunks = index.get_chunks_for_entity("ancient_forest", min_score=0.8)
        
        assert len(high_score_chunks) <= len(all_chunks)
    
    def test_combined_context(self):
        """Test getting combined context from multiple entities."""
        index = ChunkIndex()
        chunks = self.create_sample_chunks()
        entities = self.create_sample_entities()
        
        index.build_index(chunks, entities)
        
        combined = index.get_combined_context(["marcus", "ancient_forest"])
        
        assert "Marcus" in combined or "marcus" in combined.lower()
        assert "forest" in combined.lower()


class TestContextDistributor:
    """Tests for ContextDistributor."""
    
    def create_sample_data(self):
        """Create sample data for testing."""
        chunks = [
            {"id": "c1", "content": "The village is peaceful. Elder Marcus greets travelers."},
            {"id": "c2", "content": "In the ancient forest, wolves hunt at night."},
            {"id": "c3", "content": "Marcus knows many stories about the forest."},
            {"id": "c4", "content": "The wolf pack is dangerous."},
            {"id": "c5", "content": "Village life is simple but hard."}
        ]
        
        entities = [
            {"id": "village", "name": "Village", "type": "location"},
            {"id": "ancient_forest", "name": "Ancient Forest", "type": "location"},
            {"id": "marcus", "name": "Marcus", "type": "character"},
            {"id": "wolf_pack", "name": "Wolf Pack", "type": "enemy"}
        ]
        
        relationships = [
            {"source": "marcus", "target": "village", "type": "located_at"},
            {"source": "wolf_pack", "target": "ancient_forest", "type": "located_at"}
        ]
        
        return chunks, entities, relationships
    
    def test_create_distributor(self):
        """Test creating a context distributor."""
        chunks, entities, relationships = self.create_sample_data()
        
        distributor = ContextDistributor(chunks, entities, relationships=relationships)
        
        assert len(distributor.chunks) == 5
        assert len(distributor.entities) == 4
    
    def test_get_entity_context(self):
        """Test getting context for an entity."""
        chunks, entities, relationships = self.create_sample_data()
        distributor = ContextDistributor(chunks, entities, relationships=relationships)
        
        context = distributor.get_entity_context("marcus")
        
        assert isinstance(context, EntityContext)
        assert context.entity_id == "marcus"
        assert context.entity_type == "character"
        assert len(context.chunks) > 0
        assert len(context.full_context) > 0
    
    def test_get_location_context(self):
        """Test getting location context with links."""
        chunks, entities, relationships = self.create_sample_data()
        distributor = ContextDistributor(chunks, entities, relationships=relationships)
        
        context = distributor.get_location_context("village")
        
        assert isinstance(context, LocationContext)
        assert context.entity_id == "village"
        assert context.entity_type == "location"
        assert "marcus" in context.npcs_here
    
    def test_get_character_context(self):
        """Test getting character context."""
        chunks, entities, relationships = self.create_sample_data()
        distributor = ContextDistributor(chunks, entities, relationships=relationships)
        
        context = distributor.get_character_context("marcus", "village_main")
        
        assert context.entity_id == "marcus"
        assert context.return_scene_id == "village_main"
        assert len(context.relationships) > 0
    
    def test_get_enemy_context(self):
        """Test getting enemy context."""
        chunks, entities, relationships = self.create_sample_data()
        distributor = ContextDistributor(chunks, entities, relationships=relationships)
        
        context = distributor.get_enemy_context("wolf_pack", "forest_main", difficulty="hard")
        
        assert context.entity_id == "wolf_pack"
        assert context.trigger_scene_id == "forest_main"
        assert context.difficulty == "hard"
    
    def test_usage_tracking(self):
        """Test that chunk usage is tracked."""
        chunks, entities, relationships = self.create_sample_data()
        distributor = ContextDistributor(chunks, entities, relationships=relationships)
        
        assert len(distributor.used_chunks) == 0
        
        distributor.get_entity_context("marcus")
        
        assert len(distributor.used_chunks) > 0
    
    def test_coverage_report(self):
        """Test getting coverage report."""
        chunks, entities, relationships = self.create_sample_data()
        distributor = ContextDistributor(chunks, entities, relationships=relationships)
        
        # Use some context
        distributor.get_entity_context("marcus")
        distributor.get_entity_context("village")
        
        report = distributor.get_coverage_report()
        
        assert "total_chunks" in report
        assert "used_chunks" in report
        assert "coverage_percent" in report
        assert report["total_chunks"] == 5
        assert report["used_chunks"] > 0
    
    def test_get_all_chunks_for_entities(self):
        """Test getting chunks for multiple entities."""
        chunks, entities, relationships = self.create_sample_data()
        distributor = ContextDistributor(chunks, entities, relationships=relationships)
        
        all_chunks = distributor.get_all_chunks_for_entities(["marcus", "village"])
        
        assert len(all_chunks) > 0
        # Should be deduplicated
        ids = [c["id"] for c in all_chunks]
        assert len(ids) == len(set(ids))
    
    def test_max_context_chars(self):
        """Test context truncation when too large."""
        chunks, entities, relationships = self.create_sample_data()
        distributor = ContextDistributor(chunks, entities, relationships=relationships)
        
        context = distributor.get_entity_context("village", max_context_chars=50)
        
        # Should be truncated
        assert len(context.full_context) <= 100  # Some buffer
        assert context.summary is not None or len(context.full_context) <= 50
    
    def test_mark_chunks_used(self):
        """Test manually marking chunks as used."""
        chunks, entities, relationships = self.create_sample_data()
        distributor = ContextDistributor(chunks, entities, relationships=relationships)
        
        distributor.mark_chunks_used(["c1", "c2"], entity_id="test")
        
        assert "c1" in distributor.used_chunks
        assert "c2" in distributor.used_chunks
        assert "test" in distributor.entity_chunk_usage


class TestChunkMatch:
    """Tests for ChunkMatch."""
    
    def test_create_match(self):
        """Test creating a chunk match."""
        match = ChunkMatch(
            chunk_id="c1",
            content="Test content",
            match_score=0.95,
            match_type="exact",
            matched_terms=["test", "content"]
        )
        
        assert match.chunk_id == "c1"
        assert match.match_score == 0.95
        assert match.match_type == "exact"
        assert len(match.matched_terms) == 2
    
    def test_to_dict(self):
        """Test serialization."""
        match = ChunkMatch(
            chunk_id="c1",
            content="Content",
            match_score=0.8,
            match_type="alias"
        )
        
        data = match.to_dict()
        
        assert data["chunk_id"] == "c1"
        assert data["match_score"] == 0.8
        assert data["match_type"] == "alias"


