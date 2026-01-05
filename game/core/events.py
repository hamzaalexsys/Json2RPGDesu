"""
Event system for loose coupling between game components.

This module provides a publish-subscribe event system that allows
different parts of the game to communicate without direct dependencies.
"""

from enum import Enum, auto
from typing import Callable, Dict, List, Any, Optional
from dataclasses import dataclass, field
import logging

logger = logging.getLogger(__name__)


class EventType(Enum):
    """Enumeration of all game events."""
    
    # Scene events
    SCENE_CHANGED = auto()
    SCENE_DISPLAYED = auto()
    
    # Combat events
    COMBAT_STARTED = auto()
    COMBAT_ENDED = auto()
    COMBAT_TURN_STARTED = auto()
    COMBAT_TURN_ENDED = auto()
    ATTACK_PERFORMED = auto()
    
    # Player events
    PLAYER_DAMAGED = auto()
    PLAYER_HEALED = auto()
    PLAYER_DIED = auto()
    PLAYER_ACTION_SELECTED = auto()
    PLAYER_JOINED = auto()
    
    # Choice events
    CHOICE_MADE = auto()
    CHOICES_DISPLAYED = auto()
    
    # Voting events
    VOTE_STARTED = auto()
    VOTE_CAST = auto()
    VOTE_COMPLETED = auto()
    
    # Effect events
    EFFECT_APPLIED = auto()
    EFFECT_REMOVED = auto()
    
    # Game flow events
    GAME_STARTED = auto()
    GAME_ENDED = auto()
    GAME_SAVED = auto()
    GAME_LOADED = auto()
    
    # UI events
    MESSAGE_DISPLAYED = auto()
    INPUT_REQUESTED = auto()
    ANIMATION_STARTED = auto()
    ANIMATION_ENDED = auto()
    
    # Inventory events
    ITEM_ACQUIRED = auto()
    ITEM_LOST = auto()
    ITEM_USED = auto()
    ITEM_EQUIPPED = auto()
    ITEM_UNEQUIPPED = auto()
    GOLD_CHANGED = auto()
    
    # Skill events
    SKILL_LEARNED = auto()
    SKILL_USED = auto()
    SKILL_UPGRADED = auto()
    SKILL_COOLDOWN_READY = auto()
    
    # Achievement events
    ACHIEVEMENT_UNLOCKED = auto()
    ACHIEVEMENT_PROGRESS = auto()
    
    # Quest events
    QUEST_STARTED = auto()
    QUEST_COMPLETED = auto()
    QUEST_FAILED = auto()
    OBJECTIVE_COMPLETED = auto()
    OBJECTIVE_UPDATED = auto()
    
    # Encounter events
    ENCOUNTER_TRIGGERED = auto()
    ENCOUNTER_AVOIDED = auto()
    
    # World state events
    FLAG_SET = auto()
    FLAG_CLEARED = auto()
    LOCATION_DISCOVERED = auto()
    TIME_CHANGED = auto()


@dataclass
class Event:
    """
    Represents a game event with associated data.
    
    Attributes:
        event_type: The type of event
        data: Dictionary containing event-specific data
        source: Optional identifier of the event source
        timestamp: Optional timestamp of when the event occurred
    """
    event_type: EventType
    data: Dict[str, Any] = field(default_factory=dict)
    source: Optional[str] = None
    timestamp: Optional[float] = None


