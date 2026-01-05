"""
Combat Balancer Agent for procedural difficulty scaling.

This agent analyzes the narrative structure and generates balanced
combat encounters that scale appropriately throughout the story.
"""

import asyncio
import logging
import math
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple
from enum import Enum

logger = logging.getLogger(__name__)


class DifficultyTier(Enum):
    """Combat difficulty tiers."""
    TUTORIAL = "tutorial"      # First encounters, very easy
    EASY = "easy"              # Early game
    MEDIUM = "medium"          # Mid game
    HARD = "hard"              # Late game
    BOSS = "boss"              # Chapter boss fights
    FINAL_BOSS = "final_boss"  # Story climax


@dataclass
class CombatTemplate:
    """Template for generating combat encounters."""
    tier: DifficultyTier
    
    # Enemy base stats
    base_health: int
    base_attack: int
    base_defense: int
    
    # Scaling per chapter
    health_scale: float = 1.1
    attack_scale: float = 1.08
    defense_scale: float = 1.05
    
    # Encounter composition
    min_enemies: int = 1
    max_enemies: int = 1
    enemy_types: List[str] = field(default_factory=list)
    
    # Rewards
    base_xp: int = 10
    xp_scale: float = 1.15
    gold_range: Tuple[int, int] = (5, 15)
    loot_chance: float = 0.2
    
    # Behavior
    default_behavior: str = "aggressive"


# Default combat templates for each tier
DEFAULT_TEMPLATES: Dict[DifficultyTier, CombatTemplate] = {
    DifficultyTier.TUTORIAL: CombatTemplate(
        tier=DifficultyTier.TUTORIAL,
        base_health=30,
        base_attack=5,
        base_defense=2,
        min_enemies=1,
        max_enemies=1,
        base_xp=5,
        gold_range=(1, 5),
        default_behavior="balanced"
    ),
    DifficultyTier.EASY: CombatTemplate(
        tier=DifficultyTier.EASY,
        base_health=50,
        base_attack=8,
        base_defense=4,
        min_enemies=1,
        max_enemies=2,
        base_xp=15,
        gold_range=(5, 15),
        loot_chance=0.15,
        default_behavior="aggressive"
    ),
    DifficultyTier.MEDIUM: CombatTemplate(
        tier=DifficultyTier.MEDIUM,
        base_health=80,
        base_attack=12,
        base_defense=6,
        min_enemies=1,
        max_enemies=3,
        base_xp=30,
        gold_range=(15, 35),
        loot_chance=0.25,
        default_behavior="tactical"
    ),
    DifficultyTier.HARD: CombatTemplate(
        tier=DifficultyTier.HARD,
        base_health=120,
        base_attack=18,
        base_defense=10,
        min_enemies=1,
        max_enemies=3,
        base_xp=60,
        gold_range=(30, 60),
        loot_chance=0.35,
        default_behavior="tactical"
    ),
    DifficultyTier.BOSS: CombatTemplate(
        tier=DifficultyTier.BOSS,
        base_health=200,
        base_attack=20,
        base_defense=12,
        min_enemies=1,
        max_enemies=1,
        base_xp=150,
        gold_range=(75, 150),
        loot_chance=0.8,
        default_behavior="boss"
    ),
    DifficultyTier.FINAL_BOSS: CombatTemplate(
        tier=DifficultyTier.FINAL_BOSS,
        base_health=400,
        base_attack=30,
        base_defense=18,
        min_enemies=1,
        max_enemies=1,
        base_xp=500,
        gold_range=(200, 400),
        loot_chance=1.0,
        default_behavior="boss"
    ),
}


@dataclass
class BalancedEnemy:
    """A balanced enemy configuration."""
    name: str
    health: int
    attack: int
    defense: int
    behavior: str
    enemy_type: str = "normal"
    color: str = ""
    
    # Optional special abilities
    special_attack: Optional[str] = None
    special_damage_mult: float = 1.5
    
    # Rewards
    experience_reward: int = 10
    gold_reward: int = 0
    loot: List[Dict[str, Any]] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        result = {
            "name": self.name,
            "health": self.health,
            "attack": self.attack,
            "defense": self.defense,
            "behavior": self.behavior,
            "enemy_type": self.enemy_type,
        }
        if self.color:
            result["color"] = self.color
        if self.special_attack:
            result["special_attack"] = self.special_attack
            result["special_damage_mult"] = self.special_damage_mult
        return result


