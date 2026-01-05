"""
Inventory System for item management.

This module provides comprehensive inventory management including:
- Item storage and retrieval
- Equipment slots and equipping
- Item usage and effects
- Inventory capacity management
- Item stacking for consumables
"""

from enum import Enum, auto
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Callable, TYPE_CHECKING
import logging

from game.core.events import EventSystem, EventType

if TYPE_CHECKING:
    from game.entities.player import Player

logger = logging.getLogger(__name__)


class ItemType(Enum):
    """Types of items in the game."""
    CONSUMABLE = "consumable"    # Potions, food, etc.
    WEAPON = "weapon"           # Attack boosting equipment
    ARMOR = "armor"             # Defense boosting equipment
    ACCESSORY = "accessory"     # Special effect equipment
    KEY = "key"                 # Quest items, keys
    CRAFTING = "crafting"       # Crafting materials
    MISC = "misc"               # Other items


class EquipSlot(Enum):
    """Equipment slots for characters."""
    WEAPON = "weapon"
    ARMOR = "armor"
    ACCESSORY = "accessory"
    NONE = "none"


class ItemRarity(Enum):
    """Rarity tiers for items."""
    COMMON = "common"
    UNCOMMON = "uncommon"
    RARE = "rare"
    EPIC = "epic"
    LEGENDARY = "legendary"


@dataclass
class ItemEffect:
    """Effect that an item can apply when used or equipped."""
    heal: int = 0
    damage: int = 0
    buff_attack: int = 0
    buff_defense: int = 0
    buff_max_health: int = 0
    remove_status: Optional[str] = None
    apply_status: Optional[str] = None
    duration: int = 0  # 0 = permanent/instant, >0 = turns
    
    def is_empty(self) -> bool:
        """Check if effect has no actual effects."""
        return all([
            self.heal == 0,
            self.damage == 0,
            self.buff_attack == 0,
            self.buff_defense == 0,
            self.buff_max_health == 0,
            self.remove_status is None,
            self.apply_status is None
        ])
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        result = {}
        if self.heal: result["heal"] = self.heal
        if self.damage: result["damage"] = self.damage
        if self.buff_attack: result["buff_attack"] = self.buff_attack
        if self.buff_defense: result["buff_defense"] = self.buff_defense
        if self.buff_max_health: result["buff_max_health"] = self.buff_max_health
        if self.remove_status: result["remove_status"] = self.remove_status
        if self.apply_status: result["apply_status"] = self.apply_status
        if self.duration: result["duration"] = self.duration
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ItemEffect':
        """Create from dictionary."""
        return cls(
            heal=data.get("heal", 0),
            damage=data.get("damage", 0),
            buff_attack=data.get("buff_attack", 0),
            buff_defense=data.get("buff_defense", 0),
            buff_max_health=data.get("buff_max_health", 0),
            remove_status=data.get("remove_status"),
            apply_status=data.get("apply_status"),
            duration=data.get("duration", 0)
        )


