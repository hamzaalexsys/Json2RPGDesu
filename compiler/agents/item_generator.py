"""
Item Generator Agent for creating game items from source text.

This agent extracts and generates items based on the source material:
- Weapons and armor from descriptions
- Quest items from story elements
- Consumables appropriate to the setting
- Treasure and rewards
"""

import asyncio
import logging
import re
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Set

from compiler.agents.base import BaseAgent
from compiler.agents.context_manager import ContextManager, ContextStrategy, ContextConfig

logger = logging.getLogger(__name__)


@dataclass
class GeneratedItem:
    """A generated item for the game."""
    id: str
    name: str
    description: str
    item_type: str  # weapon, armor, accessory, consumable, key, misc
    rarity: str = "common"
    
    # Stats (for equipment)
    attack_bonus: int = 0
    defense_bonus: int = 0
    health_bonus: int = 0
    
    # Effects (for consumables)
    effect_heal: int = 0
    effect_buff_attack: int = 0
    effect_buff_defense: int = 0
    effect_remove_status: Optional[str] = None
    
    # Properties
    value: int = 10
    stackable: bool = False
    consumable: bool = False
    equip_slot: str = "none"
    
    # Source tracking
    source_chapter: Optional[str] = None
    extracted_from: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        result = {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "item_type": self.item_type,
            "rarity": self.rarity,
            "value": self.value,
            "stackable": self.stackable,
            "consumable": self.consumable,
        }
        
        if self.attack_bonus:
            result["attack_bonus"] = self.attack_bonus
        if self.defense_bonus:
            result["defense_bonus"] = self.defense_bonus
        if self.health_bonus:
            result["health_bonus"] = self.health_bonus
        if self.equip_slot != "none":
            result["equip_slot"] = self.equip_slot
        
        if self.effect_heal or self.effect_buff_attack or self.effect_buff_defense or self.effect_remove_status:
            result["effect"] = {}
            if self.effect_heal:
                result["effect"]["heal"] = self.effect_heal
            if self.effect_buff_attack:
                result["effect"]["buff_attack"] = self.effect_buff_attack
            if self.effect_buff_defense:
                result["effect"]["buff_defense"] = self.effect_buff_defense
            if self.effect_remove_status:
                result["effect"]["remove_status"] = self.effect_remove_status
        
        return result


@dataclass
class ItemCatalog:
    """Catalog of all generated items."""
    items: List[GeneratedItem] = field(default_factory=list)
    by_type: Dict[str, List[str]] = field(default_factory=dict)
    by_rarity: Dict[str, List[str]] = field(default_factory=dict)
    by_chapter: Dict[str, List[str]] = field(default_factory=dict)
    
    def add_item(self, item: GeneratedItem) -> None:
        """Add item to catalog with indexing."""
        self.items.append(item)
        
        # Index by type
        if item.item_type not in self.by_type:
            self.by_type[item.item_type] = []
        self.by_type[item.item_type].append(item.id)
        
        # Index by rarity
        if item.rarity not in self.by_rarity:
            self.by_rarity[item.rarity] = []
        self.by_rarity[item.rarity].append(item.id)
        
        # Index by chapter
        if item.source_chapter:
            if item.source_chapter not in self.by_chapter:
                self.by_chapter[item.source_chapter] = []
            self.by_chapter[item.source_chapter].append(item.id)
    
    def get_item(self, item_id: str) -> Optional[GeneratedItem]:
        """Get item by ID."""
        for item in self.items:
            if item.id == item_id:
                return item
        return None
    
    def get_items_for_chapter(self, chapter: str) -> List[GeneratedItem]:
        """Get items appropriate for a chapter."""
        item_ids = self.by_chapter.get(chapter, [])
        return [i for i in self.items if i.id in item_ids]
    
    def get_items_by_type(self, item_type: str) -> List[GeneratedItem]:
        """Get all items of a type."""
        item_ids = self.by_type.get(item_type, [])
        return [i for i in self.items if i.id in item_ids]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "items": [i.to_dict() for i in self.items],
            "by_type": self.by_type,
            "by_rarity": self.by_rarity,
            "by_chapter": self.by_chapter
        }


