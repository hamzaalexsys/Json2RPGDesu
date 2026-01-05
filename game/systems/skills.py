"""
Skill/Ability System for character customization.

This module provides a skill system including:
- Skill trees and progression
- Active abilities with cooldowns
- Passive bonuses
- Skill requirements and unlocks
"""

from enum import Enum, auto
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Callable, TYPE_CHECKING
import logging

from game.core.events import EventSystem, EventType

if TYPE_CHECKING:
    from game.entities.player import Player
    from game.entities.enemy import Enemy

logger = logging.getLogger(__name__)


class SkillType(Enum):
    """Types of skills."""
    ACTIVE = "active"       # Requires activation, has cooldown
    PASSIVE = "passive"     # Always active, provides bonuses
    ULTIMATE = "ultimate"   # Powerful, long cooldown


class SkillCategory(Enum):
    """Categories of skills for organization."""
    COMBAT = "combat"           # Damage dealing
    DEFENSE = "defense"         # Protection and mitigation
    SUPPORT = "support"         # Healing and buffs
    UTILITY = "utility"         # Non-combat benefits
    SPECIAL = "special"         # Unique class abilities


class TargetType(Enum):
    """Valid targets for skills."""
    SELF = "self"
    SINGLE_ENEMY = "single_enemy"
    ALL_ENEMIES = "all_enemies"
    SINGLE_ALLY = "single_ally"
    ALL_ALLIES = "all_allies"
    ANY = "any"


@dataclass
class SkillEffect:
    """Effect applied when a skill is used."""
    damage: int = 0
    damage_multiplier: float = 1.0
    heal: int = 0
    heal_percent: float = 0.0  # % of max HP
    buff_attack: int = 0
    buff_defense: int = 0
    buff_duration: int = 0
    apply_status: Optional[str] = None
    remove_status: Optional[str] = None
    lifesteal_percent: float = 0.0
    shield_amount: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "damage": self.damage,
            "damage_multiplier": self.damage_multiplier,
            "heal": self.heal,
            "heal_percent": self.heal_percent,
            "buff_attack": self.buff_attack,
            "buff_defense": self.buff_defense,
            "buff_duration": self.buff_duration,
            "apply_status": self.apply_status,
            "remove_status": self.remove_status,
            "lifesteal_percent": self.lifesteal_percent,
            "shield_amount": self.shield_amount
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SkillEffect':
        """Create from dictionary."""
        return cls(
            damage=data.get("damage", 0),
            damage_multiplier=data.get("damage_multiplier", 1.0),
            heal=data.get("heal", 0),
            heal_percent=data.get("heal_percent", 0.0),
            buff_attack=data.get("buff_attack", 0),
            buff_defense=data.get("buff_defense", 0),
            buff_duration=data.get("buff_duration", 0),
            apply_status=data.get("apply_status"),
            remove_status=data.get("remove_status"),
            lifesteal_percent=data.get("lifesteal_percent", 0.0),
            shield_amount=data.get("shield_amount", 0)
        )


@dataclass
class PassiveBonus:
    """Passive stat bonuses from skills."""
    attack_bonus: int = 0
    attack_percent: float = 0.0
    defense_bonus: int = 0
    defense_percent: float = 0.0
    health_bonus: int = 0
    health_percent: float = 0.0
    critical_chance: float = 0.0
    dodge_chance: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "attack_bonus": self.attack_bonus,
            "attack_percent": self.attack_percent,
            "defense_bonus": self.defense_bonus,
            "defense_percent": self.defense_percent,
            "health_bonus": self.health_bonus,
            "health_percent": self.health_percent,
            "critical_chance": self.critical_chance,
            "dodge_chance": self.dodge_chance
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'PassiveBonus':
        """Create from dictionary."""
        return cls(
            attack_bonus=data.get("attack_bonus", 0),
            attack_percent=data.get("attack_percent", 0.0),
            defense_bonus=data.get("defense_bonus", 0),
            defense_percent=data.get("defense_percent", 0.0),
            health_bonus=data.get("health_bonus", 0),
            health_percent=data.get("health_percent", 0.0),
            critical_chance=data.get("critical_chance", 0.0),
            dodge_chance=data.get("dodge_chance", 0.0)
        )


