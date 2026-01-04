"""Tests for VotingSystem."""
import pytest
from game.systems.voting import VotingSystem, VoteResult, VoteOption, TieBreaker, RequiresVoteSystem
from game.core.events import EventSystem, EventType


@pytest.fixture
def event_system():
    """Create an event system for tests."""
    return EventSystem()


class TestVoteOption:
    """Test suite for VoteOption."""

    def test_vote_option_creation(self):
        """Test creating a vote option."""
        option = VoteOption(index=0, text="Option 1", effect={"heal": 20})
        
        assert option.index == 0
        assert option.text == "Option 1"
        assert option.effect == {"heal": 20}

    def test_vote_option_with_scene(self):
        """Test vote option with next scene."""
        option = VoteOption(index=1, text="Go left", next_scene="forest")
        
        assert option.next_scene == "forest"


class TestVotingSystemInitialization:
    """Test suite for VotingSystem initialization."""

    def test_initialization(self):
        """Test voting system initialization."""
        voting = VotingSystem()
        
        assert voting.is_active is False
        assert voting.options == []
        assert voting.votes == {}

    def test_initialization_with_events(self, event_system):
        """Test initialization with event system."""
        voting = VotingSystem(event_system)
        
        assert voting._events is event_system


class TestVotingSystemStartVote:
    """Test suite for starting votes."""

    def test_start_vote(self):
        """Test starting a vote."""
        voting = VotingSystem()
        options = [
            {"text": "Option 1"},
            {"text": "Option 2"}
        ]
        
        result = voting.start_vote(options, ["Player1", "Player2"])
        
        assert result is True
        assert voting.is_active is True
        assert len(voting.options) == 2

    def test_start_vote_no_options(self):
        """Test starting vote with no options."""
        voting = VotingSystem()
        
        result = voting.start_vote([], ["Player1"])
        
        assert result is False

    def test_start_vote_no_voters(self):
        """Test starting vote with no voters."""
        voting = VotingSystem()
        
        result = voting.start_vote([{"text": "Option 1"}], [])
        
        assert result is False

    def test_start_vote_from_story(self):
        """Test starting vote from story format."""
        voting = VotingSystem()
        voting_system = {
            "options": [
                {"text": "Go left", "scene": "left_path"},
                {"text": "Go right", "scene": "right_path"}
            ],
            "tie_breaker": "random"
        }
        
        result = voting.start_vote_from_story(voting_system, ["Player1", "Player2"])
        
        assert result is True
        assert len(voting.options) == 2
        assert voting.options[0].next_scene == "left_path"


class TestVotingSystemCastVote:
    """Test suite for casting votes."""

    def test_cast_vote(self):
        """Test casting a vote."""
        voting = VotingSystem()
        voting.start_vote([{"text": "A"}, {"text": "B"}], ["Player1"])
        
        result = voting.cast_vote("Player1", 0)
        
        assert result is True
        assert voting.votes["Player1"] == 0

    def test_cast_vote_invalid_option(self):
        """Test casting vote for invalid option."""
        voting = VotingSystem()
        voting.start_vote([{"text": "A"}], ["Player1"])
        
        result = voting.cast_vote("Player1", 5)
        
        assert result is False

    def test_cast_vote_when_inactive(self):
        """Test casting vote when no vote is active."""
        voting = VotingSystem()
        
        result = voting.cast_vote("Player1", 0)
        
        assert result is False

    def test_cast_vote_emits_event(self, event_system):
        """Test that casting vote emits event."""
        voting = VotingSystem(event_system)
        events = []
        event_system.subscribe(EventType.VOTE_CAST, lambda e: events.append(e))
        
        voting.start_vote([{"text": "A"}], ["Player1"])
        voting.cast_vote("Player1", 0)
        
        assert len(events) == 1
        assert events[0].data['voter'] == "Player1"


class TestVotingSystemRemainingVoters:
    """Test suite for tracking remaining voters."""

    def test_get_remaining_voters(self):
        """Test getting remaining voters."""
        voting = VotingSystem()
        voting.start_vote([{"text": "A"}], ["Player1", "Player2", "Player3"])
        
        voting.cast_vote("Player1", 0)
        
        remaining = voting.get_remaining_voters()
        assert "Player1" not in remaining
        assert "Player2" in remaining
        assert "Player3" in remaining

    def test_has_all_votes_false(self):
        """Test has_all_votes when not all have voted."""
        voting = VotingSystem()
        voting.start_vote([{"text": "A"}], ["Player1", "Player2"])
        voting.cast_vote("Player1", 0)
        
        assert voting.has_all_votes() is False

    def test_has_all_votes_true(self):
        """Test has_all_votes when all have voted."""
        voting = VotingSystem()
        voting.start_vote([{"text": "A"}], ["Player1", "Player2"])
        voting.cast_vote("Player1", 0)
        voting.cast_vote("Player2", 0)
        
        assert voting.has_all_votes() is True


class TestVotingSystemCountVotes:
    """Test suite for counting votes."""

    def test_count_votes(self):
        """Test counting votes."""
        voting = VotingSystem()
        voting.start_vote([{"text": "A"}, {"text": "B"}], ["P1", "P2", "P3"])
        
        voting.cast_vote("P1", 0)
        voting.cast_vote("P2", 0)
        voting.cast_vote("P3", 1)
        
        counts = voting.count_votes()
        
        assert counts[0] == 2
        assert counts[1] == 1

    def test_count_votes_includes_zero_counts(self):
        """Test that count includes options with zero votes."""
        voting = VotingSystem()
        voting.start_vote([{"text": "A"}, {"text": "B"}, {"text": "C"}], ["P1"])
        
        voting.cast_vote("P1", 1)
        
        counts = voting.count_votes()
        
        assert counts[0] == 0
        assert counts[1] == 1
        assert counts[2] == 0


