"""
Multiplayer system for network-based gameplay.

This module provides P2P-style multiplayer functionality where one player
hosts a game server and others join via room codes.

Components:
- protocol: Message types and data structures for network communication
- room: Room and session management
- sync: State synchronization between server and clients
- reconnection: Player reconnection handling
"""

from game.multiplayer.protocol import (
    MessageType,
    Message,
    JoinRequest,
    JoinResponse,
    LeaveNotification,
    StartGameRequest,
    ActionRequest,
    VoteRequest,
    StateUpdate,
    ErrorMessage,
    HeartbeatMessage,
    ChatMessage,
    PlayerStatus,
    ErrorCode,
    TurnNotification,
    CombatNotification,
    ReconnectRequest,
    RoomInfoMessage,
    parse_message,
    create_system_message,
    create_error,
)
from game.multiplayer.room import (
    Room,
    RoomManager,
    RoomSettings,
    RoomStatus,
    ConnectedPlayer,
)
from game.multiplayer.sync import (
    StateSynchronizer,
    StateSnapshot,
    StateDelta,
    SyncStrategy,
    GameStateAdapter,
    TurnManager,
)
from game.multiplayer.reconnection import (
    ReconnectionToken,
    ReconnectionManager,
    PlayerSession,
    SessionManager,
)
from game.multiplayer.engine import (
    MultiplayerEngine,
    MultiplayerMode,
    MultiplayerContext,
)

__all__ = [
    # Protocol
    "MessageType",
    "Message",
    "JoinRequest",
    "JoinResponse",
    "LeaveNotification",
    "StartGameRequest",
    "ActionRequest",
    "VoteRequest",
    "StateUpdate",
    "ErrorMessage",
    "HeartbeatMessage",
    "ChatMessage",
    "PlayerStatus",
    "ErrorCode",
    "TurnNotification",
    "CombatNotification",
    "ReconnectRequest",
    "RoomInfoMessage",
    "parse_message",
    "create_system_message",
    "create_error",
    # Room
    "Room",
    "RoomManager",
    "RoomSettings",
    "RoomStatus",
    "ConnectedPlayer",
    # Sync
    "StateSynchronizer",
    "StateSnapshot",
    "StateDelta",
    "SyncStrategy",
    "GameStateAdapter",
    "TurnManager",
    # Reconnection
    "ReconnectionToken",
    "ReconnectionManager",
    "PlayerSession",
    "SessionManager",
    # Engine
    "MultiplayerEngine",
    "MultiplayerMode",
    "MultiplayerContext",
]

