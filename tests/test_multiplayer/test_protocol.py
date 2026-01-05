"""
Tests for multiplayer protocol module.
"""

import pytest
import json
from datetime import datetime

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
    TurnNotification,
    ReconnectRequest,
    RoomInfoMessage,
    PlayerStatus,
    ErrorCode,
    parse_message,
    create_system_message,
    create_error,
)


class TestMessageType:
    """Tests for MessageType enum."""
    
    def test_message_types_exist(self):
        """Test that all expected message types exist."""
        assert MessageType.JOIN_REQUEST.value == "join_request"
        assert MessageType.JOIN_RESPONSE.value == "join_response"
        assert MessageType.LEAVE.value == "leave"
        assert MessageType.ACTION.value == "action"
        assert MessageType.STATE_UPDATE.value == "state_update"
        assert MessageType.ERROR.value == "error"
        assert MessageType.HEARTBEAT.value == "heartbeat"
    
    def test_message_type_values_unique(self):
        """Test that all message type values are unique."""
        values = [mt.value for mt in MessageType]
        assert len(values) == len(set(values))


class TestBaseMessage:
    """Tests for base Message class."""
    
    def test_message_creation(self):
        """Test creating a basic message."""
        msg = Message(type=MessageType.HEARTBEAT)
        
        assert msg.type == MessageType.HEARTBEAT
        assert msg.message_id is not None
        assert msg.timestamp is not None
    
    def test_message_to_dict(self):
        """Test converting message to dictionary."""
        msg = Message(type=MessageType.HEARTBEAT)
        data = msg.to_dict()
        
        assert data['type'] == 'heartbeat'
        assert 'message_id' in data
        assert 'timestamp' in data
    
    def test_message_to_json(self):
        """Test converting message to JSON."""
        msg = Message(type=MessageType.HEARTBEAT)
        json_str = msg.to_json()
        
        data = json.loads(json_str)
        assert data['type'] == 'heartbeat'
    
    def test_message_from_dict(self):
        """Test creating message from dictionary."""
        data = {
            'type': 'heartbeat',
            'message_id': 'test123',
            'timestamp': '2024-01-01T00:00:00'
        }
        msg = Message.from_dict(data)
        
        assert msg.type == MessageType.HEARTBEAT
        assert msg.message_id == 'test123'


class TestJoinRequest:
    """Tests for JoinRequest message."""
    
    def test_join_request_creation(self):
        """Test creating a join request."""
        req = JoinRequest(
            room_code="ABC123",
            player_name="TestPlayer"
        )
        
        assert req.type == MessageType.JOIN_REQUEST
        assert req.room_code == "ABC123"
        assert req.player_name == "TestPlayer"
        assert req.reconnect_token is None
    
    def test_join_request_with_token(self):
        """Test join request with reconnection token."""
        req = JoinRequest(
            room_code="ABC123",
            player_name="TestPlayer",
            reconnect_token="token123"
        )
        
        assert req.reconnect_token == "token123"
    
    def test_join_request_to_dict(self):
        """Test converting join request to dict."""
        req = JoinRequest(
            room_code="ABC123",
            player_name="TestPlayer"
        )
        data = req.to_dict()
        
        assert data['type'] == 'join_request'
        assert data['room_code'] == "ABC123"
        assert data['player_name'] == "TestPlayer"
    
    def test_join_request_from_dict(self):
        """Test creating join request from dict."""
        data = {
            'type': 'join_request',
            'room_code': 'XYZ789',
            'player_name': 'Player2',
            'reconnect_token': 'token456'
        }
        req = JoinRequest.from_dict(data)
        
        assert req.room_code == 'XYZ789'
        assert req.player_name == 'Player2'
        assert req.reconnect_token == 'token456'


class TestJoinResponse:
    """Tests for JoinResponse message."""
    
    def test_join_response_success(self):
        """Test successful join response."""
        resp = JoinResponse(
            success=True,
            player_token="token123",
            player_id="player1",
            room_code="ABC123",
            players=[{"name": "Host", "is_host": True}],
            is_host=False
        )
        
        assert resp.success is True
        assert resp.player_token == "token123"
        assert resp.player_id == "player1"
        assert resp.is_host is False
    
    def test_join_response_failure(self):
        """Test failed join response."""
        resp = JoinResponse(
            success=False,
            error_code=ErrorCode.ROOM_FULL.value,
            error_message="Room is full"
        )
        
        assert resp.success is False
        assert resp.error_code == "room_full"
        assert resp.error_message == "Room is full"


class TestActionRequest:
    """Tests for ActionRequest message."""
    
    def test_action_request_choice(self):
        """Test action request for a choice."""
        req = ActionRequest(
            player_id="player1",
            action_type="choice",
            action_data={"choice_index": 2}
        )
        
        assert req.type == MessageType.ACTION
        assert req.player_id == "player1"
        assert req.action_type == "choice"
        assert req.action_data["choice_index"] == 2
    
    def test_action_request_combat(self):
        """Test action request for combat."""
        req = ActionRequest(
            player_id="player1",
            action_type="attack",
            action_data={"target": "enemy1"}
        )
        
        assert req.action_type == "attack"


