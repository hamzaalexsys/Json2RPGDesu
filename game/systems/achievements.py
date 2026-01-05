"""
Achievement System for tracking player accomplishments.

This module provides a comprehensive achievement system including:
- Achievement definitions with conditions
- Progress tracking
- Unlock notifications
- Persistence support
"""

from enum import Enum, auto
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Callable, Set
from datetime import datetime
import logging

from game.core.events import EventSystem, EventType, Event

logger = logging.getLogger(__name__)


class AchievementCategory(Enum):
    """Categories of achievements."""
    STORY = "story"             # Story progression
    COMBAT = "combat"           # Combat-related
    EXPLORATION = "exploration"  # Discovery and travel
    COLLECTION = "collection"   # Item/resource gathering
    SOCIAL = "social"           # Multiplayer/NPC interactions
    SECRET = "secret"           # Hidden achievements
    CHALLENGE = "challenge"     # Special challenges


class AchievementRarity(Enum):
    """Rarity/difficulty of achievements."""
    COMMON = "common"
    UNCOMMON = "uncommon"
    RARE = "rare"
    EPIC = "epic"
    LEGENDARY = "legendary"


@dataclass
class AchievementCondition:
    """Condition that must be met to unlock an achievement."""
    event_type: Optional[EventType] = None
    stat_name: Optional[str] = None           # e.g., "enemies_killed", "scenes_visited"
    target_value: int = 1                      # Value needed to unlock
    comparison: str = "gte"                    # gte, eq, lte
    entity_id: Optional[str] = None           # Specific entity (scene, enemy, etc.)
    
    def check(self, current_value: int) -> bool:
        """Check if condition is met."""
        if self.comparison == "gte":
            return current_value >= self.target_value
        elif self.comparison == "eq":
            return current_value == self.target_value
        elif self.comparison == "lte":
            return current_value <= self.target_value
        return False
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_type": self.event_type.name if self.event_type else None,
            "stat_name": self.stat_name,
            "target_value": self.target_value,
            "comparison": self.comparison,
            "entity_id": self.entity_id
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AchievementCondition':
        event_type = None
        if data.get("event_type"):
            try:
                event_type = EventType[data["event_type"]]
            except KeyError:
                pass
        
        return cls(
            event_type=event_type,
            stat_name=data.get("stat_name"),
            target_value=data.get("target_value", 1),
            comparison=data.get("comparison", "gte"),
            entity_id=data.get("entity_id")
        )


@dataclass
class Achievement:
    """Represents a single achievement."""
    id: str
    name: str
    description: str
    category: AchievementCategory
    rarity: AchievementRarity = AchievementRarity.COMMON
    icon: str = "🏆"
    
    # Unlock conditions
    conditions: List[AchievementCondition] = field(default_factory=list)
    
    # Progress tracking
    current_progress: int = 0
    max_progress: int = 1
    is_unlocked: bool = False
    unlocked_at: Optional[str] = None
    
    # Hidden/secret achievement
    is_secret: bool = False
    hint: str = ""
    
    # Rewards
    reward_xp: int = 0
    reward_item_ids: List[str] = field(default_factory=list)
    reward_skill_points: int = 0
    
    def update_progress(self, amount: int = 1) -> bool:
        """
        Update progress towards achievement.
        
        Returns:
            True if achievement was just unlocked
        """
        if self.is_unlocked:
            return False
        
        self.current_progress = min(self.current_progress + amount, self.max_progress)
        
        if self.current_progress >= self.max_progress:
            return self.unlock()
        
        return False
    
    def unlock(self) -> bool:
        """
        Unlock the achievement.
        
        Returns:
            True if achievement was just unlocked
        """
        if self.is_unlocked:
            return False
        
        self.is_unlocked = True
        self.unlocked_at = datetime.now().isoformat()
        self.current_progress = self.max_progress
        logger.info(f"Achievement unlocked: {self.name}")
        return True
    
    @property
    def progress_percent(self) -> float:
        """Get progress as a percentage."""
        if self.max_progress == 0:
            return 100.0 if self.is_unlocked else 0.0
        return (self.current_progress / self.max_progress) * 100
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "category": self.category.value,
            "rarity": self.rarity.value,
            "icon": self.icon,
            "conditions": [c.to_dict() for c in self.conditions],
            "current_progress": self.current_progress,
            "max_progress": self.max_progress,
            "is_unlocked": self.is_unlocked,
            "unlocked_at": self.unlocked_at,
            "is_secret": self.is_secret,
            "hint": self.hint,
            "reward_xp": self.reward_xp,
            "reward_item_ids": self.reward_item_ids,
            "reward_skill_points": self.reward_skill_points
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Achievement':
        return cls(
            id=data["id"],
            name=data["name"],
            description=data.get("description", ""),
            category=AchievementCategory(data.get("category", "story")),
            rarity=AchievementRarity(data.get("rarity", "common")),
            icon=data.get("icon", "🏆"),
            conditions=[AchievementCondition.from_dict(c) for c in data.get("conditions", [])],
            current_progress=data.get("current_progress", 0),
            max_progress=data.get("max_progress", 1),
            is_unlocked=data.get("is_unlocked", False),
            unlocked_at=data.get("unlocked_at"),
            is_secret=data.get("is_secret", False),
            hint=data.get("hint", ""),
            reward_xp=data.get("reward_xp", 0),
            reward_item_ids=data.get("reward_item_ids", []),
            reward_skill_points=data.get("reward_skill_points", 0)
        )


