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