class TestVoteRequest:
    """Tests for VoteRequest message."""
    
    def test_vote_request_option(self):
        """Test voting for an option."""
        req = VoteRequest(
            player_id="player1",
            vote_session_id="vote123",
            option_index=1
        )
        
        assert req.type == MessageType.VOTE_CAST
        assert req.option_index == 1
        assert req.agrees is None
    
    def test_vote_request_requires_vote(self):
        """Test voting for requires_vote (yes/no)."""
        req = VoteRequest(
            player_id="player1",
            vote_session_id="vote123",
            option_index=0,
            agrees=True
        )
        
        assert req.agrees is True


class TestStateUpdate:
    """Tests for StateUpdate message."""
    
    def test_state_update_full(self):
        """Test full state update."""
        state = {
            "players": [{"name": "Player1", "health": 100}],
            "current_scene": "start"
        }
        
        update = StateUpdate(
            update_type="full",
            state_data=state,
            version=5
        )
        
        assert update.type == MessageType.STATE_UPDATE
        assert update.update_type == "full"
        assert update.version == 5
        assert update.state_data == state
    
    def test_state_update_delta(self):
        """Test delta state update."""
        update = StateUpdate(
            update_type="delta",
            state_data={"players.0.health": 80},
            version=6,
            affected_players=["player1"]
        )
        
        assert update.update_type == "delta"
        assert "player1" in update.affected_players


class TestErrorMessage:
    """Tests for ErrorMessage class."""
    
    def test_error_message_creation(self):
        """Test creating an error message."""
        err = ErrorMessage(
            error_code=ErrorCode.INVALID_ACTION.value,
            error_message="Cannot perform that action"
        )
        
        assert err.type == MessageType.ERROR
        assert err.error_code == "invalid_action"
    
    def test_error_message_factory(self):
        """Test factory method for creating errors."""
        err = ErrorMessage.create(
            ErrorCode.NOT_YOUR_TURN,
            "Wait for your turn",
            player_id="player2"
        )
        
        assert err.error_code == "not_your_turn"
        assert err.details["player_id"] == "player2"
    
    def test_create_error_helper(self):
        """Test create_error helper function."""
        err = create_error(ErrorCode.ROOM_NOT_FOUND, "No such room", room_code="ABC123")
        
        assert err.error_code == "room_not_found"
        assert err.details["room_code"] == "ABC123"


class TestChatMessage:
    """Tests for ChatMessage class."""
    
    def test_chat_message_player(self):
        """Test player chat message."""
        msg = ChatMessage(
            player_id="player1",
            player_name="TestPlayer",
            content="Hello everyone!",
            is_system=False
        )
        
        assert msg.type == MessageType.CHAT
        assert msg.content == "Hello everyone!"
        assert msg.is_system is False
    
    def test_system_message_helper(self):
        """Test system message helper."""
        msg = create_system_message("Game starting in 5 seconds...")
        
        assert msg.is_system is True
        assert msg.player_id == "system"
        assert "Game starting" in msg.content


class TestParseMessage:
    """Tests for message parsing."""
    
    def test_parse_json_string(self):
        """Test parsing JSON string."""
        json_str = '{"type": "heartbeat", "sequence": 1}'
        msg = parse_message(json_str)
        
        assert msg is not None
        assert msg.type == MessageType.HEARTBEAT
    
    def test_parse_dict(self):
        """Test parsing dictionary."""
        data = {
            'type': 'join_request',
            'room_code': 'ABC123',
            'player_name': 'Test'
        }
        msg = parse_message(data)
        
        assert msg is not None
        assert isinstance(msg, JoinRequest)
        assert msg.room_code == 'ABC123'
    
    def test_parse_invalid_json(self):
        """Test parsing invalid JSON returns None."""
        msg = parse_message("not valid json")
        assert msg is None
    
    def test_parse_missing_type(self):
        """Test parsing dict without type returns None."""
        msg = parse_message({"data": "test"})
        assert msg is None
    
    def test_parse_unknown_type(self):
        """Test parsing unknown message type returns None."""
        msg = parse_message({"type": "unknown_type"})
        assert msg is None


class TestTurnNotification:
    """Tests for TurnNotification message."""
    
    def test_turn_notification(self):
        """Test turn notification."""
        notif = TurnNotification(
            player_id="player1",
            player_name="TestPlayer",
            turn_number=5,
            time_limit=60,
            available_actions=["attack", "defend", "heal"]
        )
        
        assert notif.type == MessageType.TURN_START
        assert notif.turn_number == 5
        assert notif.time_limit == 60
        assert "attack" in notif.available_actions


class TestReconnectRequest:
    """Tests for ReconnectRequest message."""
    
    def test_reconnect_request(self):
        """Test reconnect request."""
        req = ReconnectRequest(
            room_code="ABC123",
            player_token="token456",
            player_id="player1"
        )
        
        assert req.type == MessageType.RECONNECT_REQUEST
        assert req.room_code == "ABC123"
        assert req.player_token == "token456"


class TestRoomInfoMessage:
    """Tests for RoomInfoMessage."""
    
    def test_room_info(self):
        """Test room info message."""
        info = RoomInfoMessage(
            room_code="ABC123",
            host_name="HostPlayer",
            player_count=3,
            max_players=8,
            game_started=False,
            players=[
                {"name": "HostPlayer", "is_host": True},
                {"name": "Player2", "is_host": False},
                {"name": "Player3", "is_host": False}
            ]
        )
        
        assert info.type == MessageType.ROOM_INFO
        assert info.room_code == "ABC123"
        assert info.player_count == 3
        assert not info.game_started

