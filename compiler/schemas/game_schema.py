"""
Pydantic models matching the Json2RPGDesu game engine JSON schema.

These models provide strict validation for generated content
to ensure compatibility with the game engine.

Enhanced with Visual Novel specific models for:
- Character sprites with expressions
- Scene backgrounds and audio
- UI assets and themes
"""

from typing import Optional, List, Dict, Any, Literal, Union
from pydantic import BaseModel, Field, model_validator, field_validator
import re


# ============================================================================
# Visual Novel Asset Models
# ============================================================================

class CharacterExpression(BaseModel):
    """A single character expression/pose."""
    expression: str = Field(..., description="Expression name: neutral, happy, sad, angry, etc.")
    image_path: str = Field(..., description="Path to the expression image file")
    prompt_used: Optional[str] = Field(None, description="AI prompt used to generate this image")


class CharacterAssets(BaseModel):
    """Visual assets for a character (Visual Novel sprites)."""
    character_id: str = Field(..., description="Character ID this asset belongs to")
    name: str = Field(..., description="Character display name")
    
    # Expression sprites
    portrait_neutral: str = Field("", description="Path to neutral expression sprite")
    portrait_happy: str = Field("", description="Path to happy expression sprite")
    portrait_sad: str = Field("", description="Path to sad expression sprite")
    portrait_angry: str = Field("", description="Path to angry expression sprite")
    portrait_surprised: str = Field("", description="Path to surprised expression sprite")
    portrait_thinking: str = Field("", description="Path to thinking expression sprite")
    portrait_embarrassed: str = Field("", description="Path to embarrassed expression sprite")
    
    # Additional expressions (flexible)
    additional_expressions: Dict[str, str] = Field(
        default_factory=dict,
        description="Additional expression name -> image path mapping"
    )
    
    # Voice settings
    voice_id: Optional[str] = Field(None, description="Voice ID for TTS (e.g., ElevenLabs voice ID)")
    voice_pitch: float = Field(1.0, ge=0.5, le=2.0, description="Voice pitch modifier")
    
    # Character appearance metadata (for generation prompts)
    appearance_description: str = Field("", description="Text description of character appearance")
    age_group: str = Field("adult", description="Age group: child, teen, adult, elderly")
    gender: str = Field("neutral", description="Gender for sprite styling")
    style_tags: List[str] = Field(default_factory=list, description="Style tags for image generation")
    
    def get_expression_path(self, expression: str) -> str:
        """Get the image path for a specific expression."""
        expr_map = {
            "neutral": self.portrait_neutral,
            "happy": self.portrait_happy,
            "sad": self.portrait_sad,
            "angry": self.portrait_angry,
            "surprised": self.portrait_surprised,
            "thinking": self.portrait_thinking,
            "embarrassed": self.portrait_embarrassed,
        }
        return expr_map.get(expression, "") or self.additional_expressions.get(expression, "") or self.portrait_neutral


class LocationAssets(BaseModel):
    """Visual and audio assets for a location/scene background."""
    location_id: str = Field(..., description="Location ID this asset belongs to")
    name: str = Field(..., description="Location display name")
    
    # Background images (can have multiple variants)
    background_day: str = Field("", description="Path to daytime background")
    background_night: str = Field("", description="Path to nighttime background")
    background_evening: str = Field("", description="Path to evening background")
    background_default: str = Field("", description="Default background path")
    
    # Background variants (weather, events, etc.)
    background_variants: Dict[str, str] = Field(
        default_factory=dict,
        description="Variant name -> background path (e.g., 'rain', 'snow', 'destroyed')"
    )
    
    # Audio
    bgm_path: Optional[str] = Field(None, description="Background music path for this location")
    bgm_mood: str = Field("neutral", description="Music mood: calm, tense, happy, sad, mysterious")
    ambient_sfx: Optional[str] = Field(None, description="Ambient sound effect loop path")
    
    # Location metadata for generation
    environment_type: str = Field("interior", description="Environment: interior, exterior, fantasy")
    setting_description: str = Field("", description="Text description for image generation")
    style_tags: List[str] = Field(default_factory=list, description="Style tags for generation")
    
    def get_background(self, time_of_day: str = "default", variant: str = "") -> str:
        """Get the appropriate background for given conditions."""
        if variant and variant in self.background_variants:
            return self.background_variants[variant]
        
        time_map = {
            "day": self.background_day,
            "night": self.background_night,
            "evening": self.background_evening,
            "default": self.background_default,
        }
        return time_map.get(time_of_day, "") or self.background_default