@dataclass
class Item:
    """Represents an item in the game."""
    id: str
    name: str
    description: str
    item_type: ItemType
    rarity: ItemRarity = ItemRarity.COMMON
    equip_slot: EquipSlot = EquipSlot.NONE
    effect: Optional[ItemEffect] = None
    value: int = 0  # Gold value
    stackable: bool = False
    max_stack: int = 99
    consumable: bool = False  # Is destroyed on use
    
    # Equipment stats (when equipped)
    attack_bonus: int = 0
    defense_bonus: int = 0
    health_bonus: int = 0
    
    def can_equip(self) -> bool:
        """Check if this item can be equipped."""
        return self.equip_slot != EquipSlot.NONE
    
    def can_use(self) -> bool:
        """Check if this item can be used (has an effect)."""
        return self.effect is not None and not self.effect.is_empty()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "item_type": self.item_type.value,
            "rarity": self.rarity.value,
            "equip_slot": self.equip_slot.value,
            "effect": self.effect.to_dict() if self.effect else None,
            "value": self.value,
            "stackable": self.stackable,
            "max_stack": self.max_stack,
            "consumable": self.consumable,
            "attack_bonus": self.attack_bonus,
            "defense_bonus": self.defense_bonus,
            "health_bonus": self.health_bonus
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Item':
        """Create from dictionary."""
        return cls(
            id=data["id"],
            name=data["name"],
            description=data.get("description", ""),
            item_type=ItemType(data.get("item_type", "misc")),
            rarity=ItemRarity(data.get("rarity", "common")),
            equip_slot=EquipSlot(data.get("equip_slot", "none")),
            effect=ItemEffect.from_dict(data["effect"]) if data.get("effect") else None,
            value=data.get("value", 0),
            stackable=data.get("stackable", False),
            max_stack=data.get("max_stack", 99),
            consumable=data.get("consumable", False),
            attack_bonus=data.get("attack_bonus", 0),
            defense_bonus=data.get("defense_bonus", 0),
            health_bonus=data.get("health_bonus", 0)
        )


@dataclass
class InventorySlot:
    """A slot in the inventory holding an item and quantity."""
    item: Item
    quantity: int = 1
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "item": self.item.to_dict(),
            "quantity": self.quantity
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'InventorySlot':
        """Create from dictionary."""
        return cls(
            item=Item.from_dict(data["item"]),
            quantity=data.get("quantity", 1)
        )


@dataclass
class Equipment:
    """Tracks equipped items for a character."""
    weapon: Optional[Item] = None
    armor: Optional[Item] = None
    accessory: Optional[Item] = None
    
    def get_total_attack_bonus(self) -> int:
        """Get total attack bonus from all equipment."""
        bonus = 0
        if self.weapon: bonus += self.weapon.attack_bonus
        if self.armor: bonus += self.armor.attack_bonus
        if self.accessory: bonus += self.accessory.attack_bonus
        return bonus
    
    def get_total_defense_bonus(self) -> int:
        """Get total defense bonus from all equipment."""
        bonus = 0
        if self.weapon: bonus += self.weapon.defense_bonus
        if self.armor: bonus += self.armor.defense_bonus
        if self.accessory: bonus += self.accessory.defense_bonus
        return bonus
    
    def get_total_health_bonus(self) -> int:
        """Get total health bonus from all equipment."""
        bonus = 0
        if self.weapon: bonus += self.weapon.health_bonus
        if self.armor: bonus += self.armor.health_bonus
        if self.accessory: bonus += self.accessory.health_bonus
        return bonus
    
    def get_equipped_in_slot(self, slot: EquipSlot) -> Optional[Item]:
        """Get item equipped in a specific slot."""
        if slot == EquipSlot.WEAPON: return self.weapon
        if slot == EquipSlot.ARMOR: return self.armor
        if slot == EquipSlot.ACCESSORY: return self.accessory
        return None
    
    def equip(self, item: Item) -> Optional[Item]:
        """
        Equip an item and return the previously equipped item (if any).
        
        Args:
            item: Item to equip
            
        Returns:
            Previously equipped item or None
        """
        if not item.can_equip():
            return None
        
        previous = None
        
        if item.equip_slot == EquipSlot.WEAPON:
            previous = self.weapon
            self.weapon = item
        elif item.equip_slot == EquipSlot.ARMOR:
            previous = self.armor
            self.armor = item
        elif item.equip_slot == EquipSlot.ACCESSORY:
            previous = self.accessory
            self.accessory = item
        
        return previous
    
    def unequip(self, slot: EquipSlot) -> Optional[Item]:
        """
        Unequip an item from a slot.
        
        Args:
            slot: Slot to unequip from
            
        Returns:
            The unequipped item or None
        """
        item = None
        
        if slot == EquipSlot.WEAPON:
            item = self.weapon
            self.weapon = None
        elif slot == EquipSlot.ARMOR:
            item = self.armor
            self.armor = None
        elif slot == EquipSlot.ACCESSORY:
            item = self.accessory
            self.accessory = None
        
        return item
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "weapon": self.weapon.to_dict() if self.weapon else None,
            "armor": self.armor.to_dict() if self.armor else None,
            "accessory": self.accessory.to_dict() if self.accessory else None
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Equipment':
        """Create from dictionary."""
        return cls(
            weapon=Item.from_dict(data["weapon"]) if data.get("weapon") else None,
            armor=Item.from_dict(data["armor"]) if data.get("armor") else None,
            accessory=Item.from_dict(data["accessory"]) if data.get("accessory") else None
        )


