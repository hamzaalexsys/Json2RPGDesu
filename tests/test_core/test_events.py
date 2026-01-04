"""Tests for the EventSystem."""
import pytest
from game.core.events import EventSystem, EventType, Event


class TestEventType:
    """Test suite for EventType enum."""

    def test_event_types_exist(self):
        """Test that all expected event types exist."""
        assert hasattr(EventType, 'SCENE_CHANGED')
        assert hasattr(EventType, 'COMBAT_STARTED')
        assert hasattr(EventType, 'COMBAT_ENDED')
        assert hasattr(EventType, 'PLAYER_DAMAGED')
        assert hasattr(EventType, 'PLAYER_HEALED')
        assert hasattr(EventType, 'CHOICE_MADE')
        assert hasattr(EventType, 'VOTE_COMPLETED')
        assert hasattr(EventType, 'GAME_STARTED')
        assert hasattr(EventType, 'GAME_ENDED')

    def test_event_types_unique(self):
        """Test that all event types have unique values."""
        values = [e.value for e in EventType]
        assert len(values) == len(set(values))


class TestEvent:
    """Test suite for Event dataclass."""

    def test_event_creation_minimal(self):
        """Test creating an event with minimal data."""
        event = Event(event_type=EventType.GAME_STARTED)
        assert event.event_type == EventType.GAME_STARTED
        assert event.data == {}
        assert event.source is None
        assert event.timestamp is None

    def test_event_creation_with_data(self):
        """Test creating an event with data."""
        event = Event(
            event_type=EventType.PLAYER_DAMAGED,
            data={'damage': 10, 'player': 'Hero'},
            source='combat_system',
            timestamp=12345.0
        )
        assert event.event_type == EventType.PLAYER_DAMAGED
        assert event.data['damage'] == 10
        assert event.data['player'] == 'Hero'
        assert event.source == 'combat_system'
        assert event.timestamp == 12345.0


class TestEventSystemBasic:
    """Test suite for basic EventSystem functionality."""

    def test_event_system_initialization(self):
        """Test that event system initializes correctly."""
        es = EventSystem()
        assert es.get_subscriber_count() == 0

    def test_subscribe_single_event(self):
        """Test subscribing to a single event type."""
        es = EventSystem()
        callback_called = []

        def callback(event):
            callback_called.append(event)

        es.subscribe(EventType.GAME_STARTED, callback)
        assert es.get_subscriber_count(EventType.GAME_STARTED) == 1

    def test_subscribe_multiple_events(self):
        """Test subscribing to multiple event types."""
        es = EventSystem()

        def callback(event):
            pass

        es.subscribe(EventType.GAME_STARTED, callback)
        es.subscribe(EventType.GAME_ENDED, callback)

        assert es.get_subscriber_count(EventType.GAME_STARTED) == 1
        assert es.get_subscriber_count(EventType.GAME_ENDED) == 1

    def test_subscribe_same_callback_twice(self):
        """Test that the same callback is not added twice."""
        es = EventSystem()

        def callback(event):
            pass

        es.subscribe(EventType.GAME_STARTED, callback)
        es.subscribe(EventType.GAME_STARTED, callback)

        assert es.get_subscriber_count(EventType.GAME_STARTED) == 1


class TestEventSystemEmit:
    """Test suite for event emission."""

    def test_emit_triggers_callback(self):
        """Test that emitting an event triggers the callback."""
        es = EventSystem()
        received_events = []

        def callback(event):
            received_events.append(event)

        es.subscribe(EventType.PLAYER_DAMAGED, callback)
        es.emit(EventType.PLAYER_DAMAGED, {'damage': 15})

        assert len(received_events) == 1
        assert received_events[0].data['damage'] == 15

    def test_emit_with_source(self):
        """Test emitting an event with a source."""
        es = EventSystem()
        received_events = []

        def callback(event):
            received_events.append(event)

        es.subscribe(EventType.COMBAT_STARTED, callback)
        es.emit(EventType.COMBAT_STARTED, {'enemy': 'Dragon'}, source='combat_system')

        assert received_events[0].source == 'combat_system'

    def test_emit_returns_event(self):
        """Test that emit returns the created event."""
        es = EventSystem()
        event = es.emit(EventType.GAME_STARTED)

        assert isinstance(event, Event)
        assert event.event_type == EventType.GAME_STARTED
        assert event.timestamp is not None

    def test_emit_no_subscribers(self):
        """Test emitting an event with no subscribers."""
        es = EventSystem()
        # Should not raise an exception
        event = es.emit(EventType.GAME_STARTED)
        assert event is not None

    def test_emit_triggers_multiple_callbacks(self):
        """Test that emitting triggers all subscribed callbacks."""
        es = EventSystem()
        results = []

        def callback1(event):
            results.append('callback1')

        def callback2(event):
            results.append('callback2')

        es.subscribe(EventType.GAME_STARTED, callback1)
        es.subscribe(EventType.GAME_STARTED, callback2)
        es.emit(EventType.GAME_STARTED)

        assert 'callback1' in results
        assert 'callback2' in results


