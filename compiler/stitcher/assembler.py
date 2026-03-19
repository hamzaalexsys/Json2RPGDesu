"""
Story assembler for building final JSON output.

Pulls fragments from the database and assembles them into
a complete, validated story.json file.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional

from compiler.config import get_config
from compiler.database.fragment_store import FragmentStore
from compiler.database.models import Scene, get_session
from compiler.validation.graph_builder import SceneGraphBuilder
from compiler.validation.reference_checker import ReferenceChecker
from compiler.validation.issue_tracker import IssueTracker, IssueType, IssueSeverity
from compiler.schemas.validators import StoryValidator, ValidationResult

logger = logging.getLogger(__name__)


class StoryAssembler:
    """
    Assembles fragments into a complete story.
    
    Features:
    - Pulls scenes from database
    - Validates scene graph
    - Identifies issues
    - Produces final JSON
    
    Example:
        assembler = StoryAssembler()
        
        # From database
        result = assembler.assemble_from_db()
        
        # Or from dict
        result = assembler.assemble(scenes_dict)
        
        if result["valid"]:
            assembler.save(result["story"], "story.json")
    """
    
    def __init__(self, fragment_store: Optional[FragmentStore] = None):
        """
        Initialize the assembler.
        
        Args:
            fragment_store: Optional fragment store. Creates new one if not provided.
        """
        self._store = fragment_store
        self._graph_builder = SceneGraphBuilder()
        self._ref_checker = ReferenceChecker()
        self._validator = StoryValidator()
        self._issue_tracker = IssueTracker()
    
    @property
    def store(self) -> FragmentStore:
        """Get the fragment store."""
        if self._store is None:
            self._store = FragmentStore()
        return self._store
    
    @property
    def issues(self) -> IssueTracker:
        """Get the issue tracker."""
        return self._issue_tracker
    
    def assemble_from_db(self) -> Dict[str, Any]:
        """
        Assemble story from database fragments.
        
        Returns:
            Dictionary with 'valid', 'story', 'issues', 'stats'
        """
        # Export from database
        story_data = self.store.export_to_story_json()
        return self.assemble(story_data)
    
    def assemble(self, scenes: Dict[str, Any]) -> Dict[str, Any]:
        """
        Assemble and validate a story from scene data.
        
        Args:
            scenes: Dictionary of scenes (including 'config')
            
        Returns:
            Assembly result with validation info
        """
        self._issue_tracker.clear()
        
        # Default config with all Visual Novel fields
        default_config = {
            # Colors for text display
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
            },
            # Story metadata
            "title": "Untitled Story",
            "author": "",
            "version": "1.0.0",
            "setting": "fantasy",
            
            # Visual Novel mode settings
            "visual_novel_mode": True,
            "ui_theme": "visual_novel_dark",
            
            # Audio settings
            "theme_music": "",
            "menu_music": "",
            "default_bgm": "",
            
            # UI backgrounds
            "menu_background": "",
            "title_background": "",
            "dialogue_box_image": "",
            
            # Text display
            "text_speed": 30,
            "auto_advance": False,
            "auto_advance_delay": 2.0,
            
            # Character display
            "max_characters_on_screen": 3,
            "character_scale": 1.0,
            
            # Transitions
            "default_transition": "fade",
            "transition_duration": 0.5,
            
            # Gallery settings
            "enable_gallery": True,
            "enable_music_room": True,
            
            # Asset registries (populated during asset generation)
            "character_assets": {},
            "location_assets": {},
            "style_guide": {
                "art_style": "anime",
                "style_prompt": "",
                "negative_prompt": "",
                "color_palette": [],
                "character_style_tags": [],
                "background_style_tags": [],
                "lighting_preference": "",
            },
            "asset_manifest_path": "",

            # Asset paths
            "assets_path": "assets/",
            "images_path": "assets/images/",
            "audio_path": "assets/audio/",
            
            # Game features
            "items": [],
            "skills": [],
            "quests": [],
            "achievements": [],
            "encounters": [],
            "narrative_paths": [],
            "endings": [],
            "total_chapters": 1
        }
        
        # Merge with provided config, keeping provided values
        provided_config = scenes.get("config", {})
        config = {**default_config, **provided_config}
        
        # Ensure colors are complete
        if "colors" in provided_config:
            config["colors"] = {**default_config["colors"], **provided_config.get("colors", {})}
        
        scene_data = {k: v for k, v in scenes.items() if k != "config"}
        
        # Check for start scene
        if "start" not in scene_data:
            self._issue_tracker.add_issue(
                IssueType.MISSING_START,
                IssueSeverity.ERROR,
                "start",
                "Story missing required 'start' scene",
                auto_fixable=False
            )
        
        # Build scene graph
        graph = self._graph_builder.build(scene_data)
        graph_stats = self._graph_builder.get_stats()
        
        # Check for unreachable scenes
        unreachable = self._graph_builder.find_unreachable_scenes()
        for scene_id in unreachable:
            self._issue_tracker.add_issue(
                IssueType.UNREACHABLE,
                IssueSeverity.WARNING,
                scene_id,
                f"Scene is not reachable from 'start'",
                details={"unreachable": True}
            )
        
        # Check for dead ends
        dead_ends = self._graph_builder.find_dead_ends()
        for scene_id in dead_ends:
            self._issue_tracker.add_issue(
                IssueType.DEAD_END,
                IssueSeverity.ERROR,
                scene_id,
                "Scene has no path to 'end'",
                details={"dead_end": True}
            )
        
        # Check for scenes without choices
        no_choices = self._graph_builder.find_scenes_without_choices()
        for scene_id in no_choices:
            self._issue_tracker.add_issue(
                IssueType.NO_CHOICES,
                IssueSeverity.ERROR,
                scene_id,
                "Scene has no choices (implicit dead end)",
                details={"no_choices": True}
            )
        
        # Check references
        ref_issues = self._ref_checker.check_all(scene_data)
        for ref_issue in ref_issues:
            issue_type = IssueType.DANGLING_REF
            if "combat" in ref_issue.reference_type:
                issue_type = IssueType.MISSING_COMBAT_PATH
            elif "voting" in ref_issue.reference_type:
                issue_type = IssueType.ORPHAN_VOTING_OPTION
            
            self._issue_tracker.add_issue(
                issue_type,
                IssueSeverity.ERROR,
                ref_issue.source_scene,
                ref_issue.message,
                details={
                    "target": ref_issue.target_scene,
                    "ref_type": ref_issue.reference_type,
                    "choice_index": ref_issue.choice_index
                }
            )
        
        # Perform schema validation
        validation_result = self._validator.validate_dict(scenes)
        
        # Build final story structure
        story = {
            "config": config,
            **scene_data
        }
        
        # Determine validity
        is_valid = (
            validation_result.is_valid and
            not self._issue_tracker.has_errors()
        )
        
        return {
            "valid": is_valid,
            "story": story,
            "issues": self._issue_tracker.to_dict(),
            "stats": {
                **graph_stats,
                "validation_errors": validation_result.error_count,
                "validation_warnings": validation_result.warning_count,
                "issue_count": len(self._issue_tracker.get_all())
            },
            "validation_result": validation_result
        }
    
    def get_fixable_issues(self) -> List[Dict[str, Any]]:
        """
        Get issues that can be auto-fixed.
        
        Returns:
            List of issue dictionaries
        """
        return [i.to_dict() for i in self._issue_tracker.get_auto_fixable()]
    
    def apply_fixes(
        self,
        story: Dict[str, Any],
        fixes: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Apply fixes to a story.
        
        Args:
            story: Original story data
            fixes: List of fix instructions
            
        Returns:
            Updated story data
        """
        updated = story.copy()
        
        for fix in fixes:
            fix_type = fix.get("fix_type")
            
            if fix_type == "bridge_scene":
                # Add new scenes
                for scene in fix.get("scenes_to_add", []):
                    scene_id = scene.get("id")
                    if scene_id:
                        updated[scene_id] = {
                            "title": scene.get("title"),
                            "description": scene.get("description"),
                            "choices": scene.get("choices", [])
                        }
            
            elif fix_type == "redirect":
                # Apply redirects
                for redirect in fix.get("redirects", []):
                    from_scene = redirect.get("from_scene")
                    choice_idx = redirect.get("from_choice_index", 0)
                    new_target = redirect.get("new_target")
                    
                    if from_scene in updated and new_target:
                        choices = updated[from_scene].get("choices", [])
                        if choice_idx < len(choices):
                            choices[choice_idx]["next_scene"] = new_target
            
            elif fix_type == "add_choice":
                # Add choices to scenes
                for mod in fix.get("scenes_to_modify", []):
                    scene_id = mod.get("scene_id")
                    add_choice = mod.get("modifications", {}).get("add_choice")
                    
                    if scene_id in updated and add_choice:
                        if "choices" not in updated[scene_id]:
                            updated[scene_id]["choices"] = []
                        updated[scene_id]["choices"].append(add_choice)
        
        return updated
    
    def save(
        self,
        story: Dict[str, Any],
        filename: Optional[str] = None,
        output_path: Optional[Path] = None
    ) -> Path:
        """
        Save story to JSON file.
        
        Args:
            story: Story data to save
            filename: Output filename
            output_path: Output directory
            
        Returns:
            Path to saved file
        """
        config = get_config()
        
        output_dir = output_path or config.output_path
        output_dir.mkdir(parents=True, exist_ok=True)
        
        file_name = filename or config.story_filename
        file_path = output_dir / file_name
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(story, f, indent=4, ensure_ascii=False)
        
        logger.info(f"Saved story to {file_path}")
        return file_path
    
    def generate_report(self, result: Dict[str, Any]) -> str:
        """
        Generate a human-readable assembly report.
        
        Args:
            result: Assembly result dictionary
            
        Returns:
            Report string
        """
        stats = result.get("stats", {})
        issues = result.get("issues", [])
        
        lines = [
            "=" * 60,
            "STORY ASSEMBLY REPORT",
            "=" * 60,
            f"Generated: {datetime.now().isoformat()}",
            "",
            "STATISTICS:",
            f"  Total Scenes: {stats.get('total_scenes', 0)}",
            f"  Reachable Scenes: {stats.get('reachable_scenes', 0)}",
            f"  Scenes Reaching End: {stats.get('scenes_reaching_end', 0)}",
            f"  Combat Scenes: {stats.get('combat_scenes', 0)}",
            f"  Voting Scenes: {stats.get('voting_scenes', 0)}",
            "",
            "VALIDATION:",
            f"  Valid: {'YES' if result.get('valid') else 'NO'}",
            f"  Errors: {stats.get('validation_errors', 0)}",
            f"  Warnings: {stats.get('validation_warnings', 0)}",
            f"  Issues Found: {stats.get('issue_count', 0)}",
            ""
        ]
        
        if issues:
            lines.append("ISSUES:")
            for issue in issues:
                severity = issue.get('severity', 'unknown').upper()
                scene = issue.get('scene_id', 'unknown')
                message = issue.get('message', 'No message')
                lines.append(f"  [{severity}] {scene}: {message}")
        
        lines.append("")
        lines.append("=" * 60)
        
        return "\n".join(lines)
