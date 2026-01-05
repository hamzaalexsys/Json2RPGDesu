"""
State synchronization system for multiplayer games.

This module handles synchronizing game state between the server and clients,
including full state transfers, delta updates, and conflict resolution.
"""

from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List, Set, Callable, TYPE_CHECKING
from datetime import datetime
from enum import Enum, auto
import copy
import json
import hashlib
import logging

if TYPE_CHECKING:
    from game.multiplayer.room import Room, ConnectedPlayer
    from game.multiplayer.protocol import StateUpdate

logger = logging.getLogger(__name__)


class SyncStrategy(Enum):
    """Strategy for state synchronization."""
    FULL = "full"           # Send complete state
    DELTA = "delta"         # Send only changes
    SELECTIVE = "selective"  # Send only relevant parts per player


@dataclass
class StateSnapshot:
    """A snapshot of game state at a point in time."""
    version: int
    timestamp: str
    state: Dict[str, Any]
    checksum: str
    
    @staticmethod
    def calculate_checksum(state: Dict[str, Any]) -> str:
        """Calculate a checksum for state validation."""
        state_json = json.dumps(state, sort_keys=True)
        return hashlib.md5(state_json.encode()).hexdigest()[:8]
    
    @classmethod
    def create(cls, version: int, state: Dict[str, Any]) -> 'StateSnapshot':
        """Create a new snapshot."""
        return cls(
            version=version,
            timestamp=datetime.now().isoformat(),
            state=copy.deepcopy(state),
            checksum=cls.calculate_checksum(state)
        )


@dataclass
class StateDelta:
    """Represents changes between two state versions."""
    from_version: int
    to_version: int
    changes: Dict[str, Any]
    removed_keys: List[str] = field(default_factory=list)
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'from_version': self.from_version,
            'to_version': self.to_version,
            'changes': self.changes,
            'removed_keys': self.removed_keys,
            'timestamp': self.timestamp,
        }