class TestEventSystemUnsubscribe:
    """Test suite for unsubscribing from events."""

    def test_unsubscribe_existing_callback(self):
        """Test unsubscribing an existing callback."""
        es = EventSystem()

        def callback(event):
            pass

        es.subscribe(EventType.GAME_STARTED, callback)
        result = es.unsubscribe(EventType.GAME_STARTED, callback)

        assert result is True
        assert es.get_subscriber_count(EventType.GAME_STARTED) == 0

    def test_unsubscribe_nonexistent_callback(self):
        """Test unsubscribing a callback that wasn't subscribed."""
        es = EventSystem()

        def callback(event):
            pass

        result = es.unsubscribe(EventType.GAME_STARTED, callback)
        assert result is False

    def test_unsubscribed_callback_not_called(self):
        """Test that unsubscribed callback is not called."""
        es = EventSystem()
        results = []

        def callback(event):
            results.append('called')

        es.subscribe(EventType.GAME_STARTED, callback)
        es.unsubscribe(EventType.GAME_STARTED, callback)
        es.emit(EventType.GAME_STARTED)

        assert len(results) == 0


class TestEventSystemGlobalSubscribers:
    """Test suite for global event subscribers."""

    def test_subscribe_all(self):
        """Test subscribing to all events."""
        es = EventSystem()
        received_events = []

        def global_callback(event):
            received_events.append(event)

        es.subscribe_all(global_callback)
        es.emit(EventType.GAME_STARTED)
        es.emit(EventType.COMBAT_STARTED)

        assert len(received_events) == 2

    def test_unsubscribe_all(self):
        """Test unsubscribing from all events."""
        es = EventSystem()

        def global_callback(event):
            pass

        es.subscribe_all(global_callback)
        result = es.unsubscribe_all(global_callback)

        assert result is True
        assert es.get_subscriber_count() == 0


class TestEventSystemClear:
    """Test suite for clearing subscribers."""

    def test_clear_specific_event_type(self):
        """Test clearing subscribers for a specific event type."""
        es = EventSystem()

        def callback(event):
            pass

        es.subscribe(EventType.GAME_STARTED, callback)
        es.subscribe(EventType.GAME_ENDED, callback)

        es.clear_subscribers(EventType.GAME_STARTED)

        assert es.get_subscriber_count(EventType.GAME_STARTED) == 0
        assert es.get_subscriber_count(EventType.GAME_ENDED) == 1

    def test_clear_all_subscribers(self):
        """Test clearing all subscribers."""
        es = EventSystem()

        def callback(event):
            pass

        es.subscribe(EventType.GAME_STARTED, callback)
        es.subscribe(EventType.GAME_ENDED, callback)
        es.subscribe_all(callback)

        es.clear_subscribers()

        assert es.get_subscriber_count() == 0


class TestEventSystemHistory:
    """Test suite for event history functionality."""

    def test_history_disabled_by_default(self):
        """Test that history is disabled by default."""
        es = EventSystem()
        es.emit(EventType.GAME_STARTED)

        assert len(es.get_history()) == 0

    def test_enable_history(self):
        """Test enabling event history."""
        es = EventSystem()
        es.enable_history(True)
        es.emit(EventType.GAME_STARTED)
        es.emit(EventType.GAME_ENDED)

        assert len(es.get_history()) == 2

    def test_history_max_size(self):
        """Test that history respects max size."""
        es = EventSystem()
        es.enable_history(True, max_size=3)

        for _ in range(5):
            es.emit(EventType.GAME_STARTED)

        assert len(es.get_history()) == 3

    def test_history_filter_by_type(self):
        """Test filtering history by event type."""
        es = EventSystem()
        es.enable_history(True)

        es.emit(EventType.GAME_STARTED)
        es.emit(EventType.COMBAT_STARTED)
        es.emit(EventType.GAME_ENDED)

        history = es.get_history(event_type=EventType.COMBAT_STARTED)
        assert len(history) == 1
        assert history[0].event_type == EventType.COMBAT_STARTED

    def test_clear_history(self):
        """Test clearing event history."""
        es = EventSystem()
        es.enable_history(True)
        es.emit(EventType.GAME_STARTED)

        es.clear_history()

        assert len(es.get_history()) == 0


class TestEventSystemErrorHandling:
    """Test suite for error handling in event system."""

    def test_callback_exception_doesnt_break_others(self):
        """Test that an exception in one callback doesn't break others."""
        es = EventSystem()
        results = []

        def bad_callback(event):
            raise ValueError("Test error")

        def good_callback(event):
            results.append('good')

        es.subscribe(EventType.GAME_STARTED, bad_callback)
        es.subscribe(EventType.GAME_STARTED, good_callback)

        # Should not raise
        es.emit(EventType.GAME_STARTED)

        assert 'good' in results

