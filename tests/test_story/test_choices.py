"""Tests for ChoiceHandler."""
import pytest
from game.story.choices import Choice, ChoiceHandler
from game.core.events import EventSystem, EventType


class MockPlayer:
    """Mock player for testing."""
    def __init__(self, name: str):
        self.name = name
        self.health = 100
        self.effects_applied = []
    
    def apply_effect(self, effect):
        self.effects_applied.append(effect)


@pytest.fixture
def event_system():
    """Create an event system for tests."""
    return EventSystem()


class TestChoice:
    """Test suite for Choice."""

    def test_from_dict_simple(self):
        """Test creating simple choice from dict."""
        data = {"text": "Go left", "next_scene": "forest"}
        
        choice = Choice.from_dict(0, data)
        
        assert choice.index == 0
        assert choice.text == "Go left"
        assert choice.next_scene == "forest"

    def test_from_dict_combat(self):
        """Test creating combat choice from dict."""
        data = {
            "text": "Fight!",
            "combat": {"name": "Goblin", "health": 50},
            "success": "victory",
            "failure": "defeat"
        }
        
        choice = Choice.from_dict(0, data)
        
        assert choice.is_combat() is True
        assert choice.combat["name"] == "Goblin"
        assert choice.success_scene == "victory"
        assert choice.failure_scene == "defeat"

    def test_from_dict_voting(self):
        """Test creating voting choice from dict."""
        data = {
            "text": "Vote",
            "voting_system": {"options": [{"text": "A"}]}
        }
        
        choice = Choice.from_dict(0, data)
        
        assert choice.is_voting() is True

    def test_from_dict_requires_vote(self):
        """Test creating requires_vote choice from dict."""
        data = {
            "text": "Agree?",
            "requires_vote": {"min_players": 2}
        }
        
        choice = Choice.from_dict(0, data)
        
        assert choice.is_requires_vote() is True

    def test_from_dict_with_effect(self):
        """Test creating choice with effect."""
        data = {
            "text": "Heal",
            "next_scene": "continue",
            "effect": {"heal": 20}
        }
        
        choice = Choice.from_dict(0, data)
        
        assert choice.has_effect() is True
        assert choice.effect["heal"] == 20

    def test_is_simple(self):
        """Test is_simple method."""
        simple = Choice(index=0, text="Go", next_scene="next")
        combat = Choice(index=0, text="Fight", combat={})
        voting = Choice(index=0, text="Vote", voting_system={})
        
        assert simple.is_simple() is True
        assert combat.is_simple() is False
        assert voting.is_simple() is False


class TestChoiceHandlerInitialization:
    """Test suite for ChoiceHandler initialization."""

    def test_initialization(self):
        """Test default initialization."""
        handler = ChoiceHandler()
        assert handler._placeholder_values == {}

    def test_initialization_with_events(self, event_system):
        """Test initialization with event system."""
        handler = ChoiceHandler(event_system)
        assert handler._events is event_system


class TestChoiceHandlerGetChoices:
    """Test suite for getting choices."""

    def test_get_choices(self):
        """Test getting choices from scene data."""
        handler = ChoiceHandler()
        scene_data = {
            "choices": [
                {"text": "Choice 1", "next_scene": "a"},
                {"text": "Choice 2", "next_scene": "b"}
            ]
        }
        
        choices = handler.get_choices(scene_data)
        
        assert len(choices) == 2
        assert choices[0].text == "Choice 1"
        assert choices[1].text == "Choice 2"

    def test_get_choices_empty(self):
        """Test getting choices when none exist."""
        handler = ChoiceHandler()
        scene_data = {}
        
        choices = handler.get_choices(scene_data)
        
        assert choices == []


class TestChoiceHandlerValidation:
    """Test suite for choice validation."""

    def test_validate_choice_valid(self):
        """Test validating a valid choice."""
        handler = ChoiceHandler()
        choices = [
            Choice(index=0, text="A"),
            Choice(index=1, text="B")
        ]
        
        assert handler.validate_choice(0, choices) is True
        assert handler.validate_choice(1, choices) is True

    def test_validate_choice_invalid(self):
        """Test validating an invalid choice."""
        handler = ChoiceHandler()
        choices = [Choice(index=0, text="A")]
        
        assert handler.validate_choice(-1, choices) is False
        assert handler.validate_choice(5, choices) is False


