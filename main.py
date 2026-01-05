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

Multiplayer:
  python main.py multiplayer host                    Host a multiplayer game
  python main.py multiplayer host --port 8765        Host on specific port
  python main.py multiplayer join ABC123 --host 192.168.1.5:8765  Join a game
  python main.py multiplayer resume ABC123           Resume a saved room
  python main.py multiplayer list                    List saved rooms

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
    
    # Multiplayer subcommands
    subparsers = parser.add_subparsers(dest='command', help='Commands')
    
    # Multiplayer parent parser
    mp_parser = subparsers.add_parser(
        'multiplayer',
        help='Multiplayer commands',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    mp_subparsers = mp_parser.add_subparsers(dest='mp_command', help='Multiplayer actions')
    
    # Host command
    host_parser = mp_subparsers.add_parser('host', help='Host a multiplayer game')
    host_parser.add_argument(
        '--port', '-p',
        type=int,
        default=8765,
        help='Port to host on (default: 8765)'
    )
    host_parser.add_argument(
        '--name', '-n',
        default='Host',
        help='Your player name (default: Host)'
    )
    host_parser.add_argument(
        '--max-players', '-m',
        type=int,
        default=8,
        help='Maximum players (default: 8)'
    )
    host_parser.add_argument(
        '--story', '-s',
        default='story.json',
        help='Story file to use (default: story.json)'
    )
    host_parser.add_argument(
        '--private',
        action='store_true',
        help='Create a private room'
    )
    host_parser.add_argument(
        '--password',
        help='Set a room password'
    )
    
    # Join command
    join_parser = mp_subparsers.add_parser('join', help='Join a multiplayer game')
    join_parser.add_argument(
        'code',
        help='Room code to join'
    )
    join_parser.add_argument(
        '--host', '-H',
        default='localhost:8765',
        help='Host address (default: localhost:8765)'
    )
    join_parser.add_argument(
        '--name', '-n',
        required=True,
        help='Your player name'
    )
    join_parser.add_argument(
        '--password',
        help='Room password if required'
    )
    
    # Resume command
    resume_parser = mp_subparsers.add_parser('resume', help='Resume a saved room')
    resume_parser.add_argument(
        'code',
        help='Room code to resume'
    )
    resume_parser.add_argument(
        '--port', '-p',
        type=int,
        default=8765,
        help='Port to host on (default: 8765)'
    )
    
    # List command
    list_parser = mp_subparsers.add_parser('list', help='List saved multiplayer rooms')
    list_parser.add_argument(
        '--all', '-a',
        action='store_true',
        help='Show all rooms including finished ones'
    )
    
    # Info command
    info_parser = mp_subparsers.add_parser('info', help='Show info about a room')
    info_parser.add_argument(
        'code',
        help='Room code to get info about'
    )
    
    # Cleanup command
    cleanup_parser = mp_subparsers.add_parser('cleanup', help='Clean up old room saves')
    cleanup_parser.add_argument(
        '--max-age',
        type=int,
        default=24,
        help='Maximum age in hours (default: 24)'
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


# --- Multiplayer Commands ---

def run_multiplayer_host(args: argparse.Namespace) -> int:
    """
    Host a multiplayer game.
    
    Args:
        args: Parsed arguments with port, name, etc.
        
    Returns:
        Exit code
    """
    from game.core.config import ConfigManager
    from game.multiplayer import MultiplayerEngine, RoomSettings
    
    print(f"\n✧･ﾟ: *✧ Starting Multiplayer Host ✧*:･ﾟ✧")
    print("─" * 50)
    
    # Configure
    config_manager = ConfigManager()
    config = config_manager.get_config()
    config.story_file = args.story
    config.multiplayer.default_port = args.port
    config.multiplayer.max_players_per_room = args.max_players
    config_manager.set_config(config)
    
    # Create engine and room
    engine = MultiplayerEngine(config_manager)
    
    settings = RoomSettings(
        max_players=args.max_players,
        private=args.private,
        password=args.password,
        story_file=args.story,
    )
    
    room = engine.create_room(args.name, settings)
    
    print(f"\n✓ Room created successfully!")
    print(f"\n📍 Room Code: {room.code}")
    print(f"👤 Host: {args.name}")
    print(f"🔌 Port: {args.port}")
    print(f"👥 Max Players: {args.max_players}")
    print(f"📖 Story: {args.story}")
    if args.private:
        print(f"🔒 Private room")
    if args.password:
        print(f"🔑 Password protected")
    
    print(f"\n─" * 50)
    print(f"Share this code with other players: {room.code}")
    print(f"Other players can join with:")
    print(f"  python main.py multiplayer join {room.code} --host <your_ip>:{args.port} --name <name>")
    print(f"\n─" * 50)
    
    print("\n⚠️  Note: Full WebSocket server not yet implemented.")
    print("    Room has been created and saved. Players can join when server is running.")
    
    # Show room info
    print(f"\n📋 Room Info:")
    print(f"   Status: {room.status.value}")
    print(f"   Players: {room.player_count}/{settings.max_players}")
    for player in room.players:
        host_tag = " (Host)" if player.is_host else ""
        print(f"   - {player.name}{host_tag}")
    
    return 0


def run_multiplayer_join(args: argparse.Namespace) -> int:
    """
    Join a multiplayer game.
    
    Args:
        args: Parsed arguments with code, host, name
        
    Returns:
        Exit code
    """
    print(f"\n✧･ﾟ: *✧ Joining Multiplayer Game ✧*:･ﾟ✧")
    print("─" * 50)
    
    print(f"\n📍 Room Code: {args.code}")
    print(f"🌐 Host: {args.host}")
    print(f"👤 Name: {args.name}")
    
    print("\n⚠️  Note: Full WebSocket client not yet implemented.")
    print("    Connection info has been saved for when client is ready.")
    
    # Save session info for when client is implemented
    from game.multiplayer.reconnection import SessionManager, PlayerSession
    import uuid
    
    session_mgr = SessionManager()
    session = PlayerSession(
        player_id=str(uuid.uuid4())[:8],
        player_name=args.name,
        room_code=args.code.upper(),
        token="",  # Will be set by server
        host=args.host,
        is_host=False,
    )
    session_mgr.save_session(session)
    
    print(f"\n✓ Session saved. Ready to connect when server is available.")
    
    return 0


def run_multiplayer_resume(args: argparse.Namespace) -> int:
    """
    Resume a saved multiplayer room.
    
    Args:
        args: Parsed arguments with code, port
        
    Returns:
        Exit code
    """
    from game.persistence.save_manager import SaveManager
    
    print(f"\n✧･ﾟ: *✧ Resuming Multiplayer Room ✧*:･ﾟ✧")
    print("─" * 50)
    
    save_mgr = SaveManager()
    room_data = save_mgr.load_room(args.code.upper())
    
    if not room_data:
        print(f"\n✗ Room {args.code} not found in saved rooms.")
        print("  Use 'python main.py multiplayer list' to see available rooms.")
        return 1
    
    print(f"\n✓ Room {args.code} found!")
    print(f"\n📋 Room Info:")
    print(f"   Saved: {room_data.get('timestamp', 'Unknown')}")
    
    rd = room_data.get('room_data', {})
    print(f"   Players: {len(rd.get('players', []))}")
    for player in rd.get('players', []):
        name = player.get('name', 'Unknown')
        host_tag = " (Host)" if player.get('is_host') else ""
        print(f"   - {name}{host_tag}")
    
    has_state = room_data.get('game_state') is not None
    print(f"   Has game state: {'Yes' if has_state else 'No'}")
    
    print(f"\n⚠️  Note: Full WebSocket server not yet implemented.")
    print(f"    Room data loaded and ready to resume when server is running.")
    
    return 0


def run_multiplayer_list(args: argparse.Namespace) -> int:
    """
    List saved multiplayer rooms.
    
    Args:
        args: Parsed arguments
        
    Returns:
        Exit code
    """
    from game.persistence.save_manager import SaveManager
    
    print(f"\n✧･ﾟ: *✧ Saved Multiplayer Rooms ✧*:･ﾟ✧")
    print("═" * 60)
    
    save_mgr = SaveManager()
    rooms = save_mgr.list_room_saves()
    
    if not rooms:
        print("\nNo saved rooms found.")
        print("Start hosting with: python main.py multiplayer host")
        return 0
    
    for room in rooms:
        status_icon = {
            'waiting': '⏳',
            'in_progress': '🎮',
            'paused': '⏸️',
            'finished': '✅',
            'closed': '🔒',
        }.get(room.get('status', ''), '❓')
        
        print(f"\n{status_icon} [{room['room_code']}]")
        print(f"   Host: {room.get('host_name', 'Unknown')}")
        print(f"   Players: {room.get('player_count', 0)}")
        print(f"   Status: {room.get('status', 'unknown')}")
        print(f"   Saved: {room.get('timestamp', 'Unknown')}")
        print(f"   Has game: {'Yes' if room.get('has_game_state') else 'No'}")
    
    print(f"\n{'═' * 60}")
    print(f"Total: {len(rooms)} room(s)")
    
    return 0


def run_multiplayer_info(args: argparse.Namespace) -> int:
    """
    Show info about a specific room.
    
    Args:
        args: Parsed arguments with code
        
    Returns:
        Exit code
    """
    from game.persistence.save_manager import SaveManager
    
    print(f"\n✧･ﾟ: *✧ Room Info: {args.code} ✧*:･ﾟ✧")
    print("═" * 60)
    
    save_mgr = SaveManager()
    room_data = save_mgr.load_room(args.code.upper())
    
    if not room_data:
        print(f"\n✗ Room {args.code} not found.")
        return 1
    
    rd = room_data.get('room_data', {})
    settings = rd.get('settings', {})
    
    print(f"\n📍 Room Code: {args.code.upper()}")
    print(f"📅 Saved: {room_data.get('timestamp', 'Unknown')}")
    print(f"📊 Status: {rd.get('status', 'unknown')}")
    
    print(f"\n⚙️  Settings:")
    print(f"   Max Players: {settings.get('max_players', 8)}")
    print(f"   Turn Timeout: {settings.get('turn_timeout', 'None')}")
    print(f"   Spectators: {'Allowed' if settings.get('allow_spectators') else 'Not allowed'}")
    print(f"   Private: {'Yes' if settings.get('private') else 'No'}")
    print(f"   Password: {'Set' if settings.get('has_password') else 'None'}")
    
    players = rd.get('players', [])
    print(f"\n👥 Players ({len(players)}):")
    for player in players:
        name = player.get('name', 'Unknown')
        host_tag = " 👑" if player.get('is_host') else ""
        connected = "🟢" if player.get('is_connected') else "🔴"
        ready = "✓" if player.get('is_ready') else "○"
        print(f"   {connected} {name}{host_tag} [{ready}]")
    
    game_state = room_data.get('game_state')
    if game_state:
        print(f"\n🎮 Game State:")
        story = game_state.get('story', {})
        print(f"   Current Scene: {story.get('current_scene', 'N/A')}")
        print(f"   Scenes Visited: {len(story.get('scenes_visited', []))}")
        
        players_state = game_state.get('players', [])
        if players_state:
            print(f"\n💚 Player Stats:")
            for ps in players_state:
                hp = f"{ps.get('health', 0)}/{ps.get('max_health', 100)}"
                alive = "💚" if ps.get('is_alive') else "💀"
                print(f"   {alive} {ps.get('name', 'Unknown')}: {hp} HP")
    
    return 0


def run_multiplayer_cleanup(args: argparse.Namespace) -> int:
    """
    Clean up old room saves.
    
    Args:
        args: Parsed arguments with max_age
        
    Returns:
        Exit code
    """
    from game.persistence.save_manager import SaveManager
    from game.multiplayer.reconnection import ReconnectionManager
    
    print(f"\n✧･ﾟ: *✧ Cleaning Up Old Data ✧*:･ﾟ✧")
    print("─" * 50)
    
    save_mgr = SaveManager()
    
    # Clean up old room saves
    rooms_removed = save_mgr.cleanup_old_room_saves(max_age_hours=args.max_age)
    print(f"\n✓ Removed {rooms_removed} old room save(s)")
    
    # Clean up expired tokens
    reconnect_mgr = ReconnectionManager()
    tokens_removed = reconnect_mgr.cleanup_expired()
    print(f"✓ Removed {tokens_removed} expired token(s)")
    
    print(f"\n─" * 50)
    print("Cleanup complete!")
    
    return 0


def handle_multiplayer_command(args: argparse.Namespace) -> int:
    """
    Handle multiplayer subcommands.
    
    Args:
        args: Parsed arguments
        
    Returns:
        Exit code
    """
    if not hasattr(args, 'mp_command') or args.mp_command is None:
        print("Usage: python main.py multiplayer <command>")
        print("Commands: host, join, resume, list, info, cleanup")
        print("Use 'python main.py multiplayer <command> --help' for more info")
        return 1
    
    command_handlers = {
        'host': run_multiplayer_host,
        'join': run_multiplayer_join,
        'resume': run_multiplayer_resume,
        'list': run_multiplayer_list,
        'info': run_multiplayer_info,
        'cleanup': run_multiplayer_cleanup,
    }
    
    handler = command_handlers.get(args.mp_command)
    if handler:
        return handler(args)
    
    print(f"Unknown multiplayer command: {args.mp_command}")
    return 1


def main() -> int:
    """
    Main entry point.
    
    Returns:
        Exit code (0 for success, 1 for error)
    """
    parser = create_parser()
    args = parser.parse_args()
    
    try:
        # Handle multiplayer commands
        if args.command == 'multiplayer':
            return handle_multiplayer_command(args)
        
        # Handle utility commands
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