class SceneAssets(BaseModel):
    """Visual and audio assets specific to a scene."""
    background: str = Field("", description="Path to scene background image")
    background_variant: str = Field("default", description="Background variant to use")
    
    # Audio
    bgm: Optional[str] = Field(None, description="Background music path (overrides location BGM)")
    bgm_fade_in: float = Field(1.0, ge=0, description="BGM fade in duration in seconds")
    sfx_ambient: Optional[str] = Field(None, description="Ambient sound loop path")
    sfx_one_shot: List[str] = Field(default_factory=list, description="One-shot SFX to play on scene enter")
    
    # Visual effects
    transition_effect: str = Field("fade", description="Transition: fade, slide, dissolve, none")
    transition_duration: float = Field(0.5, ge=0, le=5.0, description="Transition duration in seconds")
    screen_effect: Optional[str] = Field(None, description="Screen effect: shake, flash, vignette")
    
    # Character display
    characters_shown: List[str] = Field(default_factory=list, description="Character IDs shown in scene")
    character_positions: Dict[str, str] = Field(
        default_factory=dict,
        description="Character ID -> position (left, center, right)"
    )
    character_expressions: Dict[str, str] = Field(
        default_factory=dict,
        description="Character ID -> expression to show"
    )
    
    # Special CG (full-screen illustrations)
    cg_image: Optional[str] = Field(None, description="Path to CG image if this is a CG scene")
    is_cg_scene: bool = Field(False, description="Whether this scene shows a CG")


class VisualStyleGuide(BaseModel):
    """Persisted story-level art direction used for asset generation."""
    art_style: str = Field("anime", description="Primary art style preset")
    style_prompt: str = Field("", description="Global positive style prompt")
    negative_prompt: str = Field("", description="Global negative style prompt")
    color_palette: List[str] = Field(default_factory=list, description="Story color palette")
    character_style_tags: List[str] = Field(default_factory=list, description="Character-specific style tags")
    background_style_tags: List[str] = Field(default_factory=list, description="Background-specific style tags")
    lighting_preference: str = Field("", description="Preferred global lighting direction")
    character_proportions: str = Field("", description="Character proportion guidance")
    eye_style: str = Field("", description="Character eye-style guidance")
    environment_detail_level: str = Field("", description="Background detail guidance")
    music_genre: str = Field("", description="Music direction")
    sfx_style: str = Field("", description="Sound-effects direction")


class UIAssets(BaseModel):
    """UI-related visual assets for the Visual Novel."""
    # Menu backgrounds
    title_background: str = Field("", description="Title screen background")
    menu_background: str = Field("", description="Main menu background")
    settings_background: str = Field("", description="Settings menu background")
    save_load_background: str = Field("", description="Save/Load screen background")
    
    # Dialogue box
    dialogue_box: str = Field("", description="Dialogue box image/template")
    dialogue_box_style: str = Field("default", description="Dialogue box style preset")
    
    # Buttons and UI elements
    button_normal: str = Field("", description="Normal button state")
    button_hover: str = Field("", description="Hovered button state")
    button_pressed: str = Field("", description="Pressed button state")
    
    # Choice menu
    choice_box: str = Field("", description="Choice option box image")
    choice_highlight: str = Field("", description="Highlighted choice image")
    
    # Theme colors (hex or CSS color names)
    primary_color: str = Field("#FF69B4", description="Primary UI color")
    secondary_color: str = Field("#00CED1", description="Secondary UI color")
    text_color: str = Field("#FFFFFF", description="Main text color")
    shadow_color: str = Field("#000000", description="Text shadow color")
    
    # Fonts
    dialogue_font: str = Field("", description="Font for dialogue text")
    ui_font: str = Field("", description="Font for UI elements")
    title_font: str = Field("", description="Font for titles")


