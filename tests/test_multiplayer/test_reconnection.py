"""
Tests for reconnection handling module.
"""

import pytest
import tempfile
import os
import time
from datetime import datetime, timedelta

from game.multiplayer.reconnection import (
    ReconnectionToken,
    ReconnectionManager,
    PlayerSession,
    SessionManager,
)


class TestReconnectionToken:
    """Tests for ReconnectionToken class."""
    
    def test_token_creation(self):
        """Test creating a reconnection token."""
        token = ReconnectionToken.create(
            player_id="player1",
            player_name="TestPlayer",
            room_code="ABC123",
            validity_seconds=300
        )
        
        assert token.player_id == "player1"
        assert token.player_name == "TestPlayer"
        assert token.room_code == "ABC123"
        assert token.token is not None
        assert len(token.token) > 0
        assert token.used is False
    
    def test_token_is_valid(self):
        """Test token validity check."""
        token = ReconnectionToken.create(
            player_id="player1",
            player_name="Test",
            room_code="ABC123",
            validity_seconds=300
        )
        
        assert token.is_valid() is True
        
        # Mark as used
        token.used = True
        assert token.is_valid() is False
    
    def test_token_expired(self):
        """Test expired token is invalid."""
        # Create token that's already expired
        token = ReconnectionToken(
            token="test",
            player_id="p1",
            player_name="Test",
            room_code="ABC",
            created_at=(datetime.now() - timedelta(hours=1)).isoformat(),
            expires_at=(datetime.now() - timedelta(minutes=1)).isoformat()
        )
        
        assert token.is_valid() is False
    
    def test_token_to_dict(self):
        """Test converting token to dictionary."""
        token = ReconnectionToken.create(
            player_id="player1",
            player_name="Test",
            room_code="ABC123"
        )
        data = token.to_dict()
        
        assert data['player_id'] == "player1"
        assert data['room_code'] == "ABC123"
        assert 'token' in data
        assert 'expires_at' in data
    
    def test_token_from_dict(self):
        """Test creating token from dictionary."""
        original = ReconnectionToken.create(
            player_id="player1",
            player_name="Test",
            room_code="ABC123"
        )
        data = original.to_dict()
        
        restored = ReconnectionToken.from_dict(data)
        
        assert restored.player_id == original.player_id
        assert restored.token == original.token