@dataclass
class Skill:
    """Represents a skill or ability."""
    id: str
    name: str
    description: str
    skill_type: SkillType
    category: SkillCategory
    target_type: TargetType = TargetType.SINGLE_ENEMY
    
    # Active skill properties
    cooldown: int = 0           # Turns until can use again
    current_cooldown: int = 0   # Current cooldown counter
    mana_cost: int = 0          # Resource cost (future)
    effect: Optional[SkillEffect] = None
    
    # Passive skill properties
    passive_bonus: Optional[PassiveBonus] = None
    
    # Progression
    level: int = 1
    max_level: int = 5
    experience: int = 0
    xp_to_next: int = 100
    
    # Requirements
    required_level: int = 1
    prerequisite_skills: List[str] = field(default_factory=list)
    
    # State
    is_unlocked: bool = False
    
    def can_use(self) -> bool:
        """Check if skill can be used right now."""
        if self.skill_type == SkillType.PASSIVE:
            return False
        return self.is_unlocked and self.current_cooldown == 0
    
    def use(self) -> bool:
        """Mark skill as used, triggering cooldown."""
        if not self.can_use():
            return False
        self.current_cooldown = self.cooldown
        return True
    
    def tick_cooldown(self) -> None:
        """Reduce cooldown by 1 turn."""
        if self.current_cooldown > 0:
            self.current_cooldown -= 1
    
    def add_experience(self, amount: int) -> bool:
        """
        Add experience to the skill.
        
        Returns:
            True if skill leveled up
        """
        if self.level >= self.max_level:
            return False
        
        self.experience += amount
        if self.experience >= self.xp_to_next:
            self._level_up()
            return True
        return False
    
    def _level_up(self) -> None:
        """Level up the skill."""
        self.level += 1
        self.experience = 0
        self.xp_to_next = int(self.xp_to_next * 1.5)
        
        # Improve effect on level up
        if self.effect:
            if self.effect.damage > 0:
                self.effect.damage = int(self.effect.damage * 1.2)
            if self.effect.heal > 0:
                self.effect.heal = int(self.effect.heal * 1.2)
        
        # Improve passive bonus on level up
        if self.passive_bonus:
            if self.passive_bonus.attack_bonus > 0:
                self.passive_bonus.attack_bonus += 1
            if self.passive_bonus.defense_bonus > 0:
                self.passive_bonus.defense_bonus += 1
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "skill_type": self.skill_type.value,
            "category": self.category.value,
            "target_type": self.target_type.value,
            "cooldown": self.cooldown,
            "current_cooldown": self.current_cooldown,
            "mana_cost": self.mana_cost,
            "effect": self.effect.to_dict() if self.effect else None,
            "passive_bonus": self.passive_bonus.to_dict() if self.passive_bonus else None,
            "level": self.level,
            "max_level": self.max_level,
            "experience": self.experience,
            "xp_to_next": self.xp_to_next,
            "required_level": self.required_level,
            "prerequisite_skills": self.prerequisite_skills,
            "is_unlocked": self.is_unlocked
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Skill':
        """Create from dictionary."""
        return cls(
            id=data["id"],
            name=data["name"],
            description=data.get("description", ""),
            skill_type=SkillType(data.get("skill_type", "active")),
            category=SkillCategory(data.get("category", "combat")),
            target_type=TargetType(data.get("target_type", "single_enemy")),
            cooldown=data.get("cooldown", 0),
            current_cooldown=data.get("current_cooldown", 0),
            mana_cost=data.get("mana_cost", 0),
            effect=SkillEffect.from_dict(data["effect"]) if data.get("effect") else None,
            passive_bonus=PassiveBonus.from_dict(data["passive_bonus"]) if data.get("passive_bonus") else None,
            level=data.get("level", 1),
            max_level=data.get("max_level", 5),
            experience=data.get("experience", 0),
            xp_to_next=data.get("xp_to_next", 100),
            required_level=data.get("required_level", 1),
            prerequisite_skills=data.get("prerequisite_skills", []),
            is_unlocked=data.get("is_unlocked", False)
        )


