"""
React Ink Renderer - Python UIInterface Implementation

Communicates with the React Ink Node.js process via JSON over stdin/stdout
for the cyberpunk neon terminal UI.

80s Japanese PC aesthetic - PC-98, MSX, Sharp X68000 vibes
"""

import json
import subprocess
import sys
import os
import time
import threading
import queue
from pathlib import Path
from typing import List, Dict, Any, Optional, TYPE_CHECKING

from game.ui.base import UIInterface, InputResult

if TYPE_CHECKING:
    from game.entities.player import Player
    from game.story.scene import Scene


class InkRenderer(UIInterface):
    """
    React Ink based UI renderer.
    
    Spawns a Node.js process running the React Ink app
    and communicates via JSON over stdin/stdout.
    """
    
    def __init__(self, config_manager: Optional[Any] = None):
        """Initialize the Ink renderer."""
        self._config_manager = config_manager
        self._node_process: Optional[subprocess.Popen] = None
        self._response_queue: queue.Queue = queue.Queue()
        self._reader_thread: Optional[threading.Thread] = None
        self._running = False
        self._ink_dir = Path(__file__).parent / "ink"
        
        # Determine if animations are enabled
        if config_manager:
            config = config_manager.get_config()
            self._enable_animations = config.ui.enable_animations
        else:
            self._enable_animations = True
    
    def _start_node_process(self) -> bool:
        """Start the Node.js React Ink process."""
        if self._node_process and self._node_process.poll() is None:
            return True  # Already running
        
        # Check if node modules are installed
        node_modules = self._ink_dir / "node_modules"
        if not node_modules.exists():
            print("Installing React Ink dependencies...")
            try:
                subprocess.run(
                    ["npm", "install"],
                    cwd=str(self._ink_dir),
                    check=True,
                    capture_output=True
                )
            except subprocess.CalledProcessError as e:
                print(f"Failed to install dependencies: {e}")
                return False
            except FileNotFoundError:
                print("npm not found. Please install Node.js and npm.")
                return False
        
        # Check if built
        dist_dir = self._ink_dir / "dist"
        if not dist_dir.exists():
            print("Building React Ink UI...")
            try:
                subprocess.run(
                    ["npm", "run", "build"],
                    cwd=str(self._ink_dir),
                    check=True,
                    capture_output=True
                )
            except subprocess.CalledProcessError as e:
                print(f"Failed to build: {e}")
                return False
        
        # Start the Node process
        try:
            self._node_process = subprocess.Popen(
                ["node", "dist/index.js"],
                cwd=str(self._ink_dir),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,  # Line buffered
                encoding='utf-8',
            )
            self._running = True
            
            # Start reader thread
            self._reader_thread = threading.Thread(target=self._read_responses, daemon=True)
            self._reader_thread.start()
            
            return True
            
        except FileNotFoundError:
            print("Node.js not found. Please install Node.js.")
            return False
        except Exception as e:
            print(f"Failed to start Ink UI: {e}")
            return False
    
    def _read_responses(self) -> None:
        """Read responses from Node.js process in background thread."""
        while self._running and self._node_process:
            try:
                if self._node_process.stdout:
                    line = self._node_process.stdout.readline()
                    if line:
                        try:
                            response = json.loads(line.strip())
                            self._response_queue.put(response)
                        except json.JSONDecodeError:
                            pass  # Not JSON, ignore
                    elif self._node_process.poll() is not None:
                        break  # Process ended
            except Exception:
                break
    
    def _send_command(self, command: Dict[str, Any]) -> None:
        """Send a command to the Node.js process."""
        if not self._node_process or not self._node_process.stdin:
            if not self._start_node_process():
                return
        
        try:
            json_str = json.dumps(command) + '\n'
            if self._node_process and self._node_process.stdin:
                self._node_process.stdin.write(json_str)
                self._node_process.stdin.flush()
        except Exception as e:
            print(f"Failed to send command: {e}")
    
    def _wait_for_response(self, timeout: float = 60.0) -> Optional[Dict[str, Any]]:
        """Wait for a response from the Node.js process."""
        try:
            return self._response_queue.get(timeout=timeout)
        except queue.Empty:
            return None
    
    def _shutdown(self) -> None:
        """Shutdown the Node.js process."""
        self._running = False
        if self._node_process:
            self._send_command({"type": "exit"})
            self._node_process.terminate()
            self._node_process.wait(timeout=5)
            self._node_process = None
    
    # ═══════════════════════════════════════════════════════════════
    # UIInterface Implementation
    # ═══════════════════════════════════════════════════════════════
    
    def clear_screen(self) -> None:
        """Clear the display."""
        self._send_command({"type": "clear"})
    
    def display_title_screen(self) -> None:
        """Display the game's title screen."""
        if not self._start_node_process():
            print("═══ JSON2RPGDESU ═══")
            print("(Ink UI failed to start)")
            return
        
        self._send_command({"type": "display_title"})
    
    def display_main_menu(self, options: List[Dict[str, str]]) -> None:
        """Display the main menu."""
        self._send_command({
            "type": "display_menu",
            "options": options,
        })
    
    def display_scene(self, scene: 'Scene', players: List['Player']) -> None:
        """Display a story scene."""
        scene_data = {
            "title": scene.title if hasattr(scene, 'title') else str(scene.scene_id),
            "description": scene.description.text if hasattr(scene, 'description') else str(scene),
        }
        
        players_data = [self._player_to_dict(p) for p in players]
        
        self._send_command({
            "type": "display_scene",
            "scene": scene_data,
            "players": players_data,
        })
    
    def display_choices(self, choices: List[str]) -> None:
        """Display available choices."""
        self._send_command({
            "type": "display_choices",
            "choices": choices,
        })
    
    def display_player_status(self, player: 'Player') -> None:
        """Display a player's status."""
        self._send_command({
            "type": "display_player",
            "player": self._player_to_dict(player),
        })
    
    def display_all_players_status(self, players: List['Player']) -> None:
        """Display status for all players."""
        players_data = [self._player_to_dict(p) for p in players]
        self._send_command({
            "type": "update_players",
            "players": players_data,
        })
    
    def display_combat_state(self, enemy_name: str, enemy_health: int,
                            enemy_max_health: int, players: List['Player'],
                            combat_log: List[str]) -> None:
        """Display the current combat state."""
        players_data = [self._player_to_dict(p) for p in players]
        
        self._send_command({
            "type": "display_combat",
            "enemy": {
                "name": enemy_name,
                "health": enemy_health,
                "maxHealth": enemy_max_health,
            },
            "players": players_data,
            "combatLog": combat_log,
        })
    
    def display_combat_log(self, messages: List[str], max_lines: int = 5) -> None:
        """Display the combat log."""
        for msg in messages[-max_lines:]:
            self._send_command({
                "type": "update_combat_log",
                "message": msg,
            })
    
    def display_progress_bar(self, progress: float) -> None:
        """Display a progress bar."""
        self._send_command({
            "type": "set_progress",
            "progress": progress,
        })
    
    def display_message(self, message: str, message_type: str = "info") -> None:
        """Display a message to the user."""
        self._send_command({
            "type": "display_message",
            "message": message,
            "messageType": message_type,
        })
    
    def display_credits(self) -> None:
        """Display the game credits."""
        self._send_command({"type": "set_screen", "screen": "credits"})
    
    def get_text_input(self, prompt: str) -> InputResult:
        """Get text input from the user."""
        self._send_command({
            "type": "get_input",
            "inputType": "text",
            "prompt": prompt,
        })
        
        response = self._wait_for_response()
        if response:
            return InputResult(
                value=response.get("value", ""),
                cancelled=response.get("cancelled", False),
            )
        return InputResult(value="", cancelled=True)
    
    def get_choice_input(self, prompt: str, num_choices: int) -> InputResult:
        """Get a numbered choice from the user."""
        self._send_command({
            "type": "get_input",
            "inputType": "choice",
            "prompt": prompt,
            "numChoices": num_choices,
        })
        
        response = self._wait_for_response()
        if response:
            return InputResult(
                value=response.get("value", "1"),
                index=response.get("index", 0),
                cancelled=response.get("cancelled", False),
            )
        return InputResult(value="1", index=0, cancelled=False)
    
    def get_yes_no_input(self, prompt: str) -> bool:
        """Get a yes/no response from the user."""
        self._send_command({
            "type": "get_input",
            "inputType": "yesno",
            "prompt": prompt,
        })
        
        response = self._wait_for_response()
        if response:
            return response.get("value", False)
        return False
    
    def get_combat_action(self, player_name: str, 
                         actions: List[Dict[str, str]]) -> InputResult:
        """Get a combat action from the player."""
        self._send_command({
            "type": "get_input",
            "inputType": "combat",
            "prompt": f"{player_name}'s turn!",
            "actions": actions,
        })
        
        response = self._wait_for_response()
        if response:
            return InputResult(
                value=response.get("value", "attack"),
                cancelled=response.get("cancelled", False),
            )
        return InputResult(value="attack", cancelled=False)
    
    def animate_attack(self, attacker: str, defender: str, damage: int) -> None:
        """Animate an attack sequence."""
        if not self._enable_animations:
            return
        
        self._send_command({
            "type": "animate_attack",
            "attacker": attacker,
            "defender": defender,
            "damage": damage,
            "isHit": damage > 0,
        })
        
        # Small delay to show animation
        time.sleep(0.5)
    
    def loading_animation(self, text: str, duration: float) -> None:
        """Display a loading animation."""
        if not self._enable_animations:
            return
        
        self._send_command({
            "type": "loading",
            "text": text,
            "duration": duration,
        })
        
        time.sleep(duration)
    
    def wait_for_continue(self, prompt: str = "Press Enter to continue...") -> None:
        """Wait for user to acknowledge."""
        self._send_command({
            "type": "wait_for_continue",
            "prompt": prompt,
        })
        
        self._wait_for_response()
    
    def pause(self, duration: float) -> None:
        """Pause for a specified duration."""
        time.sleep(duration)
    
    def set_colors(self, colors) -> None:
        """
        Set custom color mappings from story config.
        
        Args:
            colors: Dictionary of color_name -> color_value
        """
        self._send_command({
            'type': 'set_colors',
            'colors': colors,
        })

    
    # ═══════════════════════════════════════════════════════════════
    # Helper Methods
    # ═══════════════════════════════════════════════════════════════
    
    def _player_to_dict(self, player: 'Player') -> Dict[str, Any]:
        """Convert a Player object to a dictionary for JSON serialization."""
        return {
            "name": player.name,
            "health": player.health,
            "maxHealth": player.max_health,
            "attack": getattr(player, 'attack', 10),
            "defense": getattr(player, 'defense', 5),
            "statusEffects": getattr(player, 'status_effects', []),
            "isAlive": player.is_alive,
        }
    
    def __del__(self):
        """Cleanup on destruction."""
        self._shutdown()


# Factory function for easy creation
def create_ink_renderer(config_manager=None) -> InkRenderer:
    """Create a new Ink renderer instance."""
    return InkRenderer(config_manager)


