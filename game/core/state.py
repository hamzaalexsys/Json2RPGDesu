"""
Game state management.

This module provides centralized state management for the game,
tracking all game data including players, scenes, and progress.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Set, Any, Optional, TYPE_CHECKING
from enum import Enum, auto
import copy

if TYPE_CHECKING:
    from game.entities.player import Player
    from game.entities.enemy import Enemy


class GamePhase(Enum):
    """Current phase of the game."""
    MENU = auto()
    INITIALIZING = auto()
    STORY = auto()
    COMBAT = auto()
    VOTING = auto()
    DIALOGUE = auto()
    GAME_OVER = auto()
    VICTORY = auto()


@dataclass
class CombatState:
    """State for an active combat encounter."""
    enemy_name: str = ""
    enemy_health: int = 0
    enemy_max_health: int = 0
    enemy_attack: int = 0
    enemy_defense: int = 0
    enemy_color: str = ""
    current_turn: int = 0
    combat_log: List[str] = field(default_factory=list)
    is_active: bool = False
    
    def reset(self) -> None:
        """Reset combat state for a new encounter."""
        self.enemy_name = ""
        self.enemy_health = 0
        self.enemy_max_health = 0
        self.enemy_attack = 0
        self.enemy_defense = 0
        self.enemy_color = ""
        self.current_turn = 0
        self.combat_log.clear()
        self.is_active = False


@dataclass
class VotingState:
    """State for an active voting session."""
    options: List[Dict[str, Any]] = field(default_factory=list)
    votes: Dict[str, int] = field(default_factory=dict)
    tie_breaker: str = "random"
    min_players: int = 1
    is_active: bool = False
    
    def reset(self) -> None:
        """Reset voting state for a new session."""
        self.options.clear()
        self.votes.clear()
        self.tie_breaker = "random"
        self.min_players = 1
        self.is_active = False


@dataclass
class StoryState:
    """State for story progression."""
    current_scene: str = "start"
    story_data: Dict[str, Any] = field(default_factory=dict)
    scenes_visited: Set[str] = field(default_factory=set)
    total_scenes: int = 0
    colors: Dict[str, str] = field(default_factory=dict)
    
    def calculate_progress(self) -> float:
        """
        Calculate the player's progress through the game.
        
        Returns:
            Percentage of scenes visited (0.0 to 100.0)
        """
        if self.total_scenes == 0:
            scene_count = len([k for k in self.story_data.keys() if k != 'config'])
            self.total_scenes = scene_count
        
        if self.total_scenes == 0:
            return 0.0
        
        progress = (len(self.scenes_visited) / self.total_scenes) * 100
        return min(100.0, progress)
    
    def reset(self) -> None:
        """Reset story state for a new game."""
        self.current_scene = "start"
        self.scenes_visited.clear()


class GameState:
    """
    Centralized game state manager.
    
    Tracks all mutable game state including players, story progress,
    combat status, and session data.
    
    Example:
        state = GameState()
        state.add_player(player)
        state.story.current_scene = "forest_entrance"
        state.story.scenes_visited.add("forest_entrance")
    """
    
    def __init__(self):
        """Initialize a new game state."""
        self._players: List[Any] = []  # Will be List[Player]
        self._current_player_index: int = 0
        self._phase: GamePhase = GamePhase.MENU
        self._story: StoryState = StoryState()
        self._combat: CombatState = CombatState()
        self._voting: VotingState = VotingState()
        self._session_data: Dict[str, Any] = {}
    
    # Player management
    @property
    def players(self) -> List[Any]:
        """Get the list of players."""
        return self._players
    
    @players.setter
    def players(self, value: List[Any]) -> None:
        """Set the list of players."""
        self._players = value
    
    def add_player(self, player: Any) -> bool:
        """
        Add a player to the game.
        
        Args:
            player: The player to add
            
        Returns:
            True if added successfully, False if name already exists
        """
        if any(p.name == player.name for p in self._players):
            return False
        self._players.append(player)
        return True
    
    def remove_player(self, name: str) -> bool:
        """
        Remove a player by name.
        
        Args:
            name: Name of the player to remove
            
        Returns:
            True if removed, False if not found
        """
        for i, player in enumerate(self._players):
            if player.name == name:
                self._players.pop(i)
                if self._current_player_index >= len(self._players):
                    self._current_player_index = 0
                return True
        return False
    
    def get_player(self, name: str) -> Optional[Any]:
        """
        Get a player by name.
        
        Args:
            name: Name of the player to find
            
        Returns:
            The player if found, None otherwise
        """
        for player in self._players:
            if player.name == name:
                return player
        return None
    
    @property
    def current_player_index(self) -> int:
        """Get the current player index."""
        return self._current_player_index
    
    @current_player_index.setter
    def current_player_index(self, value: int) -> None:
        """Set the current player index."""
        if self._players:
            self._current_player_index = value % len(self._players)
        else:
            self._current_player_index = 0
    
    @property
    def current_player(self) -> Optional[Any]:
        """Get the current player."""
        if self._players and 0 <= self._current_player_index < len(self._players):
            return self._players[self._current_player_index]
        return None
    
    def next_player(self) -> Optional[Any]:
        """
        Advance to the next player.
        
        Returns:
            The next player, or None if no players
        """
        if not self._players:
            return None
        self._current_player_index = (self._current_player_index + 1) % len(self._players)
        return self.current_player
    
    def get_alive_players(self) -> List[Any]:
        """Get all living players."""
        return [p for p in self._players if p.is_alive]
    
    def any_player_alive(self) -> bool:
        """Check if any player is still alive."""
        return any(p.is_alive for p in self._players)
    
    # Phase management
    @property
    def phase(self) -> GamePhase:
        """Get the current game phase."""
        return self._phase
    
    @phase.setter
    def phase(self, value: GamePhase) -> None:
        """Set the current game phase."""
        self._phase = value
    
    # State components
    @property
    def story(self) -> StoryState:
        """Get the story state."""
        return self._story
    
    @property
    def combat(self) -> CombatState:
        """Get the combat state."""
        return self._combat
    
    @property
    def voting(self) -> VotingState:
        """Get the voting state."""
        return self._voting
    
    # Session data
    def set_session_data(self, key: str, value: Any) -> None:
        """Store arbitrary session data."""
        self._session_data[key] = value
    
    def get_session_data(self, key: str, default: Any = None) -> Any:
        """Retrieve session data."""
        return self._session_data.get(key, default)
    
    def clear_session_data(self) -> None:
        """Clear all session data."""
        self._session_data.clear()
    
    # State serialization
    def to_dict(self) -> Dict[str, Any]:
        """
        Serialize the game state to a dictionary.
        
        Returns:
            Dictionary representation of the game state
        """
        return {
            'players': [
                {
                    'name': p.name,
                    'health': p.health,
                    'max_health': p.max_health,
                    'attack': p.attack,
                    'defense': p.defense,
                    'is_alive': p.is_alive,
                    'status_effects': list(p.status_effects)
                }
                for p in self._players
            ],
            'current_player_index': self._current_player_index,
            'phase': self._phase.name,
            'story': {
                'current_scene': self._story.current_scene,
                'scenes_visited': list(self._story.scenes_visited),
                'total_scenes': self._story.total_scenes
            },
            'session_data': copy.deepcopy(self._session_data)
        }
    
    def reset(self) -> None:
        """Reset the entire game state for a new game."""
        self._players.clear()
        self._current_player_index = 0
        self._phase = GamePhase.MENU
        self._story.reset()
        self._combat.reset()
        self._voting.reset()
        self._session_data.clear()
    
    def create_snapshot(self) -> 'GameState':
        """
        Create a snapshot of the current state.
        
        Returns:
            A deep copy of the current game state
        """
        snapshot = GameState()
        snapshot._players = copy.deepcopy(self._players)
        snapshot._current_player_index = self._current_player_index
        snapshot._phase = self._phase
        snapshot._story = copy.deepcopy(self._story)
        snapshot._combat = copy.deepcopy(self._combat)
        snapshot._voting = copy.deepcopy(self._voting)
        snapshot._session_data = copy.deepcopy(self._session_data)
        return snapshot
    
    def restore_from(self, snapshot: 'GameState') -> None:
        """
        Restore state from a snapshot.
        
        Args:
            snapshot: A previously created snapshot to restore from
        """
        self._players = copy.deepcopy(snapshot._players)
        self._current_player_index = snapshot._current_player_index
        self._phase = snapshot._phase
        self._story = copy.deepcopy(snapshot._story)
        self._combat = copy.deepcopy(snapshot._combat)
        self._voting = copy.deepcopy(snapshot._voting)
        self._session_data = copy.deepcopy(snapshot._session_data)
    
    def transaction(self) -> 'StateTransaction':
        """
        Create a transaction context for atomic state changes.
        
        Usage:
            with state.transaction():
                player.take_damage(50)
                # If an exception occurs, state is rolled back
        
        Returns:
            StateTransaction context manager
        """
        return StateTransaction(self)


class StateTransaction:
    """
    Context manager for atomic state changes with automatic rollback.
    
    If an exception occurs within the transaction block, the game state
    is automatically restored to its pre-transaction snapshot.
    
    Example:
        state = GameState()
        
        try:
            with state.transaction():
                player.health -= 100
                if player.health < 0:
                    raise PlayerDiedException()
        except PlayerDiedException:
            # State has been rolled back, player.health is restored
            pass
    """
    
    def __init__(self, state: GameState):
        """
        Initialize a state transaction.
        
        Args:
            state: The GameState to create a transaction for
        """
        self._state = state
        self._snapshot: Optional[GameState] = None
        self._committed = False
    
    def __enter__(self) -> 'StateTransaction':
        """Create a snapshot when entering the transaction."""
        self._snapshot = self._state.create_snapshot()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        """
        Handle transaction exit.
        
        If an exception occurred and commit() wasn't called,
        restore state from snapshot.
        
        Returns:
            False to propagate any exception
        """
        if exc_type is not None and not self._committed:
            # Exception occurred, rollback
            if self._snapshot is not None:
                self._state.restore_from(self._snapshot)
        return False  # Don't suppress exceptions
    
    def commit(self) -> None:
        """
        Mark the transaction as committed.
        
        After calling commit(), the transaction will not roll back
        even if an exception occurs later.
        """
        self._committed = True
    
    def rollback(self) -> None:
        """
        Manually rollback the transaction.
        
        Restores state to the snapshot immediately.
        """
        if self._snapshot is not None:
            self._state.restore_from(self._snapshot)
            self._committed = True  # Prevent double rollback


