#!/usr/bin/env python3
"""
Json2RPGDesu - Main entry point.

A Kawaii Interactive Anime-Inspired RPG Engine.

Usage:
    python main.py                      # Start game with default settings
    python main.py --story mygame.json  # Use custom story file
    python main.py --validate story.json # Validate story file format
    python main.py --help               # Show all commands
"""

import sys
import os
import argparse

# Fix Windows console encoding for Unicode characters
if sys.platform == 'win32':
    os.system('chcp 65001 > nul 2>&1')
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except (AttributeError, OSError):
        pass

__version__ = "2.0.0"


def create_parser() -> argparse.ArgumentParser:
    """Create the argument parser with all CLI options."""
    parser = argparse.ArgumentParser(
        prog='Json2RPGDesu',
        description='✧･ﾟ: *✧ Json2RPGDesu - A Kawaii RPG Engine ✧*:･ﾟ✧',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                          Start game with defaults
  python main.py --story adventure.json   Use custom story file
  python main.py --players 2              Play with 2 players
  python main.py --validate story.json    Check if story file is valid
  python main.py --list-scenes story.json Show all scenes in story
  python main.py --difficulty hard        Set game difficulty
  python main.py --ink                    Use cyberpunk neon UI (Node.js)

(ﾉ◕ヮ◕)ﾉ*:･ﾟ✧ Happy adventuring! ✧･ﾟ:*ヽ(◕ヮ◕ヽ)
"""
    )
    
    # Game options
    parser.add_argument(
        '--story', '-s',
        metavar='FILE',
        default='story.json',
        help='Path to the story JSON file (default: story.json)'
    )
    
    parser.add_argument(
        '--players', '-p',
        type=int,
        choices=[1, 2, 3, 4],
        default=4,
        help='Number of players (1-4, default: 4)'
    )
    
    parser.add_argument(
        '--difficulty', '-d',
        choices=['easy', 'normal', 'hard', 'nightmare'],
        default='normal',
        help='Game difficulty (default: normal)'
    )
    
    parser.add_argument(
        '--no-animations',
        action='store_true',
        help='Disable animations for faster gameplay'
    )
    
    parser.add_argument(
        '--legacy',
        action='store_true',
        help='Use legacy terminal renderer (colorama-based)'
    )
    
    parser.add_argument(
        '--ink',
        action='store_true',
        help='Use React Ink UI (80s cyberpunk neon style, requires Node.js)'
    )
    
    # Utility commands
    parser.add_argument(
        '--validate', '-v',
        metavar='FILE',
        nargs='?',
        const='story.json',
        help='Validate a story JSON file without starting the game'
    )
    
    parser.add_argument(
        '--list-scenes', '-l',
        metavar='FILE',
        nargs='?',
        const='story.json',
        help='List all scenes in a story file'
    )
    
    parser.add_argument(
        '--version',
        action='version',
        version=f'%(prog)s {__version__}'
    )
    
    return parser


def validate_story_file(filepath: str, verbose: bool = True) -> bool:
    """
    Validate a story JSON file.
    
    Args:
        filepath: Path to the story file
        verbose: Whether to print detailed output
        
    Returns:
        True if valid, False otherwise
    """
    import json
    
    # Direct validation without importing game modules to avoid circular imports
    if verbose:
        print(f"\n✧ Validating: {filepath}")
        print("─" * 50)
    
    # Check if file exists
    if not os.path.exists(filepath):
        if verbose:
            print(f"✗ File not found: {filepath}")
        return False
    
    # Try to load JSON
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        if verbose:
            print(f"✗ Invalid JSON: {e}")
        return False
    except Exception as e:
        if verbose:
            print(f"✗ Error reading file: {e}")
        return False
    
    if verbose:
        print(f"✓ JSON syntax is valid")
    
    # Validate structure
    errors = []
    
    if not isinstance(data, dict):
        errors.append("Story must be a JSON object/dictionary")
    else:
        # Check for start scene
        if 'start' not in data:
            errors.append("Missing required 'start' scene")
        
        # Get all scene IDs
        scene_ids = set(data.keys()) - {'config'}
        
        # Validate scenes
        for scene_id, scene in data.items():
            if scene_id == 'config':
                continue
            
            if not isinstance(scene, dict):
                errors.append(f"Scene '{scene_id}' must be a dictionary")
                continue
            
            # Check choices references
            choices = scene.get('choices', [])
            for i, choice in enumerate(choices):
                if isinstance(choice, dict):
                    # Check next_scene reference
                    next_scene = choice.get('next_scene')
                    if next_scene and next_scene not in scene_ids and next_scene != 'end':
                        errors.append(
                            f"Scene '{scene_id}' choice {i+1}: references unknown scene '{next_scene}'"
                        )
                    
                    # Check combat success/failure
                    if 'combat' in choice:
                        success = choice.get('success')
                        failure = choice.get('failure')
                        if success and success not in scene_ids and success != 'end':
                            errors.append(
                                f"Scene '{scene_id}' combat: success references unknown scene '{success}'"
                            )
                        if failure and failure not in scene_ids and failure != 'end':
                            errors.append(
                                f"Scene '{scene_id}' combat: failure references unknown scene '{failure}'"
                            )
                    
                    # Check voting_system scene references
                    voting = choice.get('voting_system', {})
                    if voting:
                        for opt in voting.get('options', []):
                            opt_scene = opt.get('scene')
                            if opt_scene and opt_scene not in scene_ids and opt_scene != 'end':
                                errors.append(
                                    f"Scene '{scene_id}' voting: references unknown scene '{opt_scene}'"
                                )
                    
                    # Check requires_vote scene references
                    req_vote = choice.get('requires_vote', {})
                    if req_vote:
                        for key in ['success_scene', 'failure_scene']:
                            vote_scene = req_vote.get(key)
                            if vote_scene and vote_scene not in scene_ids and vote_scene != 'end':
                                errors.append(
                                    f"Scene '{scene_id}' requires_vote: {key} references unknown scene '{vote_scene}'"
                                )
    
    if errors:
        if verbose:
            print(f"✗ Found {len(errors)} validation error(s):")
            for error in errors:
                print(f"  └─ {error}")
        return False
    
    if verbose:
        print(f"✓ Story structure is valid!")
        
        # Show stats
        scenes = [k for k in data.keys() if k != 'config']
        
        print(f"\n📊 Story Statistics:")
        print(f"  ├─ Total scenes: {len(scenes)}")
        print(f"  ├─ Has 'start' scene: ✓")
        
        # Count choice types
        combat_count = 0
        voting_count = 0
        simple_count = 0
        
        for scene_id, scene in data.items():
            if scene_id == 'config':
                continue
            choices = scene.get('choices', [])
            for choice in choices:
                if isinstance(choice, dict):
                    if 'combat' in choice:
                        combat_count += 1
                    elif 'voting_system' in choice or 'requires_vote' in choice:
                        voting_count += 1
                    else:
                        simple_count += 1
        
        print(f"  ├─ Combat encounters: {combat_count}")
        print(f"  ├─ Voting sequences: {voting_count}")
        print(f"  └─ Simple choices: {simple_count}")
        
        # Show colors config if present
        colors = data.get('config', {}).get('colors', {})
        if colors:
            print(f"\n🎨 Color Configuration:")
            for name, value in list(colors.items())[:5]:
                print(f"  ├─ {name}: {value}")
            if len(colors) > 5:
                print(f"  └─ ... and {len(colors) - 5} more")
        
        print(f"\n✧ Validation complete! File is ready to play.")
    
    return True


def _validate_story_file_old(filepath: str, verbose: bool = True) -> bool:
    """Old validation using StoryLoader (kept for reference)."""
    from game.story.loader import StoryLoader
    
    if verbose:
        print(f"\n✧ Validating: {filepath}")
        print("─" * 50)
    
    loader = StoryLoader()
    success, data = loader.load(filepath)
    
    if not success:
        if verbose:
            print(f"✗ Failed to load file!")
            for error in loader.validation_errors:
                print(f"  └─ {error}")
        return False
    
    if verbose:
        print(f"✓ File loaded successfully")
        print(f"  └─ Found {loader.get_scene_count()} scenes")
    
    # Validate structure
    is_valid = loader.validate()
    
    if is_valid:
        if verbose:
            print(f"✓ Story structure is valid!")
            
            # Show some stats
            scenes = loader.get_all_scene_ids()
            has_start = 'start' in scenes
            has_end = 'end' in data or any(
                'end' in str(scene) for scene in data.values()
            )
            
            print(f"\n📊 Story Statistics:")
            print(f"  ├─ Total scenes: {len(scenes)}")
            print(f"  ├─ Has 'start' scene: {'✓' if has_start else '✗'}")
            print(f"  ├─ References 'end': {'✓' if has_end else '?'}")
            
            # Count choice types
            combat_count = 0
            voting_count = 0
            simple_count = 0
            
            for scene_id, scene in data.items():
                if scene_id == 'config':
                    continue
                choices = scene.get('choices', [])
                for choice in choices:
                    if isinstance(choice, dict):
                        if 'combat' in choice:
                            combat_count += 1
                        elif 'voting_system' in choice or 'requires_vote' in choice:
                            voting_count += 1
                        else:
                            simple_count += 1
            
            print(f"  ├─ Combat encounters: {combat_count}")
            print(f"  ├─ Voting sequences: {voting_count}")
            print(f"  └─ Simple choices: {simple_count}")
            
            # Show colors config if present
            colors = loader.get_colors_config()
            if colors:
                print(f"\n🎨 Color Configuration:")
                for name, value in colors.items():
                    print(f"  ├─ {name}: {value}")
            
            print(f"\n✧ Validation complete! File is ready to play.")
    else:
        if verbose:
            print(f"✗ Validation errors found:")
            for error in loader.validation_errors:
                print(f"  └─ {error}")
    
    return is_valid


def list_scenes(filepath: str) -> bool:
    """
    List all scenes in a story file.
    
    Args:
        filepath: Path to the story file
        
    Returns:
        True if successful, False otherwise
    """
    import json
    
    print(f"\n✧ Scenes in: {filepath}")
    print("═" * 60)
    
    # Check if file exists
    if not os.path.exists(filepath):
        print(f"✗ File not found: {filepath}")
        return False
    
    # Try to load JSON
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        print(f"✗ Invalid JSON: {e}")
        return False
    except Exception as e:
        print(f"✗ Error reading file: {e}")
        return False
    
    scenes = [k for k in data.keys() if k != 'config']
    
    for i, scene_id in enumerate(scenes, 1):
        scene = data.get(scene_id, {})
        
        # Get title
        title = scene.get('title', scene_id)
        
        # Get description preview
        desc = scene.get('description', {})
        if isinstance(desc, dict):
            text = desc.get('text', '')[:50]
        else:
            text = str(desc)[:50]
        text = text.replace('\n', ' ').strip()
        if len(text) >= 50:
            text = text[:47] + "..."
        
        # Count choices
        choices = scene.get('choices', [])
        choice_count = len(choices)
        
        # Determine scene type
        scene_type = "📖"  # Default: narrative
        for choice in choices:
            if isinstance(choice, dict):
                if 'combat' in choice:
                    scene_type = "⚔️"
                    break
                elif 'voting_system' in choice:
                    scene_type = "🗳️"
                    break
                elif 'requires_vote' in choice:
                    scene_type = "🤝"
                    break
        
        # Print scene info
        print(f"\n{scene_type} [{scene_id}]")
        print(f"   Title: {title}")
        if text:
            print(f"   Preview: {text}")
        print(f"   Choices: {choice_count}")
    
    print(f"\n{'═' * 60}")
    print(f"Total: {len(scenes)} scenes")
    print(f"\nLegend: 📖 Story | ⚔️ Combat | 🗳️ Vote | 🤝 Group Decision")
    
    return True


def run_game(args: argparse.Namespace) -> None:
    """
    Run the game with the specified options.
    
    Args:
        args: Parsed command line arguments
    """
    from game.core.config import ConfigManager, Difficulty
    
    # Configure the game
    config_manager = ConfigManager()
    config = config_manager.get_config()
    
    # Set story file
    config.story_file = args.story
    
    # Set player count
    config.player.max_players = args.players
    
    # Set difficulty
    difficulty_map = {
        'easy': Difficulty.EASY,
        'normal': Difficulty.NORMAL,
        'hard': Difficulty.HARD,
        'nightmare': Difficulty.NIGHTMARE
    }
    config_manager.apply_difficulty(difficulty_map[args.difficulty])
    
    # Set animation preference
    config.ui.enable_animations = not args.no_animations
    
    config_manager.set_config(config)
    
    if args.legacy:
        # Use legacy engine
        print("Running legacy engine...")
        from game_engine import Game
        game = Game()
        game.run()
    elif args.ink:
        # Use React Ink cyberpunk neon UI
        print("✧･ﾟ: *✧ Starting Cyberpunk Neon UI... ✧*:･ﾟ✧")
        from game.core import GameEngine
        from game.ui.ink_renderer import InkRenderer
        
        ui = InkRenderer(config_manager)
        engine = GameEngine(ui=ui, config_manager=config_manager)
        engine.run()
    else:
        # Use new modular engine with Rich UI
        from game.core import GameEngine
        from game.ui.terminal.rich_renderer import RichRenderer
        
        ui = RichRenderer(config_manager)
        engine = GameEngine(ui=ui, config_manager=config_manager)
        engine.run()


def run_legacy_engine() -> None:
    """Run the game using the legacy engine."""
    from game_engine import Game
    game = Game()
    game.run()


def main() -> int:
    """
    Main entry point.
    
    Returns:
        Exit code (0 for success, 1 for error)
    """
    parser = create_parser()
    args = parser.parse_args()
    
    try:
        # Handle utility commands first
        if args.validate:
            success = validate_story_file(args.validate)
            return 0 if success else 1
        
        if args.list_scenes:
            success = list_scenes(args.list_scenes)
            return 0 if success else 1
        
        # Run the game
        run_game(args)
        return 0
        
    except KeyboardInterrupt:
        print("\n\n(｡•́︿•̀｡) Game interrupted. Goodbye!")
        return 0
    except Exception as e:
        print(f"\n✗ Error: {e}")
        if '--legacy' not in sys.argv:
            print("Tip: Try running with --legacy flag if issues persist")
        return 1


if __name__ == "__main__":
    sys.exit(main())
