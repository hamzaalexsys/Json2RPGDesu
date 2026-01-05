"""
Procedural Encounter Generation System.

This module provides dynamic encounter generation including:
- Random encounter tables
- Probability-based spawning
- Area-specific encounters
- Dynamic difficulty adjustment
"""

import random
import logging
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Callable, Set
from enum import Enum

from game.core.events import EventSystem, EventType

logger = logging.getLogger(__name__)


class EncounterType(Enum):
    """Types of encounters."""
    COMBAT = "combat"           # Fight encounter
    TREASURE = "treasure"       # Find items/gold
    NPC = "npc"                 # Meet an NPC
    EVENT = "event"             # Story/random event
    TRAP = "trap"               # Dangerous obstacle
    REST = "rest"               # Safe rest point
    MERCHANT = "merchant"       # Trading opportunity
    PUZZLE = "puzzle"           # Problem to solve


class AreaType(Enum):
    """Area types that affect encounter tables."""
    FOREST = "forest"
    DUNGEON = "dungeon"
    TOWN = "town"
    WILDERNESS = "wilderness"
    CAVE = "cave"
    CASTLE = "castle"
    VILLAGE = "village"
    ROAD = "road"
    MOUNTAIN = "mountain"
    SWAMP = "swamp"


@dataclass
class EncounterTemplate:
    """Template for generating encounters."""
    id: str
    name: str
    encounter_type: EncounterType
    description: str
    
    # Spawn conditions
    min_chapter: int = 0
    max_chapter: int = 999
    valid_areas: List[AreaType] = field(default_factory=list)
    required_flags: List[str] = field(default_factory=list)
    excluded_flags: List[str] = field(default_factory=list)
    
    # Probability
    base_weight: float = 1.0  # Higher = more common
    
    # Combat data (if applicable)
    enemy_templates: List[str] = field(default_factory=list)
    enemy_count_range: tuple = (1, 1)
    
    # Rewards (if applicable)
    gold_range: tuple = (0, 0)
    item_pool: List[str] = field(default_factory=list)
    item_count: int = 1
    xp_reward: int = 0
    
    # Effects
    health_effect: int = 0  # +/- HP
    apply_status: Optional[str] = None
    
    # Scene generation
    scene_prefix: str = ""
    custom_choices: List[Dict[str, Any]] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "encounter_type": self.encounter_type.value,
            "description": self.description,
            "min_chapter": self.min_chapter,
            "max_chapter": self.max_chapter,
            "valid_areas": [a.value for a in self.valid_areas],
            "base_weight": self.base_weight,
            "enemy_templates": self.enemy_templates,
            "enemy_count_range": list(self.enemy_count_range),
            "gold_range": list(self.gold_range),
            "item_pool": self.item_pool,
            "xp_reward": self.xp_reward
        }


@dataclass
class GeneratedEncounter:
    """A fully generated encounter instance."""
    template_id: str
    encounter_type: EncounterType
    name: str
    description: str
    
    # Generated content
    enemies: List[Dict[str, Any]] = field(default_factory=list)
    rewards: Dict[str, Any] = field(default_factory=lambda: {"gold": 0, "items": [], "xp": 0})
    effects: Dict[str, Any] = field(default_factory=dict)
    choices: List[Dict[str, Any]] = field(default_factory=list)
    
    # Metadata
    area_type: Optional[AreaType] = None
    chapter: int = 0
    is_avoidable: bool = True
    
    def to_scene_data(self, scene_id: str) -> Dict[str, Any]:
        """Convert to scene data format."""
        scene = {
            "scene_id": scene_id,
            "description": [
                {"text": self.description}
            ],
            "choices": self.choices or []
        }
        
        if self.encounter_type == EncounterType.COMBAT and self.enemies:
            scene["combat"] = self.enemies[0]  # Primary enemy
        
        if self.effects:
            scene["effects"] = self.effects
        
        return scene