@dataclass
class UseResult:
    """Result of using an item."""
    success: bool
    message: str
    effect_applied: Optional[ItemEffect] = None
    item_consumed: bool = False


class Inventory:
    """
    Player inventory for storing and managing items.
    
    Features:
    - Capacity-limited storage
    - Item stacking
    - Equipment management
    - Item usage
    
    Example:
        inventory = Inventory(max_slots=20)
        inventory.add_item(health_potion)
        
        if inventory.has_item("health_potion"):
            result = inventory.use_item("health_potion", player)
    """
    
    def __init__(self, max_slots: int = 20, owner_name: str = ""):
        """
        Initialize inventory.
        
        Args:
            max_slots: Maximum number of unique item types
            owner_name: Name of the inventory owner
        """
        self.max_slots = max_slots
        self.owner_name = owner_name
        self._slots: Dict[str, InventorySlot] = {}  # item_id -> slot
        self._equipment = Equipment()
        self._gold: int = 0
    
    @property
    def equipment(self) -> Equipment:
        """Get equipment manager."""
        return self._equipment
    
    @property
    def gold(self) -> int:
        """Get current gold."""
        return self._gold
    
    @gold.setter
    def gold(self, value: int) -> None:
        """Set gold amount."""
        self._gold = max(0, value)
    
    @property
    def slot_count(self) -> int:
        """Get number of used slots."""
        return len(self._slots)
    
    @property
    def is_full(self) -> bool:
        """Check if inventory is full."""
        return self.slot_count >= self.max_slots
    
    def add_item(self, item: Item, quantity: int = 1) -> int:
        """
        Add an item to the inventory.
        
        Args:
            item: Item to add
            quantity: Number to add
            
        Returns:
            Number of items actually added
        """
        if quantity <= 0:
            return 0
        
        added = 0
        
        # Check if item already exists and is stackable
        if item.id in self._slots and item.stackable:
            slot = self._slots[item.id]
            space = slot.item.max_stack - slot.quantity
            to_add = min(quantity, space)
            slot.quantity += to_add
            added += to_add
            quantity -= to_add
        
        # Add remaining to new slot if space available
        if quantity > 0 and not self.is_full:
            if item.stackable:
                add_qty = min(quantity, item.max_stack)
            else:
                add_qty = 1
            
            self._slots[item.id] = InventorySlot(item=item, quantity=add_qty)
            added += add_qty
        
        if added > 0:
            logger.debug(f"Added {added}x {item.name} to {self.owner_name}'s inventory")
        
        return added
    
    def remove_item(self, item_id: str, quantity: int = 1) -> int:
        """
        Remove an item from the inventory.
        
        Args:
            item_id: ID of item to remove
            quantity: Number to remove
            
        Returns:
            Number of items actually removed
        """
        if item_id not in self._slots:
            return 0
        
        slot = self._slots[item_id]
        removed = min(quantity, slot.quantity)
        slot.quantity -= removed
        
        if slot.quantity <= 0:
            del self._slots[item_id]
        
        if removed > 0:
            logger.debug(f"Removed {removed}x {slot.item.name} from {self.owner_name}'s inventory")
        
        return removed
    
    def has_item(self, item_id: str, quantity: int = 1) -> bool:
        """Check if inventory has at least quantity of an item."""
        if item_id not in self._slots:
            return False
        return self._slots[item_id].quantity >= quantity
    
    def get_item(self, item_id: str) -> Optional[Item]:
        """Get an item by ID without removing it."""
        if item_id in self._slots:
            return self._slots[item_id].item
        return None
    
    def get_quantity(self, item_id: str) -> int:
        """Get quantity of an item."""
        if item_id in self._slots:
            return self._slots[item_id].quantity
        return 0
    
    def get_all_items(self) -> List[InventorySlot]:
        """Get all inventory slots."""
        return list(self._slots.values())
    
    def get_items_by_type(self, item_type: ItemType) -> List[InventorySlot]:
        """Get all items of a specific type."""
        return [s for s in self._slots.values() if s.item.item_type == item_type]
    
    def use_item(self, item_id: str, target: 'Player') -> UseResult:
        """
        Use an item on a target.
        
        Args:
            item_id: ID of item to use
            target: Target player for the effect
            
        Returns:
            UseResult with outcome
        """
        if not self.has_item(item_id):
            return UseResult(success=False, message="Item not found in inventory")
        
        item = self._slots[item_id].item
        
        if not item.can_use():
            return UseResult(success=False, message=f"{item.name} cannot be used")
        
        # Apply effect
        effect = item.effect
        messages = []
        
        if effect.heal > 0:
            healed = target.heal(effect.heal)
            messages.append(f"Healed {healed} HP")
        
        if effect.damage > 0:
            damage = target.take_damage(effect.damage)
            messages.append(f"Took {damage} damage")
        
        if effect.buff_attack != 0:
            target.add_temp_modifier('attack', effect.buff_attack)
            messages.append(f"Attack {'increased' if effect.buff_attack > 0 else 'decreased'} by {abs(effect.buff_attack)}")
        
        if effect.buff_defense != 0:
            target.add_temp_modifier('defense', effect.buff_defense)
            messages.append(f"Defense {'increased' if effect.buff_defense > 0 else 'decreased'} by {abs(effect.buff_defense)}")
        
        if effect.remove_status:
            if hasattr(target, 'remove_status_effect'):
                target.remove_status_effect(effect.remove_status)
                messages.append(f"Removed {effect.remove_status}")
        
        if effect.apply_status:
            if hasattr(target, 'apply_status_effect'):
                target.apply_status_effect(effect.apply_status, effect.duration)
                messages.append(f"Applied {effect.apply_status}")
        
        # Consume item if consumable
        consumed = False
        if item.consumable:
            self.remove_item(item_id, 1)
            consumed = True
        
        return UseResult(
            success=True,
            message=f"Used {item.name}: " + ", ".join(messages),
            effect_applied=effect,
            item_consumed=consumed
        )
    
    def equip_item(self, item_id: str) -> tuple[bool, str, Optional[Item]]:
        """
        Equip an item from inventory.
        
        Args:
            item_id: ID of item to equip
            
        Returns:
            Tuple of (success, message, previously_equipped_item)
        """
        if not self.has_item(item_id):
            return False, "Item not found in inventory", None
        
        item = self._slots[item_id].item
        
        if not item.can_equip():
            return False, f"{item.name} cannot be equipped", None
        
        # Remove from inventory
        self.remove_item(item_id, 1)
        
        # Equip and get previous item
        previous = self._equipment.equip(item)
        
        # Add previous item back to inventory if exists
        if previous:
            self.add_item(previous, 1)
        
        return True, f"Equipped {item.name}", previous
    
    def unequip_item(self, slot: EquipSlot) -> tuple[bool, str]:
        """
        Unequip an item from a slot.
        
        Args:
            slot: Equipment slot to unequip
            
        Returns:
            Tuple of (success, message)
        """
        if self.is_full:
            return False, "Inventory is full"
        
        item = self._equipment.unequip(slot)
        
        if not item:
            return False, "Nothing equipped in that slot"
        
        self.add_item(item, 1)
        return True, f"Unequipped {item.name}"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "max_slots": self.max_slots,
            "owner_name": self.owner_name,
            "slots": {k: v.to_dict() for k, v in self._slots.items()},
            "equipment": self._equipment.to_dict(),
            "gold": self._gold
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Inventory':
        """Create from dictionary."""
        inv = cls(
            max_slots=data.get("max_slots", 20),
            owner_name=data.get("owner_name", "")
        )
        
        for item_id, slot_data in data.get("slots", {}).items():
            slot = InventorySlot.from_dict(slot_data)
            inv._slots[item_id] = slot
        
        if data.get("equipment"):
            inv._equipment = Equipment.from_dict(data["equipment"])
        
        inv._gold = data.get("gold", 0)
        
        return inv


