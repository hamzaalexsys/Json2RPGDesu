"""
Python Bridge for Ink UI Event Broadcasting.

Provides event emission from Python game engine to React Ink UI
for real-time updates (combat, scenes, quests, etc.).
"""

import json
import sys
from typing import Any, Dict, Optional, Callable
from enum import Enum
import logging

from game.core.events import EventSystem, EventType, Event

logger = logging.getLogger(__name__)


class InkEventType(str, Enum):
    """Event types for the Ink UI bridge."""
    COMBAT_UPDATE = "combat_update"
    COMBAT_STARTED = "combat_started"
    COMBAT_ENDED = "combat_ended"
    SCENE_CHANGE = "scene_change"
    PLAYER_UPDATE = "player_update"
    PLAYER_DAMAGED = "player_damaged"
    PLAYER_HEALED = "player_healed"
    CHOICE_AVAILABLE = "choice_available"
    QUEST_UPDATE = "quest_update"
    OBJECTIVE_COMPLETED = "objective_completed"
    MESSAGE = "message"
    GAME_SAVED = "game_saved"
    GAME_LOADED = "game_loaded"
    ERROR = "error"


class InkBridge:
    """
    Bridge for emitting events to the Ink UI.
    
    Sends JSON-formatted events over stdout for the Node.js
    bridge to receive and emit to React components.
    
    Example:
        bridge = InkBridge()
        
        # Emit a combat update
        bridge.emit_combat_update({
            'enemy_name': 'Goblin',
            'enemy_health': 50,
            'enemy_max_health': 100
        })
        
        # Or integrate with EventSystem
        bridge.connect_to_event_system(game.events)
    """
    
    def __init__(self, output_stream=None):
        """
        Initialize the Ink bridge.
        
        Args:
            output_stream: Stream for output (defaults to stdout)
        """
        self._output = output_stream or sys.stdout
        self._connected_systems: list = []
    
    def emit(self, event_type: InkEventType, data: Dict[str, Any]) -> None:
        """
        Emit an event to the Ink UI.
        
        Args:
            event_type: Type of event to emit
            data: Event data payload
        """
        message = {
            'type': 'event',
            'eventType': event_type.value if isinstance(event_type, InkEventType) else event_type,
            'data': data
        }
        
        try:
            json_line = json.dumps(message, ensure_ascii=False)
            self._output.write(json_line + '\n')
            self._output.flush()
        except Exception as e:
            logger.error(f"Failed to emit event to Ink UI: {e}")
    
    def emit_combat_update(
        self,
        enemy_name: str,
        enemy_health: int,
        enemy_max_health: int,
        player_health: int,
        player_max_health: int,
        current_turn: int = 0,
        round_number: int = 1,
        last_action: str = ""
    ) -> None:
        """Emit a combat state update."""
        self.emit(InkEventType.COMBAT_UPDATE, {
            'enemyName': enemy_name,
            'enemyHealth': enemy_health,
            'enemyMaxHealth': enemy_max_health,
            'playerHealth': player_health,
            'playerMaxHealth': player_max_health,
            'currentTurn': current_turn,
            'roundNumber': round_number,
            'lastAction': last_action
        })
    
    def emit_scene_change(
        self,
        scene_id: str,
        title: str,
        description: str,
        available_choices: list
    ) -> None:
        """Emit a scene change notification."""
        self.emit(InkEventType.SCENE_CHANGE, {
            'sceneId': scene_id,
            'title': title,
            'description': description,
            'availableChoices': available_choices
        })
    
    def emit_player_update(
        self,
        name: str,
        health: int,
        max_health: int,
        attack: int,
        defense: int,
        status_effects: list
    ) -> None:
        """Emit a player state update."""
        self.emit(InkEventType.PLAYER_UPDATE, {
            'name': name,
            'health': health,
            'maxHealth': max_health,
            'attack': attack,
            'defense': defense,
            'statusEffects': status_effects
        })
    
    def emit_quest_update(
        self,
        update_type: str,
        objective_id: Optional[str] = None,
        objective_description: Optional[str] = None,
        step_title: Optional[str] = None,
        progress: float = 0.0
    ) -> None:
        """Emit a quest progress update."""
        self.emit(InkEventType.QUEST_UPDATE, {
            'type': update_type,
            'objectiveId': objective_id,
            'objectiveDescription': objective_description,
            'stepTitle': step_title,
            'progress': progress
        })
    
    def emit_message(self, message: str, message_type: str = "info") -> None:
        """Emit a message notification."""
        self.emit(InkEventType.MESSAGE, {
            'message': message,
            'messageType': message_type
        })
    
    def emit_error(self, error: str, details: Optional[Dict[str, Any]] = None) -> None:
        """Emit an error notification."""
        self.emit(InkEventType.ERROR, {
            'error': error,
            'details': details or {}
        })
    
    def connect_to_event_system(self, event_system: EventSystem) -> None:
        """
        Connect to a game EventSystem to auto-forward events.
        
        Args:
            event_system: The game's event system
        """
        self._connected_systems.append(event_system)
        
        # Map game events to Ink events
        event_mappings = {
            EventType.COMBAT_STARTED: InkEventType.COMBAT_STARTED,
            EventType.COMBAT_ENDED: InkEventType.COMBAT_ENDED,
            EventType.PLAYER_DAMAGED: InkEventType.PLAYER_DAMAGED,
            EventType.PLAYER_HEALED: InkEventType.PLAYER_HEALED,
            EventType.SCENE_CHANGED: InkEventType.SCENE_CHANGE,
            EventType.GAME_SAVED: InkEventType.GAME_SAVED,
            EventType.GAME_LOADED: InkEventType.GAME_LOADED,
        }
        
        for game_event, ink_event in event_mappings.items():
            event_system.subscribe(
                game_event,
                lambda e, ie=ink_event: self._forward_event(e, ie)
            )
        
        logger.info("Connected InkBridge to EventSystem")
    
    def _forward_event(self, event: Event, ink_event_type: InkEventType) -> None:
        """Forward a game event to the Ink UI."""
        self.emit(ink_event_type, event.data)
    
    def disconnect_all(self) -> None:
        """Disconnect from all connected event systems."""
        self._connected_systems.clear()


# Singleton instance
_bridge_instance: Optional[InkBridge] = None


def get_ink_bridge() -> InkBridge:
    """Get or create the singleton Ink bridge."""
    global _bridge_instance
    if _bridge_instance is None:
        _bridge_instance = InkBridge()
    return _bridge_instance
