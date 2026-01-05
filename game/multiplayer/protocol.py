"""
Multiplayer protocol definitions.

This module defines the message types and data structures used for
communication between the game server and clients (both terminal and web).
All messages are JSON-serializable for WebSocket transmission.
"""

from enum import Enum, auto
from dataclasses import dataclass, field, asdict
from typing import Dict, Any, Optional, List, Union
from datetime import datetime
import json
import uuid


class MessageType(Enum):
    """Types of messages in the multiplayer protocol."""
    
    # Connection messages
    JOIN_REQUEST = "join_request"
    JOIN_RESPONSE = "join_response"
    LEAVE = "leave"
    KICK = "kick"
    
    # Room management
    CREATE_ROOM = "create_room"
    ROOM_CREATED = "room_created"
    ROOM_LIST = "room_list"
    ROOM_INFO = "room_info"
    ROOM_SETTINGS_UPDATE = "room_settings_update"
    
    # Game flow
    START_GAME = "start_game"
    GAME_STARTED = "game_started"
    PAUSE_GAME = "pause_game"
    RESUME_GAME = "resume_game"
    END_GAME = "end_game"
    
    # Player actions
    ACTION = "action"
    ACTION_RESULT = "action_result"
    CHOICE_MADE = "choice_made"
    
    # Voting
    VOTE_START = "vote_start"
    VOTE_CAST = "vote_cast"
    VOTE_RESULT = "vote_result"
    
    # State synchronization
    STATE_UPDATE = "state_update"
    STATE_FULL = "state_full"
    STATE_DELTA = "state_delta"
    REQUEST_STATE = "request_state"
    
    # Turn management
    TURN_START = "turn_start"
    TURN_END = "turn_end"
    TURN_TIMEOUT = "turn_timeout"
    
    # Combat
    COMBAT_START = "combat_start"
    COMBAT_ACTION = "combat_action"
    COMBAT_RESULT = "combat_result"
    COMBAT_END = "combat_end"
    
    # Communication
    CHAT = "chat"
    SYSTEM_MESSAGE = "system_message"
    
    # Heartbeat/health
    HEARTBEAT = "heartbeat"
    HEARTBEAT_ACK = "heartbeat_ack"
    PING = "ping"
    PONG = "pong"
    
    # Errors
    ERROR = "error"
    
    # Reconnection
    RECONNECT_REQUEST = "reconnect_request"
    RECONNECT_RESPONSE = "reconnect_response"
    PLAYER_RECONNECTED = "player_reconnected"
    PLAYER_DISCONNECTED = "player_disconnected"


class PlayerStatus(Enum):
    """Status of a player in the game."""
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    RECONNECTING = "reconnecting"
    SPECTATING = "spectating"
    READY = "ready"
    NOT_READY = "not_ready"
    IN_TURN = "in_turn"
    WAITING = "waiting"


class ErrorCode(Enum):
    """Error codes for error messages."""
    ROOM_NOT_FOUND = "room_not_found"
    ROOM_FULL = "room_full"
    INVALID_CODE = "invalid_code"
    INVALID_TOKEN = "invalid_token"
    INVALID_ACTION = "invalid_action"
    NOT_YOUR_TURN = "not_your_turn"
    GAME_NOT_STARTED = "game_not_started"
    GAME_ALREADY_STARTED = "game_already_started"
    PLAYER_NOT_FOUND = "player_not_found"
    NAME_TAKEN = "name_taken"
    NOT_HOST = "not_host"
    INVALID_MESSAGE = "invalid_message"
    SERVER_ERROR = "server_error"
    RECONNECT_FAILED = "reconnect_failed"
    TIMEOUT = "timeout"