class EventSystem:
    """
    Publish-subscribe event system for game components.
    
    Allows components to subscribe to specific events and emit events
    that all subscribers will receive.
    
    Example:
        event_system = EventSystem()
        
        def on_damage(event: Event):
            print(f"Player took {event.data['damage']} damage!")
        
        event_system.subscribe(EventType.PLAYER_DAMAGED, on_damage)
        event_system.emit(EventType.PLAYER_DAMAGED, {"damage": 10, "player": "Hero"})
    """
    
    def __init__(self):
        """Initialize the event system with empty subscriber lists."""
        self._subscribers: Dict[EventType, List[Callable[[Event], None]]] = {}
        self._global_subscribers: List[Callable[[Event], None]] = []
        self._event_history: List[Event] = []
        self._history_enabled: bool = False
        self._max_history_size: int = 100
    
    def subscribe(self, event_type: EventType, callback: Callable[[Event], None]) -> None:
        """
        Subscribe to a specific event type.
        
        Args:
            event_type: The type of event to subscribe to
            callback: Function to call when the event is emitted
        """
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        
        if callback not in self._subscribers[event_type]:
            self._subscribers[event_type].append(callback)
            logger.debug(f"Subscribed to {event_type.name}")
    
    def subscribe_all(self, callback: Callable[[Event], None]) -> None:
        """
        Subscribe to all events (global subscriber).
        
        Args:
            callback: Function to call for any event
        """
        if callback not in self._global_subscribers:
            self._global_subscribers.append(callback)
            logger.debug("Added global event subscriber")
    
    def unsubscribe(self, event_type: EventType, callback: Callable[[Event], None]) -> bool:
        """
        Unsubscribe from a specific event type.
        
        Args:
            event_type: The type of event to unsubscribe from
            callback: The callback function to remove
            
        Returns:
            True if the callback was found and removed, False otherwise
        """
        if event_type in self._subscribers and callback in self._subscribers[event_type]:
            self._subscribers[event_type].remove(callback)
            logger.debug(f"Unsubscribed from {event_type.name}")
            return True
        return False
    
    def unsubscribe_all(self, callback: Callable[[Event], None]) -> bool:
        """
        Remove a global subscriber.
        
        Args:
            callback: The callback function to remove
            
        Returns:
            True if the callback was found and removed, False otherwise
        """
        if callback in self._global_subscribers:
            self._global_subscribers.remove(callback)
            logger.debug("Removed global event subscriber")
            return True
        return False
    
    def emit(self, event_type: EventType, data: Optional[Dict[str, Any]] = None,
             source: Optional[str] = None) -> Event:
        """
        Emit an event to all subscribers.
        
        Args:
            event_type: The type of event to emit
            data: Optional dictionary of event-specific data
            source: Optional identifier of the event source
            
        Returns:
            The Event object that was emitted
        """
        import time
        
        event = Event(
            event_type=event_type,
            data=data or {},
            source=source,
            timestamp=time.time()
        )
        
        if self._history_enabled:
            self._event_history.append(event)
            if len(self._event_history) > self._max_history_size:
                self._event_history.pop(0)
        
        logger.debug(f"Emitting event: {event_type.name} with data: {data}")
        
        # Notify specific subscribers
        if event_type in self._subscribers:
            for callback in self._subscribers[event_type]:
                try:
                    callback(event)
                except Exception as e:
                    logger.error(f"Error in event handler for {event_type.name}: {e}")
        
        # Notify global subscribers
        for callback in self._global_subscribers:
            try:
                callback(event)
            except Exception as e:
                logger.error(f"Error in global event handler: {e}")
        
        return event
    
    def clear_subscribers(self, event_type: Optional[EventType] = None) -> None:
        """
        Clear all subscribers for a specific event type or all events.
        
        Args:
            event_type: If provided, clear only subscribers for this event type.
                       If None, clear all subscribers.
        """
        if event_type is None:
            self._subscribers.clear()
            self._global_subscribers.clear()
            logger.debug("Cleared all event subscribers")
        elif event_type in self._subscribers:
            self._subscribers[event_type].clear()
            logger.debug(f"Cleared subscribers for {event_type.name}")
    
    def get_subscriber_count(self, event_type: Optional[EventType] = None) -> int:
        """
        Get the number of subscribers.
        
        Args:
            event_type: If provided, count subscribers for this event type.
                       If None, count all subscribers including global.
                       
        Returns:
            Number of subscribers
        """
        if event_type is None:
            total = sum(len(subs) for subs in self._subscribers.values())
            return total + len(self._global_subscribers)
        return len(self._subscribers.get(event_type, []))
    
    def enable_history(self, enabled: bool = True, max_size: int = 100) -> None:
        """
        Enable or disable event history tracking.
        
        Args:
            enabled: Whether to enable history tracking
            max_size: Maximum number of events to store in history
        """
        self._history_enabled = enabled
        self._max_history_size = max_size
        if not enabled:
            self._event_history.clear()
    
    def get_history(self, event_type: Optional[EventType] = None,
                    limit: Optional[int] = None) -> List[Event]:
        """
        Get event history, optionally filtered by event type.
        
        Args:
            event_type: If provided, filter to only this event type
            limit: Maximum number of events to return (most recent first)
            
        Returns:
            List of events from history
        """
        history = self._event_history
        
        if event_type is not None:
            history = [e for e in history if e.event_type == event_type]
        
        if limit is not None:
            history = history[-limit:]
        
        return list(history)
    
    def clear_history(self) -> None:
        """Clear the event history."""
        self._event_history.clear()