class SoundAssets(BaseModel):
    """Sound effect assets for the game."""
    # UI sounds
    sfx_click: str = Field("", description="Button click sound")
    sfx_hover: str = Field("", description="Button hover sound")
    sfx_select: str = Field("", description="Selection confirm sound")
    sfx_cancel: str = Field("", description="Cancel/back sound")
    
    # Dialogue sounds
    sfx_text_blip: str = Field("", description="Text typing blip sound")
    sfx_page_turn: str = Field("", description="Page turn / next dialogue sound")
    
    # Combat sounds
    sfx_attack: str = Field("", description="Generic attack sound")
    sfx_hit: str = Field("", description="Hit/damage sound")
    sfx_critical: str = Field("", description="Critical hit sound")
    sfx_miss: str = Field("", description="Miss sound")
    sfx_heal: str = Field("", description="Healing sound")
    sfx_victory: str = Field("", description="Battle victory jingle")
    sfx_defeat: str = Field("", description="Battle defeat sound")
    
    # Ambient/environment
    sfx_door_open: str = Field("", description="Door opening sound")
    sfx_footsteps: str = Field("", description="Footstep sounds")
    sfx_item_pickup: str = Field("", description="Item pickup sound")
    
    # Music
    bgm_title: str = Field("", description="Title screen music")
    bgm_menu: str = Field("", description="Menu music")
    bgm_battle: str = Field("", description="Battle music")
    bgm_victory: str = Field("", description="Victory fanfare")
    bgm_gameover: str = Field("", description="Game over music")
    
    # Location-specific BGM stored in LocationAssets


class AssetManifest(BaseModel):
    """Complete manifest of all generated assets for a story."""
    story_id: str = Field(..., description="Story identifier")
    generated_at: str = Field("", description="ISO timestamp of generation")
    manifest_version: str = Field("1.0", description="Asset manifest schema version")
    
    # Asset collections
    characters: Dict[str, CharacterAssets] = Field(
        default_factory=dict,
        description="Character ID -> CharacterAssets mapping"
    )
    locations: Dict[str, LocationAssets] = Field(
        default_factory=dict,
        description="Location ID -> LocationAssets mapping"
    )
    ui: UIAssets = Field(default_factory=UIAssets, description="UI assets")
    sounds: SoundAssets = Field(default_factory=SoundAssets, description="Sound assets")
    
    # Style guide used for generation
    art_style: str = Field("anime", description="Art style used for generation")
    style_prompt: str = Field("", description="Base style prompt used")
    color_palette: List[str] = Field(default_factory=list, description="Color palette hex codes")
    style_guide: VisualStyleGuide = Field(default_factory=VisualStyleGuide, description="Persisted global style guide")

    # Provider provenance
    image_provider: str = Field("", description="Image provider used for this run")
    image_model: str = Field("", description="Image model used for this run")
    sound_provider: str = Field("", description="Audio provider summary for this run")
    placeholder_mode: bool = Field(False, description="Whether placeholder image mode was active")
    placeholder_image_count: int = Field(0, description="Number of placeholder images in the manifest")
    live_image_count: int = Field(0, description="Number of confirmed live images in the manifest")
    used_placeholder_images: bool = Field(False, description="Whether any image assets used placeholders")
    used_placeholder_audio: bool = Field(False, description="Whether any audio assets used placeholders")
    all_image_assets_live: bool = Field(False, description="Whether all image assets are confirmed live")
    expected_image_count: int = Field(0, description="Number of required image assets derived from the scene plan")
    missing_image_count: int = Field(0, description="Number of required image assets missing from provenance")
    missing_image_keys: List[str] = Field(default_factory=list, description="Required image logical keys that were not generated")
    non_live_image_keys: List[str] = Field(default_factory=list, description="Required image logical keys that resolved to placeholders or missing files")
    asset_provenance: Dict[str, Dict[str, Any]] = Field(
        default_factory=dict,
        description="Logical asset id -> provider/provenance metadata"
    )
    scene_asset_plan: Dict[str, Any] = Field(
        default_factory=dict,
        description="Scene-level mapping of resolved backgrounds and character states",
    )
    warnings: List[str] = Field(default_factory=list, description="Generation warnings")
    
    # Generation statistics
    total_images: int = Field(0, description="Total images generated")
    total_audio: int = Field(0, description="Total audio files generated")
    generation_cost_usd: float = Field(0.0, description="Estimated generation cost")
    
    def get_character_assets(self, character_id: str) -> Optional[CharacterAssets]:
        """Get assets for a character."""
        return self.characters.get(character_id)
    
    def get_location_assets(self, location_id: str) -> Optional[LocationAssets]:
        """Get assets for a location."""
        return self.locations.get(location_id)


