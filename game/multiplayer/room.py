"""
Room and session management for multiplayer games.

This module provides classes for managing game rooms, connected players,
and room lifecycle (create, join, start, pause, resume, end).
"""

from enum import Enum, auto
from dataclasses import dataclass, field, asdict
from typing import Dict, Any, Optional, List, Set, Callable
from datetime import datetime, timedelta
import random
import string
import uuid
import json
import logging

logger = logging.getLogger(__name__)


class RoomStatus(Enum):
    """Current status of a game room."""
    WAITING = "waiting"       # In lobby, waiting for players
    STARTING = "starting"     # Game is starting
    IN_PROGRESS = "in_progress"  # Game is active
    PAUSED = "paused"         # Game is paused
    FINISHED = "finished"     # Game has ended
    CLOSED = "closed"         # Room is closed


@dataclass
class RoomSettings:
    """Configuration settings for a game room."""
    max_players: int = 8
    min_players: int = 1
    turn_timeout: Optional[int] = None  # Seconds, None for no timeout
    allow_spectators: bool = False
    allow_reconnect: bool = True
    reconnect_timeout: int = 300  # Seconds to wait for reconnection
    auto_start: bool = False
    story_file: str = "story.json"
    private: bool = False
    password: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'max_players': self.max_players,
            'min_players': self.min_players,
            'turn_timeout': self.turn_timeout,
            'allow_spectators': self.allow_spectators,
            'allow_reconnect': self.allow_reconnect,
            'reconnect_timeout': self.reconnect_timeout,
            'auto_start': self.auto_start,
            'story_file': self.story_file,
            'private': self.private,
            'has_password': self.password is not None,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'RoomSettings':
        """Create from dictionary."""
        return cls(
            max_players=data.get('max_players', 8),
            min_players=data.get('min_players', 1),
            turn_timeout=data.get('turn_timeout'),
            allow_spectators=data.get('allow_spectators', False),
            allow_reconnect=data.get('allow_reconnect', True),
            reconnect_timeout=data.get('reconnect_timeout', 300),
            auto_start=data.get('auto_start', False),
            story_file=data.get('story_file', 'story.json'),
            private=data.get('private', False),
            password=data.get('password'),
        )


@dataclass
class ConnectedPlayer:
    """Represents a player connected to a room."""
    player_id: str
    name: str
    token: str  # Secret token for reconnection
    is_host: bool = False
    is_ready: bool = False
    is_connected: bool = True
    is_spectator: bool = False
    join_time: str = field(default_factory=lambda: datetime.now().isoformat())
    last_activity: str = field(default_factory=lambda: datetime.now().isoformat())
    disconnect_time: Optional[str] = None
    player_index: int = 0  # Index in the game's player list
    
    def to_dict(self, include_token: bool = False) -> Dict[str, Any]:
        """
        Convert to dictionary.
        
        Args:
            include_token: Whether to include the secret token (only for the player themselves)
        """
        data = {
            'player_id': self.player_id,
            'name': self.name,
            'is_host': self.is_host,
            'is_ready': self.is_ready,
            'is_connected': self.is_connected,
            'is_spectator': self.is_spectator,
            'join_time': self.join_time,
            'player_index': self.player_index,
        }
        if include_token:
            data['token'] = self.token
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ConnectedPlayer':
        """Create from dictionary."""
        return cls(
            player_id=data['player_id'],
            name=data['name'],
            token=data.get('token', str(uuid.uuid4())),
            is_host=data.get('is_host', False),
            is_ready=data.get('is_ready', False),
            is_connected=data.get('is_connected', True),
            is_spectator=data.get('is_spectator', False),
            join_time=data.get('join_time', datetime.now().isoformat()),
            last_activity=data.get('last_activity', datetime.now().isoformat()),
            disconnect_time=data.get('disconnect_time'),
            player_index=data.get('player_index', 0),
        )
    
    def update_activity(self) -> None:
        """Update the last activity timestamp."""
        self.last_activity = datetime.now().isoformat()
    
    def mark_disconnected(self) -> None:
        """Mark the player as disconnected."""
        self.is_connected = False
        self.disconnect_time = datetime.now().isoformat()
    
    def mark_reconnected(self) -> None:
        """Mark the player as reconnected."""
        self.is_connected = True
        self.disconnect_time = None
        self.update_activity()


