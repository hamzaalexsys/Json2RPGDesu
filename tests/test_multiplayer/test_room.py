"""
Tests for multiplayer room management.
"""

import pytest
import json
import tempfile
import os
from datetime import datetime, timedelta

from game.multiplayer.room import (
    Room,
    RoomManager,
    RoomSettings,
    RoomStatus,
    ConnectedPlayer,
)


class TestRoomSettings:
    """Tests for RoomSettings."""
    
    def test_default_settings(self):
        """Test default room settings."""
        settings = RoomSettings()
        
        assert settings.max_players == 8
        assert settings.min_players == 1
        assert settings.turn_timeout is None
        assert settings.allow_spectators is False
        assert settings.allow_reconnect is True
        assert settings.reconnect_timeout == 300
    
    def test_custom_settings(self):
        """Test custom room settings."""
        settings = RoomSettings(
            max_players=4,
            turn_timeout=60,
            allow_spectators=True,
            password="secret"
        )
        
        assert settings.max_players == 4
        assert settings.turn_timeout == 60
        assert settings.allow_spectators is True
        assert settings.password == "secret"
    
    def test_settings_to_dict(self):
        """Test converting settings to dictionary."""
        settings = RoomSettings(max_players=4, password="test")
        data = settings.to_dict()
        
        assert data['max_players'] == 4
        assert data['has_password'] is True
        # Password should not be in dict for security
        assert 'password' not in data
    
    def test_settings_from_dict(self):
        """Test creating settings from dictionary."""
        data = {
            'max_players': 6,
            'turn_timeout': 120,
            'allow_spectators': True
        }
        settings = RoomSettings.from_dict(data)
        
        assert settings.max_players == 6
        assert settings.turn_timeout == 120
        assert settings.allow_spectators is True


class TestConnectedPlayer:
    """Tests for ConnectedPlayer."""
    
    def test_player_creation(self):
        """Test creating a connected player."""
        player = ConnectedPlayer(
            player_id="test123",
            name="TestPlayer",
            token="token456",
            is_host=True
        )
        
        assert player.player_id == "test123"
        assert player.name == "TestPlayer"
        assert player.is_host is True
        assert player.is_connected is True
        assert player.is_ready is False
    
    def test_player_to_dict_without_token(self):
        """Test converting player to dict without token."""
        player = ConnectedPlayer(
            player_id="test123",
            name="TestPlayer",
            token="secret_token"
        )
        data = player.to_dict(include_token=False)
        
        assert data['player_id'] == "test123"
        assert data['name'] == "TestPlayer"
        assert 'token' not in data
    
    def test_player_to_dict_with_token(self):
        """Test converting player to dict with token."""
        player = ConnectedPlayer(
            player_id="test123",
            name="TestPlayer",
            token="secret_token"
        )
        data = player.to_dict(include_token=True)
        
        assert data['token'] == "secret_token"
    
    def test_player_disconnect(self):
        """Test marking player as disconnected."""
        player = ConnectedPlayer(
            player_id="test123",
            name="TestPlayer",
            token="token456"
        )
        
        assert player.is_connected is True
        assert player.disconnect_time is None
        
        player.mark_disconnected()
        
        assert player.is_connected is False
        assert player.disconnect_time is not None
    
    def test_player_reconnect(self):
        """Test marking player as reconnected."""
        player = ConnectedPlayer(
            player_id="test123",
            name="TestPlayer",
            token="token456"
        )
        player.mark_disconnected()
        player.mark_reconnected()
        
        assert player.is_connected is True
        assert player.disconnect_time is None