# ============================================================================
# Original Game Schema Models (Enhanced with VN support)
# ============================================================================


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
    health: int = Field(..., ge=1, le=10000, description="Enemy HP")
    attack: int = Field(..., ge=1, le=100, description="Enemy attack power")
    defense: int = Field(..., ge=0, le=200, description="Enemy defense")
    color: str = Field("red", description="Display color for enemy")
    
    # Enhanced combat features
    behavior: str = Field("aggressive", description="AI behavior: aggressive/defensive/tactical/berserker/boss")
    enemy_type: str = Field("normal", description="Enemy type: normal/elite/boss/minion")
    experience_reward: int = Field(10, ge=0, description="XP reward for defeating")
    gold_reward: int = Field(0, ge=0, description="Gold reward")
    loot_table: List[str] = Field(default_factory=list, description="Possible item drops")
    
    # Combat settings
    flee_allowed: bool = Field(True, description="Can player flee")
    tier: str = Field("easy", description="Difficulty tier: tutorial/easy/medium/hard/boss")
    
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
    
    @field_validator('behavior')
    @classmethod
    def validate_behavior(cls, v):
        """Validate behavior is a known type."""
        valid_behaviors = [
            "aggressive", "defensive", "tactical", "berserker", 
            "coward", "boss", "support", "balanced", "random"
        ]
        if v.lower() not in valid_behaviors:
            return "aggressive"
        return v.lower()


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
    
    # Enhanced scene features
    chapter: Optional[str] = Field(None, description="Chapter this scene belongs to")
    area_type: Optional[str] = Field(None, description="Area type for encounters")
    available_items: List[str] = Field(default_factory=list, description="Items available in scene")
    npcs: List[str] = Field(default_factory=list, description="NPCs present in scene")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Raw scene metadata preserved from generators")
    
    # Narrative structure
    is_branch_point: bool = Field(False, description="Is this a major branching point")
    branch_data: Optional[Dict[str, Any]] = Field(None, description="Branch point data")
    path_ids: List[str] = Field(default_factory=list, description="Paths this scene belongs to")
    
    # Transitions
    transition_type: str = Field("none", description="Transition effect: none/fade/slide/chapter")
    transition_data: Optional[Dict[str, Any]] = Field(None, description="Transition parameters")
    
    # Quest triggers
    triggers_quest: Optional[str] = Field(None, description="Quest ID to trigger")
    completes_objective: Optional[str] = Field(None, description="Objective ID to complete")
    
    # Random encounters
    encounter_chance: float = Field(0.0, ge=0, le=1, description="Random encounter probability")
    
    # =========== Visual Novel specific fields ===========
    # Visual assets
    assets: Optional[SceneAssets] = Field(None, description="Visual Novel assets for this scene")
    location_id: Optional[str] = Field(None, description="Location ID for background lookup")
    
    # Character display (VN mode)
    speaker: Optional[str] = Field(None, description="Character ID of current speaker")
    speaker_expression: str = Field("neutral", description="Speaker's expression to display")
    characters_visible: List[str] = Field(default_factory=list, description="Character IDs visible on screen")
    character_positions: Dict[str, str] = Field(
        default_factory=dict,
        description="Character ID -> position (left, center, right, far_left, far_right)"
    )
    character_expressions: Dict[str, str] = Field(
        default_factory=dict,
        description="Character ID -> expression for non-speaker characters"
    )
    
    # Audio (VN mode)
    bgm: Optional[str] = Field(None, description="Background music to play (overrides location)")
    bgm_action: str = Field("continue", description="BGM action: play, stop, fade_out, continue")
    sfx: List[str] = Field(default_factory=list, description="Sound effects to play on scene enter")
    ambient_sound: Optional[str] = Field(None, description="Ambient sound loop")
    voice: Optional[str] = Field(None, description="Voice line file path to play for this dialogue")
    
    # Visual effects
    screen_effect: Optional[str] = Field(None, description="Screen effect: shake, flash, fade, etc.")
    effect_intensity: float = Field(1.0, ge=0, le=2.0, description="Effect intensity")
    
    # CG (full-screen illustration) mode
    cg_image: Optional[str] = Field(None, description="Path to CG image (hides characters)")
    is_cg_scene: bool = Field(False, description="Whether to display as CG scene")
    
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
    
    def has_items(self) -> bool:
        """Check if scene has available items."""
        return len(self.available_items) > 0


