"""
Tests for validation module.
"""

import pytest

from compiler.validation.graph_builder import SceneGraphBuilder, SceneNode
from compiler.validation.reachability import ReachabilityChecker
from compiler.validation.termination import TerminationChecker
from compiler.validation.reference_checker import ReferenceChecker
from compiler.validation.issue_tracker import IssueTracker, IssueType, IssueSeverity


class TestSceneGraphBuilder:
    """Tests for SceneGraphBuilder."""
    
    def test_build_simple_graph(self, sample_story):
        """Test building a simple scene graph."""
        builder = SceneGraphBuilder()
        scenes = {k: v for k, v in sample_story.items() if k != "config"}
        nodes = builder.build(scenes)
        
        assert "start" in nodes
        assert "forest" in nodes
        assert "end" in nodes
    
    def test_reachability_from_start(self, sample_story):
        """Test computing reachability."""
        builder = SceneGraphBuilder()
        scenes = {k: v for k, v in sample_story.items() if k != "config"}
        builder.build(scenes)
        
        assert builder._nodes["start"].reachable_from_start
        assert builder._nodes["forest"].reachable_from_start
        assert builder._nodes["village"].reachable_from_start
    
    def test_find_unreachable(self, invalid_story):
        """Test finding unreachable scenes."""
        builder = SceneGraphBuilder()
        scenes = {k: v for k, v in invalid_story.items() if k != "config"}
        builder.build(scenes)
        
        unreachable = builder.find_unreachable_scenes()
        assert "orphan" in unreachable
    
    def test_find_dead_ends(self, invalid_story):
        """Test finding dead ends."""
        builder = SceneGraphBuilder()
        scenes = {k: v for k, v in invalid_story.items() if k != "config"}
        builder.build(scenes)
        
        # Start scene points to nonexistent scene, so it's a dead end
        dead_ends = builder.find_dead_ends()
        assert "start" in dead_ends
    
    def test_get_stats(self, sample_story):
        """Test getting graph statistics."""
        builder = SceneGraphBuilder()
        scenes = {k: v for k, v in sample_story.items() if k != "config"}
        builder.build(scenes)
        
        stats = builder.get_stats()
        assert stats["total_scenes"] > 0
        assert stats["reachable_scenes"] > 0


class TestReachabilityChecker:
    """Tests for ReachabilityChecker."""
    
    def test_is_reachable(self, sample_story):
        """Test checking if scene is reachable."""
        scenes = {k: v for k, v in sample_story.items() if k != "config"}
        checker = ReachabilityChecker(scenes)
        checker.analyze()
        
        assert checker.is_reachable("start")
        assert checker.is_reachable("forest")
        assert checker.is_reachable("village")
    
    def test_get_depth(self, sample_story):
        """Test getting depth from start."""
        scenes = {k: v for k, v in sample_story.items() if k != "config"}
        checker = ReachabilityChecker(scenes)
        checker.analyze()
        
        assert checker.get_depth("start") == 0
        assert checker.get_depth("forest") == 1
        assert checker.get_depth("village") == 1
    
    def test_find_path(self, sample_story):
        """Test finding path between scenes."""
        scenes = {k: v for k, v in sample_story.items() if k != "config"}
        checker = ReachabilityChecker(scenes)
        checker.analyze()
        
        path = checker.find_path("start", "treasure")
        assert path is not None
        assert path[0] == "start"
        assert path[-1] == "treasure"
    
    def test_unreachable_scene(self, invalid_story):
        """Test detecting unreachable scenes."""
        scenes = {k: v for k, v in invalid_story.items() if k != "config"}
        checker = ReachabilityChecker(scenes)
        checker.analyze()
        
        assert not checker.is_reachable("orphan")
        assert "orphan" in checker.get_unreachable()


