"""
Tests for state synchronization module.
"""

import pytest
import copy
from datetime import datetime

from game.multiplayer.sync import (
    StateSynchronizer,
    StateSnapshot,
    StateDelta,
    SyncStrategy,
    TurnManager,
)


class TestStateSnapshot:
    """Tests for StateSnapshot class."""
    
    def test_snapshot_creation(self):
        """Test creating a snapshot."""
        state = {"players": [{"name": "Test"}]}
        snapshot = StateSnapshot.create(1, state)
        
        assert snapshot.version == 1
        assert snapshot.state == state
        assert snapshot.checksum is not None
        assert snapshot.timestamp is not None
    
    def test_snapshot_checksum(self):
        """Test checksum calculation."""
        state1 = {"value": 1}
        state2 = {"value": 2}
        
        checksum1 = StateSnapshot.calculate_checksum(state1)
        checksum2 = StateSnapshot.calculate_checksum(state2)
        
        assert checksum1 != checksum2
    
    def test_snapshot_checksum_consistent(self):
        """Test checksum is consistent for same state."""
        state = {"a": 1, "b": 2}
        
        checksum1 = StateSnapshot.calculate_checksum(state)
        checksum2 = StateSnapshot.calculate_checksum(state)
        
        assert checksum1 == checksum2
    
    def test_snapshot_deep_copy(self):
        """Test snapshot creates deep copy of state."""
        state = {"nested": {"value": 1}}
        snapshot = StateSnapshot.create(1, state)
        
        # Modify original
        state["nested"]["value"] = 999
        
        # Snapshot should be unaffected
        assert snapshot.state["nested"]["value"] == 1


class TestStateDelta:
    """Tests for StateDelta class."""
    
    def test_delta_creation(self):
        """Test creating a delta."""
        delta = StateDelta(
            from_version=1,
            to_version=2,
            changes={"health": 80},
            removed_keys=["temp_buff"]
        )
        
        assert delta.from_version == 1
        assert delta.to_version == 2
        assert delta.changes == {"health": 80}
        assert "temp_buff" in delta.removed_keys
    
    def test_delta_to_dict(self):
        """Test converting delta to dictionary."""
        delta = StateDelta(
            from_version=1,
            to_version=2,
            changes={"x": 1}
        )
        data = delta.to_dict()
        
        assert data['from_version'] == 1
        assert data['to_version'] == 2
        assert data['changes'] == {"x": 1}


