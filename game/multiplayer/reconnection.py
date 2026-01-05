"""
Reconnection handling for multiplayer games.

This module provides functionality for players to reconnect to games
after disconnection, with token-based authentication.
"""

from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
import uuid
import json
import os
import logging

logger = logging.getLogger(__name__)


@dataclass
class ReconnectionToken:
    """Token for player reconnection."""
    token: str
    player_id: str
    player_name: str
    room_code: str
    created_at: str
    expires_at: str
    used: bool = False
    
    def is_valid(self) -> bool:
        """Check if the token is still valid."""
        if self.used:
            return False
        expires = datetime.fromisoformat(self.expires_at)
        return datetime.now() < expires
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'token': self.token,
            'player_id': self.player_id,
            'player_name': self.player_name,
            'room_code': self.room_code,
            'created_at': self.created_at,
            'expires_at': self.expires_at,
            'used': self.used,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ReconnectionToken':
        """Create from dictionary."""
        return cls(
            token=data['token'],
            player_id=data['player_id'],
            player_name=data['player_name'],
            room_code=data['room_code'],
            created_at=data['created_at'],
            expires_at=data['expires_at'],
            used=data.get('used', False),
        )
    
    @classmethod
    def create(cls, player_id: str, player_name: str, room_code: str,
               validity_seconds: int = 300) -> 'ReconnectionToken':
        """
        Create a new reconnection token.
        
        Args:
            player_id: ID of the player
            player_name: Name of the player
            room_code: Room to reconnect to
            validity_seconds: How long the token is valid
            
        Returns:
            New ReconnectionToken
        """
        now = datetime.now()
        expires = now + timedelta(seconds=validity_seconds)
        
        return cls(
            token=str(uuid.uuid4()),
            player_id=player_id,
            player_name=player_name,
            room_code=room_code,
            created_at=now.isoformat(),
            expires_at=expires.isoformat(),
        )