class Room:
    """
    Represents a multiplayer game room.
    
    Manages connected players, game state, and room lifecycle.
    """
    
    def __init__(self, code: str, host_name: str, settings: Optional[RoomSettings] = None):
        """
        Initialize a new room.
        
        Args:
            code: Unique room code
            host_name: Name of the host player
            settings: Room configuration settings
        """
        self.code = code
        self.settings = settings or RoomSettings()
        self.status = RoomStatus.WAITING
        self.created_at = datetime.now().isoformat()
        self.started_at: Optional[str] = None
        self.ended_at: Optional[str] = None
        
        # Players
        self._players: Dict[str, ConnectedPlayer] = {}
        self._host_id: Optional[str] = None
        
        # Game state (will be set when game starts)
        self._game_state: Optional[Dict[str, Any]] = None
        self._state_version: int = 0
        
        # Turn tracking
        self._current_turn_player_id: Optional[str] = None
        self._turn_number: int = 0
        
        # Create host player
        host_player = self._create_player(host_name, is_host=True)
        self._host_id = host_player.player_id
        
        logger.info(f"Room {code} created by {host_name}")
    
    def _create_player(self, name: str, is_host: bool = False, 
                       is_spectator: bool = False) -> ConnectedPlayer:
        """Create a new player and add to room."""
        player_id = str(uuid.uuid4())[:8]
        token = str(uuid.uuid4())
        
        player = ConnectedPlayer(
            player_id=player_id,
            name=name,
            token=token,
            is_host=is_host,
            is_spectator=is_spectator,
            player_index=len(self.active_players),
        )
        
        self._players[player_id] = player
        return player
    
    @property
    def host(self) -> Optional[ConnectedPlayer]:
        """Get the host player."""
        if self._host_id:
            return self._players.get(self._host_id)
        return None
    
    @property
    def players(self) -> List[ConnectedPlayer]:
        """Get all players (excluding spectators)."""
        return [p for p in self._players.values() if not p.is_spectator]
    
    @property
    def active_players(self) -> List[ConnectedPlayer]:
        """Get all connected players (excluding spectators)."""
        return [p for p in self._players.values() 
                if not p.is_spectator and p.is_connected]
    
    @property
    def spectators(self) -> List[ConnectedPlayer]:
        """Get all spectators."""
        return [p for p in self._players.values() if p.is_spectator]
    
    @property
    def all_connected(self) -> List[ConnectedPlayer]:
        """Get all connected players and spectators."""
        return [p for p in self._players.values() if p.is_connected]
    
    @property
    def player_count(self) -> int:
        """Get the number of players (excluding spectators)."""
        return len(self.players)
    
    @property
    def is_full(self) -> bool:
        """Check if the room is full."""
        return self.player_count >= self.settings.max_players
    
    @property
    def can_start(self) -> bool:
        """Check if the game can start."""
        if self.status != RoomStatus.WAITING:
            return False
        if self.player_count < self.settings.min_players:
            return False
        # All players must be ready (or auto_start is enabled)
        if not self.settings.auto_start:
            if not all(p.is_ready for p in self.players):
                return False
        return True
    
    @property
    def game_state(self) -> Optional[Dict[str, Any]]:
        """Get the current game state."""
        return self._game_state
    
    @property
    def state_version(self) -> int:
        """Get the current state version."""
        return self._state_version
    
    @property
    def current_turn_player(self) -> Optional[ConnectedPlayer]:
        """Get the player whose turn it currently is."""
        if self._current_turn_player_id:
            return self._players.get(self._current_turn_player_id)
        return None
    
    def get_player(self, player_id: str) -> Optional[ConnectedPlayer]:
        """Get a player by ID."""
        return self._players.get(player_id)
    
    def get_player_by_name(self, name: str) -> Optional[ConnectedPlayer]:
        """Get a player by name."""
        for player in self._players.values():
            if player.name == name:
                return player
        return None
    
    def get_player_by_token(self, token: str) -> Optional[ConnectedPlayer]:
        """Get a player by their secret token."""
        for player in self._players.values():
            if player.token == token:
                return player
        return None
    
    def join(self, player_name: str, password: Optional[str] = None,
             as_spectator: bool = False) -> tuple[bool, Optional[ConnectedPlayer], str]:
        """
        Add a player to the room.
        
        Args:
            player_name: Name of the joining player
            password: Password if room is password-protected
            as_spectator: Whether to join as a spectator
            
        Returns:
            Tuple of (success, player, error_message)
        """
        # Check room status
        if self.status == RoomStatus.CLOSED:
            return False, None, "Room is closed"
        
        if self.status != RoomStatus.WAITING and not as_spectator:
            if not self.settings.allow_spectators:
                return False, None, "Game already in progress"
            as_spectator = True
        
        # Check password
        if self.settings.password and password != self.settings.password:
            return False, None, "Incorrect password"
        
        # Check if full
        if not as_spectator and self.is_full:
            return False, None, "Room is full"
        
        # Check if spectators are allowed
        if as_spectator and not self.settings.allow_spectators:
            return False, None, "Spectators not allowed"
        
        # Check for duplicate name
        if self.get_player_by_name(player_name):
            return False, None, "Name already taken"
        
        # Create player
        player = self._create_player(player_name, is_spectator=as_spectator)
        
        logger.info(f"Player {player_name} joined room {self.code}")
        return True, player, ""
    
    def leave(self, player_id: str) -> bool:
        """
        Remove a player from the room.
        
        Args:
            player_id: ID of the player to remove
            
        Returns:
            True if player was removed
        """
        player = self._players.get(player_id)
        if not player:
            return False
        
        # If host leaves in lobby, close the room
        if player.is_host and self.status == RoomStatus.WAITING:
            self.close()
            return True
        
        # If host leaves during game, transfer host
        if player.is_host:
            self._transfer_host()
        
        del self._players[player_id]
        
        # Update player indices
        self._reindex_players()
        
        logger.info(f"Player {player.name} left room {self.code}")
        return True
    
    def disconnect(self, player_id: str) -> bool:
        """
        Mark a player as disconnected (but keep them in room for reconnection).
        
        Args:
            player_id: ID of the player
            
        Returns:
            True if player was marked disconnected
        """
        player = self._players.get(player_id)
        if not player:
            return False
        
        player.mark_disconnected()
        logger.info(f"Player {player.name} disconnected from room {self.code}")
        return True
    
    def reconnect(self, player_id: str, token: str) -> tuple[bool, str]:
        """
        Reconnect a player to the room.
        
        Args:
            player_id: ID of the player
            token: Secret token for validation
            
        Returns:
            Tuple of (success, error_message)
        """
        if not self.settings.allow_reconnect:
            return False, "Reconnection not allowed"
        
        player = self._players.get(player_id)
        if not player:
            return False, "Player not found"
        
        if player.token != token:
            return False, "Invalid token"
        
        # Check reconnect timeout
        if player.disconnect_time:
            disconnect_dt = datetime.fromisoformat(player.disconnect_time)
            timeout = timedelta(seconds=self.settings.reconnect_timeout)
            if datetime.now() - disconnect_dt > timeout:
                return False, "Reconnection timeout expired"
        
        player.mark_reconnected()
        logger.info(f"Player {player.name} reconnected to room {self.code}")
        return True, ""
    
    def set_ready(self, player_id: str, ready: bool = True) -> bool:
        """Set a player's ready status."""
        player = self._players.get(player_id)
        if not player:
            return False
        
        player.is_ready = ready
        return True
    
    def start_game(self, game_state: Dict[str, Any]) -> bool:
        """
        Start the game.
        
        Args:
            game_state: Initial game state
            
        Returns:
            True if game was started
        """
        if not self.can_start:
            return False
        
        self.status = RoomStatus.IN_PROGRESS
        self.started_at = datetime.now().isoformat()
        self._game_state = game_state
        self._state_version = 1
        self._turn_number = 0
        
        # Set first player's turn
        if self.active_players:
            self._current_turn_player_id = self.active_players[0].player_id
        
        logger.info(f"Game started in room {self.code}")
        return True
    
    def update_state(self, new_state: Dict[str, Any]) -> int:
        """
        Update the game state.
        
        Args:
            new_state: New game state
            
        Returns:
            New state version number
        """
        self._game_state = new_state
        self._state_version += 1
        return self._state_version
    
    def advance_turn(self) -> Optional[ConnectedPlayer]:
        """
        Advance to the next player's turn.
        
        Returns:
            The next player, or None if no players
        """
        active = self.active_players
        if not active:
            return None
        
        self._turn_number += 1
        
        # Find current player index
        current_idx = 0
        if self._current_turn_player_id:
            for i, p in enumerate(active):
                if p.player_id == self._current_turn_player_id:
                    current_idx = i
                    break
        
        # Move to next player
        next_idx = (current_idx + 1) % len(active)
        self._current_turn_player_id = active[next_idx].player_id
        
        return active[next_idx]
    
    def pause(self) -> bool:
        """Pause the game."""
        if self.status != RoomStatus.IN_PROGRESS:
            return False
        
        self.status = RoomStatus.PAUSED
        logger.info(f"Game paused in room {self.code}")
        return True
    
    def resume(self) -> bool:
        """Resume a paused game."""
        if self.status != RoomStatus.PAUSED:
            return False
        
        self.status = RoomStatus.IN_PROGRESS
        logger.info(f"Game resumed in room {self.code}")
        return True
    
    def end_game(self, reason: str = "completed") -> None:
        """End the game."""
        self.status = RoomStatus.FINISHED
        self.ended_at = datetime.now().isoformat()
        logger.info(f"Game ended in room {self.code}: {reason}")
    
    def close(self) -> None:
        """Close the room."""
        self.status = RoomStatus.CLOSED
        logger.info(f"Room {self.code} closed")
    
    def _transfer_host(self) -> None:
        """Transfer host status to another player."""
        active = self.active_players
        for player in active:
            if not player.is_host:
                if self.host:
                    self.host.is_host = False
                player.is_host = True
                self._host_id = player.player_id
                logger.info(f"Host transferred to {player.name} in room {self.code}")
                return
    
    def _reindex_players(self) -> None:
        """Reindex player indices after a player leaves."""
        for i, player in enumerate(self.players):
            player.player_index = i
    
    def to_dict(self, include_state: bool = True) -> Dict[str, Any]:
        """
        Convert room to dictionary for serialization.
        
        Args:
            include_state: Whether to include full game state
        """
        data = {
            'code': self.code,
            'status': self.status.value,
            'settings': self.settings.to_dict(),
            'created_at': self.created_at,
            'started_at': self.started_at,
            'ended_at': self.ended_at,
            'players': [p.to_dict() for p in self._players.values()],
            'host_id': self._host_id,
            'player_count': self.player_count,
            'state_version': self._state_version,
            'turn_number': self._turn_number,
            'current_turn_player_id': self._current_turn_player_id,
        }
        
        if include_state and self._game_state:
            data['game_state'] = self._game_state
        
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Room':
        """Create a room from dictionary."""
        settings = RoomSettings.from_dict(data.get('settings', {}))
        
        # Create room with temporary host name
        room = cls.__new__(cls)
        room.code = data['code']
        room.settings = settings
        room.status = RoomStatus(data.get('status', 'waiting'))
        room.created_at = data.get('created_at', datetime.now().isoformat())
        room.started_at = data.get('started_at')
        room.ended_at = data.get('ended_at')
        room._host_id = data.get('host_id')
        room._state_version = data.get('state_version', 0)
        room._turn_number = data.get('turn_number', 0)
        room._current_turn_player_id = data.get('current_turn_player_id')
        room._game_state = data.get('game_state')
        
        # Restore players
        room._players = {}
        for player_data in data.get('players', []):
            player = ConnectedPlayer.from_dict(player_data)
            room._players[player.player_id] = player
        
        return room