class TestChoiceHandlerPlaceholders:
    """Test suite for placeholder replacement."""

    def test_set_placeholder_values(self):
        """Test setting placeholder values."""
        handler = ChoiceHandler()
        handler.set_placeholder_values({"player1": "Hero", "player2": "Sidekick"})
        
        assert handler._placeholder_values["player1"] == "Hero"

    def test_replace_placeholders(self):
        """Test replacing placeholders in text."""
        handler = ChoiceHandler()
        handler.set_placeholder_values({"player1": "Hero", "player2": "Ally"})
        
        text = "{player1} and {player2} continue."
        result = handler.replace_placeholders(text)
        
        assert result == "Hero and Ally continue."

    def test_replace_placeholders_missing(self):
        """Test placeholder replacement with missing values."""
        handler = ChoiceHandler()
        handler.set_placeholder_values({"player1": "Hero"})
        
        text = "{player1} and {player2} continue."
        result = handler.replace_placeholders(text)
        
        assert result == "Hero and {player2} continue."

    def test_get_choice_text(self):
        """Test getting processed choice text."""
        handler = ChoiceHandler()
        handler.set_placeholder_values({"player1": "Hero"})
        choice = Choice(index=0, text="{player1} attacks!")
        
        text = handler.get_choice_text(choice)
        
        assert text == "Hero attacks!"

    def test_build_placeholder_dict(self):
        """Test building placeholder dictionary from players."""
        handler = ChoiceHandler()
        players = [MockPlayer("Alice"), MockPlayer("Bob"), MockPlayer("Charlie")]
        
        placeholders = handler.build_placeholder_dict(players, current_player_index=1)
        
        assert placeholders["current_player"] == "Bob"
        assert placeholders["player1"] == "Alice"
        assert placeholders["player2"] == "Bob"
        assert placeholders["player3"] == "Charlie"
        assert placeholders["player4"] == ""


class TestChoiceHandlerProcess:
    """Test suite for processing choices."""

    def test_process_simple_choice(self):
        """Test processing a simple choice."""
        handler = ChoiceHandler()
        choice = Choice(index=0, text="Go", next_scene="forest")
        
        result = handler.process_choice(choice)
        
        assert result['type'] == 'simple'
        assert result['next_scene'] == 'forest'

    def test_process_combat_choice(self):
        """Test processing a combat choice."""
        handler = ChoiceHandler()
        choice = Choice(
            index=0,
            text="Fight",
            combat={"name": "Goblin"},
            success_scene="win",
            failure_scene="lose"
        )
        
        result = handler.process_choice(choice)
        
        assert result['type'] == 'combat'
        assert result['combat']['name'] == "Goblin"
        assert result['success_scene'] == "win"
        assert result['failure_scene'] == "lose"

    def test_process_voting_choice(self):
        """Test processing a voting choice."""
        handler = ChoiceHandler()
        choice = Choice(
            index=0,
            text="Vote",
            voting_system={"options": []}
        )
        
        result = handler.process_choice(choice)
        
        assert result['type'] == 'voting'
        assert 'voting_system' in result

    def test_process_requires_vote_choice(self):
        """Test processing a requires_vote choice."""
        handler = ChoiceHandler()
        choice = Choice(
            index=0,
            text="Agree?",
            requires_vote={"min_players": 2}
        )
        
        result = handler.process_choice(choice)
        
        assert result['type'] == 'requires_vote'
        assert 'requires_vote' in result

    def test_process_choice_with_effect(self):
        """Test processing choice with effect."""
        handler = ChoiceHandler()
        player = MockPlayer("Hero")
        choice = Choice(
            index=0,
            text="Heal",
            next_scene="continue",
            effect={"heal": 20}
        )
        
        result = handler.process_choice(choice, player)
        
        assert result['effect'] == {"heal": 20}
        assert {"heal": 20} in player.effects_applied

    def test_process_choice_emits_event(self, event_system):
        """Test that processing choice emits event."""
        handler = ChoiceHandler(event_system)
        events = []
        event_system.subscribe(EventType.CHOICE_MADE, lambda e: events.append(e))
        choice = Choice(index=0, text="Go", next_scene="forest")
        
        handler.process_choice(choice)
        
        assert len(events) == 1
        assert events[0].data['choice_text'] == "Go"


class TestChoiceHandlerGetNextScene:
    """Test suite for getting next scene."""

    def test_get_next_scene_simple(self):
        """Test getting next scene for simple choice."""
        handler = ChoiceHandler()
        choice = Choice(index=0, text="Go", next_scene="forest")
        
        scene = handler.get_next_scene(choice)
        
        assert scene == "forest"

    def test_get_next_scene_combat_victory(self):
        """Test getting next scene after combat victory."""
        handler = ChoiceHandler()
        choice = Choice(
            index=0,
            text="Fight",
            combat={},
            success_scene="win",
            failure_scene="lose"
        )
        
        scene = handler.get_next_scene(choice, combat_victory=True)
        
        assert scene == "win"

    def test_get_next_scene_combat_defeat(self):
        """Test getting next scene after combat defeat."""
        handler = ChoiceHandler()
        choice = Choice(
            index=0,
            text="Fight",
            combat={},
            success_scene="win",
            failure_scene="lose"
        )
        
        scene = handler.get_next_scene(choice, combat_victory=False)
        
        assert scene == "lose"

    def test_get_next_scene_default_to_end(self):
        """Test that missing next_scene defaults to 'end'."""
        handler = ChoiceHandler()
        choice = Choice(index=0, text="End")
        
        scene = handler.get_next_scene(choice)
        
        assert scene == "end"

