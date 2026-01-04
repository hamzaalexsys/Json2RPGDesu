"""
Voting system for group decisions.

This module provides the voting mechanics including:
- Vote collection from multiple players
- Tie-breaking mechanisms
- Vote result processing
"""

from enum import Enum, auto
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
import random

from game.core.events import EventSystem, EventType


class TieBreaker(Enum):
    """Methods for breaking voting ties."""
    RANDOM = auto()
    FIRST = auto()
    REVOTE = auto()


@dataclass
class VoteOption:
    """A voting option."""
    index: int
    text: str
    effect: Optional[Dict[str, Any]] = None
    next_scene: Optional[str] = None


@dataclass
class VoteResult:
    """Result of a voting session."""
    winning_option: VoteOption
    vote_counts: Dict[int, int]
    total_votes: int
    was_tie: bool
    tie_broken_by: Optional[TieBreaker] = None


class VotingSystem:
    """
    Manages group voting mechanics.
    
    Handles:
    - Setting up voting options
    - Collecting votes from players
    - Counting votes and determining winners
    - Breaking ties
    
    Example:
        voting = VotingSystem(event_system)
        voting.start_vote(options, players)
        
        for player in players:
            voting.cast_vote(player.name, selected_option)
        
        result = voting.finish_vote()
        if result:
            print(f"Winner: {result.winning_option.text}")
    """
    
    def __init__(self, event_system: Optional[EventSystem] = None):
        """
        Initialize the voting system.
        
        Args:
            event_system: Optional event system for emitting voting events
        """
        self._events = event_system
        self._options: List[VoteOption] = []
        self._votes: Dict[str, int] = {}
        self._expected_voters: List[str] = []
        self._tie_breaker: TieBreaker = TieBreaker.RANDOM
        self._is_active: bool = False
        self._min_votes: int = 1
    
    @property
    def is_active(self) -> bool:
        """Check if a vote is currently active."""
        return self._is_active
    
    @property
    def options(self) -> List[VoteOption]:
        """Get the current voting options."""
        return self._options.copy()
    
    @property
    def votes(self) -> Dict[str, int]:
        """Get the current votes cast."""
        return self._votes.copy()
    
    def start_vote(self, options: List[Dict[str, Any]], 
                   voter_names: List[str],
                   tie_breaker: TieBreaker = TieBreaker.RANDOM,
                   min_votes: int = 1) -> bool:
        """
        Start a new voting session.
        
        Args:
            options: List of option dictionaries with 'text' and optional 'effect', 'scene'
            voter_names: List of expected voter names
            tie_breaker: Method for breaking ties
            min_votes: Minimum votes required for the vote to be valid
            
        Returns:
            True if vote started successfully
        """
        if not options or not voter_names:
            return False
        
        self._options = [
            VoteOption(
                index=i,
                text=opt.get('text', f'Option {i+1}'),
                effect=opt.get('effect'),
                next_scene=opt.get('scene') or opt.get('next_scene')
            )
            for i, opt in enumerate(options)
        ]
        
        self._votes = {}
        self._expected_voters = list(voter_names)
        self._tie_breaker = tie_breaker
        self._min_votes = min_votes
        self._is_active = True
        
        if self._events:
            self._events.emit(EventType.VOTE_STARTED, {
                'options': [o.text for o in self._options],
                'voters': voter_names
            })
        
        return True
    
    def start_vote_from_story(self, voting_system: Dict[str, Any],
                              voter_names: List[str]) -> bool:
        """
        Start a vote from a story voting_system definition.
        
        Args:
            voting_system: Dictionary from story with 'options' and 'tie_breaker'
            voter_names: List of voter names
            
        Returns:
            True if vote started successfully
        """
        options = voting_system.get('options', [])
        tie_breaker_str = voting_system.get('tie_breaker', 'random')
        
        tie_breaker = TieBreaker.RANDOM
        if tie_breaker_str == 'first':
            tie_breaker = TieBreaker.FIRST
        elif tie_breaker_str == 'revote':
            tie_breaker = TieBreaker.REVOTE
        
        return self.start_vote(options, voter_names, tie_breaker)
    
    def cast_vote(self, voter_name: str, option_index: int) -> bool:
        """
        Cast a vote.
        
        Args:
            voter_name: Name of the voter
            option_index: Index of the option being voted for
            
        Returns:
            True if vote was cast successfully
        """
        if not self._is_active:
            return False
        
        if option_index < 0 or option_index >= len(self._options):
            return False
        
        # Allow votes from anyone, not just expected voters
        self._votes[voter_name] = option_index
        
        if self._events:
            self._events.emit(EventType.VOTE_CAST, {
                'voter': voter_name,
                'option': option_index,
                'option_text': self._options[option_index].text
            })
        
        return True
    
    def get_remaining_voters(self) -> List[str]:
        """
        Get list of voters who haven't voted yet.
        
        Returns:
            List of voter names who haven't cast a vote
        """
        return [name for name in self._expected_voters if name not in self._votes]
    
    def has_all_votes(self) -> bool:
        """
        Check if all expected voters have voted.
        
        Returns:
            True if all expected voters have cast their votes
        """
        return len(self.get_remaining_voters()) == 0
    
    def count_votes(self) -> Dict[int, int]:
        """
        Count the current votes.
        
        Returns:
            Dictionary mapping option index to vote count
        """
        counts = {i: 0 for i in range(len(self._options))}
        for option_index in self._votes.values():
            counts[option_index] = counts.get(option_index, 0) + 1
        return counts
    
    def finish_vote(self, force: bool = False) -> Optional[VoteResult]:
        """
        Finish the voting session and determine the winner.
        
        Args:
            force: If True, finish even if not all votes are in
            
        Returns:
            VoteResult with the winning option, or None if vote invalid
        """
        if not self._is_active:
            return None
        
        if not force and not self.has_all_votes():
            return None
        
        if len(self._votes) < self._min_votes:
            return None
        
        vote_counts = self.count_votes()
        max_votes = max(vote_counts.values())
        
        # Find winners (options with max votes)
        winners = [idx for idx, count in vote_counts.items() if count == max_votes]
        
        was_tie = len(winners) > 1
        tie_broken_by = None
        
        if was_tie:
            if self._tie_breaker == TieBreaker.RANDOM:
                winning_index = random.choice(winners)
                tie_broken_by = TieBreaker.RANDOM
            elif self._tie_breaker == TieBreaker.FIRST:
                winning_index = winners[0]
                tie_broken_by = TieBreaker.FIRST
            else:
                # For REVOTE, return the first winner but indicate revote needed
                winning_index = winners[0]
                tie_broken_by = TieBreaker.REVOTE
        else:
            winning_index = winners[0]
        
        winning_option = self._options[winning_index]
        
        result = VoteResult(
            winning_option=winning_option,
            vote_counts=vote_counts,
            total_votes=len(self._votes),
            was_tie=was_tie,
            tie_broken_by=tie_broken_by
        )
        
        self._is_active = False
        
        if self._events:
            self._events.emit(EventType.VOTE_COMPLETED, {
                'winning_option': winning_option.text,
                'winning_index': winning_index,
                'vote_counts': vote_counts,
                'was_tie': was_tie
            })
        
        return result
    
    def cancel_vote(self) -> None:
        """Cancel the current voting session."""
        self._is_active = False
        self._options = []
        self._votes = {}
        self._expected_voters = []