class TestRoom:
    """Tests for Room class."""
    
    def test_room_creation(self):
        """Test creating a room."""
        room = Room(code="ABC123", host_name="HostPlayer")
        
        assert room.code == "ABC123"
        assert room.status == RoomStatus.WAITING
        assert room.host is not None
        assert room.host.name == "HostPlayer"
        assert room.host.is_host is True
    
    def test_room_with_settings(self):
        """Test room with custom settings."""
        settings = RoomSettings(max_players=4)
        room = Room(code="XYZ789", host_name="Host", settings=settings)
        
        assert room.settings.max_players == 4
    
    def test_room_player_count(self):
        """Test player count."""
        room = Room(code="ABC123", host_name="Host")
        
        # Host is already in the room
        assert room.player_count == 1
    
    def test_room_join_success(self):
        """Test successful player join."""
        room = Room(code="ABC123", host_name="Host")
        success, player, error = room.join("Player2")
        
        assert success is True
        assert player is not None
        assert player.name == "Player2"
        assert room.player_count == 2
    
    def test_room_join_duplicate_name(self):
        """Test joining with duplicate name fails."""
        room = Room(code="ABC123", host_name="Host")
        success, player, error = room.join("Host")
        
        assert success is False
        assert "taken" in error.lower()
    
    def test_room_join_full(self):
        """Test joining full room fails."""
        settings = RoomSettings(max_players=2)
        room = Room(code="ABC123", host_name="Host", settings=settings)
        room.join("Player2")
        
        success, player, error = room.join("Player3")
        
        assert success is False
        assert "full" in error.lower()
    
    def test_room_join_with_password(self):
        """Test joining password-protected room."""
        settings = RoomSettings(password="secret")
        room = Room(code="ABC123", host_name="Host", settings=settings)
        
        # Wrong password
        success, _, error = room.join("Player2", password="wrong")
        assert success is False
        assert "password" in error.lower()
        
        # Correct password
        success, player, _ = room.join("Player2", password="secret")
        assert success is True
    
    def test_room_leave(self):
        """Test player leaving."""
        room = Room(code="ABC123", host_name="Host")
        room.join("Player2")
        
        player2 = room.get_player_by_name("Player2")
        result = room.leave(player2.player_id)
        
        assert result is True
        assert room.player_count == 1
    
    def test_room_host_leave_in_lobby_closes(self):
        """Test host leaving in lobby closes room."""
        room = Room(code="ABC123", host_name="Host")
        host = room.host
        
        room.leave(host.player_id)
        
        assert room.status == RoomStatus.CLOSED
    
    def test_room_disconnect_and_reconnect(self):
        """Test player disconnect and reconnect."""
        room = Room(code="ABC123", host_name="Host")
        success, player, _ = room.join("Player2")
        
        # Disconnect
        room.disconnect(player.player_id)
        assert player.is_connected is False
        
        # Reconnect
        success, error = room.reconnect(player.player_id, player.token)
        assert success is True
        assert player.is_connected is True
    
    def test_room_reconnect_wrong_token(self):
        """Test reconnect with wrong token fails."""
        room = Room(code="ABC123", host_name="Host")
        success, player, _ = room.join("Player2")
        room.disconnect(player.player_id)
        
        success, error = room.reconnect(player.player_id, "wrong_token")
        
        assert success is False
        assert "token" in error.lower()
    
    def test_room_set_ready(self):
        """Test setting player ready status."""
        room = Room(code="ABC123", host_name="Host")
        
        host = room.host
        assert host.is_ready is False
        
        room.set_ready(host.player_id, True)
        assert host.is_ready is True
    
    def test_room_can_start(self):
        """Test checking if room can start."""
        room = Room(code="ABC123", host_name="Host")
        
        # Not ready yet
        assert room.can_start is False
        
        # Set host ready
        room.set_ready(room.host.player_id, True)
        assert room.can_start is True
    
    def test_room_can_start_min_players(self):
        """Test min players requirement for starting."""
        settings = RoomSettings(min_players=2)
        room = Room(code="ABC123", host_name="Host", settings=settings)
        room.set_ready(room.host.player_id, True)
        
        # Only 1 player, need 2
        assert room.can_start is False
        
        # Add second player
        success, player2, _ = room.join("Player2")
        room.set_ready(player2.player_id, True)
        
        assert room.can_start is True
    
    def test_room_start_game(self):
        """Test starting the game."""
        room = Room(code="ABC123", host_name="Host")
        room.set_ready(room.host.player_id, True)
        
        initial_state = {"scene": "start"}
        result = room.start_game(initial_state)
        
        assert result is True
        assert room.status == RoomStatus.IN_PROGRESS
        assert room.game_state == initial_state
        assert room.started_at is not None
    
    def test_room_pause_resume(self):
        """Test pausing and resuming game."""
        room = Room(code="ABC123", host_name="Host")
        room.set_ready(room.host.player_id, True)
        room.start_game({})
        
        # Pause
        assert room.pause() is True
        assert room.status == RoomStatus.PAUSED
        
        # Resume
        assert room.resume() is True
        assert room.status == RoomStatus.IN_PROGRESS
    
    def test_room_end_game(self):
        """Test ending the game."""
        room = Room(code="ABC123", host_name="Host")
        room.set_ready(room.host.player_id, True)
        room.start_game({})
        
        room.end_game("completed")
        
        assert room.status == RoomStatus.FINISHED
        assert room.ended_at is not None
    
    def test_room_advance_turn(self):
        """Test advancing turns."""
        room = Room(code="ABC123", host_name="Host")
        room.join("Player2")
        room.set_ready(room.host.player_id, True)
        room.set_ready(room.get_player_by_name("Player2").player_id, True)
        room.start_game({})
        
        # First player's turn
        first = room.current_turn_player
        assert first is not None
        
        # Advance to next
        next_player = room.advance_turn()
        assert next_player is not None
        assert next_player.player_id != first.player_id
    
    def test_room_to_dict(self):
        """Test converting room to dictionary."""
        room = Room(code="ABC123", host_name="Host")
        room.join("Player2")
        
        data = room.to_dict(include_state=False)
        
        assert data['code'] == "ABC123"
        assert data['status'] == "waiting"
        assert data['player_count'] == 2
        assert len(data['players']) == 2
    
    def test_room_from_dict(self):
        """Test creating room from dictionary."""
        original = Room(code="XYZ789", host_name="Host")
        original.join("Player2")
        
        data = original.to_dict()
        restored = Room.from_dict(data)
        
        assert restored.code == "XYZ789"
        assert restored.player_count == 2