@dataclass
class Message:
    """
    Base message class for all protocol messages.
    
    All messages have a type, optional message ID for tracking,
    and a timestamp for ordering.
    """
    type: MessageType = field(default=MessageType.HEARTBEAT)
    message_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert message to dictionary for JSON serialization."""
        data = asdict(self)
        data['type'] = self.type.value
        return data
    
    def to_json(self) -> str:
        """Convert message to JSON string."""
        return json.dumps(self.to_dict())
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Message':
        """Create a message from a dictionary."""
        msg_type = MessageType(data.get('type'))
        return cls(
            type=msg_type,
            message_id=data.get('message_id', str(uuid.uuid4())[:8]),
            timestamp=data.get('timestamp', datetime.now().isoformat())
        )


@dataclass
class JoinRequest(Message):
    """Request to join a game room."""
    room_code: str = ""
    player_name: str = ""
    reconnect_token: Optional[str] = None
    
    def __post_init__(self):
        self.type = MessageType.JOIN_REQUEST
    
    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data['room_code'] = self.room_code
        data['player_name'] = self.player_name
        if self.reconnect_token:
            data['reconnect_token'] = self.reconnect_token
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'JoinRequest':
        return cls(
            room_code=data.get('room_code', ''),
            player_name=data.get('player_name', ''),
            reconnect_token=data.get('reconnect_token'),
            message_id=data.get('message_id', str(uuid.uuid4())[:8]),
            timestamp=data.get('timestamp', datetime.now().isoformat())
        )


@dataclass
class JoinResponse(Message):
    """Response to a join request."""
    success: bool = False
    player_token: str = ""
    player_id: str = ""
    room_code: str = ""
    players: List[Dict[str, Any]] = field(default_factory=list)
    is_host: bool = False
    game_state: Optional[Dict[str, Any]] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    
    def __post_init__(self):
        self.type = MessageType.JOIN_RESPONSE
    
    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data['success'] = self.success
        data['player_token'] = self.player_token
        data['player_id'] = self.player_id
        data['room_code'] = self.room_code
        data['players'] = self.players
        data['is_host'] = self.is_host
        if self.game_state:
            data['game_state'] = self.game_state
        if self.error_code:
            data['error_code'] = self.error_code
        if self.error_message:
            data['error_message'] = self.error_message
        return data


@dataclass
class LeaveNotification(Message):
    """Notification that a player has left."""
    player_id: str = ""
    player_name: str = ""
    reason: str = "left"  # left, kicked, disconnected, timeout
    
    def __post_init__(self):
        self.type = MessageType.LEAVE
    
    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data['player_id'] = self.player_id
        data['player_name'] = self.player_name
        data['reason'] = self.reason
        return data


@dataclass
class StartGameRequest(Message):
    """Request to start the game (host only)."""
    story_file: str = "story.json"
    settings: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        self.type = MessageType.START_GAME
    
    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data['story_file'] = self.story_file
        data['settings'] = self.settings
        return data


@dataclass 
class ActionRequest(Message):
    """Player action request (choice, combat action, etc.)."""
    player_id: str = ""
    action_type: str = ""  # choice, attack, defend, heal, special
    action_data: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        self.type = MessageType.ACTION
    
    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data['player_id'] = self.player_id
        data['action_type'] = self.action_type
        data['action_data'] = self.action_data
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ActionRequest':
        return cls(
            player_id=data.get('player_id', ''),
            action_type=data.get('action_type', ''),
            action_data=data.get('action_data', {}),
            message_id=data.get('message_id', str(uuid.uuid4())[:8]),
            timestamp=data.get('timestamp', datetime.now().isoformat())
        )


@dataclass
class VoteRequest(Message):
    """Player vote in a voting session."""
    player_id: str = ""
    vote_session_id: str = ""
    option_index: int = 0
    agrees: Optional[bool] = None  # For requires_vote type
    
    def __post_init__(self):
        self.type = MessageType.VOTE_CAST
    
    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data['player_id'] = self.player_id
        data['vote_session_id'] = self.vote_session_id
        data['option_index'] = self.option_index
        if self.agrees is not None:
            data['agrees'] = self.agrees
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'VoteRequest':
        return cls(
            player_id=data.get('player_id', ''),
            vote_session_id=data.get('vote_session_id', ''),
            option_index=data.get('option_index', 0),
            agrees=data.get('agrees'),
            message_id=data.get('message_id', str(uuid.uuid4())[:8]),
            timestamp=data.get('timestamp', datetime.now().isoformat())
        )


@dataclass
class StateUpdate(Message):
    """Game state update broadcast to all clients."""
    update_type: str = "full"  # full, delta, partial
    state_data: Dict[str, Any] = field(default_factory=dict)
    version: int = 0
    affected_players: List[str] = field(default_factory=list)
    
    def __post_init__(self):
        self.type = MessageType.STATE_UPDATE
    
    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data['update_type'] = self.update_type
        data['state_data'] = self.state_data
        data['version'] = self.version
        data['affected_players'] = self.affected_players
        return data


@dataclass
class ErrorMessage(Message):
    """Error message sent to clients."""
    error_code: str = ""
    error_message: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        self.type = MessageType.ERROR
    
    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data['error_code'] = self.error_code
        data['error_message'] = self.error_message
        data['details'] = self.details
        return data
    
    @classmethod
    def create(cls, code: ErrorCode, message: str, **details) -> 'ErrorMessage':
        """Factory method to create an error message."""
        return cls(
            error_code=code.value,
            error_message=message,
            details=details
        )


@dataclass
class HeartbeatMessage(Message):
    """Heartbeat message for connection health monitoring."""
    sequence: int = 0
    
    def __post_init__(self):
        self.type = MessageType.HEARTBEAT
    
    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data['sequence'] = self.sequence
        return data


@dataclass
class ChatMessage(Message):
    """In-game chat message."""
    player_id: str = ""
    player_name: str = ""
    content: str = ""
    is_system: bool = False
    
    def __post_init__(self):
        self.type = MessageType.CHAT
    
    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data['player_id'] = self.player_id
        data['player_name'] = self.player_name
        data['content'] = self.content
        data['is_system'] = self.is_system
        return data


@dataclass
class TurnNotification(Message):
    """Notification about turn changes."""
    player_id: str = ""
    player_name: str = ""
    turn_number: int = 0
    time_limit: Optional[int] = None  # seconds, None for no limit
    available_actions: List[str] = field(default_factory=list)
    
    def __post_init__(self):
        self.type = MessageType.TURN_START
    
    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data['player_id'] = self.player_id
        data['player_name'] = self.player_name
        data['turn_number'] = self.turn_number
        data['time_limit'] = self.time_limit
        data['available_actions'] = self.available_actions
        return data


@dataclass
class CombatNotification(Message):
    """Combat-related notification."""
    combat_type: str = ""  # start, action, result, end
    attacker: str = ""
    defender: str = ""
    action: str = ""
    damage: int = 0
    result: str = ""
    combat_log: List[str] = field(default_factory=list)
    
    def __post_init__(self):
        self.type = MessageType.COMBAT_RESULT
    
    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data['combat_type'] = self.combat_type
        data['attacker'] = self.attacker
        data['defender'] = self.defender
        data['action'] = self.action
        data['damage'] = self.damage
        data['result'] = self.result
        data['combat_log'] = self.combat_log
        return data


@dataclass
class ReconnectRequest(Message):
    """Request to reconnect to a game."""
    room_code: str = ""
    player_token: str = ""
    player_id: str = ""
    
    def __post_init__(self):
        self.type = MessageType.RECONNECT_REQUEST
    
    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data['room_code'] = self.room_code
        data['player_token'] = self.player_token
        data['player_id'] = self.player_id
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ReconnectRequest':
        return cls(
            room_code=data.get('room_code', ''),
            player_token=data.get('player_token', ''),
            player_id=data.get('player_id', ''),
            message_id=data.get('message_id', str(uuid.uuid4())[:8]),
            timestamp=data.get('timestamp', datetime.now().isoformat())
        )


@dataclass
class RoomInfoMessage(Message):
    """Room information message."""
    room_code: str = ""
    host_name: str = ""
    player_count: int = 0
    max_players: int = 8
    game_started: bool = False
    story_name: str = ""
    players: List[Dict[str, Any]] = field(default_factory=list)
    settings: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        self.type = MessageType.ROOM_INFO
    
    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data['room_code'] = self.room_code
        data['host_name'] = self.host_name
        data['player_count'] = self.player_count
        data['max_players'] = self.max_players
        data['game_started'] = self.game_started
        data['story_name'] = self.story_name
        data['players'] = self.players
        data['settings'] = self.settings
        return data


def parse_message(data: Union[str, Dict[str, Any]]) -> Optional[Message]:
    """
    Parse a message from JSON string or dictionary.
    
    Args:
        data: JSON string or dictionary containing message data
        
    Returns:
        Appropriate Message subclass, or None if parsing fails
    """
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except json.JSONDecodeError:
            return None
    
    if not isinstance(data, dict) or 'type' not in data:
        return None
    
    try:
        msg_type = MessageType(data['type'])
    except ValueError:
        return None
    
    # Map message types to their classes
    message_classes = {
        MessageType.JOIN_REQUEST: JoinRequest,
        MessageType.JOIN_RESPONSE: JoinResponse,
        MessageType.LEAVE: LeaveNotification,
        MessageType.START_GAME: StartGameRequest,
        MessageType.ACTION: ActionRequest,
        MessageType.VOTE_CAST: VoteRequest,
        MessageType.STATE_UPDATE: StateUpdate,
        MessageType.ERROR: ErrorMessage,
        MessageType.HEARTBEAT: HeartbeatMessage,
        MessageType.CHAT: ChatMessage,
        MessageType.TURN_START: TurnNotification,
        MessageType.COMBAT_RESULT: CombatNotification,
        MessageType.RECONNECT_REQUEST: ReconnectRequest,
        MessageType.ROOM_INFO: RoomInfoMessage,
    }
    
    msg_class = message_classes.get(msg_type)
    if msg_class and hasattr(msg_class, 'from_dict'):
        return msg_class.from_dict(data)
    
    # Fallback to base Message
    return Message.from_dict(data)


def create_system_message(content: str) -> ChatMessage:
    """Create a system chat message."""
    return ChatMessage(
        player_id="system",
        player_name="System",
        content=content,
        is_system=True
    )


def create_error(error_code: ErrorCode, message: str, **details) -> ErrorMessage:
    """Convenience function to create error messages."""
    return ErrorMessage.create(error_code, message, **details)