class AchievementTracker:
    """
    Tracks statistics and progress for achievements.
    """
    
    def __init__(self):
        self._stats: Dict[str, int] = {}
        self._visited_scenes: Set[str] = set()
        self._defeated_enemies: Set[str] = set()
        self._acquired_items: Set[str] = set()
        self._completed_quests: Set[str] = set()
    
    def increment_stat(self, stat_name: str, amount: int = 1) -> int:
        """Increment a stat and return new value."""
        current = self._stats.get(stat_name, 0)
        self._stats[stat_name] = current + amount
        return self._stats[stat_name]
    
    def get_stat(self, stat_name: str) -> int:
        """Get current value of a stat."""
        return self._stats.get(stat_name, 0)
    
    def set_stat(self, stat_name: str, value: int) -> None:
        """Set a stat to a specific value."""
        self._stats[stat_name] = value
    
    def visit_scene(self, scene_id: str) -> bool:
        """Mark a scene as visited. Returns True if new."""
        if scene_id in self._visited_scenes:
            return False
        self._visited_scenes.add(scene_id)
        self.increment_stat("scenes_visited")
        return True
    
    def defeat_enemy(self, enemy_id: str) -> bool:
        """Mark an enemy type as defeated. Returns True if first time."""
        first_time = enemy_id not in self._defeated_enemies
        self._defeated_enemies.add(enemy_id)
        self.increment_stat("enemies_defeated")
        if first_time:
            self.increment_stat("unique_enemies_defeated")
        return first_time
    
    def acquire_item(self, item_id: str) -> bool:
        """Mark an item as acquired. Returns True if first time."""
        first_time = item_id not in self._acquired_items
        self._acquired_items.add(item_id)
        self.increment_stat("items_acquired")
        if first_time:
            self.increment_stat("unique_items_acquired")
        return first_time
    
    def complete_quest(self, quest_id: str) -> bool:
        """Mark a quest as completed. Returns True if first time."""
        if quest_id in self._completed_quests:
            return False
        self._completed_quests.add(quest_id)
        self.increment_stat("quests_completed")
        return True
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "stats": dict(self._stats),
            "visited_scenes": list(self._visited_scenes),
            "defeated_enemies": list(self._defeated_enemies),
            "acquired_items": list(self._acquired_items),
            "completed_quests": list(self._completed_quests)
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AchievementTracker':
        tracker = cls()
        tracker._stats = dict(data.get("stats", {}))
        tracker._visited_scenes = set(data.get("visited_scenes", []))
        tracker._defeated_enemies = set(data.get("defeated_enemies", []))
        tracker._acquired_items = set(data.get("acquired_items", []))
        tracker._completed_quests = set(data.get("completed_quests", []))
        return tracker