class RequiresVoteSystem:
    """
    Handles 'requires_vote' type decisions where agreement is needed.
    
    Unlike the main VotingSystem which picks between options,
    this system requires a minimum number of players to agree
    (vote yes) for success.
    """
    
    def __init__(self, event_system: Optional[EventSystem] = None):
        """
        Initialize the requires_vote system.
        
        Args:
            event_system: Optional event system for emitting events
        """
        self._events = event_system
        self._votes: Dict[str, bool] = {}
        self._expected_voters: List[str] = []
        self._min_agreement: int = 1
        self._success_scene: str = "end"
        self._failure_scene: str = "end"
        self._is_active: bool = False
    
    @property
    def is_active(self) -> bool:
        """Check if a vote is currently active."""
        return self._is_active
    
    def start_vote(self, voter_names: List[str],
                   min_agreement: int,
                   success_scene: str = "end",
                   failure_scene: str = "end") -> bool:
        """
        Start a requires_vote session.
        
        Args:
            voter_names: List of expected voter names
            min_agreement: Minimum number of 'yes' votes needed
            success_scene: Scene to go to on success
            failure_scene: Scene to go to on failure
            
        Returns:
            True if vote started successfully
        """
        if not voter_names:
            return False
        
        self._votes = {}
        self._expected_voters = list(voter_names)
        self._min_agreement = min(min_agreement, len(voter_names))
        self._success_scene = success_scene
        self._failure_scene = failure_scene
        self._is_active = True
        
        return True
    
    def start_from_story(self, requires_vote: Dict[str, Any],
                         voter_names: List[str]) -> bool:
        """
        Start from a story requires_vote definition.
        
        Args:
            requires_vote: Dictionary from story
            voter_names: List of voter names
            
        Returns:
            True if started successfully
        """
        min_players = requires_vote.get('min_players', len(voter_names))
        success_scene = requires_vote.get('success_scene', 'end')
        failure_scene = requires_vote.get('failure_scene', 'end')
        
        return self.start_vote(voter_names, min_players, success_scene, failure_scene)
    
    def cast_vote(self, voter_name: str, agrees: bool) -> bool:
        """
        Cast an agreement vote.
        
        Args:
            voter_name: Name of the voter
            agrees: True for yes, False for no
            
        Returns:
            True if vote was cast successfully
        """
        if not self._is_active:
            return False
        
        self._votes[voter_name] = agrees
        return True
    
    def get_remaining_voters(self) -> List[str]:
        """Get list of voters who haven't voted yet."""
        return [name for name in self._expected_voters if name not in self._votes]
    
    def has_all_votes(self) -> bool:
        """Check if all expected voters have voted."""
        return len(self.get_remaining_voters()) == 0
    
    def finish_vote(self, force: bool = False) -> Optional[Dict[str, Any]]:
        """
        Finish the voting session and determine outcome.
        
        Args:
            force: If True, finish even if not all votes are in
            
        Returns:
            Dictionary with 'success', 'scene', 'agreement_count', etc.
        """
        if not self._is_active:
            return None
        
        if not force and not self.has_all_votes():
            return None
        
        agreement_count = sum(1 for v in self._votes.values() if v)
        success = agreement_count >= self._min_agreement
        
        result = {
            'success': success,
            'scene': self._success_scene if success else self._failure_scene,
            'agreement_count': agreement_count,
            'total_votes': len(self._votes),
            'min_required': self._min_agreement
        }
        
        self._is_active = False
        
        if self._events:
            self._events.emit(EventType.VOTE_COMPLETED, result)
        
        return result
    
    def cancel_vote(self) -> None:
        """Cancel the current voting session."""
        self._is_active = False
        self._votes = {}
        self._expected_voters = []

