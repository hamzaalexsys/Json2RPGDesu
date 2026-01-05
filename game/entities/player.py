"""
Player character class.

This module provides the Player class that extends BaseCharacter
with player-specific functionality.
"""

from typing import Dict, Any, Optional, List, TYPE_CHECKING
from game.entities.base import BaseCharacter, CharacterStats
from game.core.config import ConfigManager

if TYPE_CHECKING:
    from game.systems.inventory import Inventory
    from game.systems.skills import SkillSet


class Player(BaseCharacter):
    """
    Represents a player character in the game.
    
    Extends BaseCharacter with:
    - Configuration-based default stats
    - Full inventory system with equipment
    - Experience/leveling system
    - Skill system
    - Player-specific actions
    
    Attributes:
        name: Player's name
        stats: Character statistics
        inventory: Player's inventory
        skills: Player's skill set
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
        
        # Initialize new inventory system
        from game.systems.inventory import Inventory
        self._inventory_system: Inventory = Inventory(max_slots=20, owner_name=name)
        
        # Legacy inventory for backward compatibility
        self._legacy_inventory: List[Dict[str, Any]] = []
        
        # Experience and leveling
        self._experience: int = 0
        self._level: int = 1
        
        # Skill system (initialized lazily)
        self._skills: Optional['SkillSet'] = None
    
    @property
    def inventory(self) -> 'Inventory':
        """Get player's inventory system."""
        return self._inventory_system
    
    @property
    def legacy_inventory(self) -> List[Dict[str, Any]]:
        """Get legacy inventory for backward compatibility."""
        return self._legacy_inventory.copy()
    
    @property
    def skills(self) -> Optional['SkillSet']:
        """Get player's skill set."""
        return self._skills
    
    @skills.setter
    def skills(self, skill_set: 'SkillSet') -> None:
        """Set player's skill set."""
        self._skills = skill_set
    
    @property
    def experience(self) -> int:
        """Get player's experience points."""
        return self._experience
    
    @property
    def level(self) -> int:
        """Get player's level."""
        return self._level
    
    @property
    def attack(self) -> int:
        """Get total attack including equipment bonuses."""
        base = self._stats.attack
        equipment_bonus = self._inventory_system.equipment.get_total_attack_bonus()
        return base + equipment_bonus
    
    @property
    def defense(self) -> int:
        """Get total defense including equipment bonuses."""
        base = self._stats.defense
        equipment_bonus = self._inventory_system.equipment.get_total_defense_bonus()
        return base + equipment_bonus
    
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
        Add an item to the player's inventory (legacy method).
        
        For new code, use inventory.add_item() with Item objects.
        
        Args:
            item: Item dictionary with at least 'name' key
            
        Returns:
            True if item was added successfully
        """
        if 'name' not in item:
            return False
        self._legacy_inventory.append(item)
        return True
    
    def remove_item(self, item_name: str) -> Optional[Dict[str, Any]]:
        """
        Remove an item from legacy inventory by name.
        
        For new code, use inventory.remove_item() with item IDs.
        
        Args:
            item_name: Name of the item to remove
            
        Returns:
            The removed item, or None if not found
        """
        for i, item in enumerate(self._legacy_inventory):
            if item.get('name') == item_name:
                return self._legacy_inventory.pop(i)
        return None
    
    def has_item(self, item_name: str) -> bool:
        """
        Check if player has an item (checks both systems).
        
        Args:
            item_name: Name of the item to check
            
        Returns:
            True if item is in inventory
        """
        # Check legacy inventory
        if any(item.get('name') == item_name for item in self._legacy_inventory):
            return True
        # Check new inventory system by name
        for slot in self._inventory_system.get_all_items():
            if slot.item.name == item_name:
                return True
        return False
    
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
            'legacy_inventory': self._legacy_inventory.copy(),
            'inventory': self._inventory_system.to_dict(),
            'experience': self._experience,
            'level': self._level,
            'skills': self._skills.to_dict() if self._skills else None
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
        player._legacy_inventory = data.get('legacy_inventory', data.get('inventory', []))
        player._experience = data.get('experience', 0)
        player._level = data.get('level', 1)
        
        # Restore new inventory system if present
        if 'inventory' in data and isinstance(data['inventory'], dict):
            from game.systems.inventory import Inventory
            player._inventory_system = Inventory.from_dict(data['inventory'])
        
        # Restore skills if present
        if data.get('skills'):
            from game.systems.skills import SkillSet
            player._skills = SkillSet.from_dict(data['skills'])
        
        return player

