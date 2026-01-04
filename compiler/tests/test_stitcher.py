"""
Tests for stitcher module (assembly and optimization).
"""

import pytest
import json
from pathlib import Path

from compiler.stitcher.assembler import StoryAssembler
from compiler.stitcher.optimizer import StoryOptimizer


class TestStoryAssembler:
    """Tests for StoryAssembler."""
    
    def test_assemble_valid_story(self, sample_story):
        """Test assembling a valid story."""
        assembler = StoryAssembler()
        result = assembler.assemble(sample_story)
        
        assert result["valid"]
        assert "story" in result
        assert "stats" in result
    
    def test_assemble_invalid_story(self, invalid_story):
        """Test assembling an invalid story."""
        assembler = StoryAssembler()
        result = assembler.assemble(invalid_story)
        
        assert not result["valid"]
        assert len(result["issues"]) > 0
    
    def test_assemble_detects_missing_start(self):
        """Test detection of missing start scene."""
        story = {
            "config": {},
            "some_scene": {
                "description": {"text": "Test", "color": "dialogue"},
                "choices": [{"text": "End", "next_scene": "end"}]
            }
        }
        
        assembler = StoryAssembler()
        result = assembler.assemble(story)
        
        assert not result["valid"]
        assert any("start" in str(i).lower() for i in result["issues"])
    
    def test_assemble_detects_dead_ends(self):
        """Test detection of dead ends."""
        story = {
            "config": {},
            "start": {
                "description": {"text": "Start", "color": "dialogue"},
                "choices": [{"text": "Go", "next_scene": "dead_end"}]
            },
            "dead_end": {
                "description": {"text": "Dead end", "color": "dialogue"},
                "choices": [{"text": "Loop", "next_scene": "dead_end"}]  # Loops but no path to end
            }
        }
        
        assembler = StoryAssembler()
        result = assembler.assemble(story)
        
        assert not result["valid"]
        # Should detect that dead_end can't reach 'end'
    
    def test_get_fixable_issues(self, invalid_story):
        """Test getting fixable issues."""
        assembler = StoryAssembler()
        assembler.assemble(invalid_story)
        
        fixable = assembler.get_fixable_issues()
        
        assert isinstance(fixable, list)
    
    def test_apply_fixes_bridge_scene(self, sample_story):
        """Test applying bridge scene fixes."""
        assembler = StoryAssembler()
        
        fixes = [{
            "fix_type": "bridge_scene",
            "scenes_to_add": [{
                "id": "new_bridge_scene",
                "title": "Bridge Scene",
                "description": {"text": "A bridge scene", "color": "dialogue"},
                "choices": [{"text": "Continue", "next_scene": "end"}]
            }]
        }]
        
        updated = assembler.apply_fixes(sample_story, fixes)
        
        assert "new_bridge_scene" in updated
    
    def test_apply_fixes_redirect(self, sample_story):
        """Test applying redirect fixes."""
        assembler = StoryAssembler()
        
        fixes = [{
            "fix_type": "redirect",
            "redirects": [{
                "from_scene": "start",
                "from_choice_index": 0,
                "old_target": "forest",
                "new_target": "village"
            }]
        }]
        
        updated = assembler.apply_fixes(sample_story, fixes)
        
        assert updated["start"]["choices"][0]["next_scene"] == "village"
    
    def test_save_story(self, sample_story, temp_dir):
        """Test saving story to file."""
        assembler = StoryAssembler()
        
        path = assembler.save(sample_story, "test_output.json", temp_dir)
        
        assert path.exists()
        with open(path) as f:
            loaded = json.load(f)
        assert "start" in loaded
    
    def test_generate_report(self, sample_story):
        """Test generating assembly report."""
        assembler = StoryAssembler()
        result = assembler.assemble(sample_story)
        
        report = assembler.generate_report(result)
        
        assert isinstance(report, str)
        assert "STORY ASSEMBLY REPORT" in report


class TestStoryOptimizer:
    """Tests for StoryOptimizer."""
    
    def test_optimize_valid_story(self, sample_story):
        """Test optimizing a valid story."""
        optimizer = StoryOptimizer()
        optimized = optimizer.optimize(sample_story)
        
        assert "config" in optimized
        assert "start" in optimized
    
    def test_remove_unreachable_scenes(self):
        """Test removing unreachable scenes."""
        story = {
            "config": {},
            "start": {
                "description": {"text": "Start", "color": "dialogue"},
                "choices": [{"text": "Go", "next_scene": "reachable"}]
            },
            "reachable": {
                "description": {"text": "Reachable", "color": "dialogue"},
                "choices": [{"text": "End", "next_scene": "end"}]
            },
            "unreachable": {
                "description": {"text": "Unreachable", "color": "dialogue"},
                "choices": [{"text": "End", "next_scene": "end"}]
            }
        }
        
        optimizer = StoryOptimizer()
        optimized = optimizer.optimize(story, remove_unreachable=True)
        
        assert "start" in optimized
        assert "reachable" in optimized
        assert "unreachable" not in optimized
    
    def test_balance_combat(self):
        """Test balancing combat stats."""
        story = {
            "config": {},
            "start": {
                "description": {"text": "Start", "color": "dialogue"},
                "choices": [{
                    "text": "Fight",
                    "combat": {
                        "name": "Boss",
                        "health": 9999,  # Way too high
                        "attack": 999,
                        "defense": 999
                    },
                    "success": "end",
                    "failure": "start"
                }]
            }
        }
        
        optimizer = StoryOptimizer()
        optimized = optimizer.optimize(story, balance_combat=True)
        
        combat = optimized["start"]["choices"][0]["combat"]
        assert combat["health"] <= 200
        assert combat["attack"] <= 50
        assert combat["defense"] <= 30
    
    def test_analyze_difficulty(self, sample_story):
        """Test analyzing combat difficulty."""
        optimizer = StoryOptimizer()
        analysis = optimizer.analyze_difficulty(sample_story)
        
        assert "combat_count" in analysis
        if analysis["combat_count"] > 0:
            assert "avg_difficulty" in analysis
            assert "min_difficulty" in analysis
            assert "max_difficulty" in analysis
    
    def test_get_story_stats(self, sample_story):
        """Test getting story statistics."""
        optimizer = StoryOptimizer()
        stats = optimizer.get_story_stats(sample_story)
        
        assert stats["total_scenes"] > 0
        assert stats["total_choices"] > 0
        assert stats["has_start"]
        assert "avg_choices_per_scene" in stats