class TestTerminationChecker:
    """Tests for TerminationChecker."""
    
    def test_can_reach_end(self, sample_story):
        """Test checking if scene can reach end."""
        scenes = {k: v for k, v in sample_story.items() if k != "config"}
        checker = TerminationChecker(scenes)
        checker.analyze()
        
        assert checker.can_reach_end("village")
        assert checker.can_reach_end("treasure")
    
    def test_find_dead_ends(self, invalid_story):
        """Test finding dead ends."""
        scenes = {k: v for k, v in invalid_story.items() if k != "config"}
        checker = TerminationChecker(scenes)
        checker.analyze()
        
        dead_ends = checker.find_dead_ends()
        # Start points to nonexistent scene, so it's a dead end
        assert "start" in dead_ends
    
    def test_find_path_to_end(self, sample_story):
        """Test finding path to end."""
        scenes = {k: v for k, v in sample_story.items() if k != "config"}
        checker = TerminationChecker(scenes)
        checker.analyze()
        
        path = checker.find_path_to_end("village")
        assert path is not None
        assert path[-1] == "end"


class TestReferenceChecker:
    """Tests for ReferenceChecker."""
    
    def test_check_valid_references(self, sample_story):
        """Test checking valid references."""
        scenes = {k: v for k, v in sample_story.items() if k != "config"}
        checker = ReferenceChecker()
        issues = checker.check_all(scenes)
        
        # Sample story should have no reference issues
        dangling = [i for i in issues if "does not exist" in i.message]
        assert len(dangling) == 0
    
    def test_check_dangling_reference(self, invalid_story):
        """Test detecting dangling references."""
        scenes = {k: v for k, v in invalid_story.items() if k != "config"}
        checker = ReferenceChecker()
        issues = checker.check_all(scenes)
        
        assert len(issues) > 0
        assert any("nonexistent" in i.target_scene for i in issues)
    
    def test_get_orphan_scenes(self, invalid_story):
        """Test finding orphan scenes."""
        scenes = {k: v for k, v in invalid_story.items() if k != "config"}
        checker = ReferenceChecker()
        orphans = checker.get_orphan_scenes(scenes)
        
        assert "orphan" in orphans


class TestIssueTracker:
    """Tests for IssueTracker."""
    
    def test_add_issue(self):
        """Test adding issues."""
        tracker = IssueTracker()
        
        issue = tracker.add_issue(
            IssueType.DANGLING_REF,
            IssueSeverity.ERROR,
            "test_scene",
            "Test error message"
        )
        
        assert issue.type == IssueType.DANGLING_REF
        assert issue.severity == IssueSeverity.ERROR
        assert len(tracker.get_all()) == 1
    
    def test_get_by_severity(self):
        """Test filtering by severity."""
        tracker = IssueTracker()
        
        tracker.add_issue(IssueType.DANGLING_REF, IssueSeverity.ERROR, "s1", "Error 1")
        tracker.add_issue(IssueType.UNREACHABLE, IssueSeverity.WARNING, "s2", "Warning 1")
        tracker.add_issue(IssueType.DEAD_END, IssueSeverity.ERROR, "s3", "Error 2")
        
        errors = tracker.get_errors()
        warnings = tracker.get_warnings()
        
        assert len(errors) == 2
        assert len(warnings) == 1
    
    def test_mark_fixed(self):
        """Test marking issues as fixed."""
        tracker = IssueTracker()
        
        issue = tracker.add_issue(
            IssueType.DANGLING_REF,
            IssueSeverity.ERROR,
            "test_scene",
            "Test error"
        )
        
        tracker.mark_fixed(issue.id, {"fix": "redirect"})
        
        assert issue.fixed
        assert len(tracker.get_unfixed()) == 0
    
    def test_has_errors(self):
        """Test checking for errors."""
        tracker = IssueTracker()
        
        assert not tracker.has_errors()
        
        tracker.add_issue(IssueType.UNREACHABLE, IssueSeverity.WARNING, "s1", "Warning")
        assert not tracker.has_errors()
        
        tracker.add_issue(IssueType.DANGLING_REF, IssueSeverity.ERROR, "s2", "Error")
        assert tracker.has_errors()
    
    def test_get_stats(self):
        """Test getting statistics."""
        tracker = IssueTracker()
        
        tracker.add_issue(IssueType.DANGLING_REF, IssueSeverity.ERROR, "s1", "E1")
        tracker.add_issue(IssueType.UNREACHABLE, IssueSeverity.WARNING, "s2", "W1")
        tracker.add_issue(IssueType.DEAD_END, IssueSeverity.ERROR, "s3", "E2")
        
        stats = tracker.get_stats()
        
        assert stats["total"] == 3
        assert stats["error_count"] == 2
        assert stats["warning_count"] == 1