class TestReconnectionManager:
    """Tests for ReconnectionManager class."""
    
    def test_create_token(self):
        """Test creating a token."""
        manager = ReconnectionManager()
        token = manager.create_token(
            player_id="player1",
            player_name="TestPlayer",
            room_code="ABC123"
        )
        
        assert token is not None
        assert token.player_id == "player1"
        assert token.is_valid()
    
    def test_validate_token(self):
        """Test validating a token."""
        manager = ReconnectionManager()
        created = manager.create_token("p1", "Test", "ABC")
        
        validated = manager.validate_token(created.token)
        
        assert validated is not None
        assert validated.player_id == "p1"
    
    def test_validate_invalid_token(self):
        """Test validating invalid token returns None."""
        manager = ReconnectionManager()
        
        result = manager.validate_token("nonexistent_token")
        
        assert result is None
    
    def test_use_token(self):
        """Test marking token as used."""
        manager = ReconnectionManager()
        token = manager.create_token("p1", "Test", "ABC")
        
        result = manager.use_token(token.token)
        
        assert result is True
        
        # Token should no longer be valid
        validated = manager.validate_token(token.token)
        assert validated is None
    
    def test_invalidate_token(self):
        """Test invalidating a token."""
        manager = ReconnectionManager()
        token = manager.create_token("p1", "Test", "ABC")
        
        result = manager.invalidate_token(token.token)
        
        assert result is True
        assert manager.validate_token(token.token) is None
    
    def test_invalidate_player_tokens(self):
        """Test invalidating all tokens for a player."""
        manager = ReconnectionManager()
        manager.create_token("p1", "Test1", "ABC")
        manager.create_token("p1", "Test1", "DEF")  # Different room
        manager.create_token("p2", "Test2", "ABC")
        
        manager.invalidate_player_tokens("p1")
        
        # p1's token should be invalid
        p1_token = manager.get_player_token("p1")
        assert p1_token is None
    
    def test_get_player_token(self):
        """Test getting current token for a player."""
        manager = ReconnectionManager()
        token = manager.create_token("p1", "Test", "ABC")
        
        retrieved = manager.get_player_token("p1")
        
        assert retrieved is not None
        assert retrieved.token == token.token
    
    def test_new_token_invalidates_old(self):
        """Test creating new token invalidates old one."""
        manager = ReconnectionManager()
        old_token = manager.create_token("p1", "Test", "ABC")
        new_token = manager.create_token("p1", "Test", "ABC")
        
        # Old token should be invalid
        assert manager.validate_token(old_token.token) is None
        
        # New token should be valid
        assert manager.validate_token(new_token.token) is not None
    
    def test_cleanup_expired(self):
        """Test cleaning up expired tokens."""
        manager = ReconnectionManager(token_validity=1)  # 1 second validity
        manager.create_token("p1", "Test", "ABC")
        
        # Wait for token to expire
        time.sleep(1.5)
        
        removed = manager.cleanup_expired()
        
        assert removed >= 1
    
    def test_get_room_tokens(self):
        """Test getting tokens for a room."""
        manager = ReconnectionManager()
        manager.create_token("p1", "Player1", "ABC123")
        manager.create_token("p2", "Player2", "ABC123")
        manager.create_token("p3", "Player3", "XYZ789")
        
        abc_tokens = manager.get_room_tokens("ABC123")
        
        assert len(abc_tokens) == 2
        player_ids = [t.player_id for t in abc_tokens]
        assert "p1" in player_ids
        assert "p2" in player_ids
    
    def test_persistence(self):
        """Test token persistence."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            temp_path = f.name
        
        try:
            # Create manager and token
            manager1 = ReconnectionManager(storage_path=temp_path)
            token = manager1.create_token("p1", "Test", "ABC")
            token_str = token.token
            
            # Create new manager loading from file
            manager2 = ReconnectionManager(storage_path=temp_path)
            
            validated = manager2.validate_token(token_str)
            assert validated is not None
            assert validated.player_id == "p1"
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)


class TestPlayerSession:
    """Tests for PlayerSession class."""
    
    def test_session_creation(self):
        """Test creating a player session."""
        session = PlayerSession(
            player_id="p1",
            player_name="TestPlayer",
            room_code="ABC123",
            token="token123",
            host="localhost:8765",
            is_host=False
        )
        
        assert session.player_id == "p1"
        assert session.player_name == "TestPlayer"
        assert session.room_code == "ABC123"
        assert session.is_host is False
    
    def test_session_to_dict(self):
        """Test converting session to dictionary."""
        session = PlayerSession(
            player_id="p1",
            player_name="Test",
            room_code="ABC",
            token="token",
            host="localhost:8765",
            is_host=True
        )
        data = session.to_dict()
        
        assert data['player_id'] == "p1"
        assert data['is_host'] is True
        assert 'created_at' in data
    
    def test_session_from_dict(self):
        """Test creating session from dictionary."""
        data = {
            'player_id': 'p1',
            'player_name': 'Test',
            'room_code': 'ABC',
            'token': 'token123',
            'host': 'localhost:8765',
            'is_host': False,
            'created_at': '2024-01-01T00:00:00',
            'last_connected': '2024-01-01T00:00:00'
        }
        
        session = PlayerSession.from_dict(data)
        
        assert session.player_id == 'p1'
        assert session.room_code == 'ABC'


class TestSessionManager:
    """Tests for SessionManager class."""
    
    def test_save_session(self):
        """Test saving a session."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = SessionManager(storage_dir=temp_dir)
            
            session = PlayerSession(
                player_id="p1",
                player_name="Test",
                room_code="ABC123",
                token="token",
                host="localhost:8765",
                is_host=True
            )
            
            manager.save_session(session)
            
            # Should be retrievable
            retrieved = manager.get_session("ABC123")
            assert retrieved is not None
            assert retrieved.player_id == "p1"
    
    def test_get_session_not_found(self):
        """Test getting non-existent session."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = SessionManager(storage_dir=temp_dir)
            
            result = manager.get_session("NOTEXIST")
            
            assert result is None
    
    def test_get_all_sessions(self):
        """Test getting all sessions."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = SessionManager(storage_dir=temp_dir)
            
            session1 = PlayerSession("p1", "Test1", "ABC", "t1", "h:1", False)
            session2 = PlayerSession("p2", "Test2", "DEF", "t2", "h:2", True)
            
            manager.save_session(session1)
            manager.save_session(session2)
            
            all_sessions = manager.get_all_sessions()
            
            assert len(all_sessions) == 2
    
    def test_delete_session(self):
        """Test deleting a session."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = SessionManager(storage_dir=temp_dir)
            
            session = PlayerSession("p1", "Test", "ABC", "t1", "h:1", False)
            manager.save_session(session)
            
            result = manager.delete_session("ABC")
            
            assert result is True
            assert manager.get_session("ABC") is None
    
    def test_update_last_connected(self):
        """Test updating last connected timestamp."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = SessionManager(storage_dir=temp_dir)
            
            session = PlayerSession("p1", "Test", "ABC", "t1", "h:1", False)
            manager.save_session(session)
            
            old_time = session.last_connected
            time.sleep(0.1)
            
            manager.update_last_connected("ABC")
            
            updated = manager.get_session("ABC")
            assert updated.last_connected != old_time
    
    def test_persistence(self):
        """Test session persistence across manager instances."""
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create and save session
            manager1 = SessionManager(storage_dir=temp_dir)
            session = PlayerSession("p1", "Test", "ABC", "token", "h:1", True)
            manager1.save_session(session)
            
            # New manager should load saved session
            manager2 = SessionManager(storage_dir=temp_dir)
            loaded = manager2.get_session("ABC")
            
            assert loaded is not None
            assert loaded.player_id == "p1"
            assert loaded.is_host is True