@dataclass
class UseSkillResult:
    """Result of using a skill."""
    success: bool
    message: str
    damage_dealt: int = 0
    healing_done: int = 0
    effects_applied: List[str] = field(default_factory=list)
    targets_affected: List[str] = field(default_factory=list)


class SkillSet:
    """
    Collection of skills for a character.
    
    Manages skill unlocking, usage, and passive bonuses.
    """
    
    def __init__(self, owner_name: str = ""):
        """
        Initialize skill set.
        
        Args:
            owner_name: Name of the skill set owner
        """
        self.owner_name = owner_name
        self._skills: Dict[str, Skill] = {}
        self._skill_points: int = 0
    
    @property
    def skill_points(self) -> int:
        """Get available skill points."""
        return self._skill_points
    
    @skill_points.setter
    def skill_points(self, value: int) -> None:
        """Set skill points."""
        self._skill_points = max(0, value)
    
    def add_skill(self, skill: Skill) -> None:
        """Add a skill to the set."""
        self._skills[skill.id] = skill
    
    def get_skill(self, skill_id: str) -> Optional[Skill]:
        """Get a skill by ID."""
        return self._skills.get(skill_id)
    
    def unlock_skill(self, skill_id: str, player_level: int = 1) -> tuple[bool, str]:
        """
        Attempt to unlock a skill.
        
        Args:
            skill_id: ID of skill to unlock
            player_level: Player's current level
            
        Returns:
            Tuple of (success, message)
        """
        skill = self._skills.get(skill_id)
        if not skill:
            return False, "Skill not found"
        
        if skill.is_unlocked:
            return False, f"{skill.name} is already unlocked"
        
        if player_level < skill.required_level:
            return False, f"Requires level {skill.required_level}"
        
        # Check prerequisites
        for prereq_id in skill.prerequisite_skills:
            prereq = self._skills.get(prereq_id)
            if not prereq or not prereq.is_unlocked:
                prereq_name = prereq.name if prereq else prereq_id
                return False, f"Requires {prereq_name} to be unlocked first"
        
        # Check skill points
        if self._skill_points < 1:
            return False, "Not enough skill points"
        
        # Unlock
        self._skill_points -= 1
        skill.is_unlocked = True
        
        return True, f"Unlocked {skill.name}!"
    
    def get_unlocked_skills(self) -> List[Skill]:
        """Get all unlocked skills."""
        return [s for s in self._skills.values() if s.is_unlocked]
    
    def get_available_skills(self) -> List[Skill]:
        """Get unlocked active skills that can be used now."""
        return [s for s in self._skills.values() 
                if s.is_unlocked and s.can_use()]
    
    def get_passive_bonuses(self) -> PassiveBonus:
        """Get combined passive bonuses from all unlocked passive skills."""
        combined = PassiveBonus()
        
        for skill in self._skills.values():
            if skill.is_unlocked and skill.skill_type == SkillType.PASSIVE and skill.passive_bonus:
                combined.attack_bonus += skill.passive_bonus.attack_bonus
                combined.attack_percent += skill.passive_bonus.attack_percent
                combined.defense_bonus += skill.passive_bonus.defense_bonus
                combined.defense_percent += skill.passive_bonus.defense_percent
                combined.health_bonus += skill.passive_bonus.health_bonus
                combined.health_percent += skill.passive_bonus.health_percent
                combined.critical_chance += skill.passive_bonus.critical_chance
                combined.dodge_chance += skill.passive_bonus.dodge_chance
        
        return combined
    
    def tick_cooldowns(self) -> List[str]:
        """
        Tick cooldowns for all skills.
        
        Returns:
            List of skill names that came off cooldown
        """
        ready_skills = []
        for skill in self._skills.values():
            was_on_cooldown = skill.current_cooldown > 0
            skill.tick_cooldown()
            if was_on_cooldown and skill.current_cooldown == 0:
                ready_skills.append(skill.name)
        return ready_skills
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "owner_name": self.owner_name,
            "skills": {k: v.to_dict() for k, v in self._skills.items()},
            "skill_points": self._skill_points
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SkillSet':
        """Create from dictionary."""
        skill_set = cls(owner_name=data.get("owner_name", ""))
        skill_set._skill_points = data.get("skill_points", 0)
        
        for skill_id, skill_data in data.get("skills", {}).items():
            skill_set._skills[skill_id] = Skill.from_dict(skill_data)
        
        return skill_set