class TestStateSynchronizer:
    """Tests for StateSynchronizer class."""
    
    def test_initialization(self):
        """Test initializing synchronizer."""
        sync = StateSynchronizer()
        initial = {"players": [], "scene": "start"}
        
        version = sync.initialize(initial)
        
        assert version == 1
        assert sync.version == 1
        assert sync.state == initial
    
    def test_update_state(self):
        """Test updating state."""
        sync = StateSynchronizer()
        sync.initialize({"value": 1})
        
        new_version = sync.update({"value": 2})
        
        assert new_version == 2
        assert sync.state["value"] == 2
    
    def test_update_deep_merge(self):
        """Test deep merge on update."""
        sync = StateSynchronizer()
        sync.initialize({
            "player": {"health": 100, "attack": 10}
        })
        
        sync.update({"player": {"health": 80}})
        
        # Health should be updated
        assert sync.state["player"]["health"] == 80
        # Attack should be preserved
        assert sync.state["player"]["attack"] == 10
    
    def test_update_with_removed_keys(self):
        """Test removing keys on update."""
        sync = StateSynchronizer()
        sync.initialize({"a": 1, "b": 2, "c": 3})
        
        sync.update({}, removed_keys=["b"])
        
        assert "a" in sync.state
        assert "b" not in sync.state
        assert "c" in sync.state
    
    def test_set_state_replaces(self):
        """Test set_state replaces entire state."""
        sync = StateSynchronizer()
        sync.initialize({"old": "data"})
        
        sync.set_state({"new": "data"})
        
        assert "old" not in sync.state
        assert sync.state["new"] == "data"
    
    def test_get_full_state(self):
        """Test getting full state for sync."""
        sync = StateSynchronizer()
        sync.initialize({"test": "value"})
        
        full = sync.get_full_state()
        
        assert full['version'] == 1
        assert full['state']['test'] == "value"
        assert 'checksum' in full
        assert 'timestamp' in full
    
    def test_get_delta(self):
        """Test getting delta between versions."""
        sync = StateSynchronizer()
        sync.initialize({"value": 1})
        sync.update({"value": 2})
        sync.update({"value": 3})
        
        delta = sync.get_delta(from_version=1)
        
        assert delta is not None
        assert delta.from_version == 1
        assert delta.to_version == 3
        assert delta.changes["value"] == 3
    
    def test_get_delta_no_changes(self):
        """Test getting delta when no changes."""
        sync = StateSynchronizer()
        sync.initialize({"value": 1})
        
        delta = sync.get_delta(from_version=1)
        
        assert delta is None
    
    def test_get_delta_version_too_old(self):
        """Test delta returns None if version too old."""
        sync = StateSynchronizer()
        sync.initialize({"value": 0})
        
        # Make many updates to exceed snapshot limit
        for i in range(15):
            sync.update({"value": i})
        
        # Version 1 snapshot should be gone
        delta = sync.get_delta(from_version=1)
        
        # Should return None (need full sync)
        assert delta is None
    
    def test_apply_delta(self):
        """Test applying a delta."""
        sync = StateSynchronizer()
        sync.initialize({"value": 1})
        
        delta = StateDelta(
            from_version=1,
            to_version=2,
            changes={"value": 5, "new_key": "new"}
        )
        
        result = sync.apply_delta(delta)
        
        assert result is True
        assert sync.version == 2
        assert sync.state["value"] == 5
        assert sync.state["new_key"] == "new"
    
    def test_apply_delta_version_mismatch(self):
        """Test apply_delta fails on version mismatch."""
        sync = StateSynchronizer()
        sync.initialize({"value": 1})
        
        delta = StateDelta(
            from_version=99,  # Wrong version
            to_version=100,
            changes={"value": 5}
        )
        
        result = sync.apply_delta(delta)
        
        assert result is False
        assert sync.version == 1  # Unchanged
    
    def test_validate_checksum(self):
        """Test checksum validation."""
        sync = StateSynchronizer()
        sync.initialize({"test": "data"})
        
        full_state = sync.get_full_state()
        
        # Valid checksum
        assert sync.validate_checksum(full_state['checksum']) is True
        
        # Invalid checksum
        assert sync.validate_checksum("invalid") is False
    
    def test_subscriber_notifications(self):
        """Test subscriber callbacks."""
        sync = StateSynchronizer()
        sync.initialize({"value": 0})
        
        notifications = []
        
        def on_change(state, version):
            notifications.append((copy.deepcopy(state), version))
        
        sync.subscribe(on_change)
        
        sync.update({"value": 1})
        sync.update({"value": 2})
        
        assert len(notifications) == 2
        assert notifications[0][0]["value"] == 1
        assert notifications[1][0]["value"] == 2
    
    def test_unsubscribe(self):
        """Test unsubscribing from notifications."""
        sync = StateSynchronizer()
        sync.initialize({"value": 0})
        
        notifications = []
        
        def on_change(state, version):
            notifications.append(version)
        
        sync.subscribe(on_change)
        sync.update({"value": 1})
        
        sync.unsubscribe(on_change)
        sync.update({"value": 2})
        
        assert len(notifications) == 1
    
    def test_player_specific_state(self):
        """Test getting player-specific filtered state."""
        sync = StateSynchronizer()
        sync.initialize({
            "public_data": "visible",
            "private_data": "hidden",
            "players": []
        })
        
        player_state = sync.get_player_state(
            "player1",
            visible_keys={"public_data", "players"}
        )
        
        assert "public_data" in player_state
        assert "private_data" not in player_state
        assert player_state["_meta"]["player_id"] == "player1"