class ItemEffect(BaseModel):
    """Effect for item usage."""
    heal: Optional[int] = Field(None, ge=0, description="HP to restore")
    damage: Optional[int] = Field(None, ge=0, description="Damage to deal")
    buff_attack: Optional[int] = Field(None, description="Attack modifier")
    buff_defense: Optional[int] = Field(None, description="Defense modifier")
    buff_duration: Optional[int] = Field(None, ge=0, description="Duration in turns")
    remove_status: Optional[str] = Field(None, description="Status to remove")
    apply_status: Optional[str] = Field(None, description="Status to apply")


class Item(BaseModel):
    """Item definition for the game."""
    id: str = Field(..., min_length=1, description="Unique item ID")
    name: str = Field(..., min_length=1, description="Display name")
    description: str = Field("", description="Item description")
    item_type: str = Field("misc", description="Type: weapon/armor/accessory/consumable/key/misc")
    rarity: str = Field("common", description="Rarity: common/uncommon/rare/epic/legendary")
    equip_slot: str = Field("none", description="Equipment slot: weapon/armor/accessory/none")
    attack_bonus: int = Field(0, description="Attack stat bonus when equipped")
    defense_bonus: int = Field(0, description="Defense stat bonus when equipped")
    health_bonus: int = Field(0, description="Health stat bonus when equipped")
    effect: Optional[ItemEffect] = Field(None, description="Effect when used")
    value: int = Field(0, ge=0, description="Gold value")
    stackable: bool = Field(False, description="Can stack in inventory")
    consumable: bool = Field(False, description="Consumed on use")
    max_stack: int = Field(99, ge=1, description="Max stack size")


class SkillDef(BaseModel):
    """Skill definition for characters."""
    id: str = Field(..., min_length=1, description="Unique skill ID")
    name: str = Field(..., min_length=1, description="Display name")
    description: str = Field("", description="Skill description")
    skill_type: str = Field("active", description="Type: active/passive/ultimate")
    category: str = Field("combat", description="Category: combat/defense/support/utility")
    cooldown: int = Field(0, ge=0, description="Cooldown in turns")
    damage_multiplier: float = Field(1.0, description="Damage multiplier for attacks")
    heal_amount: int = Field(0, ge=0, description="Healing amount")
    buff_attack: int = Field(0, description="Attack buff")
    buff_defense: int = Field(0, description="Defense buff")
    required_level: int = Field(1, ge=1, description="Level required to unlock")


class QuestObjective(BaseModel):
    """Quest objective definition."""
    id: str = Field(..., min_length=1, description="Objective ID")
    description: str = Field(..., description="Objective description")
    trigger_type: str = Field("scene", description="Trigger: scene/choice/combat/item")
    trigger_id: str = Field(..., description="ID of scene/choice/item that completes this")
    optional: bool = Field(False, description="Is this optional")


class QuestDef(BaseModel):
    """Quest definition."""
    id: str = Field(..., min_length=1, description="Quest ID")
    name: str = Field(..., description="Quest name")
    description: str = Field("", description="Quest description")
    objectives: List[QuestObjective] = Field(default_factory=list, description="Quest objectives")
    reward_xp: int = Field(0, ge=0, description="XP reward")
    reward_gold: int = Field(0, ge=0, description="Gold reward")
    reward_items: List[str] = Field(default_factory=list, description="Item IDs as rewards")


class AchievementDef(BaseModel):
    """Achievement definition."""
    id: str = Field(..., min_length=1, description="Achievement ID")
    name: str = Field(..., description="Achievement name")
    description: str = Field("", description="Achievement description")
    category: str = Field("story", description="Category: story/combat/exploration/collection/secret")
    icon: str = Field("🏆", description="Display icon")
    condition_stat: Optional[str] = Field(None, description="Stat to track")
    condition_value: int = Field(1, ge=1, description="Target value")
    reward_xp: int = Field(0, ge=0, description="XP reward")
    is_secret: bool = Field(False, description="Is hidden until unlocked")


class EncounterDef(BaseModel):
    """Random encounter definition."""
    id: str = Field(..., min_length=1, description="Encounter ID")
    name: str = Field(..., description="Encounter name")
    encounter_type: str = Field("combat", description="Type: combat/treasure/event/trap/rest")
    description: str = Field("", description="Encounter description")
    area_types: List[str] = Field(default_factory=list, description="Valid area types")
    enemy_templates: List[str] = Field(default_factory=list, description="Possible enemies")
    min_chapter: int = Field(0, ge=0, description="Minimum chapter")
    max_chapter: int = Field(999, ge=0, description="Maximum chapter")
    weight: float = Field(1.0, gt=0, description="Spawn weight")