class SkillSystem:
    """
    System for managing skills across the game.
    
    Handles skill usage, effect application, and events.
    """
    
    def __init__(self, event_system: Optional[EventSystem] = None):
        """
        Initialize the skill system.
        
        Args:
            event_system: Optional event system for emitting events
        """
        self._events = event_system
        self._skill_templates: Dict[str, Skill] = {}
        
        # Register default skills
        self._register_default_skills()
    
    def _register_default_skills(self) -> None:
        """Register default skill templates."""
        default_skills = [
            # Combat skills
            Skill(
                id="power_strike",
                name="Power Strike",
                description="A powerful attack that deals 150% damage.",
                skill_type=SkillType.ACTIVE,
                category=SkillCategory.COMBAT,
                target_type=TargetType.SINGLE_ENEMY,
                cooldown=2,
                effect=SkillEffect(damage=0, damage_multiplier=1.5),
                required_level=1
            ),
            Skill(
                id="whirlwind",
                name="Whirlwind",
                description="Attack all enemies for 75% damage.",
                skill_type=SkillType.ACTIVE,
                category=SkillCategory.COMBAT,
                target_type=TargetType.ALL_ENEMIES,
                cooldown=3,
                effect=SkillEffect(damage=0, damage_multiplier=0.75),
                required_level=3
            ),
            Skill(
                id="critical_eye",
                name="Critical Eye",
                description="Passive: +10% critical hit chance.",
                skill_type=SkillType.PASSIVE,
                category=SkillCategory.COMBAT,
                passive_bonus=PassiveBonus(critical_chance=0.1),
                required_level=2
            ),
            
            # Defense skills
            Skill(
                id="iron_skin",
                name="Iron Skin",
                description="Passive: +5 defense.",
                skill_type=SkillType.PASSIVE,
                category=SkillCategory.DEFENSE,
                passive_bonus=PassiveBonus(defense_bonus=5),
                required_level=1
            ),
            Skill(
                id="shield_wall",
                name="Shield Wall",
                description="Gain a shield that absorbs 30 damage.",
                skill_type=SkillType.ACTIVE,
                category=SkillCategory.DEFENSE,
                target_type=TargetType.SELF,
                cooldown=4,
                effect=SkillEffect(shield_amount=30),
                required_level=3,
                prerequisite_skills=["iron_skin"]
            ),
            Skill(
                id="evasion",
                name="Evasion",
                description="Passive: +8% dodge chance.",
                skill_type=SkillType.PASSIVE,
                category=SkillCategory.DEFENSE,
                passive_bonus=PassiveBonus(dodge_chance=0.08),
                required_level=4
            ),
            
            # Support skills
            Skill(
                id="first_aid",
                name="First Aid",
                description="Heal yourself for 25 HP.",
                skill_type=SkillType.ACTIVE,
                category=SkillCategory.SUPPORT,
                target_type=TargetType.SELF,
                cooldown=3,
                effect=SkillEffect(heal=25),
                required_level=1
            ),
            Skill(
                id="battle_cry",
                name="Battle Cry",
                description="Boost all allies' attack by 3 for 3 turns.",
                skill_type=SkillType.ACTIVE,
                category=SkillCategory.SUPPORT,
                target_type=TargetType.ALL_ALLIES,
                cooldown=4,
                effect=SkillEffect(buff_attack=3, buff_duration=3),
                required_level=3
            ),
            Skill(
                id="vampiric_strike",
                name="Vampiric Strike",
                description="Attack that heals you for 30% of damage dealt.",
                skill_type=SkillType.ACTIVE,
                category=SkillCategory.SUPPORT,
                target_type=TargetType.SINGLE_ENEMY,
                cooldown=3,
                effect=SkillEffect(damage_multiplier=1.0, lifesteal_percent=0.3),
                required_level=5,
                prerequisite_skills=["first_aid"]
            ),
            
            # Ultimate skills
            Skill(
                id="berserk",
                name="Berserk",
                description="Ultimate: Triple damage on next attack but take 20 damage.",
                skill_type=SkillType.ULTIMATE,
                category=SkillCategory.COMBAT,
                target_type=TargetType.SELF,
                cooldown=6,
                effect=SkillEffect(damage_multiplier=3.0, damage=20),
                required_level=5,
                prerequisite_skills=["power_strike", "critical_eye"]
            ),
        ]
        
        for skill in default_skills:
            self._skill_templates[skill.id] = skill
    
    def create_skill_set(self, owner_name: str, starting_skills: Optional[List[str]] = None) -> SkillSet:
        """
        Create a new skill set for a character.
        
        Args:
            owner_name: Name of the owner
            starting_skills: Optional list of skill IDs to include unlocked
            
        Returns:
            New SkillSet with skills from templates
        """
        skill_set = SkillSet(owner_name=owner_name)
        
        # Add all skill templates
        for skill_id, template in self._skill_templates.items():
            skill = Skill.from_dict(template.to_dict())
            skill_set.add_skill(skill)
        
        # Unlock starting skills
        if starting_skills:
            for skill_id in starting_skills:
                skill = skill_set.get_skill(skill_id)
                if skill:
                    skill.is_unlocked = True
        
        return skill_set
    
    def use_skill(
        self,
        user: 'Player',
        skill_id: str,
        target: Optional[Any] = None
    ) -> UseSkillResult:
        """
        Use a skill.
        
        Args:
            user: Player using the skill
            skill_id: ID of skill to use
            target: Target of the skill
            
        Returns:
            UseSkillResult with outcome
        """
        if not user.skills:
            return UseSkillResult(success=False, message="No skills available")
        
        skill = user.skills.get_skill(skill_id)
        if not skill:
            return UseSkillResult(success=False, message="Skill not found")
        
        if not skill.can_use():
            if not skill.is_unlocked:
                return UseSkillResult(success=False, message=f"{skill.name} is locked")
            if skill.current_cooldown > 0:
                return UseSkillResult(
                    success=False, 
                    message=f"{skill.name} on cooldown ({skill.current_cooldown} turns)"
                )
            return UseSkillResult(success=False, message=f"Cannot use {skill.name}")
        
        # Mark skill as used
        skill.use()
        
        # Apply effects
        result = self._apply_skill_effect(user, skill, target)
        
        # Emit event
        if self._events:
            self._events.emit(EventType.SKILL_USED, {
                'user': user.name,
                'skill': skill.name,
                'result': result.message
            })
        
        return result
    
    def _apply_skill_effect(
        self,
        user: 'Player',
        skill: Skill,
        target: Optional[Any]
    ) -> UseSkillResult:
        """Apply a skill's effect."""
        if not skill.effect:
            return UseSkillResult(
                success=True,
                message=f"Used {skill.name}!"
            )
        
        effect = skill.effect
        messages = []
        total_damage = 0
        total_healing = 0
        targets = []
        
        # Self-targeting effects
        if skill.target_type == TargetType.SELF:
            target = user
        
        # Damage
        if effect.damage > 0 or effect.damage_multiplier != 1.0:
            if target and hasattr(target, 'take_damage'):
                base_damage = user.attack if hasattr(user, 'attack') else 10
                damage = int((base_damage + effect.damage) * effect.damage_multiplier)
                actual_damage = target.take_damage(damage)
                total_damage = actual_damage
                targets.append(target.name if hasattr(target, 'name') else 'target')
                messages.append(f"Dealt {actual_damage} damage")
                
                # Lifesteal
                if effect.lifesteal_percent > 0:
                    lifesteal = int(actual_damage * effect.lifesteal_percent)
                    user.heal(lifesteal)
                    total_healing += lifesteal
                    messages.append(f"Healed {lifesteal} from lifesteal")
        
        # Healing
        if effect.heal > 0:
            heal_target = target or user
            if hasattr(heal_target, 'heal'):
                healed = heal_target.heal(effect.heal)
                total_healing += healed
                messages.append(f"Healed {healed} HP")
        
        # Percent healing
        if effect.heal_percent > 0:
            heal_target = target or user
            if hasattr(heal_target, 'max_health') and hasattr(heal_target, 'heal'):
                amount = int(heal_target.max_health * effect.heal_percent)
                healed = heal_target.heal(amount)
                total_healing += healed
                messages.append(f"Healed {healed} HP ({int(effect.heal_percent * 100)}%)")
        
        # Buffs
        if effect.buff_attack != 0:
            buff_target = target or user
            if hasattr(buff_target, 'add_temp_modifier'):
                buff_target.add_temp_modifier('attack', effect.buff_attack)
                messages.append(f"+{effect.buff_attack} attack for {effect.buff_duration} turns")
        
        if effect.buff_defense != 0:
            buff_target = target or user
            if hasattr(buff_target, 'add_temp_modifier'):
                buff_target.add_temp_modifier('defense', effect.buff_defense)
                messages.append(f"+{effect.buff_defense} defense for {effect.buff_duration} turns")
        
        # Status effects
        if effect.apply_status:
            if target and hasattr(target, 'apply_effect'):
                target.apply_effect({'status': effect.apply_status})
                messages.append(f"Applied {effect.apply_status}")
        
        if effect.remove_status:
            if target and hasattr(target, 'remove_status_effect'):
                target.remove_status_effect(effect.remove_status)
                messages.append(f"Removed {effect.remove_status}")
        
        # Self-damage (for abilities like Berserk)
        if effect.damage > 0 and skill.target_type == TargetType.SELF:
            user.take_damage(effect.damage)
            messages.append(f"Took {effect.damage} self-damage")
        
        return UseSkillResult(
            success=True,
            message=f"Used {skill.name}: " + ", ".join(messages) if messages else f"Used {skill.name}!",
            damage_dealt=total_damage,
            healing_done=total_healing,
            targets_affected=targets
        )
    
    def on_turn_end(self, player: 'Player') -> List[str]:
        """
        Process end of turn for skills.
        
        Args:
            player: Player ending their turn
            
        Returns:
            List of notifications (skills coming off cooldown)
        """
        notifications = []
        
        if player.skills:
            ready_skills = player.skills.tick_cooldowns()
            for skill_name in ready_skills:
                notifications.append(f"{skill_name} is ready!")
                if self._events:
                    self._events.emit(EventType.SKILL_COOLDOWN_READY, {
                        'player': player.name,
                        'skill': skill_name
                    })
        
        return notifications
    
    def learn_skill(self, player: 'Player', skill_id: str) -> tuple[bool, str]:
        """
        Have a player learn/unlock a skill.
        
        Args:
            player: Player learning the skill
            skill_id: ID of skill to learn
            
        Returns:
            Tuple of (success, message)
        """
        if not player.skills:
            return False, "Player has no skill set"
        
        success, message = player.skills.unlock_skill(skill_id, player.level)
        
        if success and self._events:
            self._events.emit(EventType.SKILL_LEARNED, {
                'player': player.name,
                'skill_id': skill_id
            })
        
        return success, message


# Singleton skill system instance
_skill_system: Optional[SkillSystem] = None


def get_skill_system(event_system: Optional[EventSystem] = None) -> SkillSystem:
    """Get or create the global skill system."""
    global _skill_system
    if _skill_system is None:
        _skill_system = SkillSystem(event_system)
    return _skill_system