class StateSynchronizer:
    """
    Manages state synchronization between server and clients.
    
    Features:
    - Full state snapshots
    - Delta updates for efficiency
    - State versioning
    - Conflict detection
    - Player-specific state filtering
    """
    
    MAX_SNAPSHOTS = 10  # Keep last N snapshots for delta calculation
    
    def __init__(self):
        """Initialize the synchronizer."""
        self._current_state: Dict[str, Any] = {}
        self._version: int = 0
        self._snapshots: List[StateSnapshot] = []
        self._pending_changes: Dict[str, Any] = {}
        self._subscribers: List[Callable[[Dict[str, Any], int], None]] = []
    
    @property
    def version(self) -> int:
        """Get the current state version."""
        return self._version
    
    @property
    def state(self) -> Dict[str, Any]:
        """Get the current state (copy)."""
        return copy.deepcopy(self._current_state)
    
    def initialize(self, initial_state: Dict[str, Any]) -> int:
        """
        Initialize with an initial state.
        
        Args:
            initial_state: The initial game state
            
        Returns:
            Initial version number
        """
        self._current_state = copy.deepcopy(initial_state)
        self._version = 1
        self._snapshots = [StateSnapshot.create(1, self._current_state)]
        self._pending_changes = {}
        
        logger.debug(f"State synchronizer initialized with version {self._version}")
        return self._version
    
    def update(self, changes: Dict[str, Any], 
               removed_keys: Optional[List[str]] = None) -> int:
        """
        Apply changes to the state.
        
        Args:
            changes: Dictionary of changes to apply (nested merge)
            removed_keys: Keys to remove from state
            
        Returns:
            New version number
        """
        # Apply changes using deep merge
        self._deep_merge(self._current_state, changes)
        
        # Remove specified keys
        if removed_keys:
            for key in removed_keys:
                self._remove_nested_key(self._current_state, key)
        
        # Increment version
        self._version += 1
        
        # Create snapshot
        snapshot = StateSnapshot.create(self._version, self._current_state)
        self._snapshots.append(snapshot)
        
        # Trim old snapshots
        if len(self._snapshots) > self.MAX_SNAPSHOTS:
            self._snapshots = self._snapshots[-self.MAX_SNAPSHOTS:]
        
        # Notify subscribers
        self._notify_subscribers()
        
        logger.debug(f"State updated to version {self._version}")
        return self._version
    
    def set_state(self, new_state: Dict[str, Any]) -> int:
        """
        Replace the entire state.
        
        Args:
            new_state: New complete state
            
        Returns:
            New version number
        """
        self._current_state = copy.deepcopy(new_state)
        self._version += 1
        
        snapshot = StateSnapshot.create(self._version, self._current_state)
        self._snapshots.append(snapshot)
        
        if len(self._snapshots) > self.MAX_SNAPSHOTS:
            self._snapshots = self._snapshots[-self.MAX_SNAPSHOTS:]
        
        self._notify_subscribers()
        return self._version
    
    def get_full_state(self) -> Dict[str, Any]:
        """
        Get the full current state for synchronization.
        
        Returns:
            Complete state dictionary with version info
        """
        return {
            'version': self._version,
            'state': copy.deepcopy(self._current_state),
            'checksum': StateSnapshot.calculate_checksum(self._current_state),
            'timestamp': datetime.now().isoformat(),
        }
    
    def get_delta(self, from_version: int) -> Optional[StateDelta]:
        """
        Get changes since a specific version.
        
        Args:
            from_version: Version to calculate delta from
            
        Returns:
            StateDelta with changes, or None if full sync needed
        """
        if from_version >= self._version:
            return None  # No changes
        
        # Find snapshot for from_version
        from_snapshot = None
        for snapshot in self._snapshots:
            if snapshot.version == from_version:
                from_snapshot = snapshot
                break
        
        if not from_snapshot:
            # Can't calculate delta, need full sync
            return None
        
        # Calculate differences
        changes, removed = self._calculate_diff(
            from_snapshot.state, 
            self._current_state
        )
        
        return StateDelta(
            from_version=from_version,
            to_version=self._version,
            changes=changes,
            removed_keys=removed
        )
    
    def apply_delta(self, delta: StateDelta) -> bool:
        """
        Apply a delta update from the server.
        
        Args:
            delta: The delta to apply
            
        Returns:
            True if applied successfully
        """
        if delta.from_version != self._version:
            logger.warning(f"Delta version mismatch: expected {self._version}, got {delta.from_version}")
            return False
        
        self._deep_merge(self._current_state, delta.changes)
        
        for key in delta.removed_keys:
            self._remove_nested_key(self._current_state, key)
        
        self._version = delta.to_version
        return True
    
    def get_player_state(self, player_id: str, 
                         visible_keys: Optional[Set[str]] = None) -> Dict[str, Any]:
        """
        Get state filtered for a specific player.
        
        Some state may be hidden from certain players (e.g., other players' hidden info).
        
        Args:
            player_id: The player to get state for
            visible_keys: Optional set of keys the player can see
            
        Returns:
            Filtered state dictionary
        """
        state = copy.deepcopy(self._current_state)
        
        if visible_keys:
            state = {k: v for k, v in state.items() if k in visible_keys}
        
        # Add player-specific metadata
        state['_meta'] = {
            'version': self._version,
            'player_id': player_id,
            'timestamp': datetime.now().isoformat(),
        }
        
        return state
    
    def validate_checksum(self, checksum: str) -> bool:
        """
        Validate state integrity using checksum.
        
        Args:
            checksum: Expected checksum
            
        Returns:
            True if checksum matches
        """
        actual = StateSnapshot.calculate_checksum(self._current_state)
        return actual == checksum
    
    def subscribe(self, callback: Callable[[Dict[str, Any], int], None]) -> None:
        """
        Subscribe to state changes.
        
        Args:
            callback: Function(state, version) called on changes
        """
        self._subscribers.append(callback)
    
    def unsubscribe(self, callback: Callable[[Dict[str, Any], int], None]) -> None:
        """Unsubscribe from state changes."""
        if callback in self._subscribers:
            self._subscribers.remove(callback)
    
    def _notify_subscribers(self) -> None:
        """Notify all subscribers of state change."""
        state = copy.deepcopy(self._current_state)
        for callback in self._subscribers:
            try:
                callback(state, self._version)
            except Exception as e:
                logger.error(f"Error in state subscriber callback: {e}")
    
    def _deep_merge(self, base: Dict[str, Any], changes: Dict[str, Any]) -> None:
        """
        Deep merge changes into base dictionary (in-place).
        
        Args:
            base: Base dictionary to modify
            changes: Changes to merge in
        """
        for key, value in changes.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._deep_merge(base[key], value)
            else:
                base[key] = copy.deepcopy(value)
    
    def _remove_nested_key(self, state: Dict[str, Any], key_path: str) -> None:
        """
        Remove a nested key from state.
        
        Args:
            state: State dictionary
            key_path: Dot-separated key path (e.g., "players.0.inventory")
        """
        keys = key_path.split('.')
        current = state
        
        for key in keys[:-1]:
            if key not in current or not isinstance(current[key], dict):
                return
            current = current[key]
        
        final_key = keys[-1]
        if final_key in current:
            del current[final_key]
    
    def _calculate_diff(self, old: Dict[str, Any], 
                        new: Dict[str, Any],
                        path: str = "") -> tuple[Dict[str, Any], List[str]]:
        """
        Calculate the difference between two states.
        
        Args:
            old: Old state
            new: New state
            path: Current path (for nested keys)
            
        Returns:
            Tuple of (changes, removed_keys)
        """
        changes = {}
        removed = []
        
        # Find changed/added keys
        for key in new:
            full_path = f"{path}.{key}" if path else key
            
            if key not in old:
                # New key
                changes[key] = copy.deepcopy(new[key])
            elif isinstance(new[key], dict) and isinstance(old[key], dict):
                # Recurse into nested dicts
                nested_changes, nested_removed = self._calculate_diff(
                    old[key], new[key], full_path
                )
                if nested_changes:
                    changes[key] = nested_changes
                removed.extend(nested_removed)
            elif old[key] != new[key]:
                # Changed value
                changes[key] = copy.deepcopy(new[key])
        
        # Find removed keys
        for key in old:
            if key not in new:
                full_path = f"{path}.{key}" if path else key
                removed.append(full_path)
        
        return changes, removed