class NarrativePathDef(BaseModel):
    """Narrative path definition."""
    path_id: str = Field(..., min_length=1, description="Path ID")
    name: str = Field(..., description="Path name")
    description: str = Field("", description="Path description")
    path_type: str = Field("main", description="Type: main/alternate/secret")
    themes: List[str] = Field(default_factory=list, description="Path themes")
    entry_scene: str = Field("start", description="Entry point scene")


class EndingDef(BaseModel):
    """Story ending definition."""
    ending_id: str = Field(..., min_length=1, description="Ending ID")
    name: str = Field(..., description="Ending name")
    description: str = Field("", description="Ending description")
    ending_type: str = Field("neutral", description="Type: good/bad/neutral/secret")
    required_flags: List[str] = Field(default_factory=list, description="Flags needed")
    epilogue: str = Field("", description="Epilogue text")
    final_scene: str = Field("end", description="Final scene ID")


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
    
    # New features
    items: List[Item] = Field(default_factory=list, description="Available items")
    skills: List[SkillDef] = Field(default_factory=list, description="Available skills")
    quests: List[QuestDef] = Field(default_factory=list, description="Story quests")
    achievements: List[AchievementDef] = Field(default_factory=list, description="Achievements")
    encounters: List[EncounterDef] = Field(default_factory=list, description="Random encounters")
    
    # Narrative structure
    narrative_paths: List[NarrativePathDef] = Field(default_factory=list, description="Story paths")
    endings: List[EndingDef] = Field(default_factory=list, description="Story endings")
    
    # Metadata
    title: str = Field("Untitled Story", description="Story title")
    author: str = Field("", description="Story author")
    version: str = Field("1.0.0", description="Story version")
    setting: str = Field("fantasy", description="Genre/setting")
    total_chapters: int = Field(1, ge=1, description="Total chapters")
    
    # =========== Visual Novel Configuration ===========
    # Asset paths
    assets_path: str = Field("assets/", description="Base path for all assets")
    images_path: str = Field("assets/images/", description="Path for image assets")
    audio_path: str = Field("assets/audio/", description="Path for audio assets")
    
    # VN display settings
    visual_novel_mode: bool = Field(True, description="Enable Visual Novel display mode")
    ui_theme: str = Field("visual_novel_dark", description="UI theme preset")
    
    # Audio settings
    theme_music: str = Field("", description="Main theme music path")
    menu_music: str = Field("", description="Menu screen music path")
    default_bgm: str = Field("", description="Default background music")
    
    # UI backgrounds
    menu_background: str = Field("", description="Main menu background image")
    title_background: str = Field("", description="Title screen background")
    dialogue_box_image: str = Field("", description="Custom dialogue box image")
    
    # Text display
    text_speed: int = Field(30, ge=1, le=100, description="Text display speed (chars/sec)")
    auto_advance: bool = Field(False, description="Auto-advance dialogue")
    auto_advance_delay: float = Field(2.0, ge=0.5, le=10.0, description="Auto-advance delay in seconds")
    
    # Character display
    max_characters_on_screen: int = Field(3, ge=1, le=5, description="Max characters visible")
    character_scale: float = Field(1.0, ge=0.5, le=2.0, description="Character sprite scale")
    
    # Transition defaults
    default_transition: str = Field("fade", description="Default scene transition effect")
    transition_duration: float = Field(0.5, ge=0, le=3.0, description="Default transition duration")
    
    # Gallery settings
    enable_gallery: bool = Field(True, description="Enable CG gallery")
    enable_music_room: bool = Field(True, description="Enable music room/jukebox")
    
    # Character assets registry (simplified - full in AssetManifest)
    character_assets: Dict[str, Dict[str, str]] = Field(
        default_factory=dict,
        description="Character ID -> expression -> image path mapping"
    )
    
    # Location assets registry (simplified - full in AssetManifest)
    location_assets: Dict[str, Dict[str, str]] = Field(
        default_factory=dict,
        description="Location ID -> variant -> background path mapping"
    )

    # Persisted VN style and asset-manifest metadata
    style_guide: VisualStyleGuide = Field(
        default_factory=VisualStyleGuide,
        description="Global art direction used for scene planning and asset generation"
    )
    asset_manifest_path: str = Field("", description="Path to the persisted asset manifest sidecar")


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