class TestTurnManager:
    """Tests for TurnManager class."""
    
    def test_set_players(self):
        """Test setting player order."""
        manager = TurnManager()
        manager.set_players(["p1", "p2", "p3"])
        
        assert manager.player_order == ["p1", "p2", "p3"]
        assert manager.turn_number == 0
    
    def test_start_turn(self):
        """Test starting a turn."""
        manager = TurnManager()
        manager.set_players(["p1", "p2"])
        
        current = manager.start_turn()
        
        assert current == "p1"
        assert manager.turn_number == 1
    
    def test_end_turn_advances(self):
        """Test ending turn advances to next player."""
        manager = TurnManager()
        manager.set_players(["p1", "p2", "p3"])
        manager.start_turn()
        
        next_player = manager.end_turn()
        
        assert next_player == "p2"
        assert manager.current_player_id == "p2"
    
    def test_turn_wraps_around(self):
        """Test turn order wraps around."""
        manager = TurnManager()
        manager.set_players(["p1", "p2"])
        manager.start_turn()  # p1
        manager.end_turn()    # p2
        next_player = manager.end_turn()  # should wrap to p1
        
        assert next_player == "p1"
    
    def test_is_player_turn(self):
        """Test checking whose turn it is."""
        manager = TurnManager()
        manager.set_players(["p1", "p2"])
        manager.start_turn()
        
        assert manager.is_player_turn("p1") is True
        assert manager.is_player_turn("p2") is False
    
    def test_turn_timeout(self):
        """Test turn timeout functionality."""
        manager = TurnManager(timeout_seconds=60)
        manager.set_players(["p1"])
        manager.start_turn()
        
        # Just started, should not be expired
        assert manager.is_turn_expired() is False
        
        # Should have remaining time
        remaining = manager.get_remaining_time()
        assert remaining is not None
        assert remaining > 0
        assert remaining <= 60
    
    def test_no_timeout(self):
        """Test without timeout."""
        manager = TurnManager(timeout_seconds=None)
        manager.set_players(["p1"])
        manager.start_turn()
        
        assert manager.is_turn_expired() is False
        assert manager.get_remaining_time() is None
    
    def test_skip_player(self):
        """Test skipping a player."""
        manager = TurnManager()
        manager.set_players(["p1", "p2", "p3"])
        
        manager.skip_player("p2")
        
        assert "p2" not in manager.player_order
        assert manager.player_order == ["p1", "p3"]
    
    def test_add_player(self):
        """Test adding a player."""
        manager = TurnManager()
        manager.set_players(["p1", "p2"])
        
        manager.add_player("p3")
        
        assert "p3" in manager.player_order
        assert manager.player_order == ["p1", "p2", "p3"]
    
    def test_add_player_at_position(self):
        """Test adding player at specific position."""
        manager = TurnManager()
        manager.set_players(["p1", "p3"])
        
        manager.add_player("p2", position=1)
        
        assert manager.player_order == ["p1", "p2", "p3"]
    
    def test_to_dict(self):
        """Test converting to dictionary."""
        manager = TurnManager(timeout_seconds=30)
        manager.set_players(["p1", "p2"])
        manager.start_turn()
        
        data = manager.to_dict()
        
        assert data['player_order'] == ["p1", "p2"]
        assert data['turn_number'] == 1
        assert data['current_player_id'] == "p1"
        assert data['timeout'] == 30
    
    def test_from_dict(self):
        """Test creating from dictionary."""
        data = {
            'player_order': ["a", "b", "c"],
            'current_index': 1,
            'turn_number': 5,
            'timeout': 60,
            'turn_start_time': datetime.now().isoformat()
        }
        
        manager = TurnManager.from_dict(data)
        
        assert manager.player_order == ["a", "b", "c"]
        assert manager.turn_number == 5
        assert manager.current_player_id == "b"  # index 1

