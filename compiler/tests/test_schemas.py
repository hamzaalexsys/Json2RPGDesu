"""
Tests for Pydantic schema validation.
"""

import pytest
from pydantic import ValidationError

from compiler.schemas.game_schema import (
    Effect, Combat, VotingOption, VotingSystem,
    RequiresVote, Choice, Description, Scene, Story
)
from compiler.schemas.validators import StoryValidator, validate_story_json


class TestEffect:
    """Tests for Effect schema."""
    
    def test_empty_effect(self):
        """Test empty effect is valid."""
        effect = Effect()
        assert effect.is_empty()
    
    def test_heal_effect(self):
        """Test heal effect."""
        effect = Effect(heal=20)
        assert effect.heal == 20
        assert not effect.is_empty()
    
    def test_buff_effect(self):
        """Test buff effects."""
        effect = Effect(buff_attack=5, buff_defense=3)
        assert effect.buff_attack == 5
        assert effect.buff_defense == 3
    
    def test_poison_effect(self):
        """Test poison effect."""
        effect = Effect(poison={"duration": 3, "damage": 5})
        assert effect.poison["duration"] == 3
        assert effect.poison["damage"] == 5
    
    def test_invalid_poison(self):
        """Test invalid poison effect."""
        with pytest.raises(ValidationError):
            Effect(poison={"duration": 15})  # Missing damage
    
    def test_to_dict(self):
        """Test converting to dictionary."""
        effect = Effect(heal=20, buff_attack=5)
        d = effect.to_dict()
        assert d == {"heal": 20, "buff_attack": 5}


class TestCombat:
    """Tests for Combat schema."""
    
    def test_valid_combat(self):
        """Test valid combat data."""
        combat = Combat(name="Wolf", health=50, attack=10, defense=5)
        assert combat.name == "Wolf"
        assert combat.health == 50
    
    def test_combat_default_color(self):
        """Test combat default color."""
        combat = Combat(name="Enemy", health=20, attack=5, defense=2)
        assert combat.color == "red"
    
    def test_invalid_health(self):
        """Test invalid health value."""
        with pytest.raises(ValidationError):
            Combat(name="Enemy", health=0, attack=5, defense=2)
    
    def test_invalid_attack(self):
        """Test invalid attack value."""
        with pytest.raises(ValidationError):
            Combat(name="Enemy", health=50, attack=150, defense=2)


class TestChoice:
    """Tests for Choice schema."""
    
    def test_simple_choice(self):
        """Test simple choice."""
        choice = Choice(text="Go north", next_scene="forest")
        assert choice.text == "Go north"
        assert choice.next_scene == "forest"
        assert choice.get_choice_type() == "simple"
    
    def test_combat_choice(self):
        """Test combat choice."""
        choice = Choice(
            text="Fight!",
            combat=Combat(name="Wolf", health=30, attack=8, defense=3),
            success="victory",
            failure="defeat"
        )
        assert choice.combat is not None
        assert choice.get_choice_type() == "combat"
    
    def test_combat_missing_paths(self):
        """Test combat choice without success/failure."""
        with pytest.raises(ValidationError):
            Choice(
                text="Fight!",
                combat=Combat(name="Wolf", health=30, attack=8, defense=3)
            )
    
    def test_voting_choice(self):
        """Test voting choice."""
        choice = Choice(
            text="Vote!",
            voting_system=VotingSystem(
                type="majority",
                options=[
                    VotingOption(text="Option A", scene="scene_a"),
                    VotingOption(text="Option B", scene="scene_b")
                ]
            )
        )
        assert choice.voting_system is not None
        assert choice.get_choice_type() == "voting"
    
    def test_get_all_refs(self):
        """Test getting all scene references."""
        choice = Choice(
            text="Fight!",
            combat=Combat(name="Enemy", health=50, attack=10, defense=5),
            success="victory",
            failure="defeat"
        )
        refs = choice.get_all_scene_refs()
        assert "victory" in refs
        assert "defeat" in refs


class TestScene:
    """Tests for Scene schema."""
    
    def test_valid_scene(self):
        """Test valid scene."""
        scene = Scene(
            title="Test Scene",
            description=Description(text="Test description", color="dialogue"),
            choices=[Choice(text="Continue", next_scene="end")]
        )
        assert scene.title == "Test Scene"
        assert len(scene.choices) == 1
    
    def test_scene_requires_choices(self):
        """Test scene requires at least one choice."""
        with pytest.raises(ValidationError):
            Scene(
                description=Description(text="No choices", color="dialogue"),
                choices=[]
            )
    
    def test_get_all_refs(self):
        """Test getting all scene references."""
        scene = Scene(
            description=Description(text="Test", color="dialogue"),
            choices=[
                Choice(text="Go A", next_scene="scene_a"),
                Choice(text="Go B", next_scene="scene_b")
            ]
        )
        refs = scene.get_all_scene_refs()
        assert "scene_a" in refs
        assert "scene_b" in refs


class TestStoryValidator:
    """Tests for StoryValidator."""
    
    def test_valid_story(self, sample_story):
        """Test validating a valid story."""
        validator = StoryValidator()
        result = validator.validate_dict(sample_story)
        assert result.is_valid
    
    def test_invalid_story(self, invalid_story):
        """Test validating an invalid story."""
        validator = StoryValidator()
        result = validator.validate_dict(invalid_story)
        assert not result.is_valid
        assert result.error_count > 0
    
    def test_missing_start(self):
        """Test story without start scene."""
        story = {
            "config": {},
            "some_scene": {
                "description": {"text": "Test", "color": "dialogue"},
                "choices": [{"text": "End", "next_scene": "end"}]
            }
        }
        result = validate_story_json(story)
        assert not result.is_valid
    
    def test_dangling_reference(self):
        """Test detecting dangling references."""
        story = {
            "config": {},
            "start": {
                "description": {"text": "Start", "color": "dialogue"},
                "choices": [{"text": "Go", "next_scene": "nonexistent"}]
            }
        }
        result = validate_story_json(story)
        assert not result.is_valid
        # Should have at least one issue about the dangling reference
        assert any("nonexistent" in str(e.message) for e in result.issues)

    def test_terminal_end_scene_allows_empty_choices(self):
        """Test canonical end scenes can omit menu choices."""
        story = {
            "config": {},
            "start": {
                "description": {"text": "Start", "color": "dialogue"},
                "choices": [{"text": "Finish", "next_scene": "end"}],
            },
            "end": {
                "description": {"text": "The story ends.", "color": "system"},
                "choices": [],
            },
        }
        result = validate_story_json(story)
        assert result.is_valid

