"""Tests for the GameState."""
import pytest
from game.core.state import GameState, GamePhase, CombatState, VotingState, StoryState


class MockPlayer:
    """Mock player class for testing."""
    def __init__(self, name: str, is_alive: bool = True):
        self.name = name
        self.health = 100
        self.max_health = 100
        self.attack = 10
        self.defense = 10
        self.is_alive = is_alive
        self.status_effects = []


class TestGamePhase:
    """Test suite for GamePhase enum."""

    def test_game_phases_exist(self):
        """Test that all expected game phases exist."""
        assert hasattr(GamePhase, 'MENU')
        assert hasattr(GamePhase, 'INITIALIZING')
        assert hasattr(GamePhase, 'STORY')
        assert hasattr(GamePhase, 'COMBAT')
        assert hasattr(GamePhase, 'VOTING')
        assert hasattr(GamePhase, 'DIALOGUE')
        assert hasattr(GamePhase, 'GAME_OVER')
        assert hasattr(GamePhase, 'VICTORY')


class TestCombatState:
    """Test suite for CombatState."""

    def test_default_values(self):
        """Test default combat state values."""
        state = CombatState()
        assert state.enemy_name == ""
        assert state.enemy_health == 0
        assert state.enemy_max_health == 0
        assert state.enemy_attack == 0
        assert state.enemy_defense == 0
        assert state.current_turn == 0
        assert state.combat_log == []
        assert state.is_active is False

    def test_reset(self):
        """Test resetting combat state."""
        state = CombatState(
            enemy_name="Dragon",
            enemy_health=100,
            enemy_max_health=100,
            is_active=True,
            combat_log=["Battle started"]
        )

        state.reset()

        assert state.enemy_name == ""
        assert state.enemy_health == 0
        assert state.is_active is False
        assert state.combat_log == []


class TestVotingState:
    """Test suite for VotingState."""

    def test_default_values(self):
        """Test default voting state values."""
        state = VotingState()
        assert state.options == []
        assert state.votes == {}
        assert state.tie_breaker == "random"
        assert state.min_players == 1
        assert state.is_active is False

    def test_reset(self):
        """Test resetting voting state."""
        state = VotingState(
            options=[{"text": "Option 1"}],
            votes={"Player1": 0},
            is_active=True
        )

        state.reset()

        assert state.options == []
        assert state.votes == {}
        assert state.is_active is False


class TestStoryState:
    """Test suite for StoryState."""

    def test_default_values(self):
        """Test default story state values."""
        state = StoryState()
        assert state.current_scene == "start"
        assert state.story_data == {}
        assert state.scenes_visited == set()
        assert state.total_scenes == 0
        assert state.colors == {}

    def test_calculate_progress_no_scenes(self):
        """Test progress calculation with no scenes."""
        state = StoryState()
        assert state.calculate_progress() == 0.0

    def test_calculate_progress_partial(self):
        """Test progress calculation with partial completion."""
        state = StoryState(
            story_data={"scene1": {}, "scene2": {}, "scene3": {}, "scene4": {}},
            scenes_visited={"scene1", "scene2"}
        )
        assert state.calculate_progress() == 50.0

    def test_calculate_progress_complete(self):
        """Test progress calculation with full completion."""
        state = StoryState(
            story_data={"scene1": {}, "scene2": {}},
            scenes_visited={"scene1", "scene2"}
        )
        assert state.calculate_progress() == 100.0

    def test_calculate_progress_excludes_config(self):
        """Test that config is excluded from progress calculation."""
        state = StoryState(
            story_data={"config": {}, "scene1": {}, "scene2": {}},
            scenes_visited={"scene1", "scene2"}
        )
        assert state.calculate_progress() == 100.0

    def test_reset(self):
        """Test resetting story state."""
        state = StoryState(
            current_scene="forest",
            scenes_visited={"start", "forest"}
        )

        state.reset()

        assert state.current_scene == "start"
        assert state.scenes_visited == set()


class TestGameStateInitialization:
    """Test suite for GameState initialization."""

    def test_default_values(self):
        """Test default game state values."""
        state = GameState()
        assert state.players == []
        assert state.current_player_index == 0
        assert state.phase == GamePhase.MENU
        assert isinstance(state.story, StoryState)
        assert isinstance(state.combat, CombatState)
        assert isinstance(state.voting, VotingState)


class TestGameStatePlayerManagement:
    """Test suite for player management in GameState."""

    def test_add_player(self):
        """Test adding a player."""
        state = GameState()
        player = MockPlayer("Hero")

        result = state.add_player(player)

        assert result is True
        assert len(state.players) == 1
        assert state.players[0].name == "Hero"

    def test_add_duplicate_player(self):
        """Test adding a player with duplicate name."""
        state = GameState()
        player1 = MockPlayer("Hero")
        player2 = MockPlayer("Hero")

        state.add_player(player1)
        result = state.add_player(player2)

        assert result is False
        assert len(state.players) == 1

    def test_remove_player(self):
        """Test removing a player."""
        state = GameState()
        player = MockPlayer("Hero")
        state.add_player(player)

        result = state.remove_player("Hero")

        assert result is True
        assert len(state.players) == 0

    def test_remove_nonexistent_player(self):
        """Test removing a player that doesn't exist."""
        state = GameState()

        result = state.remove_player("NoOne")

        assert result is False

    def test_get_player(self):
        """Test getting a player by name."""
        state = GameState()
        player = MockPlayer("Hero")
        state.add_player(player)

        found = state.get_player("Hero")

        assert found is player

    def test_get_nonexistent_player(self):
        """Test getting a player that doesn't exist."""
        state = GameState()

        found = state.get_player("NoOne")

        assert found is None


