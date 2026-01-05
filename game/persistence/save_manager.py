"""
Save and load manager for game state persistence.

This module provides functionality to save and load game state
to/from files for session persistence.
"""

import json
import os
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class SaveManager:
    """
    Manages saving and loading game state.
    
    Handles:
    - Saving game state to JSON files
    - Loading game state from files
    - Managing multiple save slots
    - Save file validation
    
    Example:
        save_manager = SaveManager("saves/")
        
        # Save game
        save_manager.save_game(game_state, slot=1)
        
        # Load game
        state_data = save_manager.load_game(slot=1)
    """
    
    SAVE_VERSION = "2.0.0"
    
    def __init__(self, save_directory: str = "saves"):
        """
        Initialize the save manager.
        
        Args:
            save_directory: Directory to store save files
        """
        self._save_dir = save_directory
        self._max_slots = 10
        self._ensure_save_directory()
    
    def _ensure_save_directory(self) -> None:
        """Create the save directory if it doesn't exist."""
        if not os.path.exists(self._save_dir):
            try:
                os.makedirs(self._save_dir)
                logger.info(f"Created save directory: {self._save_dir}")
            except OSError as e:
                logger.error(f"Failed to create save directory: {e}")
    
    def _get_save_path(self, slot: int) -> str:
        """
        Get the file path for a save slot.
        
        Args:
            slot: Save slot number (1-based)
            
        Returns:
            Full path to the save file
        """
        return os.path.join(self._save_dir, f"save_{slot}.json")
    
    def save_game(self, game_state: Dict[str, Any], slot: int = 1,
                  metadata: Optional[Dict[str, Any]] = None) -> bool:
        """
        Save the game state to a file.
        
        Args:
            game_state: Dictionary containing game state data
            slot: Save slot number (1-based)
            metadata: Optional additional metadata to include
            
        Returns:
            True if save was successful, False otherwise
        """
        if not 1 <= slot <= self._max_slots:
            logger.error(f"Invalid save slot: {slot}")
            return False
        
        save_data = {
            "version": self.SAVE_VERSION,
            "timestamp": datetime.now().isoformat(),
            "slot": slot,
            "metadata": metadata or {},
            "game_state": game_state
        }
        
        try:
            filepath = self._get_save_path(slot)
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(save_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Game saved to slot {slot}")
            return True
            
        except (IOError, OSError) as e:
            logger.error(f"Failed to save game: {e}")
            return False
        except TypeError as e:
            logger.error(f"Failed to serialize game state: {e}")
            return False
    
    def load_game(self, slot: int = 1) -> Optional[Dict[str, Any]]:
        """
        Load a game state from a file.
        
        Args:
            slot: Save slot number (1-based)
            
        Returns:
            Game state dictionary, or None if load failed
        """
        if not 1 <= slot <= self._max_slots:
            logger.error(f"Invalid save slot: {slot}")
            return None
        
        filepath = self._get_save_path(slot)
        
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                save_data = json.load(f)
            
            # Validate save data
            if not self._validate_save_data(save_data):
                logger.error("Save file validation failed")
                return None
            
            logger.info(f"Game loaded from slot {slot}")
            return save_data.get("game_state")
            
        except FileNotFoundError:
            logger.error(f"Save file not found: {filepath}")
            return None
        except json.JSONDecodeError as e:
            logger.error(f"Invalid save file format: {e}")
            return None
        except Exception as e:
            logger.error(f"Failed to load game: {e}")
            return None
    
    def _validate_save_data(self, save_data: Dict[str, Any]) -> bool:
        """
        Validate save data structure.
        
        Args:
            save_data: Data loaded from save file
            
        Returns:
            True if valid, False otherwise
        """
        required_fields = ["version", "timestamp", "game_state"]
        
        for field in required_fields:
            if field not in save_data:
                logger.error(f"Missing required field: {field}")
                return False
        
        return True
    
    def delete_save(self, slot: int) -> bool:
        """
        Delete a save file.
        
        Args:
            slot: Save slot number to delete
            
        Returns:
            True if deleted successfully, False otherwise
        """
        if not 1 <= slot <= self._max_slots:
            return False
        
        filepath = self._get_save_path(slot)
        
        try:
            if os.path.exists(filepath):
                os.remove(filepath)
                logger.info(f"Deleted save slot {slot}")
                return True
            return False
        except OSError as e:
            logger.error(f"Failed to delete save: {e}")
            return False
    
    def slot_exists(self, slot: int) -> bool:
        """
        Check if a save slot has a save file.
        
        Args:
            slot: Save slot number to check
            
        Returns:
            True if save exists, False otherwise
        """
        if not 1 <= slot <= self._max_slots:
            return False
        return os.path.exists(self._get_save_path(slot))
    
    def get_save_info(self, slot: int) -> Optional[Dict[str, Any]]:
        """
        Get information about a save without loading full state.
        
        Args:
            slot: Save slot number
            
        Returns:
            Dictionary with save info, or None if not found
        """
        if not self.slot_exists(slot):
            return None
        
        try:
            filepath = self._get_save_path(slot)
            with open(filepath, 'r', encoding='utf-8') as f:
                save_data = json.load(f)
            
            return {
                "slot": slot,
                "timestamp": save_data.get("timestamp"),
                "version": save_data.get("version"),
                "metadata": save_data.get("metadata", {})
            }
        except Exception:
            return None
    
    def list_saves(self) -> List[Dict[str, Any]]:
        """
        List all available saves.
        
        Returns:
            List of save info dictionaries
        """
        saves = []
        
        for slot in range(1, self._max_slots + 1):
            if self.slot_exists(slot):
                info = self.get_save_info(slot)
                if info:
                    saves.append(info)
        
        return saves
    
    def get_next_available_slot(self) -> Optional[int]:
        """
        Get the next available save slot.
        
        Returns:
            Slot number, or None if all slots are full
        """
        for slot in range(1, self._max_slots + 1):
            if not self.slot_exists(slot):
                return slot
        return None
    
    def export_save(self, slot: int, export_path: str) -> bool:
        """
        Export a save to a specific file path.
        
        Args:
            slot: Save slot to export
            export_path: Path to export to
            
        Returns:
            True if exported successfully
        """
        game_state = self.load_game(slot)
        if game_state is None:
            return False
        
        try:
            with open(export_path, 'w', encoding='utf-8') as f:
                json.dump({
                    "version": self.SAVE_VERSION,
                    "timestamp": datetime.now().isoformat(),
                    "exported_from_slot": slot,
                    "game_state": game_state
                }, f, indent=2, ensure_ascii=False)
            return True
        except Exception as e:
            logger.error(f"Failed to export save: {e}")
            return False
    
    def import_save(self, import_path: str, slot: int) -> bool:
        """
        Import a save from a file path.
        
        Args:
            import_path: Path to import from
            slot: Slot to import into
            
        Returns:
            True if imported successfully
        """
        try:
            with open(import_path, 'r', encoding='utf-8') as f:
                import_data = json.load(f)
            
            if "game_state" not in import_data:
                logger.error("Invalid import file: missing game_state")
                return False
            
            return self.save_game(import_data["game_state"], slot)
            
        except Exception as e:
            logger.error(f"Failed to import save: {e}")
            return False
    
    def create_backup(self, slot: int) -> Optional[str]:
        """
        Create a backup of a save slot.
        
        Args:
            slot: Slot to backup
            
        Returns:
            Path to backup file, or None if failed
        """
        if not self.slot_exists(slot):
            return None
        
        backup_dir = os.path.join(self._save_dir, "backups")
        if not os.path.exists(backup_dir):
            os.makedirs(backup_dir)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = os.path.join(backup_dir, f"save_{slot}_backup_{timestamp}.json")
        
        if self.export_save(slot, backup_path):
            return backup_path
        return None
    
    # --- Multiplayer Room Persistence ---
    
    def _get_room_save_path(self, room_code: str) -> str:
        """Get the file path for a room save."""
        rooms_dir = os.path.join(self._save_dir, "multiplayer_rooms")
        if not os.path.exists(rooms_dir):
            os.makedirs(rooms_dir)
        return os.path.join(rooms_dir, f"room_{room_code}.json")
    
    def save_room(self, room_code: str, room_data: Dict[str, Any],
                  game_state: Optional[Dict[str, Any]] = None) -> bool:
        """
        Save a multiplayer room state.
        
        Args:
            room_code: The room's unique code
            room_data: Room configuration and player data
            game_state: Optional game state to include
            
        Returns:
            True if saved successfully
        """
        save_data = {
            "version": self.SAVE_VERSION,
            "type": "multiplayer_room",
            "timestamp": datetime.now().isoformat(),
            "room_code": room_code,
            "room_data": room_data,
            "game_state": game_state
        }
        
        try:
            filepath = self._get_room_save_path(room_code)
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(save_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Room {room_code} saved")
            return True
            
        except (IOError, OSError, TypeError) as e:
            logger.error(f"Failed to save room {room_code}: {e}")
            return False
    
    def load_room(self, room_code: str) -> Optional[Dict[str, Any]]:
        """
        Load a multiplayer room state.
        
        Args:
            room_code: The room's unique code
            
        Returns:
            Dictionary with room_data and game_state, or None if not found
        """
        filepath = self._get_room_save_path(room_code)
        
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                save_data = json.load(f)
            
            if save_data.get("type") != "multiplayer_room":
                logger.error(f"Invalid room save file type")
                return None
            
            logger.info(f"Room {room_code} loaded")
            return {
                "room_data": save_data.get("room_data", {}),
                "game_state": save_data.get("game_state"),
                "timestamp": save_data.get("timestamp")
            }
            
        except FileNotFoundError:
            logger.debug(f"Room save not found: {room_code}")
            return None
        except Exception as e:
            logger.error(f"Failed to load room {room_code}: {e}")
            return None
    
    def delete_room_save(self, room_code: str) -> bool:
        """
        Delete a room save file.
        
        Args:
            room_code: The room's unique code
            
        Returns:
            True if deleted successfully
        """
        filepath = self._get_room_save_path(room_code)
        
        try:
            if os.path.exists(filepath):
                os.remove(filepath)
                logger.info(f"Deleted room save: {room_code}")
                return True
            return False
        except OSError as e:
            logger.error(f"Failed to delete room save: {e}")
            return False
    
    def room_save_exists(self, room_code: str) -> bool:
        """Check if a room save exists."""
        return os.path.exists(self._get_room_save_path(room_code))
    
    def list_room_saves(self) -> List[Dict[str, Any]]:
        """
        List all saved multiplayer rooms.
        
        Returns:
            List of room info dictionaries
        """
        rooms_dir = os.path.join(self._save_dir, "multiplayer_rooms")
        if not os.path.exists(rooms_dir):
            return []
        
        rooms = []
        for filename in os.listdir(rooms_dir):
            if filename.startswith("room_") and filename.endswith(".json"):
                room_code = filename[5:-5]  # Remove "room_" prefix and ".json" suffix
                try:
                    filepath = os.path.join(rooms_dir, filename)
                    with open(filepath, 'r', encoding='utf-8') as f:
                        save_data = json.load(f)
                    
                    room_data = save_data.get("room_data", {})
                    rooms.append({
                        "room_code": room_code,
                        "timestamp": save_data.get("timestamp"),
                        "host_name": room_data.get("host_name", "Unknown"),
                        "player_count": room_data.get("player_count", 0),
                        "status": room_data.get("status", "unknown"),
                        "has_game_state": save_data.get("game_state") is not None
                    })
                except Exception as e:
                    logger.warning(f"Failed to read room save {filename}: {e}")
        
        # Sort by timestamp, most recent first
        rooms.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        return rooms
    
    def cleanup_old_room_saves(self, max_age_hours: int = 24) -> int:
        """
        Remove old room saves.
        
        Args:
            max_age_hours: Maximum age in hours
            
        Returns:
            Number of saves removed
        """
        rooms_dir = os.path.join(self._save_dir, "multiplayer_rooms")
        if not os.path.exists(rooms_dir):
            return 0
        
        removed = 0
        cutoff = datetime.now()
        
        for filename in os.listdir(rooms_dir):
            if not filename.endswith(".json"):
                continue
            
            filepath = os.path.join(rooms_dir, filename)
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    save_data = json.load(f)
                
                timestamp_str = save_data.get("timestamp")
                if timestamp_str:
                    save_time = datetime.fromisoformat(timestamp_str)
                    age_hours = (cutoff - save_time).total_seconds() / 3600
                    
                    if age_hours > max_age_hours:
                        os.remove(filepath)
                        removed += 1
                        logger.info(f"Removed old room save: {filename}")
                        
            except Exception as e:
                logger.warning(f"Error processing room save {filename}: {e}")
        
        return removed
    
    # --- Multiplayer Save with Room Context ---
    
    def save_multiplayer_game(self, room_code: str, game_state: Dict[str, Any],
                              player_states: List[Dict[str, Any]],
                              room_settings: Dict[str, Any]) -> bool:
        """
        Save a complete multiplayer game state.
        
        Args:
            room_code: The room's unique code
            game_state: The game state dictionary
            player_states: List of player state dictionaries
            room_settings: Room configuration settings
            
        Returns:
            True if saved successfully
        """
        room_data = {
            "room_code": room_code,
            "settings": room_settings,
            "players": player_states,
            "player_count": len(player_states),
            "status": "paused"  # Saved games are considered paused
        }
        
        return self.save_room(room_code, room_data, game_state)
    
    def load_multiplayer_game(self, room_code: str) -> Optional[Dict[str, Any]]:
        """
        Load a complete multiplayer game state.
        
        Args:
            room_code: The room's unique code
            
        Returns:
            Dictionary with all game data, or None if not found
        """
        data = self.load_room(room_code)
        if not data:
            return None
        
        room_data = data.get("room_data", {})
        
        return {
            "room_code": room_code,
            "settings": room_data.get("settings", {}),
            "players": room_data.get("players", []),
            "game_state": data.get("game_state"),
            "timestamp": data.get("timestamp")
        }