class EncounterTable:
    """
    Table of possible encounters for an area.
    
    Manages weighted random selection of encounters based on
    area type, player progress, and game state.
    """
    
    def __init__(self, area_type: AreaType):
        """
        Initialize encounter table.
        
        Args:
            area_type: The area this table is for
        """
        self.area_type = area_type
        self._templates: List[EncounterTemplate] = []
        self._encounter_history: List[str] = []
        self._max_history = 10
    
    def add_template(self, template: EncounterTemplate) -> None:
        """Add an encounter template to the table."""
        self._templates.append(template)
    
    def remove_template(self, template_id: str) -> bool:
        """Remove a template by ID."""
        for i, t in enumerate(self._templates):
            if t.id == template_id:
                self._templates.pop(i)
                return True
        return False
    
    def get_valid_templates(
        self,
        chapter: int = 0,
        active_flags: Optional[Set[str]] = None
    ) -> List[EncounterTemplate]:
        """
        Get templates valid for current game state.
        
        Args:
            chapter: Current chapter number
            active_flags: Currently active game flags
            
        Returns:
            List of valid encounter templates
        """
        active_flags = active_flags or set()
        valid = []
        
        for template in self._templates:
            # Check chapter range
            if chapter < template.min_chapter or chapter > template.max_chapter:
                continue
            
            # Check area validity
            if template.valid_areas and self.area_type not in template.valid_areas:
                continue
            
            # Check required flags
            if template.required_flags:
                if not all(flag in active_flags for flag in template.required_flags):
                    continue
            
            # Check excluded flags
            if template.excluded_flags:
                if any(flag in active_flags for flag in template.excluded_flags):
                    continue
            
            valid.append(template)
        
        return valid
    
    def select_encounter(
        self,
        chapter: int = 0,
        active_flags: Optional[Set[str]] = None,
        avoid_recent: bool = True
    ) -> Optional[EncounterTemplate]:
        """
        Select a random encounter from valid templates.
        
        Args:
            chapter: Current chapter
            active_flags: Active game flags
            avoid_recent: Avoid recently encountered templates
            
        Returns:
            Selected encounter template or None
        """
        valid = self.get_valid_templates(chapter, active_flags)
        
        if not valid:
            return None
        
        # Adjust weights to avoid recent encounters
        weights = []
        for template in valid:
            weight = template.base_weight
            if avoid_recent and template.id in self._encounter_history[-5:]:
                weight *= 0.2  # Reduce weight for recent encounters
            weights.append(weight)
        
        # Weighted random selection
        total_weight = sum(weights)
        if total_weight <= 0:
            return random.choice(valid)
        
        roll = random.uniform(0, total_weight)
        cumulative = 0
        
        for template, weight in zip(valid, weights):
            cumulative += weight
            if roll <= cumulative:
                self._encounter_history.append(template.id)
                if len(self._encounter_history) > self._max_history:
                    self._encounter_history.pop(0)
                return template
        
        return valid[-1]