class AchievementSystem:
    """
    Main achievement system for managing all achievements.
    
    Handles:
    - Achievement registration
    - Progress tracking via events
    - Unlock notifications
    - Reward distribution
    
    Example:
        system = AchievementSystem(event_system)
        
        # Register achievements
        system.register_achievement(first_blood)
        
        # System automatically tracks via events
        # Or manually check
        unlocked = system.check_achievements()
    """
    
    def __init__(self, event_system: Optional[EventSystem] = None):
        """
        Initialize the achievement system.
        
        Args:
            event_system: Optional event system for automatic tracking
        """
        self._events = event_system
        self._achievements: Dict[str, Achievement] = {}
        self._tracker = AchievementTracker()
        self._pending_rewards: List[Dict[str, Any]] = []
        
        # Subscribe to events for automatic tracking
        if event_system:
            self._setup_event_handlers()
        
        # Register default achievements
        self._register_default_achievements()
    
    def _setup_event_handlers(self) -> None:
        """Set up event handlers for automatic tracking."""
        self._events.subscribe(EventType.SCENE_CHANGED, self._on_scene_changed)
        self._events.subscribe(EventType.COMBAT_ENDED, self._on_combat_ended)
        self._events.subscribe(EventType.ITEM_ACQUIRED, self._on_item_acquired)
        self._events.subscribe(EventType.QUEST_COMPLETED, self._on_quest_completed)
        self._events.subscribe(EventType.PLAYER_HEALED, self._on_player_healed)
        self._events.subscribe(EventType.CHOICE_MADE, self._on_choice_made)
    
    def _on_scene_changed(self, event: Event) -> None:
        """Handle scene change events."""
        scene_id = event.data.get('scene_id', '')
        if scene_id:
            self._tracker.visit_scene(scene_id)
            self._check_stat_achievements("scenes_visited")
    
    def _on_combat_ended(self, event: Event) -> None:
        """Handle combat end events."""
        if event.data.get('victory'):
            enemy_name = event.data.get('enemy_name', '')
            if enemy_name:
                self._tracker.defeat_enemy(enemy_name)
            self._tracker.increment_stat("combats_won")
            self._check_stat_achievements("combats_won")
            self._check_stat_achievements("enemies_defeated")
    
    def _on_item_acquired(self, event: Event) -> None:
        """Handle item acquisition events."""
        item_id = event.data.get('item_id', '')
        if item_id:
            self._tracker.acquire_item(item_id)
            self._check_stat_achievements("items_acquired")
    
    def _on_quest_completed(self, event: Event) -> None:
        """Handle quest completion events."""
        quest_id = event.data.get('quest_id', '')
        if quest_id:
            self._tracker.complete_quest(quest_id)
            self._check_stat_achievements("quests_completed")
    
    def _on_player_healed(self, event: Event) -> None:
        """Handle player heal events."""
        amount = event.data.get('amount', 0)
        self._tracker.increment_stat("total_healing", amount)
        self._check_stat_achievements("total_healing")
    
    def _on_choice_made(self, event: Event) -> None:
        """Handle choice events."""
        self._tracker.increment_stat("choices_made")
        self._check_stat_achievements("choices_made")
    
    def _check_stat_achievements(self, stat_name: str) -> List[Achievement]:
        """Check achievements related to a specific stat."""
        unlocked = []
        current_value = self._tracker.get_stat(stat_name)
        
        for achievement in self._achievements.values():
            if achievement.is_unlocked:
                continue
            
            for condition in achievement.conditions:
                if condition.stat_name == stat_name:
                    if condition.check(current_value):
                        if achievement.unlock():
                            unlocked.append(achievement)
                            self._queue_rewards(achievement)
                            self._emit_unlock(achievement)
        
        return unlocked
    
    def _register_default_achievements(self) -> None:
        """Register default achievements."""
        defaults = [
            # Story achievements
            Achievement(
                id="first_steps",
                name="First Steps",
                description="Begin your adventure",
                category=AchievementCategory.STORY,
                icon="👣",
                conditions=[AchievementCondition(stat_name="scenes_visited", target_value=1)],
                reward_xp=10
            ),
            Achievement(
                id="adventurer",
                name="Adventurer",
                description="Visit 10 different locations",
                category=AchievementCategory.EXPLORATION,
                icon="🗺️",
                max_progress=10,
                conditions=[AchievementCondition(stat_name="scenes_visited", target_value=10)],
                reward_xp=50
            ),
            Achievement(
                id="explorer",
                name="Explorer",
                description="Visit 25 different locations",
                category=AchievementCategory.EXPLORATION,
                rarity=AchievementRarity.UNCOMMON,
                icon="🧭",
                max_progress=25,
                conditions=[AchievementCondition(stat_name="scenes_visited", target_value=25)],
                reward_xp=100,
                reward_skill_points=1
            ),
            
            # Combat achievements
            Achievement(
                id="first_blood",
                name="First Blood",
                description="Win your first combat",
                category=AchievementCategory.COMBAT,
                icon="⚔️",
                conditions=[AchievementCondition(stat_name="combats_won", target_value=1)],
                reward_xp=20
            ),
            Achievement(
                id="warrior",
                name="Warrior",
                description="Win 10 combats",
                category=AchievementCategory.COMBAT,
                icon="🗡️",
                max_progress=10,
                conditions=[AchievementCondition(stat_name="combats_won", target_value=10)],
                reward_xp=75
            ),
            Achievement(
                id="champion",
                name="Champion",
                description="Win 25 combats",
                category=AchievementCategory.COMBAT,
                rarity=AchievementRarity.RARE,
                icon="🏅",
                max_progress=25,
                conditions=[AchievementCondition(stat_name="combats_won", target_value=25)],
                reward_xp=150,
                reward_skill_points=1
            ),
            Achievement(
                id="monster_hunter",
                name="Monster Hunter",
                description="Defeat 50 enemies",
                category=AchievementCategory.COMBAT,
                rarity=AchievementRarity.EPIC,
                icon="🐉",
                max_progress=50,
                conditions=[AchievementCondition(stat_name="enemies_defeated", target_value=50)],
                reward_xp=250,
                reward_skill_points=2
            ),
            
            # Collection achievements
            Achievement(
                id="collector",
                name="Collector",
                description="Acquire 10 different items",
                category=AchievementCategory.COLLECTION,
                icon="📦",
                max_progress=10,
                conditions=[AchievementCondition(stat_name="unique_items_acquired", target_value=10)],
                reward_xp=50
            ),
            Achievement(
                id="hoarder",
                name="Hoarder",
                description="Acquire 25 different items",
                category=AchievementCategory.COLLECTION,
                rarity=AchievementRarity.UNCOMMON,
                icon="💎",
                max_progress=25,
                conditions=[AchievementCondition(stat_name="unique_items_acquired", target_value=25)],
                reward_xp=100
            ),
            
            # Challenge achievements
            Achievement(
                id="decisive",
                name="Decisive",
                description="Make 50 choices",
                category=AchievementCategory.CHALLENGE,
                icon="🎯",
                max_progress=50,
                conditions=[AchievementCondition(stat_name="choices_made", target_value=50)],
                reward_xp=75
            ),
            Achievement(
                id="healer",
                name="Healer",
                description="Heal a total of 500 HP",
                category=AchievementCategory.CHALLENGE,
                icon="💚",
                max_progress=500,
                conditions=[AchievementCondition(stat_name="total_healing", target_value=500)],
                reward_xp=50
            ),
            
            # Secret achievements
            Achievement(
                id="secret_ending",
                name="???",
                description="Discover a secret ending",
                category=AchievementCategory.SECRET,
                rarity=AchievementRarity.LEGENDARY,
                icon="🌟",
                is_secret=True,
                hint="Some paths lead to unexpected destinations...",
                conditions=[AchievementCondition(stat_name="secret_endings_found", target_value=1)],
                reward_xp=500,
                reward_skill_points=3
            ),
        ]
        
        for achievement in defaults:
            self._achievements[achievement.id] = achievement
    
    def register_achievement(self, achievement: Achievement) -> None:
        """Register a new achievement."""
        self._achievements[achievement.id] = achievement
        logger.debug(f"Registered achievement: {achievement.name}")
    
    def get_achievement(self, achievement_id: str) -> Optional[Achievement]:
        """Get an achievement by ID."""
        return self._achievements.get(achievement_id)
    
    def get_all_achievements(self) -> List[Achievement]:
        """Get all registered achievements."""
        return list(self._achievements.values())
    
    def get_unlocked_achievements(self) -> List[Achievement]:
        """Get all unlocked achievements."""
        return [a for a in self._achievements.values() if a.is_unlocked]
    
    def get_locked_achievements(self, include_secret: bool = False) -> List[Achievement]:
        """Get all locked achievements."""
        achievements = [a for a in self._achievements.values() if not a.is_unlocked]
        if not include_secret:
            achievements = [a for a in achievements if not a.is_secret]
        return achievements
    
    def get_achievements_by_category(self, category: AchievementCategory) -> List[Achievement]:
        """Get achievements filtered by category."""
        return [a for a in self._achievements.values() if a.category == category]
    
    def unlock_achievement(self, achievement_id: str) -> bool:
        """
        Manually unlock an achievement.
        
        Returns:
            True if achievement was just unlocked
        """
        achievement = self._achievements.get(achievement_id)
        if not achievement:
            return False
        
        if achievement.unlock():
            self._queue_rewards(achievement)
            self._emit_unlock(achievement)
            return True
        
        return False
    
    def update_progress(self, achievement_id: str, progress: int = 1) -> bool:
        """
        Update progress for an achievement.
        
        Returns:
            True if achievement was just unlocked
        """
        achievement = self._achievements.get(achievement_id)
        if not achievement:
            return False
        
        if achievement.update_progress(progress):
            self._queue_rewards(achievement)
            self._emit_unlock(achievement)
            return True
        
        # Emit progress event
        if self._events and not achievement.is_unlocked:
            self._events.emit(EventType.ACHIEVEMENT_PROGRESS, {
                'achievement_id': achievement_id,
                'name': achievement.name,
                'progress': achievement.current_progress,
                'max_progress': achievement.max_progress,
                'percent': achievement.progress_percent
            })
        
        return False
    
    def check_achievements(self) -> List[Achievement]:
        """
        Check all achievements for unlocks.
        
        Returns:
            List of newly unlocked achievements
        """
        unlocked = []
        
        for achievement in self._achievements.values():
            if achievement.is_unlocked:
                continue
            
            all_conditions_met = True
            for condition in achievement.conditions:
                if condition.stat_name:
                    value = self._tracker.get_stat(condition.stat_name)
                    if not condition.check(value):
                        all_conditions_met = False
                        break
            
            if all_conditions_met and achievement.conditions:
                if achievement.unlock():
                    unlocked.append(achievement)
                    self._queue_rewards(achievement)
                    self._emit_unlock(achievement)
        
        return unlocked
    
    def _queue_rewards(self, achievement: Achievement) -> None:
        """Queue rewards from an achievement for distribution."""
        if achievement.reward_xp > 0 or achievement.reward_item_ids or achievement.reward_skill_points > 0:
            self._pending_rewards.append({
                'achievement_id': achievement.id,
                'xp': achievement.reward_xp,
                'items': achievement.reward_item_ids,
                'skill_points': achievement.reward_skill_points
            })
    
    def _emit_unlock(self, achievement: Achievement) -> None:
        """Emit unlock event."""
        if self._events:
            self._events.emit(EventType.ACHIEVEMENT_UNLOCKED, {
                'achievement_id': achievement.id,
                'name': achievement.name,
                'description': achievement.description,
                'icon': achievement.icon,
                'rarity': achievement.rarity.value,
                'reward_xp': achievement.reward_xp
            })
    
    def get_pending_rewards(self) -> List[Dict[str, Any]]:
        """Get and clear pending rewards."""
        rewards = self._pending_rewards.copy()
        self._pending_rewards.clear()
        return rewards
    
    def get_completion_stats(self) -> Dict[str, Any]:
        """Get achievement completion statistics."""
        total = len(self._achievements)
        unlocked = len(self.get_unlocked_achievements())
        
        by_category = {}
        for category in AchievementCategory:
            cat_achievements = self.get_achievements_by_category(category)
            cat_unlocked = [a for a in cat_achievements if a.is_unlocked]
            by_category[category.value] = {
                'total': len(cat_achievements),
                'unlocked': len(cat_unlocked),
                'percent': (len(cat_unlocked) / len(cat_achievements) * 100) if cat_achievements else 0
            }
        
        return {
            'total': total,
            'unlocked': unlocked,
            'percent': (unlocked / total * 100) if total > 0 else 0,
            'by_category': by_category
        }
    
    @property
    def tracker(self) -> AchievementTracker:
        """Get the achievement tracker for stat management."""
        return self._tracker
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize for saving."""
        return {
            'achievements': {k: v.to_dict() for k, v in self._achievements.items()},
            'tracker': self._tracker.to_dict(),
            'pending_rewards': self._pending_rewards
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any], event_system: Optional[EventSystem] = None) -> 'AchievementSystem':
        """Restore from save data."""
        system = cls(event_system)
        
        # Restore achievements (merge with defaults)
        for achievement_id, achievement_data in data.get('achievements', {}).items():
            if achievement_id in system._achievements:
                # Update existing achievement with saved progress
                saved = Achievement.from_dict(achievement_data)
                existing = system._achievements[achievement_id]
                existing.current_progress = saved.current_progress
                existing.is_unlocked = saved.is_unlocked
                existing.unlocked_at = saved.unlocked_at
            else:
                # Add custom achievement
                system._achievements[achievement_id] = Achievement.from_dict(achievement_data)
        
        # Restore tracker
        if data.get('tracker'):
            system._tracker = AchievementTracker.from_dict(data['tracker'])
        
        # Restore pending rewards
        system._pending_rewards = data.get('pending_rewards', [])
        
        return system


# Singleton instance
_achievement_system: Optional[AchievementSystem] = None


def get_achievement_system(event_system: Optional[EventSystem] = None) -> AchievementSystem:
    """Get or create the global achievement system."""
    global _achievement_system
    if _achievement_system is None:
        _achievement_system = AchievementSystem(event_system)
    return _achievement_system