@dataclass 
class BalancedCombat:
    """A fully balanced combat encounter."""
    enemies: List[BalancedEnemy]
    tier: DifficultyTier
    chapter_progress: float  # 0.0 to 1.0
    expected_difficulty: str
    
    # Narrative context
    context: str = ""
    trigger_condition: str = ""
    
    # Victory/defeat handling
    victory_scene: Optional[str] = None
    defeat_scene: Optional[str] = None
    flee_allowed: bool = True
    flee_scene: Optional[str] = None
    
    # Total rewards
    total_xp: int = 0
    total_gold: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "enemies": [e.to_dict() for e in self.enemies],
            "tier": self.tier.value,
            "expected_difficulty": self.expected_difficulty,
            "context": self.context,
            "flee_allowed": self.flee_allowed,
            "total_xp": self.total_xp,
            "total_gold": self.total_gold
        }


class CombatBalancer:
    """
    Balances combat encounters based on story progression.
    
    Features:
    - Automatic difficulty scaling by chapter
    - Enemy stat generation based on templates
    - Reward balancing for progression
    - Boss fight generation
    
    Example:
        balancer = CombatBalancer()
        
        # Generate a combat for chapter 3 of 10
        combat = balancer.generate_combat(
            chapter_index=3,
            total_chapters=10,
            enemy_name="Dark Knight",
            is_boss=False
        )
    """
    
    def __init__(
        self,
        templates: Optional[Dict[DifficultyTier, CombatTemplate]] = None,
        player_base_health: int = 100,
        player_base_attack: int = 10,
        player_base_defense: int = 10
    ):
        """
        Initialize the balancer.
        
        Args:
            templates: Custom combat templates
            player_base_health: Expected player starting health
            player_base_attack: Expected player starting attack
            player_base_defense: Expected player starting defense
        """
        self.templates = templates or DEFAULT_TEMPLATES
        self.player_base_health = player_base_health
        self.player_base_attack = player_base_attack
        self.player_base_defense = player_base_defense
    
    def get_tier_for_progress(
        self,
        progress: float,
        is_boss: bool = False
    ) -> DifficultyTier:
        """
        Determine difficulty tier based on story progress.
        
        Args:
            progress: Story progress from 0.0 (start) to 1.0 (end)
            is_boss: Whether this is a boss encounter
            
        Returns:
            Appropriate difficulty tier
        """
        if is_boss:
            if progress >= 0.95:
                return DifficultyTier.FINAL_BOSS
            return DifficultyTier.BOSS
        
        if progress < 0.1:
            return DifficultyTier.TUTORIAL
        elif progress < 0.3:
            return DifficultyTier.EASY
        elif progress < 0.6:
            return DifficultyTier.MEDIUM
        else:
            return DifficultyTier.HARD
    
    def calculate_scaled_stats(
        self,
        template: CombatTemplate,
        chapter_index: int,
        total_chapters: int
    ) -> Tuple[int, int, int]:
        """
        Calculate scaled enemy stats for a chapter.
        
        Args:
            template: Combat template to use
            chapter_index: Current chapter (0-indexed)
            total_chapters: Total number of chapters
            
        Returns:
            Tuple of (health, attack, defense)
        """
        # Calculate scaling factor based on chapter
        scale_factor = chapter_index / max(total_chapters - 1, 1)
        
        # Apply scaling
        health = int(template.base_health * (template.health_scale ** chapter_index))
        attack = int(template.base_attack * (template.attack_scale ** chapter_index))
        defense = int(template.base_defense * (template.defense_scale ** chapter_index))
        
        # Add some randomness (±10%)
        import random
        health = int(health * random.uniform(0.9, 1.1))
        attack = int(attack * random.uniform(0.9, 1.1))
        defense = int(defense * random.uniform(0.9, 1.1))
        
        return health, attack, defense
    
    def calculate_rewards(
        self,
        template: CombatTemplate,
        chapter_index: int,
        enemy_count: int = 1
    ) -> Tuple[int, int]:
        """
        Calculate rewards for defeating enemies.
        
        Args:
            template: Combat template
            chapter_index: Current chapter
            enemy_count: Number of enemies in encounter
            
        Returns:
            Tuple of (xp, gold)
        """
        import random
        
        # Scale XP
        xp = int(template.base_xp * (template.xp_scale ** chapter_index))
        xp = xp * enemy_count
        
        # Random gold in range
        gold_min, gold_max = template.gold_range
        gold_min = int(gold_min * (1 + chapter_index * 0.2))
        gold_max = int(gold_max * (1 + chapter_index * 0.2))
        gold = random.randint(gold_min, gold_max) * enemy_count
        
        return xp, gold
    
    def generate_enemy(
        self,
        name: str,
        chapter_index: int,
        total_chapters: int,
        tier: Optional[DifficultyTier] = None,
        custom_behavior: Optional[str] = None,
        color: str = ""
    ) -> BalancedEnemy:
        """
        Generate a balanced enemy.
        
        Args:
            name: Enemy name
            chapter_index: Current chapter
            total_chapters: Total chapters
            tier: Override difficulty tier
            custom_behavior: Override AI behavior
            color: Display color
            
        Returns:
            Balanced enemy configuration
        """
        import random
        
        # Determine tier if not provided
        if tier is None:
            progress = chapter_index / max(total_chapters - 1, 1)
            tier = self.get_tier_for_progress(progress)
        
        template = self.templates[tier]
        health, attack, defense = self.calculate_scaled_stats(
            template, chapter_index, total_chapters
        )
        
        # Calculate rewards
        xp, gold = self.calculate_rewards(template, chapter_index)
        
        # Determine enemy type based on tier
        enemy_type = "normal"
        if tier == DifficultyTier.BOSS:
            enemy_type = "boss"
        elif tier == DifficultyTier.FINAL_BOSS:
            enemy_type = "boss"
        elif tier == DifficultyTier.HARD:
            enemy_type = "elite" if random.random() < 0.3 else "normal"
        
        # Special attack for bosses
        special_attack = None
        special_mult = 1.5
        if tier in [DifficultyTier.BOSS, DifficultyTier.FINAL_BOSS]:
            special_attack = f"{name}'s Fury"
            special_mult = 1.8 if tier == DifficultyTier.FINAL_BOSS else 1.5
        
        return BalancedEnemy(
            name=name,
            health=health,
            attack=attack,
            defense=defense,
            behavior=custom_behavior or template.default_behavior,
            enemy_type=enemy_type,
            color=color,
            special_attack=special_attack,
            special_damage_mult=special_mult,
            experience_reward=xp,
            gold_reward=gold
        )
    
    def generate_combat(
        self,
        chapter_index: int,
        total_chapters: int,
        enemy_name: str,
        is_boss: bool = False,
        enemy_count: Optional[int] = None,
        context: str = "",
        flee_allowed: bool = True,
        color: str = ""
    ) -> BalancedCombat:
        """
        Generate a complete balanced combat encounter.
        
        Args:
            chapter_index: Current chapter (0-indexed)
            total_chapters: Total number of chapters
            enemy_name: Name for the primary enemy
            is_boss: Whether this is a boss fight
            enemy_count: Override enemy count
            context: Narrative context for the fight
            flee_allowed: Whether player can flee
            color: Enemy display color
            
        Returns:
            Balanced combat encounter
        """
        import random
        
        progress = chapter_index / max(total_chapters - 1, 1)
        tier = self.get_tier_for_progress(progress, is_boss)
        template = self.templates[tier]
        
        # Determine enemy count
        if enemy_count is None:
            enemy_count = random.randint(template.min_enemies, template.max_enemies)
        
        # Generate enemies
        enemies = []
        for i in range(enemy_count):
            if i == 0:
                # Primary enemy
                enemies.append(self.generate_enemy(
                    name=enemy_name,
                    chapter_index=chapter_index,
                    total_chapters=total_chapters,
                    tier=tier,
                    color=color
                ))
            else:
                # Additional enemies are slightly weaker
                minion_tier = DifficultyTier.EASY if tier in [DifficultyTier.BOSS, DifficultyTier.FINAL_BOSS] else tier
                enemies.append(self.generate_enemy(
                    name=f"{enemy_name} Minion",
                    chapter_index=chapter_index,
                    total_chapters=total_chapters,
                    tier=minion_tier
                ))
        
        # Calculate total rewards
        total_xp = sum(e.experience_reward for e in enemies)
        total_gold = sum(e.gold_reward for e in enemies)
        
        # Determine expected difficulty description
        difficulty_desc = {
            DifficultyTier.TUTORIAL: "Very Easy",
            DifficultyTier.EASY: "Easy",
            DifficultyTier.MEDIUM: "Moderate",
            DifficultyTier.HARD: "Challenging",
            DifficultyTier.BOSS: "Boss Fight",
            DifficultyTier.FINAL_BOSS: "Final Boss"
        }
        
        return BalancedCombat(
            enemies=enemies,
            tier=tier,
            chapter_progress=progress,
            expected_difficulty=difficulty_desc[tier],
            context=context,
            flee_allowed=flee_allowed and tier not in [DifficultyTier.BOSS, DifficultyTier.FINAL_BOSS],
            total_xp=total_xp,
            total_gold=total_gold
        )
    
    def estimate_player_power(
        self,
        chapter_index: int,
        total_chapters: int,
        encounters_per_chapter: int = 3
    ) -> Tuple[int, int, int]:
        """
        Estimate player power level at a given chapter.
        
        Assumes player gains experience and levels up.
        
        Args:
            chapter_index: Current chapter
            total_chapters: Total chapters
            encounters_per_chapter: Average combats per chapter
            
        Returns:
            Tuple of estimated (health, attack, defense)
        """
        # Estimate levels gained (rough approximation)
        total_encounters = chapter_index * encounters_per_chapter
        levels_gained = int(math.sqrt(total_encounters))  # Diminishing returns
        
        # Stats per level
        health_per_level = 10
        attack_per_level = 2
        defense_per_level = 2
        
        health = self.player_base_health + (levels_gained * health_per_level)
        attack = self.player_base_attack + (levels_gained * attack_per_level)
        defense = self.player_base_defense + (levels_gained * defense_per_level)
        
        return health, attack, defense
    
    def validate_balance(
        self,
        combat: BalancedCombat,
        chapter_index: int,
        total_chapters: int
    ) -> Dict[str, Any]:
        """
        Validate combat balance against expected player power.
        
        Returns analysis of the encounter balance.
        """
        player_hp, player_atk, player_def = self.estimate_player_power(
            chapter_index, total_chapters
        )
        
        total_enemy_hp = sum(e.health for e in combat.enemies)
        total_enemy_atk = sum(e.attack for e in combat.enemies)
        avg_enemy_def = sum(e.defense for e in combat.enemies) / len(combat.enemies)
        
        # Estimate turns to kill enemies
        player_damage = max(1, player_atk - avg_enemy_def)
        turns_to_win = total_enemy_hp / player_damage
        
        # Estimate damage taken
        enemy_damage_per_turn = sum(max(1, e.attack - player_def) for e in combat.enemies)
        total_damage_taken = enemy_damage_per_turn * turns_to_win
        
        # Balance assessment
        survival_ratio = player_hp / max(1, total_damage_taken)
        
        assessment = "balanced"
        if survival_ratio < 0.5:
            assessment = "too_hard"
        elif survival_ratio > 2.0:
            assessment = "too_easy"
        elif survival_ratio < 0.8:
            assessment = "challenging"
        elif survival_ratio > 1.5:
            assessment = "easy"
        
        return {
            "assessment": assessment,
            "estimated_turns": int(turns_to_win),
            "estimated_damage_taken": int(total_damage_taken),
            "player_survival_ratio": round(survival_ratio, 2),
            "player_estimated_stats": {
                "health": player_hp,
                "attack": player_atk,
                "defense": player_def
            },
            "enemy_total_hp": total_enemy_hp,
            "enemy_total_attack": total_enemy_atk
        }