class InventorySystem:
    """
    System for managing inventories across the game.
    
    Provides centralized item management and events.
    
    Example:
        system = InventorySystem(event_system)
        
        # Add item to player
        success = system.give_item(player, item)
        
        # Use item
        result = system.use_item(player, "health_potion")
    """
    
    def __init__(self, event_system: Optional[EventSystem] = None):
        """
        Initialize the inventory system.
        
        Args:
            event_system: Optional event system for emitting events
        """
        self._events = event_system
        self._item_database: Dict[str, Item] = {}
    
    def register_item(self, item: Item) -> None:
        """Register an item in the database."""
        self._item_database[item.id] = item
        logger.debug(f"Registered item: {item.name} ({item.id})")
    
    def get_item_template(self, item_id: str) -> Optional[Item]:
        """Get an item template from the database."""
        return self._item_database.get(item_id)
    
    def create_item(self, item_id: str) -> Optional[Item]:
        """Create a new instance of an item from the database."""
        template = self.get_item_template(item_id)
        if template:
            return Item.from_dict(template.to_dict())
        return None
    
    def give_item(self, player: 'Player', item: Item, quantity: int = 1) -> bool:
        """
        Give an item to a player.
        
        Args:
            player: Player to give item to
            item: Item to give
            quantity: Number of items
            
        Returns:
            True if item was added
        """
        if not hasattr(player, 'inventory'):
            return False
        
        added = player.inventory.add_item(item, quantity)
        
        if added > 0 and self._events:
            self._events.emit(EventType.ITEM_ACQUIRED, {
                'player': player.name,
                'item': item.name,
                'quantity': added
            })
        
        return added > 0
    
    def take_item(self, player: 'Player', item_id: str, quantity: int = 1) -> bool:
        """
        Take an item from a player.
        
        Args:
            player: Player to take from
            item_id: ID of item to take
            quantity: Number to take
            
        Returns:
            True if items were removed
        """
        if not hasattr(player, 'inventory'):
            return False
        
        removed = player.inventory.remove_item(item_id, quantity)
        
        if removed > 0 and self._events:
            self._events.emit(EventType.ITEM_LOST, {
                'player': player.name,
                'item_id': item_id,
                'quantity': removed
            })
        
        return removed > 0
    
    def use_item(self, player: 'Player', item_id: str, target: Optional['Player'] = None) -> UseResult:
        """
        Use an item from a player's inventory.
        
        Args:
            player: Player using the item
            item_id: ID of item to use
            target: Target for the effect (defaults to self)
            
        Returns:
            UseResult with outcome
        """
        if not hasattr(player, 'inventory'):
            return UseResult(success=False, message="Player has no inventory")
        
        target = target or player
        result = player.inventory.use_item(item_id, target)
        
        if result.success and self._events:
            self._events.emit(EventType.ITEM_USED, {
                'player': player.name,
                'item_id': item_id,
                'target': target.name,
                'effect': result.effect_applied.to_dict() if result.effect_applied else None
            })
        
        return result
    
    def load_items_from_story(self, story_data: Dict[str, Any]) -> int:
        """
        Load items from compiled story data.
        
        Args:
            story_data: The story.json data
            
        Returns:
            Number of items loaded
        """
        items_loaded = 0
        config = story_data.get('config', {})
        items_data = config.get('items', [])
        
        for item_data in items_data:
            try:
                item = Item.from_dict(item_data)
                self.register_item(item)
                items_loaded += 1
            except Exception as e:
                logger.warning(f"Failed to load item: {e}")
        
        logger.info(f"Loaded {items_loaded} items from story data")
        return items_loaded