class TestRoomManager:
    """Tests for RoomManager."""
    
    def test_create_room(self):
        """Test creating a room."""
        manager = RoomManager()
        room = manager.create_room("Host")
        
        assert room is not None
        assert len(room.code) == 6
        assert room.host.name == "Host"
    
    def test_generate_unique_codes(self):
        """Test that generated codes are unique."""
        manager = RoomManager()
        codes = set()
        
        for _ in range(100):
            code = manager.generate_code()
            assert code not in codes
            codes.add(code)
    
    def test_get_room(self):
        """Test getting a room by code."""
        manager = RoomManager()
        room = manager.create_room("Host")
        
        found = manager.get_room(room.code)
        assert found is room
        
        # Case insensitive
        found_lower = manager.get_room(room.code.lower())
        assert found_lower is room
    
    def test_get_room_not_found(self):
        """Test getting non-existent room."""
        manager = RoomManager()
        found = manager.get_room("NOTEXIST")
        assert found is None
    
    def test_delete_room(self):
        """Test deleting a room."""
        manager = RoomManager()
        room = manager.create_room("Host")
        code = room.code
        
        result = manager.delete_room(code)
        
        assert result is True
        assert manager.get_room(code) is None
    
    def test_list_rooms(self):
        """Test listing rooms."""
        manager = RoomManager()
        manager.create_room("Host1")
        manager.create_room("Host2")
        
        rooms = manager.rooms
        assert len(rooms) == 2
    
    def test_public_rooms(self):
        """Test listing public rooms."""
        manager = RoomManager()
        manager.create_room("Host1")
        manager.create_room("Host2", RoomSettings(private=True))
        
        public = manager.public_rooms
        assert len(public) == 1
    
    def test_room_stats(self):
        """Test room statistics."""
        manager = RoomManager()
        manager.create_room("Host1")
        room2 = manager.create_room("Host2")
        room2.join("Player2")
        
        stats = manager.get_stats()
        
        assert stats['total_rooms'] == 2
        assert stats['total_players'] == 3  # Host1 + Host2 + Player2
        assert stats['by_status']['waiting'] == 2
    
    def test_cleanup_closed_rooms(self):
        """Test cleanup removes closed rooms."""
        manager = RoomManager()
        room = manager.create_room("Host")
        room.close()
        
        removed = manager.cleanup_expired_rooms()
        
        assert removed == 1
        assert len(manager.rooms) == 0
    
    def test_persistence(self):
        """Test room persistence."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            temp_path = f.name
        
        try:
            # Create manager with persistence
            manager1 = RoomManager(persistence_path=temp_path)
            room = manager1.create_room("Host")
            room.set_ready(room.host.player_id, True)
            room.start_game({"test": "state"})
            code = room.code
            
            # Force persist
            manager1._persist_rooms()
            
            # Create new manager loading from file
            manager2 = RoomManager(persistence_path=temp_path)
            
            loaded = manager2.get_room(code)
            assert loaded is not None
            assert loaded.code == code
            assert loaded.status == RoomStatus.IN_PROGRESS
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)
    
    def test_room_event_callback(self):
        """Test room event callbacks."""
        manager = RoomManager()
        events = []
        
        def on_event(code, event):
            events.append((code, event))
        
        manager.on_room_event(on_event)
        
        room = manager.create_room("Host")
        manager.delete_room(room.code)
        
        assert len(events) == 2
        assert events[0][1] == "created"
        assert events[1][1] == "deleted"