class ItemGeneratorAgent(BaseAgent):
    """
    LLM agent that generates items from source text.
    
    Creates:
    - Equipment based on described weapons/armor
    - Quest items from story elements
    - Consumables appropriate to setting
    - Balanced stats based on game progression
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._context_manager = ContextManager(
            ContextConfig(
                max_context_tokens=20000,
                max_chunk_tokens=6000,
                overlap_tokens=200
            ),
            self._client
        )
        self._generated_ids: Set[str] = set()
    
    @property
    def agent_name(self) -> str:
        return "item_generator"
    
    async def generate_items(
        self,
        source_text: str,
        chapter: Optional[str] = None,
        chapter_index: int = 0,
        total_chapters: int = 10,
        setting: str = "fantasy"
    ) -> ItemCatalog:
        """
        Generate items from source text.
        
        Args:
            source_text: Source material to extract from
            chapter: Chapter identifier
            chapter_index: Current chapter number
            total_chapters: Total chapters
            setting: Genre/setting for appropriate items
            
        Returns:
            Catalog of generated items
        """
        self._generated_ids.clear()
        
        context = {
            'chapter': chapter,
            'chapter_index': chapter_index,
            'total_chapters': total_chapters,
            'setting': setting
        }
        
        result = await self._context_manager.process_with_fallback(
            content=source_text,
            processor=self._extract_items_from_chunk,
            context=context,
            strategy=ContextStrategy.PARALLEL
        )
        
        # Build catalog
        catalog = ItemCatalog()
        item_counter = 0
        
        for chunk_items in result.results:
            if not chunk_items:
                continue
            for item_data in chunk_items:
                # Generate unique ID
                base_id = self._generate_item_id(item_data.get('name', f'item_{item_counter}'))
                while base_id in self._generated_ids:
                    item_counter += 1
                    base_id = f"{base_id}_{item_counter}"
                self._generated_ids.add(base_id)
                
                item = self._create_item_from_data(
                    item_data, base_id, chapter, chapter_index, total_chapters
                )
                catalog.add_item(item)
                item_counter += 1
        
        # Add setting-appropriate consumables if none generated
        if not catalog.get_items_by_type("consumable"):
            default_consumables = self._generate_default_consumables(setting, chapter_index)
            for item in default_consumables:
                catalog.add_item(item)
        
        logger.info(f"Generated {len(catalog.items)} items for {chapter or 'text'}")
        return catalog
    
    async def _extract_items_from_chunk(
        self,
        content: str,
        context: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Extract items from a chunk of text."""
        
        setting = context.get('setting', 'fantasy')
        
        system_prompt = f"""You are a game item designer extracting items from {setting} narrative text.
Identify items mentioned or implied that would work well in an RPG:
- Weapons and armor
- Quest items and keys
- Consumables (potions, food)
- Treasures and valuables
- Tools and equipment

Create balanced, setting-appropriate items."""
        
        user_prompt = f"""Extract items from this text and design them for a {setting} RPG.

TEXT:
{content}

For each item found, provide:
1. name: Item name
2. description: Flavor text description
3. item_type: weapon/armor/accessory/consumable/key/misc
4. rarity: common/uncommon/rare/epic/legendary
5. stats: attack_bonus, defense_bonus, health_bonus (if equipment)
6. effects: heal, buff_attack, buff_defense (if consumable)
7. extracted_from: Brief quote or reference from text

Return JSON array:
[
  {{
    "name": "Iron Sword",
    "description": "A well-forged blade...",
    "item_type": "weapon",
    "rarity": "common",
    "attack_bonus": 5,
    "extracted_from": "He drew his iron sword..."
  }}
]

Extract 5-10 items if present. Return ONLY the JSON array."""
        
        try:
            response = await self._generate(system_prompt, user_prompt)
            items = self._extract_json_from_response(response)
            
            if isinstance(items, list):
                return items
            return []
        except Exception as e:
            logger.error(f"Error extracting items: {e}")
            return []
    
    def _create_item_from_data(
        self,
        data: Dict[str, Any],
        item_id: str,
        chapter: Optional[str],
        chapter_index: int,
        total_chapters: int
    ) -> GeneratedItem:
        """Create a GeneratedItem from extracted data."""
        
        item_type = data.get('item_type', 'misc')
        rarity = data.get('rarity', 'common')
        
        # Calculate base value from rarity
        rarity_values = {
            'common': 10,
            'uncommon': 50,
            'rare': 150,
            'epic': 500,
            'legendary': 1500
        }
        base_value = rarity_values.get(rarity, 10)
        
        # Scale stats based on chapter progression
        progress = chapter_index / max(total_chapters - 1, 1)
        stat_multiplier = 1 + progress * 2  # Stats grow 1x to 3x
        
        # Get stats
        attack_bonus = int(data.get('attack_bonus', 0) * stat_multiplier)
        defense_bonus = int(data.get('defense_bonus', 0) * stat_multiplier)
        health_bonus = int(data.get('health_bonus', 0) * stat_multiplier)
        
        # Determine equip slot
        equip_slot = "none"
        if item_type == "weapon":
            equip_slot = "weapon"
        elif item_type == "armor":
            equip_slot = "armor"
        elif item_type == "accessory":
            equip_slot = "accessory"
        
        # Get effects
        effects = data.get('effects', {})
        effect_heal = int(effects.get('heal', data.get('heal', 0)) * stat_multiplier)
        effect_buff_attack = int(effects.get('buff_attack', 0))
        effect_buff_defense = int(effects.get('buff_defense', 0))
        effect_remove_status = effects.get('remove_status')
        
        # Determine properties
        consumable = item_type == "consumable"
        stackable = consumable or item_type in ['misc', 'key']
        
        return GeneratedItem(
            id=item_id,
            name=data.get('name', 'Unknown Item'),
            description=data.get('description', ''),
            item_type=item_type,
            rarity=rarity,
            attack_bonus=attack_bonus,
            defense_bonus=defense_bonus,
            health_bonus=health_bonus,
            effect_heal=effect_heal,
            effect_buff_attack=effect_buff_attack,
            effect_buff_defense=effect_buff_defense,
            effect_remove_status=effect_remove_status,
            value=base_value,
            stackable=stackable,
            consumable=consumable,
            equip_slot=equip_slot,
            source_chapter=chapter,
            extracted_from=data.get('extracted_from', '')
        )
    
    def _generate_item_id(self, name: str) -> str:
        """Generate a valid ID from item name."""
        item_id = name.lower()
        item_id = re.sub(r'[^a-z0-9\s]', '', item_id)
        item_id = re.sub(r'\s+', '_', item_id.strip())
        return item_id[:30]
    
    def _generate_default_consumables(
        self,
        setting: str,
        chapter_index: int
    ) -> List[GeneratedItem]:
        """Generate default consumables appropriate to setting."""
        
        setting_consumables = {
            'fantasy': [
                ('health_potion', 'Health Potion', 'A red potion that restores health.', 25),
                ('mana_elixir', 'Mana Elixir', 'A blue elixir that restores magical energy.', 0),
                ('antidote', 'Antidote', 'Cures poison.', 0),
            ],
            'scifi': [
                ('medkit', 'Medical Kit', 'A compact medical kit with healing supplies.', 25),
                ('stim_pack', 'Stim Pack', 'Enhances combat performance temporarily.', 0),
                ('detox_shot', 'Detox Shot', 'Removes toxins from the system.', 0),
            ],
            'modern': [
                ('first_aid', 'First Aid Kit', 'Basic medical supplies.', 20),
                ('energy_drink', 'Energy Drink', 'Boosts alertness and stamina.', 0),
                ('painkillers', 'Painkillers', 'Reduces pain and minor healing.', 10),
            ]
        }
        
        consumables_data = setting_consumables.get(setting, setting_consumables['fantasy'])
        items = []
        
        # Scale heal amount with chapter
        heal_scale = 1 + chapter_index * 0.15
        
        for item_id, name, desc, base_heal in consumables_data:
            item = GeneratedItem(
                id=item_id,
                name=name,
                description=desc,
                item_type='consumable',
                rarity='common',
                effect_heal=int(base_heal * heal_scale) if base_heal else 0,
                effect_remove_status='poison' if 'antidote' in item_id or 'detox' in item_id else None,
                value=15 + chapter_index * 5,
                stackable=True,
                consumable=True
            )
            items.append(item)
        
        return items
    
    def _extract_json_from_response(self, response: str) -> Any:
        """Extract JSON from LLM response."""
        import json
        
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            pass
        
        match = re.search(r'\[[\s\S]*\]', response)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
        
        match = re.search(r'\{[\s\S]*\}', response)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
        
        return []


def integrate_items_into_story(
    story_data: Dict[str, Any],
    item_catalog: ItemCatalog,
    scenes_by_chapter: Dict[str, List[str]]
) -> Dict[str, Any]:
    """
    Integrate generated items into story data.
    
    Adds:
    - Items to story config
    - Item drops to relevant scenes
    - Shop inventories
    """
    # Add items to config
    if 'config' not in story_data:
        story_data['config'] = {}
    
    story_data['config']['items'] = [i.to_dict() for i in item_catalog.items]
    
    # Add item references to scenes
    scenes = story_data.get('scenes', {})
    
    for chapter, scene_ids in scenes_by_chapter.items():
        chapter_items = item_catalog.get_items_for_chapter(chapter)
        
        if not chapter_items:
            continue
        
        # Distribute items across chapter scenes
        import random
        for item in chapter_items:
            if scene_ids:
                target_scene = random.choice(scene_ids)
                if target_scene in scenes:
                    if 'available_items' not in scenes[target_scene]:
                        scenes[target_scene]['available_items'] = []
                    scenes[target_scene]['available_items'].append(item.id)
    
    return story_data