def integrate_balancing_into_scene(
    scene_data: Dict[str, Any],
    balancer: CombatBalancer,
    chapter_index: int,
    total_chapters: int
) -> Dict[str, Any]:
    """
    Integrate balanced combat into a scene.
    
    Args:
        scene_data: Scene dictionary with combat
        balancer: Combat balancer instance
        chapter_index: Current chapter
        total_chapters: Total chapters
        
    Returns:
        Updated scene data with balanced combat
    """
    if 'combat' not in scene_data:
        return scene_data
    
    combat_data = scene_data['combat']
    enemy_name = combat_data.get('name', 'Enemy')
    
    # Determine if boss
    is_boss = combat_data.get('enemy_type') == 'boss' or 'boss' in enemy_name.lower()
    
    # Generate balanced combat
    balanced = balancer.generate_combat(
        chapter_index=chapter_index,
        total_chapters=total_chapters,
        enemy_name=enemy_name,
        is_boss=is_boss,
        context=combat_data.get('context', ''),
        flee_allowed=combat_data.get('flee_allowed', True),
        color=combat_data.get('color', '')
    )
    
    # Update scene combat data
    primary_enemy = balanced.enemies[0]
    scene_data['combat'] = {
        **combat_data,
        'name': primary_enemy.name,
        'health': primary_enemy.health,
        'attack': primary_enemy.attack,
        'defense': primary_enemy.defense,
        'behavior': primary_enemy.behavior,
        'enemy_type': primary_enemy.enemy_type,
        'experience_reward': balanced.total_xp,
        'gold_reward': balanced.total_gold,
        'flee_allowed': balanced.flee_allowed,
        'tier': balanced.tier.value,
        'expected_difficulty': balanced.expected_difficulty
    }
    
    if primary_enemy.color:
        scene_data['combat']['color'] = primary_enemy.color
    
    return scene_data