class ReconnectionManager:
    """
    Manages player reconnection tokens and validation.
    
    Features:
    - Token generation for disconnected players
    - Token validation for reconnection attempts
    - Persistent storage of tokens
    - Automatic cleanup of expired tokens
    """
    
    DEFAULT_TOKEN_VALIDITY = 300  # 5 minutes
    
    def __init__(self, storage_path: Optional[str] = None,
                 token_validity: int = DEFAULT_TOKEN_VALIDITY):
        """
        Initialize the reconnection manager.
        
        Args:
            storage_path: Path to persist tokens (optional)
            token_validity: Token validity in seconds
        """
        self._tokens: Dict[str, ReconnectionToken] = {}  # token -> ReconnectionToken
        self._player_tokens: Dict[str, str] = {}  # player_id -> token
        self._storage_path = storage_path
        self._token_validity = token_validity
        
        if storage_path:
            self._load_tokens()
    
    def create_token(self, player_id: str, player_name: str, 
                     room_code: str) -> ReconnectionToken:
        """
        Create a reconnection token for a player.
        
        Args:
            player_id: ID of the player
            player_name: Name of the player
            room_code: Room code to reconnect to
            
        Returns:
            New ReconnectionToken
        """
        # Invalidate any existing token for this player
        if player_id in self._player_tokens:
            old_token = self._player_tokens[player_id]
            if old_token in self._tokens:
                self._tokens[old_token].used = True
        
        # Create new token
        token = ReconnectionToken.create(
            player_id=player_id,
            player_name=player_name,
            room_code=room_code,
            validity_seconds=self._token_validity
        )
        
        self._tokens[token.token] = token
        self._player_tokens[player_id] = token.token
        
        self._persist_tokens()
        
        logger.info(f"Created reconnection token for player {player_name} in room {room_code}")
        return token
    
    def validate_token(self, token: str) -> Optional[ReconnectionToken]:
        """
        Validate a reconnection token.
        
        Args:
            token: The token string to validate
            
        Returns:
            ReconnectionToken if valid, None otherwise
        """
        token_obj = self._tokens.get(token)
        
        if not token_obj:
            logger.warning(f"Reconnection token not found: {token[:8]}...")
            return None
        
        if not token_obj.is_valid():
            logger.warning(f"Reconnection token invalid/expired: {token[:8]}...")
            return None
        
        return token_obj
    
    def use_token(self, token: str) -> bool:
        """
        Mark a token as used (after successful reconnection).
        
        Args:
            token: The token to mark as used
            
        Returns:
            True if token was marked used
        """
        token_obj = self._tokens.get(token)
        
        if not token_obj:
            return False
        
        token_obj.used = True
        self._persist_tokens()
        
        logger.info(f"Reconnection token used for player {token_obj.player_name}")
        return True
    
    def invalidate_token(self, token: str) -> bool:
        """
        Invalidate a token (e.g., if player explicitly leaves).
        
        Args:
            token: The token to invalidate
            
        Returns:
            True if token was invalidated
        """
        if token in self._tokens:
            self._tokens[token].used = True
            self._persist_tokens()
            return True
        return False
    
    def invalidate_player_tokens(self, player_id: str) -> None:
        """
        Invalidate all tokens for a player.
        
        Args:
            player_id: ID of the player
        """
        for token_obj in self._tokens.values():
            if token_obj.player_id == player_id:
                token_obj.used = True
        
        if player_id in self._player_tokens:
            del self._player_tokens[player_id]
        
        self._persist_tokens()
    
    def get_player_token(self, player_id: str) -> Optional[ReconnectionToken]:
        """
        Get the current valid token for a player.
        
        Args:
            player_id: ID of the player
            
        Returns:
            ReconnectionToken if one exists and is valid
        """
        token_str = self._player_tokens.get(player_id)
        if not token_str:
            return None
        
        token_obj = self._tokens.get(token_str)
        if token_obj and token_obj.is_valid():
            return token_obj
        
        return None
    
    def cleanup_expired(self) -> int:
        """
        Remove expired tokens.
        
        Returns:
            Number of tokens removed
        """
        expired = [
            token for token, obj in self._tokens.items()
            if not obj.is_valid()
        ]
        
        for token in expired:
            token_obj = self._tokens[token]
            if token_obj.player_id in self._player_tokens:
                if self._player_tokens[token_obj.player_id] == token:
                    del self._player_tokens[token_obj.player_id]
            del self._tokens[token]
        
        if expired:
            self._persist_tokens()
            logger.info(f"Cleaned up {len(expired)} expired reconnection tokens")
        
        return len(expired)
    
    def get_room_tokens(self, room_code: str) -> List[ReconnectionToken]:
        """
        Get all valid tokens for a room.
        
        Args:
            room_code: The room code
            
        Returns:
            List of valid tokens for the room
        """
        return [
            token for token in self._tokens.values()
            if token.room_code == room_code and token.is_valid()
        ]
    
    def _persist_tokens(self) -> None:
        """Save tokens to disk."""
        if not self._storage_path:
            return
        
        try:
            data = {
                'tokens': {k: v.to_dict() for k, v in self._tokens.items()},
                'player_tokens': self._player_tokens,
            }
            
            os.makedirs(os.path.dirname(self._storage_path), exist_ok=True)
            with open(self._storage_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to persist reconnection tokens: {e}")
    
    def _load_tokens(self) -> None:
        """Load tokens from disk."""
        if not self._storage_path or not os.path.exists(self._storage_path):
            return
        
        try:
            with open(self._storage_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            self._tokens = {
                k: ReconnectionToken.from_dict(v) 
                for k, v in data.get('tokens', {}).items()
            }
            self._player_tokens = data.get('player_tokens', {})
            
            # Clean up expired on load
            self.cleanup_expired()
            
            logger.info(f"Loaded {len(self._tokens)} reconnection tokens")
        except Exception as e:
            logger.error(f"Failed to load reconnection tokens: {e}")


@dataclass
class PlayerSession:
    """Represents a player's multiplayer session."""
    player_id: str
    player_name: str
    room_code: str
    token: str
    host: str  # host:port
    is_host: bool
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    last_connected: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'player_id': self.player_id,
            'player_name': self.player_name,
            'room_code': self.room_code,
            'token': self.token,
            'host': self.host,
            'is_host': self.is_host,
            'created_at': self.created_at,
            'last_connected': self.last_connected,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'PlayerSession':
        """Create from dictionary."""
        return cls(
            player_id=data['player_id'],
            player_name=data['player_name'],
            room_code=data['room_code'],
            token=data['token'],
            host=data['host'],
            is_host=data.get('is_host', False),
            created_at=data.get('created_at', datetime.now().isoformat()),
            last_connected=data.get('last_connected', datetime.now().isoformat()),
        )


class SessionManager:
    """
    Manages player sessions for reconnection.
    
    Stores session information locally so players can reconnect
    to games even after closing the client.
    """
    
    DEFAULT_SESSIONS_FILE = "sessions.json"
    
    def __init__(self, storage_dir: str = "saves"):
        """
        Initialize the session manager.
        
        Args:
            storage_dir: Directory to store session data
        """
        self._storage_dir = storage_dir
        self._sessions_file = os.path.join(storage_dir, self.DEFAULT_SESSIONS_FILE)
        self._sessions: Dict[str, PlayerSession] = {}  # room_code -> session
        
        self._load_sessions()
    
    def save_session(self, session: PlayerSession) -> None:
        """
        Save a session for later reconnection.
        
        Args:
            session: The session to save
        """
        self._sessions[session.room_code] = session
        self._persist_sessions()
        
        logger.info(f"Saved session for room {session.room_code}")
    
    def get_session(self, room_code: str) -> Optional[PlayerSession]:
        """
        Get a saved session.
        
        Args:
            room_code: The room code
            
        Returns:
            PlayerSession if found
        """
        return self._sessions.get(room_code)
    
    def get_all_sessions(self) -> List[PlayerSession]:
        """Get all saved sessions."""
        return list(self._sessions.values())
    
    def delete_session(self, room_code: str) -> bool:
        """
        Delete a session.
        
        Args:
            room_code: The room code
            
        Returns:
            True if session was deleted
        """
        if room_code in self._sessions:
            del self._sessions[room_code]
            self._persist_sessions()
            return True
        return False
    
    def update_last_connected(self, room_code: str) -> None:
        """Update the last connected timestamp for a session."""
        if room_code in self._sessions:
            self._sessions[room_code].last_connected = datetime.now().isoformat()
            self._persist_sessions()
    
    def _persist_sessions(self) -> None:
        """Save sessions to disk."""
        try:
            os.makedirs(self._storage_dir, exist_ok=True)
            data = {k: v.to_dict() for k, v in self._sessions.items()}
            
            with open(self._sessions_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to persist sessions: {e}")
    
    def _load_sessions(self) -> None:
        """Load sessions from disk."""
        if not os.path.exists(self._sessions_file):
            return
        
        try:
            with open(self._sessions_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            self._sessions = {
                k: PlayerSession.from_dict(v) for k, v in data.items()
            }
            
            logger.info(f"Loaded {len(self._sessions)} saved sessions")
        except Exception as e:
            logger.error(f"Failed to load sessions: {e}")

