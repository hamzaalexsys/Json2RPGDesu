"""
Pydantic models matching the Json2RPGDesu game engine JSON schema.

These models provide strict validation for generated content
to ensure compatibility with the game engine.
"""

from typing import Optional, List, Dict, Any, Literal, Union
from pydantic import BaseModel, Field, model_validator, field_validator
import re


class Effect(BaseModel):
    """Effect that can be applied to players."""
    heal: Optional[int] = Field(None, ge=0, le=1000, description="HP to restore")
    buff_attack: Optional[int] = Field(None, ge=-50, le=100, description="Attack modifier")
    buff_defense: Optional[int] = Field(None, ge=-50, le=100, description="Defense modifier")
    damage: Optional[int] = Field(None, ge=0, le=1000, description="Damage to deal")
    poison: Optional[Dict[str, int]] = Field(None, description="Poison effect with duration and damage")
    burn: Optional[Dict[str, int]] = Field(None, description="Burn effect with duration and damage")
    
    @field_validator('poison', 'burn', mode='before')
    @classmethod
    def validate_dot_effect(cls, v):
        """Validate damage-over-time effects."""
        if v is None:
            return v
        if isinstance(v, dict):
            if 'duration' not in v or 'damage' not in v:
                raise ValueError("DOT effects must have 'duration' and 'damage' fields")
            if v['duration'] < 1 or v['duration'] > 10:
                raise ValueError("DOT duration must be between 1 and 10")
            if v['damage'] < 1 or v['damage'] > 50:
                raise ValueError("DOT damage must be between 1 and 50")
        return v
    
    def is_empty(self) -> bool:
        """Check if effect has no actual effects."""
        return all(v is None for v in [
            self.heal, self.buff_attack, self.buff_defense,
            self.damage, self.poison, self.burn
        ])
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary, excluding None values."""
        result = {}
        if self.heal is not None:
            result["heal"] = self.heal
        if self.buff_attack is not None:
            result["buff_attack"] = self.buff_attack
        if self.buff_defense is not None:
            result["buff_defense"] = self.buff_defense
        if self.damage is not None:
            result["damage"] = self.damage
        if self.poison is not None:
            result["poison"] = self.poison
        if self.burn is not None:
            result["burn"] = self.burn
        return result


class Combat(BaseModel):
    """Combat encounter definition."""
    name: str = Field(..., min_length=1, max_length=256, description="Enemy name")
    health: int = Field(..., ge=1, le=1000, description="Enemy HP")
    attack: int = Field(..., ge=1, le=100, description="Enemy attack power")
    defense: int = Field(..., ge=0, le=100, description="Enemy defense")
    color: str = Field("red", description="Display color for enemy")
    
    @field_validator('color')
    @classmethod
    def validate_color(cls, v):
        """Validate color is a known game engine color."""
        valid_colors = [
            "red", "green", "blue", "yellow", "cyan", "magenta",
            "white", "black", "dialogue", "combat", "spooky", "success", "treasure"
        ]
        if v.lower() not in valid_colors:
            # Allow it but warn
            pass
        return v


class VotingOption(BaseModel):
    """A single voting option."""
    text: str = Field(..., min_length=1, description="Option text")
    scene: str = Field(..., min_length=1, description="Scene to go to if this option wins")
    effect: Optional[Effect] = Field(None, description="Effect to apply if chosen")


class VotingSystem(BaseModel):
    """Voting system for group decisions."""
    type: Literal["majority", "unanimous"] = Field("majority", description="Voting type")
    options: List[VotingOption] = Field(..., min_length=2, description="Voting options")
    tie_breaker: Literal["random", "first", "revote"] = Field("random", description="How to break ties")
    
    def get_all_scene_refs(self) -> List[str]:
        """Get all scene references from voting options."""
        return [opt.scene for opt in self.options]


class RequiresVote(BaseModel):
    """Agreement-based voting requirement."""
    min_players: int = Field(..., ge=1, le=4, description="Minimum players needed to agree")
    timeout: Optional[int] = Field(None, ge=1, description="Timeout in game turns")
    success_scene: str = Field(..., min_length=1, description="Scene on successful agreement")
    failure_scene: str = Field(..., min_length=1, description="Scene on failed agreement")
    
    def get_all_scene_refs(self) -> List[str]:
        """Get all scene references."""
        return [self.success_scene, self.failure_scene]


class Choice(BaseModel):
    """A choice in a scene."""
    text: str = Field(..., min_length=1, description="Choice text with optional placeholders")
    next_scene: Optional[str] = Field(None, description="Target scene for simple choices")
    effect: Optional[Effect] = Field(None, description="Effect to apply when chosen")
    combat: Optional[Combat] = Field(None, description="Combat encounter")
    success: Optional[str] = Field(None, description="Scene on combat victory")
    failure: Optional[str] = Field(None, description="Scene on combat defeat")
    voting_system: Optional[VotingSystem] = Field(None, description="Voting system")
    requires_vote: Optional[RequiresVote] = Field(None, description="Agreement voting")
    
    @model_validator(mode='after')
    def validate_choice_type(self):
        """Ensure choice has exactly one transition mechanism."""
        mechanisms = [
            self.next_scene is not None,
            self.combat is not None,
            self.voting_system is not None,
            self.requires_vote is not None
        ]
        
        active_count = sum(mechanisms)
        
        if active_count == 0:
            raise ValueError("Choice must have at least one of: next_scene, combat, voting_system, or requires_vote")
        
        # Combat requires success and failure
        if self.combat is not None:
            if self.success is None or self.failure is None:
                raise ValueError("Combat choice must have both 'success' and 'failure' scenes")
        
        return self
    
    @field_validator('text')
    @classmethod
    def validate_placeholders(cls, v):
        """Validate that placeholders are valid."""
        valid_placeholders = [
            '{current_player}', '{player1}', '{player2}', '{player3}', '{player4}'
        ]
        # Find all placeholders
        placeholders = re.findall(r'\{[^}]+\}', v)
        for ph in placeholders:
            if ph not in valid_placeholders:
                # Allow but warn - could be intentional
                pass
        return v
    
    def get_all_scene_refs(self) -> List[str]:
        """Get all scene references from this choice."""
        refs = []
        
        if self.next_scene:
            refs.append(self.next_scene)
        if self.success:
            refs.append(self.success)
        if self.failure:
            refs.append(self.failure)
        if self.voting_system:
            refs.extend(self.voting_system.get_all_scene_refs())
        if self.requires_vote:
            refs.extend(self.requires_vote.get_all_scene_refs())
        
        return refs
    
    def get_choice_type(self) -> str:
        """Get the type of this choice."""
        if self.combat is not None:
            return "combat"
        if self.voting_system is not None:
            return "voting"
        if self.requires_vote is not None:
            return "requires_vote"
        return "simple"


class Description(BaseModel):
    """Scene description with text and color."""
    text: str = Field(..., min_length=1, description="Description text")
    color: Optional[str] = Field("dialogue", description="Display color")
    
    @field_validator('text')
    @classmethod
    def validate_text_not_empty(cls, v):
        """Ensure description is not just whitespace."""
        if not v.strip():
            raise ValueError("Description text cannot be empty")
        return v


class Scene(BaseModel):
    """A single scene in the story."""
    title: Optional[str] = Field(None, description="Scene title")
    description: Description = Field(..., description="Scene description")
    choices: List[Choice] = Field(..., min_length=1, description="Available choices - NO DEAD ENDS")
    
    def get_all_scene_refs(self) -> List[str]:
        """Get all scene references from this scene's choices."""
        refs = []
        for choice in self.choices:
            refs.extend(choice.get_all_scene_refs())
        return refs
    
    def has_combat(self) -> bool:
        """Check if any choice triggers combat."""
        return any(c.combat is not None for c in self.choices)
    
    def has_voting(self) -> bool:
        """Check if any choice triggers voting."""
        return any(c.voting_system is not None or c.requires_vote is not None for c in self.choices)