class GameStateAdapter:
    """
    Adapts the game's state format for network synchronization.
    
    Handles conversion between the game's internal state representation
    and the network protocol format.
    """
    
    def __init__(self, synchronizer: Optional[StateSynchronizer] = None):
        """
        Initialize the adapter.
        
        Args:
            synchronizer: Optional existing synchronizer to use
        """
        self._sync = synchronizer or StateSynchronizer()
    
    @property
    def synchronizer(self) -> StateSynchronizer:
        """Get the underlying synchronizer."""
        return self._sync
    
    def from_game_state(self, game_state: 'GameState') -> Dict[str, Any]:
        """
        Convert game state to network format.
        
        Args:
            game_state: The game's GameState object
            
        Returns:
            Dictionary suitable for network transmission
        """
        # Use the existing to_dict method
        state_dict = game_state.to_dict()
        
        # Add multiplayer-specific fields
        state_dict['_sync'] = {
            'version': self._sync.version,
            'timestamp': datetime.now().isoformat(),
        }
        
        return state_dict
    
    def to_game_state_dict(self, network_state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert network state back to game state format.
        
        Args:
            network_state: State from network
            
        Returns:
            Dictionary that can be used to restore GameState
        """
        # Remove sync metadata
        state = copy.deepcopy(network_state)
        state.pop('_sync', None)
        state.pop('_meta', None)
        
        return state
    
    def create_state_update_message(self, 
                                    update_type: str = "full",
                                    for_version: Optional[int] = None) -> Dict[str, Any]:
        """
        Create a state update message for broadcasting.
        
        Args:
            update_type: "full" or "delta"
            for_version: Version to calculate delta from (for delta updates)
            
        Returns:
            Message dictionary
        """
        from game.multiplayer.protocol import StateUpdate
        
        if update_type == "delta" and for_version is not None:
            delta = self._sync.get_delta(for_version)
            if delta:
                return StateUpdate(
                    update_type="delta",
                    state_data=delta.to_dict(),
                    version=self._sync.version
                ).to_dict()
        
        # Fall back to full state
        return StateUpdate(
            update_type="full",
            state_data=self._sync.get_full_state(),
            version=self._sync.version
        ).to_dict()


class TurnManager:
    """
    Manages turn-based gameplay in multiplayer.
    
    Handles turn order, turn timeouts, and turn validation.
    """
    
    def __init__(self, timeout_seconds: Optional[int] = None):
        """
        Initialize the turn manager.
        
        Args:
            timeout_seconds: Optional turn timeout in seconds
        """
        self._player_order: List[str] = []  # Player IDs in turn order
        self._current_index: int = 0
        self._turn_number: int = 0
        self._timeout = timeout_seconds
        self._turn_start_time: Optional[str] = None
        self._on_timeout: Optional[Callable[[str], None]] = None
    
    @property
    def current_player_id(self) -> Optional[str]:
        """Get the current player's ID."""
        if not self._player_order:
            return None
        return self._player_order[self._current_index]
    
    @property
    def turn_number(self) -> int:
        """Get the current turn number."""
        return self._turn_number
    
    @property
    def player_order(self) -> List[str]:
        """Get the player order."""
        return self._player_order.copy()
    
    def set_players(self, player_ids: List[str]) -> None:
        """
        Set the player order.
        
        Args:
            player_ids: List of player IDs in turn order
        """
        self._player_order = list(player_ids)
        self._current_index = 0
        self._turn_number = 0
    
    def start_turn(self) -> str:
        """
        Start a new turn.
        
        Returns:
            ID of the player whose turn it is
        """
        self._turn_start_time = datetime.now().isoformat()
        self._turn_number += 1
        return self.current_player_id
    
    def end_turn(self) -> str:
        """
        End the current turn and advance to next player.
        
        Returns:
            ID of the next player
        """
        self._current_index = (self._current_index + 1) % len(self._player_order)
        return self.start_turn()
    
    def is_player_turn(self, player_id: str) -> bool:
        """Check if it's a player's turn."""
        return self.current_player_id == player_id
    
    def is_turn_expired(self) -> bool:
        """Check if the current turn has timed out."""
        if not self._timeout or not self._turn_start_time:
            return False
        
        start = datetime.fromisoformat(self._turn_start_time)
        elapsed = (datetime.now() - start).total_seconds()
        return elapsed > self._timeout
    
    def get_remaining_time(self) -> Optional[int]:
        """
        Get remaining time for the current turn.
        
        Returns:
            Seconds remaining, or None if no timeout
        """
        if not self._timeout or not self._turn_start_time:
            return None
        
        start = datetime.fromisoformat(self._turn_start_time)
        elapsed = (datetime.now() - start).total_seconds()
        remaining = max(0, self._timeout - int(elapsed))
        return remaining
    
    def skip_player(self, player_id: str) -> bool:
        """
        Skip a player (e.g., if disconnected).
        
        Args:
            player_id: ID of player to skip
            
        Returns:
            True if player was skipped
        """
        if player_id in self._player_order:
            self._player_order.remove(player_id)
            if self._current_index >= len(self._player_order):
                self._current_index = 0
            return True
        return False
    
    def add_player(self, player_id: str, position: Optional[int] = None) -> None:
        """
        Add a player to the turn order.
        
        Args:
            player_id: ID of player to add
            position: Optional position in order (default: end)
        """
        if player_id not in self._player_order:
            if position is not None:
                self._player_order.insert(position, player_id)
            else:
                self._player_order.append(player_id)
    
    def on_timeout(self, callback: Callable[[str], None]) -> None:
        """
        Set callback for turn timeout.
        
        Args:
            callback: Function(player_id) called on timeout
        """
        self._on_timeout = callback
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'player_order': self._player_order,
            'current_index': self._current_index,
            'turn_number': self._turn_number,
            'timeout': self._timeout,
            'turn_start_time': self._turn_start_time,
            'current_player_id': self.current_player_id,
            'remaining_time': self.get_remaining_time(),
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TurnManager':
        """Create from dictionary."""
        manager = cls(timeout_seconds=data.get('timeout'))
        manager._player_order = data.get('player_order', [])
        manager._current_index = data.get('current_index', 0)
        manager._turn_number = data.get('turn_number', 0)
        manager._turn_start_time = data.get('turn_start_time')
        return manager

