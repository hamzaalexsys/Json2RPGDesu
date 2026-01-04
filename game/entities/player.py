"""
Player character class.

This module provides the Player class that extends BaseCharacter
with player-specific functionality.
"""

from typing import Dict, Any, Optional, List
from game.entities.base import BaseCharacter, CharacterStats
from game.core.config import ConfigManager


class Player(BaseCharacter):
    """
    Represents a player character in the game.
    
    Extends BaseCharacter with:
    - Configuration-based default stats
    - Inventory system (future)
    - Experience/leveling (future)
    - Player-specific actions
    
    Attributes:
        name: Player's name
        stats: Character statistics
        inventory: Player's inventory (future)
    """
    
    def __init__(self, name: str, stats: Optional[CharacterStats] = None):
        """
        Initialize a new player.
        
        Args:
            name: The player's name
            stats: Optional stats, uses config defaults if not provided
        """
        if stats is None:
            # Get defaults from configuration
            try:
                config = ConfigManager()
                player_config = config.player
                stats = CharacterStats(
                    health=player_config.default_health,
                    max_health=player_config.default_health,
                    attack=player_config.default_attack,
                    defense=player_config.default_defense
                )
            except Exception:
                # Fallback to hardcoded defaults if config not available
                stats = CharacterStats(
                    health=100,
                    max_health=100,
                    attack=10,
                    defense=10
                )
        
        super().__init__(name, stats)
        self._inventory: List[Dict[str, Any]] = []
        self._experience: int = 0
        self._level: int = 1
    
    @property
    def inventory(self) -> List[Dict[str, Any]]:
        """Get player's inventory."""
        return self._inventory.copy()
    
    @property
    def experience(self) -> int:
        """Get player's experience points."""
        return self._experience
    
    @property
    def level(self) -> int:
        """Get player's level."""
        return self._level
    
    def add_experience(self, amount: int) -> bool:
        """
        Add experience points to the player.
        
        Args:
            amount: Amount of experience to add
            
        Returns:
            True if player leveled up, False otherwise
        """
        if amount <= 0:
            return False
        
        self._experience += amount
        
        # Simple level up check (100 XP per level)
        xp_needed = self._level * 100
        if self._experience >= xp_needed:
            self._level_up()
            return True
        return False
    
    def _level_up(self) -> None:
        """Process a level up."""
        self._level += 1
        self._experience = 0
        
        # Increase stats on level up
        self.max_health += 10
        self.health = self.max_health
        self._stats.attack += 2
        self._stats.defense += 2
    
    def add_item(self, item: Dict[str, Any]) -> bool:
        """
        Add an item to the player's inventory.
        
        Args:
            item: Item dictionary with at least 'name' key
            
        Returns:
            True if item was added successfully
        """
        if 'name' not in item:
            return False
        self._inventory.append(item)
        return True
    
    def remove_item(self, item_name: str) -> Optional[Dict[str, Any]]:
        """
        Remove an item from inventory by name.
        
        Args:
            item_name: Name of the item to remove
            
        Returns:
            The removed item, or None if not found
        """
        for i, item in enumerate(self._inventory):
            if item.get('name') == item_name:
                return self._inventory.pop(i)
        return None
    
    def has_item(self, item_name: str) -> bool:
        """
        Check if player has an item.
        
        Args:
            item_name: Name of the item to check
            
        Returns:
            True if item is in inventory
        """
        return any(item.get('name') == item_name for item in self._inventory)
    
    def heal(self, amount: int) -> int:
        """
        Heal the player and print a message.
        
        Overrides base class to add print output for compatibility.
        
        Args:
            amount: Amount to heal
            
        Returns:
            Actual amount healed
        """
        if amount <= 0 or not self._is_alive:
            return 0
        
        healed = super().heal(amount)
        
        # Note: In the new architecture, this print should be removed
        # and replaced with an event emission. Kept for backward compatibility.
        if healed > 0:
            # Import here to avoid circular imports
            try:
                from colorama import Fore, Style
                print(f"{Fore.GREEN}{self.name} heals for {healed} HP!{Style.RESET_ALL}")
            except ImportError:
                print(f"{self.name} heals for {healed} HP!")
        
        return healed
    
    def apply_effect(self, effect: Dict[str, Any]) -> Dict[str, Any]:
        """
        Apply various effects with player-specific messaging.
        
        Args:
            effect: Dictionary containing effect types and values
            
        Returns:
            Dictionary containing results of applied effects
        """
        results = {}
        
        # Import colorama for output
        try:
            from colorama import Fore, Style
            has_colors = True
        except ImportError:
            has_colors = False
            Fore = type('Fore', (), {'GREEN': '', 'YELLOW': '', 'BLUE': '', 'RED': ''})()
            Style = type('Style', (), {'RESET_ALL': ''})()
        
        if "heal" in effect:
            # heal() method already prints, so just call it
            healed = self.heal(effect["heal"])
            results['healed'] = healed
        
        if "buff_attack" in effect:
            self._stats.attack += effect["buff_attack"]
            results['attack_buffed'] = effect["buff_attack"]
            print(f"{Fore.YELLOW}{self.name}'s attack increased by {effect['buff_attack']}! (•̀ᴗ•́)و✧{Style.RESET_ALL}")
        
        if "buff_defense" in effect:
            self._stats.defense += effect["buff_defense"]
            results['defense_buffed'] = effect["buff_defense"]
            print(f"{Fore.BLUE}{self.name}'s defense increased by {effect['buff_defense']}! ᕙ(⇀‸↼‶)ᕗ{Style.RESET_ALL}")
        
        if "damage" in effect:
            damage = self.take_damage(effect["damage"])
            results['damage_taken'] = damage
            print(f"{Fore.RED}{self.name} took {damage} damage! ( >﹏< ){Style.RESET_ALL}")
        
        return results
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Serialize player to a dictionary.
        
        Returns:
            Dictionary representation of the player
        """
        return {
            'name': self.name,
            'health': self.health,
            'max_health': self.max_health,
            'attack': self._stats.attack,
            'defense': self._stats.defense,
            'speed': self._stats.speed,
            'is_alive': self.is_alive,
            'status_effects': self.status_effects,
            'inventory': self._inventory.copy(),
            'experience': self._experience,
            'level': self._level
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Player':
        """
        Create a player from a dictionary.
        
        Args:
            data: Dictionary containing player data
            
        Returns:
            New Player instance
        """
        stats = CharacterStats(
            health=data.get('health', 100),
            max_health=data.get('max_health', 100),
            attack=data.get('attack', 10),
            defense=data.get('defense', 10),
            speed=data.get('speed', 10)
        )
        
        player = cls(data.get('name', 'Unknown'), stats)
        player._is_alive = data.get('is_alive', True)
        player._inventory = data.get('inventory', [])
        player._experience = data.get('experience', 0)
        player._level = data.get('level', 1)
        
        return player