class TestVotingSystemFinishVote:
    """Test suite for finishing votes."""

    def test_finish_vote(self):
        """Test finishing a vote."""
        voting = VotingSystem()
        voting.start_vote([{"text": "A"}, {"text": "B"}], ["P1", "P2", "P3"])
        
        voting.cast_vote("P1", 0)
        voting.cast_vote("P2", 0)
        voting.cast_vote("P3", 1)
        
        result = voting.finish_vote()
        
        assert result is not None
        assert result.winning_option.text == "A"
        assert result.vote_counts[0] == 2
        assert result.was_tie is False

    def test_finish_vote_not_all_voted(self):
        """Test finishing vote when not all have voted."""
        voting = VotingSystem()
        voting.start_vote([{"text": "A"}], ["P1", "P2"])
        voting.cast_vote("P1", 0)
        
        result = voting.finish_vote()
        
        assert result is None

    def test_finish_vote_force(self):
        """Test forcing vote to finish."""
        voting = VotingSystem()
        voting.start_vote([{"text": "A"}], ["P1", "P2"])
        voting.cast_vote("P1", 0)
        
        result = voting.finish_vote(force=True)
        
        assert result is not None

    def test_finish_vote_tie_random(self):
        """Test tie-breaking with random."""
        voting = VotingSystem()
        voting.start_vote([{"text": "A"}, {"text": "B"}], ["P1", "P2"],
                         tie_breaker=TieBreaker.RANDOM)
        
        voting.cast_vote("P1", 0)
        voting.cast_vote("P2", 1)
        
        result = voting.finish_vote()
        
        assert result.was_tie is True
        assert result.tie_broken_by == TieBreaker.RANDOM

    def test_finish_vote_tie_first(self):
        """Test tie-breaking with first option."""
        voting = VotingSystem()
        voting.start_vote([{"text": "A"}, {"text": "B"}], ["P1", "P2"],
                         tie_breaker=TieBreaker.FIRST)
        
        voting.cast_vote("P1", 0)
        voting.cast_vote("P2", 1)
        
        result = voting.finish_vote()
        
        assert result.winning_option.text == "A"
        assert result.tie_broken_by == TieBreaker.FIRST

    def test_finish_vote_emits_event(self, event_system):
        """Test that finishing vote emits event."""
        voting = VotingSystem(event_system)
        events = []
        event_system.subscribe(EventType.VOTE_COMPLETED, lambda e: events.append(e))
        
        voting.start_vote([{"text": "A"}], ["P1"])
        voting.cast_vote("P1", 0)
        voting.finish_vote()
        
        assert len(events) == 1


class TestVotingSystemCancel:
    """Test suite for canceling votes."""

    def test_cancel_vote(self):
        """Test canceling a vote."""
        voting = VotingSystem()
        voting.start_vote([{"text": "A"}], ["P1"])
        voting.cast_vote("P1", 0)
        
        voting.cancel_vote()
        
        assert voting.is_active is False
        assert voting.options == []
        assert voting.votes == {}


class TestRequiresVoteSystem:
    """Test suite for RequiresVoteSystem."""

    def test_initialization(self):
        """Test requires vote system initialization."""
        rvs = RequiresVoteSystem()
        
        assert rvs.is_active is False

    def test_start_vote(self):
        """Test starting a requires_vote session."""
        rvs = RequiresVoteSystem()
        
        result = rvs.start_vote(["P1", "P2"], min_agreement=2,
                                success_scene="win", failure_scene="lose")
        
        assert result is True
        assert rvs.is_active is True

    def test_start_from_story(self):
        """Test starting from story format."""
        rvs = RequiresVoteSystem()
        requires_vote = {
            "min_players": 2,
            "success_scene": "win",
            "failure_scene": "lose"
        }
        
        result = rvs.start_from_story(requires_vote, ["P1", "P2", "P3"])
        
        assert result is True

    def test_cast_vote(self):
        """Test casting agreement votes."""
        rvs = RequiresVoteSystem()
        rvs.start_vote(["P1", "P2"], min_agreement=2)
        
        result = rvs.cast_vote("P1", True)
        
        assert result is True

    def test_finish_vote_success(self):
        """Test successful agreement."""
        rvs = RequiresVoteSystem()
        rvs.start_vote(["P1", "P2"], min_agreement=2,
                       success_scene="win", failure_scene="lose")
        
        rvs.cast_vote("P1", True)
        rvs.cast_vote("P2", True)
        
        result = rvs.finish_vote()
        
        assert result is not None
        assert result['success'] is True
        assert result['scene'] == "win"
        assert result['agreement_count'] == 2

    def test_finish_vote_failure(self):
        """Test failed agreement."""
        rvs = RequiresVoteSystem()
        rvs.start_vote(["P1", "P2"], min_agreement=2,
                       success_scene="win", failure_scene="lose")
        
        rvs.cast_vote("P1", True)
        rvs.cast_vote("P2", False)
        
        result = rvs.finish_vote()
        
        assert result['success'] is False
        assert result['scene'] == "lose"
        assert result['agreement_count'] == 1

    def test_cancel_vote(self):
        """Test canceling requires_vote."""
        rvs = RequiresVoteSystem()
        rvs.start_vote(["P1"], min_agreement=1)
        
        rvs.cancel_vote()
        
        assert rvs.is_active is False