# Pre-defined common items for easy access
COMMON_ITEMS = {
    "health_potion": Item(
        id="health_potion",
        name="Health Potion",
        description="A red potion that restores 30 HP.",
        item_type=ItemType.CONSUMABLE,
        rarity=ItemRarity.COMMON,
        effect=ItemEffect(heal=30),
        value=25,
        stackable=True,
        consumable=True
    ),
    "greater_health_potion": Item(
        id="greater_health_potion",
        name="Greater Health Potion",
        description="A potent red potion that restores 75 HP.",
        item_type=ItemType.CONSUMABLE,
        rarity=ItemRarity.UNCOMMON,
        effect=ItemEffect(heal=75),
        value=75,
        stackable=True,
        consumable=True
    ),
    "attack_elixir": Item(
        id="attack_elixir",
        name="Attack Elixir",
        description="Boosts attack by 5 for the next combat.",
        item_type=ItemType.CONSUMABLE,
        rarity=ItemRarity.UNCOMMON,
        effect=ItemEffect(buff_attack=5, duration=3),
        value=50,
        stackable=True,
        consumable=True
    ),
    "defense_elixir": Item(
        id="defense_elixir",
        name="Defense Elixir",
        description="Boosts defense by 5 for the next combat.",
        item_type=ItemType.CONSUMABLE,
        rarity=ItemRarity.UNCOMMON,
        effect=ItemEffect(buff_defense=5, duration=3),
        value=50,
        stackable=True,
        consumable=True
    ),
    "antidote": Item(
        id="antidote",
        name="Antidote",
        description="Cures poison status.",
        item_type=ItemType.CONSUMABLE,
        rarity=ItemRarity.COMMON,
        effect=ItemEffect(remove_status="poison"),
        value=15,
        stackable=True,
        consumable=True
    ),
    "iron_sword": Item(
        id="iron_sword",
        name="Iron Sword",
        description="A sturdy iron blade.",
        item_type=ItemType.WEAPON,
        rarity=ItemRarity.COMMON,
        equip_slot=EquipSlot.WEAPON,
        attack_bonus=5,
        value=100
    ),
    "steel_sword": Item(
        id="steel_sword",
        name="Steel Sword",
        description="A well-crafted steel blade.",
        item_type=ItemType.WEAPON,
        rarity=ItemRarity.UNCOMMON,
        equip_slot=EquipSlot.WEAPON,
        attack_bonus=10,
        value=250
    ),
    "leather_armor": Item(
        id="leather_armor",
        name="Leather Armor",
        description="Basic protection made of treated leather.",
        item_type=ItemType.ARMOR,
        rarity=ItemRarity.COMMON,
        equip_slot=EquipSlot.ARMOR,
        defense_bonus=3,
        value=75
    ),
    "chainmail": Item(
        id="chainmail",
        name="Chainmail",
        description="Interlocking metal rings provide solid protection.",
        item_type=ItemType.ARMOR,
        rarity=ItemRarity.UNCOMMON,
        equip_slot=EquipSlot.ARMOR,
        defense_bonus=7,
        value=200
    ),
    "lucky_charm": Item(
        id="lucky_charm",
        name="Lucky Charm",
        description="A mysterious charm that grants good fortune.",
        item_type=ItemType.ACCESSORY,
        rarity=ItemRarity.RARE,
        equip_slot=EquipSlot.ACCESSORY,
        attack_bonus=2,
        defense_bonus=2,
        value=150
    )
}