class TestGameStateCurrentPlayer:
    """Test suite for current player management."""

    def test_current_player_index(self):
        """Test current player index property."""
        state = GameState()
        player1 = MockPlayer("Hero1")
        player2 = MockPlayer("Hero2")
        state.add_player(player1)
        state.add_player(player2)

        state.current_player_index = 1

        assert state.current_player_index == 1

    def test_current_player_index_wraps(self):
        """Test that current player index wraps around."""
        state = GameState()
        player = MockPlayer("Hero")
        state.add_player(player)

        state.current_player_index = 5

        assert state.current_player_index == 0

    def test_current_player(self):
        """Test getting current player."""
        state = GameState()
        player = MockPlayer("Hero")
        state.add_player(player)

        assert state.current_player is player

    def test_current_player_no_players(self):
        """Test getting current player with no players."""
        state = GameState()

        assert state.current_player is None

    def test_next_player(self):
        """Test advancing to next player."""
        state = GameState()
        player1 = MockPlayer("Hero1")
        player2 = MockPlayer("Hero2")
        state.add_player(player1)
        state.add_player(player2)

        next_p = state.next_player()

        assert next_p is player2
        assert state.current_player_index == 1

    def test_next_player_wraps(self):
        """Test that next_player wraps to first player."""
        state = GameState()
        player1 = MockPlayer("Hero1")
        player2 = MockPlayer("Hero2")
        state.add_player(player1)
        state.add_player(player2)
        state.current_player_index = 1

        next_p = state.next_player()

        assert next_p is player1
        assert state.current_player_index == 0


class TestGameStateAlivePlayersTracking:
    """Test suite for alive players tracking."""

    def test_get_alive_players(self):
        """Test getting alive players."""
        state = GameState()
        alive = MockPlayer("Alive", is_alive=True)
        dead = MockPlayer("Dead", is_alive=False)
        state.add_player(alive)
        state.add_player(dead)

        alive_players = state.get_alive_players()

        assert len(alive_players) == 1
        assert alive_players[0].name == "Alive"

    def test_any_player_alive_true(self):
        """Test any_player_alive with living players."""
        state = GameState()
        state.add_player(MockPlayer("Alive", is_alive=True))
        state.add_player(MockPlayer("Dead", is_alive=False))

        assert state.any_player_alive() is True

    def test_any_player_alive_false(self):
        """Test any_player_alive with no living players."""
        state = GameState()
        state.add_player(MockPlayer("Dead1", is_alive=False))
        state.add_player(MockPlayer("Dead2", is_alive=False))

        assert state.any_player_alive() is False

    def test_any_player_alive_no_players(self):
        """Test any_player_alive with no players."""
        state = GameState()

        assert state.any_player_alive() is False


class TestGameStatePhase:
    """Test suite for game phase management."""

    def test_get_phase(self):
        """Test getting current phase."""
        state = GameState()
        assert state.phase == GamePhase.MENU

    def test_set_phase(self):
        """Test setting game phase."""
        state = GameState()
        state.phase = GamePhase.COMBAT

        assert state.phase == GamePhase.COMBAT


class TestGameStateSessionData:
    """Test suite for session data management."""

    def test_set_session_data(self):
        """Test setting session data."""
        state = GameState()
        state.set_session_data("score", 100)

        assert state.get_session_data("score") == 100

    def test_get_session_data_default(self):
        """Test getting session data with default value."""
        state = GameState()

        value = state.get_session_data("missing", default="default")

        assert value == "default"

    def test_clear_session_data(self):
        """Test clearing session data."""
        state = GameState()
        state.set_session_data("score", 100)

        state.clear_session_data()

        assert state.get_session_data("score") is None


class TestGameStateSerialization:
    """Test suite for game state serialization."""

    def test_to_dict(self):
        """Test converting state to dictionary."""
        state = GameState()
        player = MockPlayer("Hero")
        player.health = 80
        state.add_player(player)
        state.story.current_scene = "forest"
        state.story.scenes_visited.add("start")

        d = state.to_dict()

        assert len(d['players']) == 1
        assert d['players'][0]['name'] == "Hero"
        assert d['players'][0]['health'] == 80
        assert d['story']['current_scene'] == "forest"
        assert "start" in d['story']['scenes_visited']


class TestGameStateReset:
    """Test suite for game state reset."""

    def test_reset(self):
        """Test resetting entire game state."""
        state = GameState()
        state.add_player(MockPlayer("Hero"))
        state.phase = GamePhase.COMBAT
        state.story.current_scene = "forest"
        state.set_session_data("score", 100)

        state.reset()

        assert state.players == []
        assert state.current_player_index == 0
        assert state.phase == GamePhase.MENU
        assert state.story.current_scene == "start"
        assert state.combat.is_active is False
        assert state.voting.is_active is False
        assert state.get_session_data("score") is None


class TestGameStateSnapshot:
    """Test suite for game state snapshots."""

    def test_create_snapshot(self):
        """Test creating a state snapshot."""
        state = GameState()
        player = MockPlayer("Hero")
        state.add_player(player)
        state.story.current_scene = "forest"

        snapshot = state.create_snapshot()

        # Modify original
        state.story.current_scene = "castle"

        # Snapshot should be unchanged
        assert snapshot.story.current_scene == "forest"

    def test_snapshot_is_independent(self):
        """Test that snapshot is independent of original."""
        state = GameState()
        state.add_player(MockPlayer("Hero"))

        snapshot = state.create_snapshot()

        # Modify original
        state.players[0].health = 50

        # Snapshot should be unchanged
        assert snapshot.players[0].health == 100