class RoomManager:
    """
    Manages multiple game rooms.
    
    Handles room creation, lookup, cleanup, and persistence.
    """
    
    CODE_LENGTH = 6
    CODE_CHARS = string.ascii_uppercase + string.digits
    
    def __init__(self, persistence_path: Optional[str] = None):
        """
        Initialize the room manager.
        
        Args:
            persistence_path: Path to save room data (optional)
        """
        self._rooms: Dict[str, Room] = {}
        self._persistence_path = persistence_path
        self._room_callbacks: List[Callable[[str, str], None]] = []
        
        # Load persisted rooms if path provided
        if persistence_path:
            self._load_rooms()
    
    @property
    def rooms(self) -> List[Room]:
        """Get all active rooms."""
        return list(self._rooms.values())
    
    @property
    def public_rooms(self) -> List[Room]:
        """Get all public rooms that can be joined."""
        return [r for r in self._rooms.values() 
                if not r.settings.private 
                and r.status == RoomStatus.WAITING
                and not r.is_full]
    
    def generate_code(self) -> str:
        """Generate a unique room code."""
        while True:
            code = ''.join(random.choices(self.CODE_CHARS, k=self.CODE_LENGTH))
            if code not in self._rooms:
                return code
    
    def create_room(self, host_name: str, settings: Optional[RoomSettings] = None) -> Room:
        """
        Create a new room.
        
        Args:
            host_name: Name of the host player
            settings: Room configuration settings
            
        Returns:
            The created room
        """
        code = self.generate_code()
        room = Room(code, host_name, settings)
        self._rooms[code] = room
        
        self._notify_room_event(code, "created")
        self._persist_rooms()
        
        return room
    
    def get_room(self, code: str) -> Optional[Room]:
        """Get a room by its code."""
        return self._rooms.get(code.upper())
    
    def delete_room(self, code: str) -> bool:
        """Delete a room."""
        if code in self._rooms:
            del self._rooms[code]
            self._notify_room_event(code, "deleted")
            self._persist_rooms()
            return True
        return False
    
    def cleanup_expired_rooms(self, max_age_hours: int = 24) -> int:
        """
        Remove old/inactive rooms.
        
        Args:
            max_age_hours: Maximum age in hours for inactive rooms
            
        Returns:
            Number of rooms removed
        """
        now = datetime.now()
        expired = []
        
        for code, room in self._rooms.items():
            # Remove closed rooms
            if room.status == RoomStatus.CLOSED:
                expired.append(code)
                continue
            
            # Remove finished rooms after some time
            if room.status == RoomStatus.FINISHED:
                if room.ended_at:
                    ended = datetime.fromisoformat(room.ended_at)
                    if now - ended > timedelta(hours=1):
                        expired.append(code)
                        continue
            
            # Remove old waiting rooms with no players
            if room.status == RoomStatus.WAITING:
                if not room.active_players:
                    created = datetime.fromisoformat(room.created_at)
                    if now - created > timedelta(hours=max_age_hours):
                        expired.append(code)
        
        for code in expired:
            self.delete_room(code)
        
        if expired:
            logger.info(f"Cleaned up {len(expired)} expired rooms")
        
        return len(expired)
    
    def on_room_event(self, callback: Callable[[str, str], None]) -> None:
        """
        Register a callback for room events.
        
        Args:
            callback: Function(room_code, event_type) to call
        """
        self._room_callbacks.append(callback)
    
    def _notify_room_event(self, code: str, event: str) -> None:
        """Notify callbacks of a room event."""
        for callback in self._room_callbacks:
            try:
                callback(code, event)
            except Exception as e:
                logger.error(f"Error in room event callback: {e}")
    
    def _persist_rooms(self) -> None:
        """Save rooms to disk."""
        if not self._persistence_path:
            return
        
        try:
            data = {
                code: room.to_dict(include_state=True)
                for code, room in self._rooms.items()
                if room.status in (RoomStatus.IN_PROGRESS, RoomStatus.PAUSED)
            }
            
            with open(self._persistence_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
            
            logger.debug(f"Persisted {len(data)} rooms to disk")
        except Exception as e:
            logger.error(f"Failed to persist rooms: {e}")
    
    def _load_rooms(self) -> None:
        """Load rooms from disk."""
        if not self._persistence_path:
            return
        
        try:
            import os
            if not os.path.exists(self._persistence_path):
                return
            
            with open(self._persistence_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            for code, room_data in data.items():
                room = Room.from_dict(room_data)
                self._rooms[code] = room
            
            logger.info(f"Loaded {len(data)} rooms from disk")
        except Exception as e:
            logger.error(f"Failed to load rooms: {e}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get statistics about rooms."""
        total = len(self._rooms)
        by_status = {}
        total_players = 0
        
        for room in self._rooms.values():
            status = room.status.value
            by_status[status] = by_status.get(status, 0) + 1
            total_players += room.player_count
        
        return {
            'total_rooms': total,
            'by_status': by_status,
            'total_players': total_players,
            'public_rooms': len(self.public_rooms),
        }