class EncounterGenerator:
    """
    Generates procedural encounters from templates.
    
    Features:
    - Area-specific encounter tables
    - Dynamic difficulty scaling
    - Encounter history tracking
    - Random event generation
    
    Example:
        generator = EncounterGenerator()
        generator.load_default_templates()
        
        encounter = generator.generate(
            area_type=AreaType.FOREST,
            chapter=3,
            player_level=5
        )
    """
    
    def __init__(self, event_system: Optional[EventSystem] = None):
        """
        Initialize the encounter generator.
        
        Args:
            event_system: Optional event system for notifications
        """
        self._events = event_system
        self._tables: Dict[AreaType, EncounterTable] = {}
        self._active_flags: Set[str] = set()
        self._current_chapter: int = 0
        
        # Create tables for each area type
        for area in AreaType:
            self._tables[area] = EncounterTable(area)
    
    def add_template(self, template: EncounterTemplate) -> None:
        """Add a template to appropriate tables."""
        if template.valid_areas:
            for area in template.valid_areas:
                self._tables[area].add_template(template)
        else:
            # Add to all tables
            for table in self._tables.values():
                table.add_template(template)
    
    def set_flag(self, flag: str) -> None:
        """Set a game state flag."""
        self._active_flags.add(flag)
    
    def clear_flag(self, flag: str) -> None:
        """Clear a game state flag."""
        self._active_flags.discard(flag)
    
    def set_chapter(self, chapter: int) -> None:
        """Set current chapter."""
        self._current_chapter = chapter
    
    def generate(
        self,
        area_type: AreaType,
        chapter: Optional[int] = None,
        player_level: int = 1,
        force_type: Optional[EncounterType] = None
    ) -> Optional[GeneratedEncounter]:
        """
        Generate a random encounter.
        
        Args:
            area_type: Type of area for encounter
            chapter: Override chapter number
            player_level: Player level for scaling
            force_type: Force a specific encounter type
            
        Returns:
            Generated encounter or None if no valid templates
        """
        chapter = chapter if chapter is not None else self._current_chapter
        table = self._tables.get(area_type)
        
        if not table:
            return None
        
        # Get valid templates, optionally filtered by type
        valid = table.get_valid_templates(chapter, self._active_flags)
        if force_type:
            valid = [t for t in valid if t.encounter_type == force_type]
        
        if not valid:
            return None
        
        # Select template
        template = table.select_encounter(chapter, self._active_flags)
        if not template:
            return None
        
        # Generate encounter from template
        encounter = self._generate_from_template(template, chapter, player_level, area_type)
        
        # Emit event
        if self._events and encounter:
            self._events.emit(EventType.ENCOUNTER_TRIGGERED, {
                'template_id': template.id,
                'encounter_type': encounter.encounter_type.value,
                'area': area_type.value,
                'chapter': chapter
            })
        
        return encounter
    
    def _generate_from_template(
        self,
        template: EncounterTemplate,
        chapter: int,
        player_level: int,
        area_type: AreaType
    ) -> GeneratedEncounter:
        """Generate a concrete encounter from a template."""
        encounter = GeneratedEncounter(
            template_id=template.id,
            encounter_type=template.encounter_type,
            name=template.name,
            description=template.description,
            area_type=area_type,
            chapter=chapter
        )
        
        # Generate combat enemies
        if template.encounter_type == EncounterType.COMBAT and template.enemy_templates:
            min_enemies, max_enemies = template.enemy_count_range
            count = random.randint(min_enemies, max_enemies)
            
            for i in range(count):
                enemy_template = random.choice(template.enemy_templates)
                enemy = self._generate_enemy(enemy_template, chapter, player_level)
                encounter.enemies.append(enemy)
        
        # Generate rewards
        if template.gold_range[1] > 0:
            gold = random.randint(template.gold_range[0], template.gold_range[1])
            gold = int(gold * (1 + chapter * 0.1))  # Scale with chapter
            encounter.rewards["gold"] = gold
        
        if template.item_pool:
            items = random.sample(
                template.item_pool,
                min(template.item_count, len(template.item_pool))
            )
            encounter.rewards["items"] = items
        
        if template.xp_reward > 0:
            xp = int(template.xp_reward * (1 + chapter * 0.15))
            encounter.rewards["xp"] = xp
        
        # Apply effects
        if template.health_effect != 0:
            encounter.effects["health"] = template.health_effect
        if template.apply_status:
            encounter.effects["status"] = template.apply_status
        
        # Copy or generate choices
        if template.custom_choices:
            encounter.choices = template.custom_choices.copy()
        else:
            encounter.choices = self._generate_default_choices(template)
        
        return encounter
    
    def _generate_enemy(
        self,
        template_name: str,
        chapter: int,
        player_level: int
    ) -> Dict[str, Any]:
        """Generate an enemy based on template and scaling."""
        # Base stats that scale with chapter
        base_health = 30 + (chapter * 15) + (player_level * 5)
        base_attack = 5 + (chapter * 2) + int(player_level * 0.5)
        base_defense = 3 + (chapter * 1) + int(player_level * 0.3)
        
        # Add randomness
        health = int(base_health * random.uniform(0.9, 1.1))
        attack = int(base_attack * random.uniform(0.9, 1.1))
        defense = int(base_defense * random.uniform(0.9, 1.1))
        
        return {
            "name": template_name,
            "health": health,
            "attack": attack,
            "defense": defense,
            "experience_reward": int((health + attack * 2) * 0.5),
            "behavior": "aggressive"
        }
    
    def _generate_default_choices(
        self,
        template: EncounterTemplate
    ) -> List[Dict[str, Any]]:
        """Generate default choices for an encounter."""
        if template.encounter_type == EncounterType.COMBAT:
            return [
                {
                    "text": "Fight!",
                    "action": "combat"
                },
                {
                    "text": "Try to flee",
                    "action": "flee",
                    "requires_check": True
                }
            ]
        elif template.encounter_type == EncounterType.TREASURE:
            return [
                {
                    "text": "Take the treasure",
                    "action": "take_reward"
                },
                {
                    "text": "Leave it alone",
                    "action": "ignore"
                }
            ]
        elif template.encounter_type == EncounterType.TRAP:
            return [
                {
                    "text": "Try to disarm",
                    "action": "disarm",
                    "requires_check": True
                },
                {
                    "text": "Carefully avoid",
                    "action": "avoid"
                },
                {
                    "text": "Rush through",
                    "action": "trigger"
                }
            ]
        else:
            return [
                {
                    "text": "Continue",
                    "action": "continue"
                }
            ]
    
    def check_random_encounter(
        self,
        area_type: AreaType,
        base_chance: float = 0.2
    ) -> Optional[GeneratedEncounter]:
        """
        Check for a random encounter with probability.
        
        Args:
            area_type: Current area type
            base_chance: Base probability (0.0 to 1.0)
            
        Returns:
            Generated encounter if triggered, None otherwise
        """
        if random.random() > base_chance:
            return None
        
        return self.generate(area_type)
    
    def load_default_templates(self) -> int:
        """
        Load default encounter templates.
        
        Returns:
            Number of templates loaded
        """
        default_templates = [
            # Combat encounters
            EncounterTemplate(
                id="wolf_pack",
                name="Wolf Pack",
                encounter_type=EncounterType.COMBAT,
                description="A pack of wolves emerges from the shadows, their eyes gleaming with hunger.",
                valid_areas=[AreaType.FOREST, AreaType.WILDERNESS, AreaType.MOUNTAIN],
                base_weight=1.5,
                enemy_templates=["Wolf", "Gray Wolf"],
                enemy_count_range=(1, 3)
            ),
            EncounterTemplate(
                id="bandit_ambush",
                name="Bandit Ambush",
                encounter_type=EncounterType.COMBAT,
                description="Bandits leap from hiding spots, weapons drawn!",
                valid_areas=[AreaType.ROAD, AreaType.FOREST],
                base_weight=1.2,
                enemy_templates=["Bandit", "Bandit Scout"],
                enemy_count_range=(1, 3),
                gold_range=(10, 30)
            ),
            EncounterTemplate(
                id="skeleton_patrol",
                name="Skeleton Patrol",
                encounter_type=EncounterType.COMBAT,
                description="Skeletal warriors rise from the ground, rattling bones echoing in the darkness.",
                valid_areas=[AreaType.DUNGEON, AreaType.CAVE, AreaType.CASTLE],
                base_weight=1.3,
                enemy_templates=["Skeleton", "Skeleton Warrior"],
                enemy_count_range=(1, 4)
            ),
            EncounterTemplate(
                id="goblin_scouts",
                name="Goblin Scouts",
                encounter_type=EncounterType.COMBAT,
                description="A group of goblins spots you and attacks with crude weapons!",
                valid_areas=[AreaType.CAVE, AreaType.FOREST, AreaType.SWAMP],
                base_weight=1.4,
                enemy_templates=["Goblin", "Goblin Archer"],
                enemy_count_range=(2, 4),
                gold_range=(5, 15)
            ),
            
            # Treasure encounters
            EncounterTemplate(
                id="hidden_cache",
                name="Hidden Cache",
                encounter_type=EncounterType.TREASURE,
                description="You discover a hidden cache of supplies!",
                valid_areas=[AreaType.DUNGEON, AreaType.CAVE, AreaType.CASTLE],
                base_weight=0.8,
                gold_range=(15, 40),
                item_pool=["health_potion", "antidote"]
            ),
            EncounterTemplate(
                id="travelers_pack",
                name="Abandoned Pack",
                encounter_type=EncounterType.TREASURE,
                description="An abandoned traveler's pack lies by the roadside.",
                valid_areas=[AreaType.ROAD, AreaType.FOREST],
                base_weight=0.6,
                gold_range=(5, 20),
                item_pool=["health_potion", "attack_elixir"]
            ),
            
            # Trap encounters
            EncounterTemplate(
                id="pit_trap",
                name="Pit Trap",
                encounter_type=EncounterType.TRAP,
                description="The ground suddenly gives way beneath your feet!",
                valid_areas=[AreaType.DUNGEON, AreaType.CAVE],
                base_weight=0.5,
                health_effect=-15
            ),
            EncounterTemplate(
                id="poison_spores",
                name="Poison Spores",
                encounter_type=EncounterType.TRAP,
                description="Strange mushrooms release toxic spores into the air!",
                valid_areas=[AreaType.CAVE, AreaType.SWAMP, AreaType.FOREST],
                base_weight=0.4,
                health_effect=-10,
                apply_status="poison"
            ),
            
            # Rest encounters
            EncounterTemplate(
                id="safe_clearing",
                name="Safe Clearing",
                encounter_type=EncounterType.REST,
                description="You find a peaceful clearing, perfect for a moment of rest.",
                valid_areas=[AreaType.FOREST, AreaType.WILDERNESS],
                base_weight=0.4,
                health_effect=20
            ),
            EncounterTemplate(
                id="abandoned_campsite",
                name="Abandoned Campsite",
                encounter_type=EncounterType.REST,
                description="An abandoned campsite offers shelter and a chance to recover.",
                valid_areas=[AreaType.ROAD, AreaType.MOUNTAIN],
                base_weight=0.3,
                health_effect=30
            ),
            
            # Event encounters
            EncounterTemplate(
                id="mysterious_shrine",
                name="Mysterious Shrine",
                encounter_type=EncounterType.EVENT,
                description="A mysterious shrine stands before you, emanating strange energy.",
                valid_areas=[AreaType.FOREST, AreaType.MOUNTAIN, AreaType.DUNGEON],
                base_weight=0.3,
                custom_choices=[
                    {"text": "Pray at the shrine", "action": "pray"},
                    {"text": "Examine it carefully", "action": "examine"},
                    {"text": "Leave it alone", "action": "ignore"}
                ]
            ),
            
            # Merchant encounters
            EncounterTemplate(
                id="traveling_merchant",
                name="Traveling Merchant",
                encounter_type=EncounterType.MERCHANT,
                description="A cheerful merchant waves at you from their cart.",
                valid_areas=[AreaType.ROAD, AreaType.TOWN, AreaType.VILLAGE],
                base_weight=0.5,
                custom_choices=[
                    {"text": "Browse wares", "action": "shop"},
                    {"text": "Trade items", "action": "trade"},
                    {"text": "Continue on", "action": "ignore"}
                ]
            ),
        ]
        
        for template in default_templates:
            self.add_template(template)
        
        logger.info(f"Loaded {len(default_templates)} default encounter templates")
        return len(default_templates)
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize state for saving."""
        return {
            "active_flags": list(self._active_flags),
            "current_chapter": self._current_chapter,
            "table_history": {
                area.value: table._encounter_history 
                for area, table in self._tables.items()
            }
        }
    
    def from_dict(self, data: Dict[str, Any]) -> None:
        """Restore state from save data."""
        self._active_flags = set(data.get("active_flags", []))
        self._current_chapter = data.get("current_chapter", 0)
        
        for area_value, history in data.get("table_history", {}).items():
            try:
                area = AreaType(area_value)
                if area in self._tables:
                    self._tables[area]._encounter_history = history
            except ValueError:
                continue

