"""
Main game engine - thin coordinator for all game systems.

This module provides the main GameEngine class that orchestrates
all game components without containing game logic itself.
"""

from typing import Optional, List, Dict, Any
import sys

from game.core.events import EventSystem, EventType
from game.core.state import GameState, GamePhase
from game.core.config import ConfigManager
from game.entities.player import Player
from game.entities.enemy import Enemy
from game.systems.combat import CombatSystem, CombatAction
from game.systems.voting import VotingSystem, RequiresVoteSystem
from game.systems.effects import EffectSystem
from game.story.loader import StoryLoader
from game.story.scene import SceneManager
from game.story.choices import ChoiceHandler, Choice
from game.ui.base import UIInterface
from game.ui.terminal.rich_renderer import RichRenderer
from game.persistence.save_manager import SaveManager


class GameEngine:
    """
    Main game engine that coordinates all game systems.
    
    This is a thin coordinator that delegates to specialized systems:
    - EventSystem for inter-component communication
    - GameState for centralized state management
    - CombatSystem for battle mechanics
    - VotingSystem for group decisions
    - SceneManager for story progression
    - UIInterface for display (swappable)
    - SaveManager for persistence
    
    Example:
        engine = GameEngine()
        engine.run()  # Start the game
    """
    
    def __init__(self, ui: Optional[UIInterface] = None,
                 config_manager: Optional[ConfigManager] = None):
        """
        Initialize the game engine.
        
        Args:
            ui: UI implementation (defaults to TerminalRenderer)
            config_manager: Configuration manager (defaults to new instance)
        """
        # Core infrastructure
        self._events = EventSystem()
        self._config = config_manager or ConfigManager()
        self._state = GameState()
        
        # UI layer - use Rich renderer by default for beautiful UI
        self._ui = ui or RichRenderer(self._config)
        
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
        
        # Subscribe to events
        self._setup_event_handlers()
    
    def _setup_event_handlers(self) -> None:
        """Set up event subscriptions."""
        # These handlers can be used for logging, achievements, etc.
        pass
    
    # --- Game Flow ---
    
    def run(self) -> None:
        """Main game loop."""
        while True:
            if not self._display_main_menu():
                continue
            
            self._play_game()
            
            # After game ends, reset state
            self._reset_game_state()
    
    def _display_main_menu(self) -> bool:
        """
        Display and handle main menu.
        
        Returns:
            True if a new game should start, False to show menu again
        """
        while True:
            self._ui.display_title_screen()
            
            menu_options = [
                {"title": "New Game", "description": "Start a new kawaii adventure!"},
                {"title": "Load Game", "description": "Load your previous journey"},
                {"title": "Settings", "description": "Tweak those kawaii settings (Coming Soon)"},
                {"title": "Credits", "description": "See who made this adorable adventure!"},
                {"title": "Exit", "description": "Goodbye! (｡•́︿•̀｡)"}
            ]
            
            self._ui.display_main_menu(menu_options)
            
            result = self._ui.get_choice_input("Enter your choice (1-5):", 5)
            
            if result.cancelled:
                continue
            
            choice = result.index
            
            if choice == 0:  # New Game
                self._ui.loading_animation("Starting kawaii new game", 2)
                if self._start_new_game():
                    return True
                # If new game failed, stay in menu loop (don't return False)
                continue
            elif choice == 1:  # Load Game
                if self._load_game_menu():
                    return True
                # Stay in menu if load failed or cancelled
                continue
            elif choice == 2:  # Settings
                self._ui.display_message("Settings feature coming soon!", "warning")
                self._ui.wait_for_continue()
            elif choice == 3:  # Credits
                self._ui.display_credits()
                self._ui.wait_for_continue()
            elif choice == 4:  # Exit
                self._ui.display_message("Thanks for playing!", "info")
                sys.exit()
    
    def _start_new_game(self) -> bool:
        """
        Start a new game.
        
        Returns:
            True if game started successfully
        """
        # Load story
        success, story_data = self._story_loader.load(self._config.get_config().story_file)
        if not success:
            self._ui.display_message("Failed to load story file!", "error")
            self._ui.wait_for_continue()
            return False
        
        # Initialize scene manager
        self._scene_manager = SceneManager(story_data, self._events)
        
        # Set up colors from story config
        colors = self._story_loader.get_colors_config()
        self._ui.set_colors(colors)
        
        # Initialize players
        self._initialize_players()
        
        # Set game phase
        self._state.phase = GamePhase.STORY
        
        return True
    
    def _initialize_players(self) -> None:
        """Initialize player characters."""
        num_players = self._config.player.max_players
        
        self._ui.display_message("Let's name our brave heroes!", "info")
        
        for i in range(num_players):
            while True:
                result = self._ui.get_text_input(f"Enter name for Player {i+1}:")
                name = result.value.strip()
                
                if result.cancelled:
                    name = f"Player{i+1}"
                
                if name and not self._state.get_player(name):
                    player = Player(name)
                    self._state.add_player(player)
                    self._ui.display_message(f"{name} is ready for adventure!", "success")
                    break
                
                self._ui.display_message("Please enter a unique, non-empty name...", "warning")
        
        # Set up choice handler placeholders
        placeholders = self._choice_handler.build_placeholder_dict(
            self._state.players, 
            self._state.current_player_index
        )
        self._choice_handler.set_placeholder_values(placeholders)
    
    def _play_game(self) -> None:
        """Main gameplay loop."""
        while not self._scene_manager.is_at_end() and self._state.any_player_alive():
            # Get current scene
            scene = self._scene_manager.get_current_scene()
            if not scene:
                break
            
            # Mark scene as visited
            self._scene_manager.mark_visited()
            
            # Display scene
            self._ui.display_scene(scene, self._state.players)
            self._ui.display_progress_bar(self._scene_manager.calculate_progress())
            
            # Handle scene based on available choices
            if not scene.has_choices():
                self._scene_manager.transition_to('end')
                continue
            
            # Get choices
            scene_data = self._scene_manager.get_scene_raw_data(scene.scene_id)
            choices = self._choice_handler.get_choices(scene_data)
            
            # Handle special choice types
            first_choice = choices[0] if choices else None
            
            if first_choice and first_choice.is_voting():
                self._handle_voting(first_choice.voting_system)
            elif first_choice and first_choice.is_requires_vote():
                self._handle_requires_vote(first_choice.requires_vote)
            else:
                self._handle_player_choice(scene, choices)
        
        # Game ended
        self._show_end_screen()
    
    def _handle_player_choice(self, scene, choices: List[Choice]) -> None:
        """Handle a player making a choice."""
        current_player = self._state.current_player
        
        self._ui.display_message(f"{current_player.name}'s turn to decide!", "info")
        
        # Display choices
        choice_texts = [
            self._choice_handler.get_choice_text(c) for c in choices
        ]
        self._ui.display_choices(choice_texts)
        
        # Get player input
        while True:
            result = self._ui.get_choice_input(
                f"{current_player.name}, make your choice (enter number):",
                len(choices)
            )
            
            if result.cancelled:
                continue
            
            if self._choice_handler.validate_choice(result.index, choices):
                break
            
            self._ui.display_message("Invalid choice! Try again.", "error")
        
        selected_choice = choices[result.index]
        
        # Process the choice
        choice_result = self._choice_handler.process_choice(
            selected_choice, current_player
        )
        
        # Handle different choice types
        if choice_result['type'] == 'combat':
            self._handle_combat(choice_result)
        elif choice_result['type'] == 'voting':
            self._handle_voting(choice_result['voting_system'])
        elif choice_result['type'] == 'requires_vote':
            self._handle_requires_vote(choice_result['requires_vote'])
        else:
            # Simple transition
            self._scene_manager.transition_to(choice_result['next_scene'])
        
        # Advance to next player
        self._state.next_player()
        
        # Update placeholders
        placeholders = self._choice_handler.build_placeholder_dict(
            self._state.players,
            self._state.current_player_index
        )
        self._choice_handler.set_placeholder_values(placeholders)
    
    def _handle_combat(self, choice_result: Dict[str, Any]) -> None:
        """Handle a combat encounter."""
        combat_data = choice_result['combat']
        enemy = Enemy.from_combat_dict(combat_data)
        
        # Start combat
        self._combat.start_combat(self._state.players, [enemy])
        
        # Combat loop
        while self._combat.is_active():
            victory = self._combat.check_victory()
            if victory is not None:
                break
            
            # Display combat state
            self._ui.display_combat_state(
                enemy.name,
                enemy.health,
                enemy.max_health,
                self._state.players,
                self._combat.combat_log
            )
            
            # Player turn
            current_player = self._combat.get_current_player()
            if current_player and current_player.is_alive:
                action = self._get_player_combat_action(current_player)
                result = self._combat.execute_action(
                    current_player, 
                    action,
                    enemy
                )
                
                # Animate
                if action == CombatAction.ATTACK:
                    self._ui.animate_attack(
                        current_player.name,
                        enemy.name,
                        result.damage
                    )
                
                self._ui.pause(self._config.ui.message_pause_duration)
                
                # Check if enemy defeated
                if not enemy.is_alive:
                    break
                
                # Enemy turn
                enemy_result = self._combat.execute_enemy_turn(enemy, current_player)
                self._ui.animate_attack(
                    enemy.name,
                    current_player.name,
                    enemy_result.damage
                )
                self._ui.pause(self._config.ui.message_pause_duration)
            
            self._combat.advance_turn()
        
        # End combat
        victory = self._combat.check_victory()
        self._combat.end_combat(victory or False)
        
        # Transition to appropriate scene
        if victory:
            self._ui.display_message(f"{enemy.name} defeated!", "success")
            self._scene_manager.transition_to(
                choice_result.get('success_scene', 'end')
            )
        else:
            self._ui.display_message("The party has been defeated...", "error")
            self._scene_manager.transition_to(
                choice_result.get('failure_scene', 'end')
            )
        
        self._ui.wait_for_continue()
    
    def _get_player_combat_action(self, player: Player) -> CombatAction:
        """Get a player's combat action."""
        actions = [
            {"name": "Attack (A)", "description": "Launch a daring strike!"},
            {"name": "Defend (D)", "description": "Brace yourself for impact!"},
            {"name": "Heal (H)", "description": "Take a soothing potion!"},
            {"name": "Special (S)", "description": "Unleash your hidden power!"}
        ]
        
        result = self._ui.get_combat_action(player.name, actions)
        
        return self._combat.get_action_from_string(result.value)
    
    def _handle_voting(self, voting_system: Dict[str, Any]) -> None:
        """Handle a voting sequence."""
        voter_names = [p.name for p in self._state.players]
        self._voting.start_vote_from_story(voting_system, voter_names)
        
        self._ui.display_message("A vote is required among players.", "info")
        
        # Display options
        options = voting_system.get('options', [])
        choice_texts = [
            self._choice_handler.replace_placeholders(opt.get('text', ''))
            for opt in options
        ]
        self._ui.display_choices(choice_texts)
        
        # Collect votes
        for player in self._state.players:
            result = self._ui.get_choice_input(
                f"{player.name}, please vote (enter number):",
                len(options)
            )
            
            if not result.cancelled:
                self._voting.cast_vote(player.name, result.index)
        
        # Finish voting
        vote_result = self._voting.finish_vote(force=True)
        
        if vote_result:
            winning_text = self._choice_handler.replace_placeholders(
                vote_result.winning_option.text
            )
            self._ui.display_message(
                f"The group has decided to: {winning_text}",
                "success"
            )
            
            # Apply effect if any
            if vote_result.winning_option.effect:
                for player in self._state.players:
                    self._effects.apply_dict_effect(
                        player,
                        vote_result.winning_option.effect
                    )
            
            # Transition
            next_scene = vote_result.winning_option.next_scene or 'end'
            self._scene_manager.transition_to(next_scene)
        
        self._ui.wait_for_continue()
    
    def _handle_requires_vote(self, requires_vote: Dict[str, Any]) -> None:
        """Handle a requires_vote decision."""
        voter_names = [p.name for p in self._state.players]
        self._requires_vote.start_from_story(requires_vote, voter_names)
        
        min_players = requires_vote.get('min_players', len(self._state.players))
        self._ui.display_message(
            f"A group decision is needed. At least {min_players} players must agree.",
            "info"
        )
        
        # Collect votes
        for player in self._state.players:
            agrees = self._ui.get_yes_no_input(f"{player.name}, do you agree?")
            self._requires_vote.cast_vote(player.name, agrees)
        
        # Finish voting
        vote_result = self._requires_vote.finish_vote(force=True)
        
        if vote_result:
            if vote_result['success']:
                self._ui.display_message("Decision successful! Moving on!", "success")
            else:
                self._ui.display_message(
                    "Not enough agreement. Alternate path chosen.",
                    "warning"
                )
            
            self._scene_manager.transition_to(vote_result['scene'])
        
        self._ui.wait_for_continue()
    
    def _show_end_screen(self) -> None:
        """Show the game ending screen."""
        if not self._state.any_player_alive():
            self._ui.display_message(
                "Game Over - All players have fallen!",
                "error"
            )
        else:
            self._ui.display_message(
                "Congratulations - You've completed the adventure!",
                "success"
            )
        
        self._ui.wait_for_continue()
    
    def _reset_game_state(self) -> None:
        """Reset all game state for a new game."""
        self._state.reset()
        if self._scene_manager:
            self._scene_manager.reset()
        self._combat.end_combat()
        self._voting.cancel_vote()
        self._requires_vote.cancel_vote()
    
    # --- Save/Load ---
    
    def _load_game_menu(self) -> bool:
        """
        Display load game menu.
        
        Returns:
            True if a game was loaded successfully
        """
        saves = self._save_manager.list_saves()
        
        if not saves:
            self._ui.display_message("No saved games found!", "warning")
            self._ui.wait_for_continue()
            return False
        
        self._ui.display_message("Available Saves:", "info")
        
        for save in saves:
            self._ui.display_message(
                f"Slot {save['slot']}: {save['timestamp']}",
                "info"
            )
        
        result = self._ui.get_choice_input(
            "Enter slot number to load (0 to cancel):",
            len(saves) + 1
        )
        
        if result.cancelled or result.index == 0:
            return False
        
        slot = result.index
        game_data = self._save_manager.load_game(slot)
        
        if game_data:
            self._restore_game_state(game_data)
            self._ui.display_message("Game loaded!", "success")
            return True
        else:
            self._ui.display_message("Failed to load game!", "error")
            return False
    
    def _restore_game_state(self, game_data: Dict[str, Any]) -> None:
        """Restore game state from save data."""
        # Load story first
        success, story_data = self._story_loader.load(
            self._config.get_config().story_file
        )
        
        if not success:
            return
        
        # Restore players
        self._state.reset()
        for player_data in game_data.get('players', []):
            player = Player.from_dict(player_data)
            self._state.add_player(player)
        
        # Restore scene state
        self._scene_manager = SceneManager(story_data, self._events)
        current_scene = game_data.get('story', {}).get('current_scene', 'start')
        self._scene_manager.transition_to(current_scene)
        
        visited = game_data.get('story', {}).get('scenes_visited', [])
        for scene_id in visited:
            self._scene_manager._scenes_visited.add(scene_id)
        
        self._state.phase = GamePhase.STORY
    
    def save_current_game(self, slot: int = 1) -> bool:
        """
        Save the current game state.
        
        Args:
            slot: Save slot number
            
        Returns:
            True if save was successful
        """
        if not self._state.players:
            return False
        
        game_data = self._state.to_dict()
        
        if self._scene_manager:
            game_data['story'] = {
                'current_scene': self._scene_manager.current_scene_id,
                'scenes_visited': list(self._scene_manager.scenes_visited)
            }
        
        return self._save_manager.save_game(game_data, slot)
    
    # --- Accessors ---
    
    @property
    def state(self) -> GameState:
        """Get the game state."""
        return self._state
    
    @property
    def events(self) -> EventSystem:
        """Get the event system."""
        return self._events
    
    @property
    def config(self) -> ConfigManager:
        """Get the config manager."""
        return self._config