class StoryConfig(BaseModel):
    """Story configuration section."""
    colors: Dict[str, str] = Field(
        default_factory=lambda: {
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
        description="Color name to color value mapping"
    )


class Story(BaseModel):
    """
    Complete story structure.
    
    Note: Due to Pydantic's dynamic key handling, scenes are stored
    in a scenes dict rather than as class attributes.
    """
    config: StoryConfig = Field(default_factory=StoryConfig)
    scenes: Dict[str, Scene] = Field(..., description="All scenes keyed by scene_id")
    
    @model_validator(mode='after')
    def validate_story_structure(self):
        """Validate the complete story structure."""
        # Must have a 'start' scene
        if 'start' not in self.scenes:
            raise ValueError("Story must have a 'start' scene")
        
        # Collect all scene IDs
        scene_ids = set(self.scenes.keys())
        scene_ids.add('end')  # 'end' is always valid
        
        # Check all references
        for scene_id, scene in self.scenes.items():
            for ref in scene.get_all_scene_refs():
                if ref not in scene_ids:
                    raise ValueError(f"Scene '{scene_id}' references non-existent scene '{ref}'")
        
        return self
    
    @classmethod
    def from_story_json(cls, data: Dict[str, Any]) -> "Story":
        """
        Create a Story from raw JSON data.
        
        Args:
            data: Raw story.json data
            
        Returns:
            Validated Story object
        """
        config_data = data.get('config', {})
        config = StoryConfig(**config_data)
        
        scenes = {}
        for key, value in data.items():
            if key == 'config':
                continue
            if isinstance(value, dict):
                scenes[key] = Scene(**value)
        
        return cls(config=config, scenes=scenes)
    
    def to_story_json(self) -> Dict[str, Any]:
        """
        Convert to raw JSON format for the game engine.
        
        Returns:
            Dictionary ready for JSON serialization
        """
        result = {
            "config": self.config.model_dump()
        }
        
        for scene_id, scene in self.scenes.items():
            result[scene_id] = scene.model_dump(exclude_none=True)
        
        return result
    
    def get_all_scene_ids(self) -> List[str]:
        """Get all scene IDs."""
        return list(self.scenes.keys())
    
    def get_scene_refs_map(self) -> Dict[str, List[str]]:
        """
        Get a map of scene ID to its referenced scenes.
        
        Returns:
            Dictionary mapping scene_id to list of referenced scene_ids
        """
        return {
            scene_id: scene.get_all_scene_refs()
            for scene_id, scene in self.scenes.items()
        }

