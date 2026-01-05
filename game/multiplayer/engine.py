"""
Multiplayer game engine extension.

This module provides the MultiplayerEngine class that extends the base
GameEngine with multiplayer functionality including hosting, joining,
and state synchronization.
"""

from enum import Enum, auto
from typing import Optional, Dict, Any, List, Callable
from dataclasses import dataclass
import logging

from game.core.events import EventSystem, EventType
from game.core.state import GameState, GamePhase
from game.core.config import ConfigManager
from game.entities.player import Player
from game.story.loader import StoryLoader
from game.story.scene import SceneManager
from game.story.choices import ChoiceHandler
from game.systems.combat import CombatSystem
from game.systems.voting import VotingSystem, RequiresVoteSystem
from game.systems.effects import EffectSystem
from game.persistence.save_manager import SaveManager
from game.ui.base import UIInterface

from game.multiplayer.room import Room, RoomManager, RoomSettings, RoomStatus, ConnectedPlayer
from game.multiplayer.sync import StateSynchronizer, GameStateAdapter, TurnManager
from game.multiplayer.reconnection import ReconnectionManager, SessionManager, PlayerSession
from game.multiplayer.protocol import (
    MessageType, Message, JoinRequest, JoinResponse, LeaveNotification,
    StartGameRequest, ActionRequest, VoteRequest, StateUpdate, ErrorMessage,
    TurnNotification, create_error, ErrorCode, PlayerStatus
)

logger = logging.getLogger(__name__)


class MultiplayerMode(Enum):
    """Mode of multiplayer operation."""
    LOCAL = auto()      # Single player or local multiplayer (same machine)
    HOST = auto()       # Hosting a multiplayer game
    CLIENT = auto()     # Connected to a hosted game


@dataclass
class MultiplayerContext:
    """Context for a multiplayer session."""
    mode: MultiplayerMode
    room_code: Optional[str] = None
    player_id: Optional[str] = None
    player_token: Optional[str] = None
    host_address: Optional[str] = None
    is_host: bool = False


class MultiplayerEngine:
    """
    Multiplayer-enabled game engine.
    
    Extends the base game functionality with:
    - Room hosting and management
    - Client connection handling
    - State synchronization
    - Turn management across network
    - Reconnection support
    
    Example:
        # As host
        engine = MultiplayerEngine()
        room = engine.create_room("HostPlayer")
        print(f"Room code: {room.code}")
        engine.start_hosted_game()
        
        # As client
        engine = MultiplayerEngine()
        engine.join_room("ABC123", "ClientPlayer")
    """
    
    def __init__(self, config_manager: Optional[ConfigManager] = None):
        """
        Initialize the multiplayer engine.
        
        Args:
            config_manager: Configuration manager (defaults to new instance)
        """
        # Core infrastructure
        self._config = config_manager or ConfigManager()
        self._events = EventSystem()
        self._state = GameState()
        
        # Multiplayer context
        self._context = MultiplayerContext(mode=MultiplayerMode.LOCAL)
        
        # Room management (for host mode)
        mp_config = self._config.multiplayer
        self._room_manager = RoomManager(
            persistence_path=mp_config.rooms_persistence_file if mp_config.save_room_state else None
        )
        self._current_room: Optional[Room] = None
        
        # Synchronization
        self._synchronizer = StateSynchronizer()
        self._state_adapter = GameStateAdapter(self._synchronizer)
        self._turn_manager = TurnManager(timeout_seconds=mp_config.turn_timeout)
        
        # Reconnection
        self._reconnection_manager = ReconnectionManager(
            storage_path=mp_config.tokens_persistence_file,
            token_validity=mp_config.reconnect_timeout
        )
        self._session_manager = SessionManager(
            storage_dir=mp_config.sessions_directory
        )
        
        # Game systems
        self._combat = CombatSystem(self._events, self._config)
        self._voting = VotingSystem(self._events)
        self._requires_vote = RequiresVoteSystem(self._events)
        self._effects = EffectSystem(self._events)
        
        # Story management
        self._story_loader = StoryLoader()
        self._scene_manager: Optional[SceneManager] = None
        self._choice_handler = ChoiceHandler(self._events)
        
        # Persistence
        self._save_manager = SaveManager()
        
        # Network message handlers (to be set by server/client)
        self._message_handlers: Dict[MessageType, Callable[[Message], None]] = {}
        self._on_state_changed: Optional[Callable[[Dict[str, Any]], None]] = None
        
        # Setup internal event handlers
        self._setup_event_handlers()
    
    def _setup_event_handlers(self) -> None:
        """Set up internal event handlers."""
        # Subscribe to state changes for synchronization
        self._synchronizer.subscribe(self._on_state_update)
    
    # --- Mode and Context ---
    
    @property
    def mode(self) -> MultiplayerMode:
        """Get the current multiplayer mode."""
        return self._context.mode
    
    @property
    def context(self) -> MultiplayerContext:
        """Get the multiplayer context."""
        return self._context
    
    @property
    def is_host(self) -> bool:
        """Check if this instance is hosting."""
        return self._context.mode == MultiplayerMode.HOST
    
    @property
    def is_client(self) -> bool:
        """Check if this instance is a client."""
        return self._context.mode == MultiplayerMode.CLIENT
    
    @property
    def is_local(self) -> bool:
        """Check if running in local mode."""
        return self._context.mode == MultiplayerMode.LOCAL
    
    @property
    def room(self) -> Optional[Room]:
        """Get the current room (if any)."""
        return self._current_room
    
    @property
    def state(self) -> GameState:
        """Get the game state."""
        return self._state
    
    @property
    def events(self) -> EventSystem:
        """Get the event system."""
        return self._events
    
    # --- Room Management (Host) ---
    
    def create_room(self, host_name: str, 
                    settings: Optional[RoomSettings] = None) -> Room:
        """
        Create a new game room (becomes host).
        
        Args:
            host_name: Name of the host player
            settings: Room settings (optional)
            
        Returns:
            The created Room
        """
        # Apply config defaults to settings
        if settings is None:
            settings = RoomSettings(
                max_players=self._config.multiplayer.max_players_per_room,
                min_players=self._config.multiplayer.min_players_per_room,
                turn_timeout=self._config.multiplayer.turn_timeout,
                allow_spectators=self._config.multiplayer.allow_spectators,
                allow_reconnect=True,
                reconnect_timeout=self._config.multiplayer.reconnect_timeout,
            )
        
        room = self._room_manager.create_room(host_name, settings)
        self._current_room = room
        
        # Update context
        host = room.host
        self._context = MultiplayerContext(
            mode=MultiplayerMode.HOST,
            room_code=room.code,
            player_id=host.player_id if host else None,
            player_token=host.token if host else None,
            is_host=True,
        )
        
        # Save session for reconnection
        if host:
            self._save_session(host, room.code, is_host=True)
        
        logger.info(f"Created room {room.code} as host")
        return room
    
    def close_room(self) -> bool:
        """
        Close the current room (host only).
        
        Returns:
            True if room was closed
        """
        if not self.is_host or not self._current_room:
            return False
        
        self._current_room.close()
        self._room_manager.delete_room(self._current_room.code)
        self._current_room = None
        self._context = MultiplayerContext(mode=MultiplayerMode.LOCAL)
        
        return True
    
    def get_room_info(self) -> Optional[Dict[str, Any]]:
        """Get information about the current room."""
        if not self._current_room:
            return None
        return self._current_room.to_dict(include_state=False)
    
    # --- Joining (Client) ---
    
    def join_room(self, room_code: str, player_name: str,
                  password: Optional[str] = None) -> tuple[bool, str]:
        """
        Join an existing room (becomes client).
        
        Note: In actual multiplayer, this would send a JoinRequest
        over the network. This method prepares the local state.
        
        Args:
            room_code: Code of the room to join
            player_name: Name to use in the game
            password: Password if required
            
        Returns:
            Tuple of (success, error_message)
        """
        # In local/test mode, join directly
        if self._room_manager.get_room(room_code):
            room = self._room_manager.get_room(room_code)
            success, player, error = room.join(player_name, password)
            
            if success and player:
                self._current_room = room
                self._context = MultiplayerContext(
                    mode=MultiplayerMode.CLIENT,
                    room_code=room_code,
                    player_id=player.player_id,
                    player_token=player.token,
                    is_host=False,
                )
                
                # Save session
                self._save_session(player, room_code, is_host=False)
                
                logger.info(f"Joined room {room_code} as {player_name}")
                return True, ""
            
            return False, error
        
        # For network mode, would prepare join request
        self._context = MultiplayerContext(
            mode=MultiplayerMode.CLIENT,
            room_code=room_code,
        )
        
        return True, ""
    
    def leave_room(self) -> bool:
        """
        Leave the current room.
        
        Returns:
            True if left successfully
        """
        if not self._current_room or not self._context.player_id:
            return False
        
        self._current_room.leave(self._context.player_id)
        
        # Clear session
        self._session_manager.delete_session(self._context.room_code)
        
        self._current_room = None
        self._context = MultiplayerContext(mode=MultiplayerMode.LOCAL)
        
        return True
    
    def reconnect(self, room_code: str, token: str) -> tuple[bool, str]:
        """
        Attempt to reconnect to a room.
        
        Args:
            room_code: Code of the room
            token: Player's reconnection token
            
        Returns:
            Tuple of (success, error_message)
        """
        # Validate token
        token_obj = self._reconnection_manager.validate_token(token)
        if not token_obj:
            return False, "Invalid or expired token"
        
        if token_obj.room_code != room_code:
            return False, "Token does not match room"
        
        # Get room
        room = self._room_manager.get_room(room_code)
        if not room:
            return False, "Room not found"
        
        # Attempt reconnection
        success, error = room.reconnect(token_obj.player_id, token)
        
        if success:
            self._reconnection_manager.use_token(token)
            self._current_room = room
            
            player = room.get_player(token_obj.player_id)
            self._context = MultiplayerContext(
                mode=MultiplayerMode.HOST if player and player.is_host else MultiplayerMode.CLIENT,
                room_code=room_code,
                player_id=token_obj.player_id,
                player_token=token,
                is_host=player.is_host if player else False,
            )
            
            logger.info(f"Reconnected to room {room_code}")
        
        return success, error
    
    def get_saved_sessions(self) -> List[PlayerSession]:
        """Get all saved sessions for potential reconnection."""
        return self._session_manager.get_all_sessions()
    
    # --- Game Flow ---
    
    def start_game(self, story_file: Optional[str] = None) -> bool:
        """
        Start the game (host only in multiplayer mode).
        
        Args:
            story_file: Path to story JSON (optional, uses config default)
            
        Returns:
            True if game started successfully
        """
        if self.is_client:
            logger.warning("Clients cannot start the game")
            return False
        
        if self._current_room and not self._current_room.can_start:
            logger.warning("Room conditions not met to start game")
            return False
        
        # Load story
        story_path = story_file or self._config.get_config().story_file
        success, story_data = self._story_loader.load(story_path)
        
        if not success:
            logger.error(f"Failed to load story: {story_path}")
            return False
        
        # Initialize scene manager
        self._scene_manager = SceneManager(story_data, self._events)
        
        # Initialize players
        if self._current_room:
            self._initialize_multiplayer_players()
        
        # Set up turn manager
        player_ids = [p.player_id for p in self._current_room.active_players] if self._current_room else []
        self._turn_manager.set_players(player_ids)
        
        # Initialize state synchronizer
        initial_state = self._state.to_dict()
        if self._scene_manager:
            initial_state['story'] = {
                'current_scene': self._scene_manager.current_scene_id,
                'scenes_visited': list(self._scene_manager.scenes_visited)
            }
        self._synchronizer.initialize(initial_state)
        
        # Update room status
        if self._current_room:
            self._current_room.start_game(initial_state)
        
        self._state.phase = GamePhase.STORY
        
        logger.info("Game started")
        return True
    
    def _initialize_multiplayer_players(self) -> None:
        """Initialize player entities from room players."""
        if not self._current_room:
            return
        
        for connected_player in self._current_room.players:
            player = Player(connected_player.name)
            self._state.add_player(player)
    
    # --- Actions and Turns ---
    
    def process_action(self, player_id: str, action_type: str,
                       action_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process a player action.
        
        Args:
            player_id: ID of the acting player
            action_type: Type of action (choice, attack, etc.)
            action_data: Action-specific data
            
        Returns:
            Result of the action
        """
        # Validate it's the player's turn
        if not self._turn_manager.is_player_turn(player_id):
            return {
                'success': False,
                'error': 'not_your_turn',
                'message': "It's not your turn"
            }
        
        result = {'success': True}
        
        if action_type == 'choice':
            result = self._process_choice_action(player_id, action_data)
        elif action_type in ('attack', 'defend', 'heal', 'special'):
            result = self._process_combat_action(player_id, action_type, action_data)
        elif action_type == 'vote':
            result = self._process_vote_action(player_id, action_data)
        else:
            result = {'success': False, 'error': 'invalid_action'}
        
        # Update state if action succeeded
        if result.get('success'):
            self._update_synced_state()
            
            # Advance turn if appropriate
            if result.get('advance_turn', True):
                self._turn_manager.end_turn()
        
        return result
    
    def _process_choice_action(self, player_id: str, 
                               action_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process a story choice action."""
        choice_index = action_data.get('choice_index', 0)
        
        if not self._scene_manager:
            return {'success': False, 'error': 'no_scene_manager'}
        
        # Get current scene choices
        scene = self._scene_manager.get_current_scene()
        if not scene:
            return {'success': False, 'error': 'no_current_scene'}
        
        scene_data = self._scene_manager.get_scene_raw_data(scene.scene_id)
        choices = self._choice_handler.get_choices(scene_data)
        
        if not self._choice_handler.validate_choice(choice_index, choices):
            return {'success': False, 'error': 'invalid_choice'}
        
        # Get the player entity
        player = self._get_player_by_id(player_id)
        if not player:
            return {'success': False, 'error': 'player_not_found'}
        
        selected_choice = choices[choice_index]
        choice_result = self._choice_handler.process_choice(selected_choice, player)
        
        # Handle transitions
        if choice_result['type'] == 'simple':
            self._scene_manager.transition_to(choice_result['next_scene'])
        
        return {
            'success': True,
            'choice_result': choice_result,
            'next_scene': choice_result.get('next_scene')
        }
    
    def _process_combat_action(self, player_id: str, action_type: str,
                               action_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process a combat action."""
        # Combat actions don't advance the main turn
        return {
            'success': True,
            'action_type': action_type,
            'advance_turn': False  # Combat has its own turn system
        }
    
    def _process_vote_action(self, player_id: str,
                             action_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process a vote action."""
        option_index = action_data.get('option_index', 0)
        agrees = action_data.get('agrees')  # For requires_vote
        
        # Get player name
        player = self._get_player_by_id(player_id)
        player_name = player.name if player else player_id
        
        if agrees is not None:
            # requires_vote type
            success = self._requires_vote.cast_vote(player_name, agrees)
        else:
            # Regular voting
            success = self._voting.cast_vote(player_name, option_index)
        
        return {
            'success': success,
            'advance_turn': False  # Voting continues until all players vote
        }
    
    def _get_player_by_id(self, player_id: str) -> Optional[Player]:
        """Get a Player entity by the connected player's ID."""
        if not self._current_room:
            # Local mode - return by index
            if self._state.players:
                return self._state.players[0]
            return None
        
        connected = self._current_room.get_player(player_id)
        if connected and connected.player_index < len(self._state.players):
            return self._state.players[connected.player_index]
        return None
    
    # --- State Synchronization ---
    
    def _update_synced_state(self) -> None:
        """Update the synchronized state."""
        state_dict = self._state.to_dict()
        
        if self._scene_manager:
            state_dict['story'] = {
                'current_scene': self._scene_manager.current_scene_id,
                'scenes_visited': list(self._scene_manager.scenes_visited)
            }
        
        state_dict['turn'] = self._turn_manager.to_dict()
        
        self._synchronizer.set_state(state_dict)
    
    def _on_state_update(self, state: Dict[str, Any], version: int) -> None:
        """Called when state is updated."""
        if self._on_state_changed:
            self._on_state_changed({
                'version': version,
                'state': state
            })
    
    def get_full_state_for_sync(self) -> Dict[str, Any]:
        """Get the full state for synchronization to clients."""
        return self._synchronizer.get_full_state()
    
    def get_delta_for_sync(self, from_version: int) -> Optional[Dict[str, Any]]:
        """Get state delta for synchronization."""
        delta = self._synchronizer.get_delta(from_version)
        if delta:
            return delta.to_dict()
        return None
    
    def apply_state_from_server(self, state_data: Dict[str, Any]) -> bool:
        """
        Apply state received from server (client mode).
        
        Args:
            state_data: State data from server
            
        Returns:
            True if applied successfully
        """
        if not self.is_client:
            return False
        
        # Apply to synchronizer
        if 'state' in state_data:
            self._synchronizer.set_state(state_data['state'])
        
        # Restore game state
        self._restore_from_sync_state(state_data.get('state', {}))
        
        return True
    
    def _restore_from_sync_state(self, state: Dict[str, Any]) -> None:
        """Restore game state from synchronized state."""
        # Restore players
        self._state.reset()
        for player_data in state.get('players', []):
            player = Player.from_dict(player_data)
            self._state.add_player(player)
        
        # Restore story state
        story = state.get('story', {})
        if story and self._scene_manager:
            current_scene = story.get('current_scene', 'start')
            self._scene_manager.transition_to(current_scene)
            
            for scene_id in story.get('scenes_visited', []):
                self._scene_manager._scenes_visited.add(scene_id)
        
        # Restore turn manager
        turn_data = state.get('turn', {})
        if turn_data:
            self._turn_manager = TurnManager.from_dict(turn_data)
    
    # --- Message Handling ---
    
    def register_message_handler(self, msg_type: MessageType,
                                  handler: Callable[[Message], None]) -> None:
        """Register a handler for a message type."""
        self._message_handlers[msg_type] = handler
    
    def on_state_changed(self, callback: Callable[[Dict[str, Any]], None]) -> None:
        """Set callback for state changes (for network broadcast)."""
        self._on_state_changed = callback
    
    def handle_join_request(self, request: JoinRequest) -> JoinResponse:
        """
        Handle a join request (host only).
        
        Args:
            request: The join request
            
        Returns:
            JoinResponse
        """
        if not self.is_host or not self._current_room:
            return JoinResponse(
                success=False,
                error_code=ErrorCode.NOT_HOST.value,
                error_message="Not hosting a game"
            )
        
        # Check for reconnection
        if request.reconnect_token:
            token_obj = self._reconnection_manager.validate_token(request.reconnect_token)
            if token_obj:
                success, error = self._current_room.reconnect(
                    token_obj.player_id, 
                    request.reconnect_token
                )
                if success:
                    player = self._current_room.get_player(token_obj.player_id)
                    return JoinResponse(
                        success=True,
                        player_token=player.token if player else "",
                        player_id=token_obj.player_id,
                        room_code=self._current_room.code,
                        players=[p.to_dict() for p in self._current_room.players],
                        is_host=player.is_host if player else False,
                        game_state=self._synchronizer.get_full_state() if self._current_room.status == RoomStatus.IN_PROGRESS else None
                    )
        
        # New player join
        success, player, error = self._current_room.join(
            request.player_name,
            password=None  # Would come from request in full implementation
        )
        
        if success and player:
            return JoinResponse(
                success=True,
                player_token=player.token,
                player_id=player.player_id,
                room_code=self._current_room.code,
                players=[p.to_dict() for p in self._current_room.players],
                is_host=False,
                game_state=self._synchronizer.get_full_state() if self._current_room.status == RoomStatus.IN_PROGRESS else None
            )
        
        return JoinResponse(
            success=False,
            error_code=ErrorCode.ROOM_FULL.value if "full" in error.lower() else ErrorCode.INVALID_CODE.value,
            error_message=error
        )
    
    def handle_action_request(self, request: ActionRequest) -> Dict[str, Any]:
        """
        Handle an action request (host only).
        
        Args:
            request: The action request
            
        Returns:
            Action result
        """
        if not self.is_host:
            return {'success': False, 'error': 'not_host'}
        
        return self.process_action(
            request.player_id,
            request.action_type,
            request.action_data
        )
    
    # --- Helper Methods ---
    
    def _save_session(self, player: ConnectedPlayer, room_code: str,
                      is_host: bool) -> None:
        """Save a player session for reconnection."""
        session = PlayerSession(
            player_id=player.player_id,
            player_name=player.name,
            room_code=room_code,
            token=player.token,
            host=f"localhost:{self._config.multiplayer.default_port}",
            is_host=is_host,
        )
        self._session_manager.save_session(session)
    
    def get_current_turn_info(self) -> Dict[str, Any]:
        """Get information about the current turn."""
        return {
            'current_player_id': self._turn_manager.current_player_id,
            'turn_number': self._turn_manager.turn_number,
            'remaining_time': self._turn_manager.get_remaining_time(),
            'player_order': self._turn_manager.player_order,
        }
    
    def get_connected_players(self) -> List[Dict[str, Any]]:
        """Get list of connected players."""
        if not self._current_room:
            return []
        return [p.to_dict() for p in self._current_room.all_connected]
    
    def set_player_ready(self, player_id: str, ready: bool = True) -> bool:
        """Set a player's ready status in the lobby."""
        if not self._current_room:
            return False
        return self._current_room.set_ready(player_id, ready)
    
    def cleanup(self) -> None:
        """Clean up resources."""
        self._reconnection_manager.cleanup_expired()
        self._room_manager.cleanup_expired_rooms()

