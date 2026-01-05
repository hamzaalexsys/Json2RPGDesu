import React, { useState } from 'react';
import { Box, Text, useInput } from 'ink';
import { colors, box, japanese, emoticons } from '../theme.js';
import { NeonBox } from './NeonBox.js';

interface ItemEffect {
  heal?: number;
  buff_attack?: number;
  buff_defense?: number;
  remove_status?: string;
}

interface Item {
  id: string;
  name: string;
  description: string;
  item_type: string;
  rarity: string;
  quantity?: number;
  effect?: ItemEffect;
  attack_bonus?: number;
  defense_bonus?: number;
}

interface Equipment {
  weapon?: Item;
  armor?: Item;
  accessory?: Item;
}

interface InventoryViewProps {
  items: Item[];
  equipment: Equipment;
  gold: number;
  onUseItem?: (itemId: string) => void;
  onEquipItem?: (itemId: string) => void;
  onClose?: () => void;
}

const RARITY_COLORS: Record<string, string> = {
  common: colors.white,
  uncommon: colors.matrixGreen,
  rare: colors.electricBlue,
  epic: colors.neonPurple,
  legendary: colors.gold,
};

const TYPE_ICONS: Record<string, string> = {
  weapon: '⚔',
  armor: '🛡',
  accessory: '💍',
  consumable: '🧪',
  key: '🔑',
  misc: '📦',
};

export const InventoryView: React.FC<InventoryViewProps> = ({
  items,
  equipment,
  gold,
  onUseItem,
  onEquipItem,
  onClose,
}) => {
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [activeTab, setActiveTab] = useState<'items' | 'equipment'>('items');
  
  // Filter items by type for display
  const consumables = items.filter(i => i.item_type === 'consumable');
  const equipmentItems = items.filter(i => ['weapon', 'armor', 'accessory'].includes(i.item_type));
  const otherItems = items.filter(i => !['consumable', 'weapon', 'armor', 'accessory'].includes(i.item_type));
  
  const displayItems = activeTab === 'items' ? [...consumables, ...otherItems] : equipmentItems;
  
  useInput((input, key) => {
    if (key.escape || input === 'q') {
      onClose?.();
      return;
    }
    
    if (key.tab) {
      setActiveTab(prev => prev === 'items' ? 'equipment' : 'items');
      setSelectedIndex(0);
    }
    
    if (key.upArrow) {
      setSelectedIndex(prev => Math.max(0, prev - 1));
    }
    
    if (key.downArrow) {
      setSelectedIndex(prev => Math.min(displayItems.length - 1, prev + 1));
    }
    
    if (key.return || input === 'u') {
      const item = displayItems[selectedIndex];
      if (item) {
        if (item.item_type === 'consumable') {
          onUseItem?.(item.id);
        } else if (['weapon', 'armor', 'accessory'].includes(item.item_type)) {
          onEquipItem?.(item.id);
        }
      }
    }
  });
  
  const selectedItem = displayItems[selectedIndex];
  
  return (
    <Box flexDirection="column">
      {/* Header */}
      <Box marginBottom={1}>
        <Text color={colors.neonCyan} bold>
          {box.topLeft}{box.horizontal.repeat(30)}{box.topRight}
        </Text>
      </Box>
      <Box marginBottom={1}>
        <Text color={colors.neonPink} bold>
          {emoticons.sparkle} インベントリ INVENTORY {emoticons.sparkle}
        </Text>
      </Box>
      
      {/* Gold display */}
      <Box marginBottom={1}>
        <Text color={colors.gold}>
          💰 Gold: {gold}
        </Text>
      </Box>
      
      {/* Tabs */}
      <Box marginBottom={1}>
        <Text 
          color={activeTab === 'items' ? colors.neonCyan : colors.dimGray}
          underline={activeTab === 'items'}
        >
          [アイテム Items]
        </Text>
        <Text> | </Text>
        <Text 
          color={activeTab === 'equipment' ? colors.neonCyan : colors.dimGray}
          underline={activeTab === 'equipment'}
        >
          [装備 Equipment]
        </Text>
      </Box>
      
      {/* Main content */}
      <Box flexDirection="row">
        {/* Item list */}
        <Box flexDirection="column" width={30}>
          {displayItems.length === 0 ? (
            <Text color={colors.dimGray}>No items...</Text>
          ) : (
            displayItems.map((item, index) => (
              <Box key={item.id}>
                <Text color={index === selectedIndex ? colors.neonPink : colors.white}>
                  {index === selectedIndex ? box.arrowRight : ' '} 
                </Text>
                <Text color={RARITY_COLORS[item.rarity] || colors.white}>
                  {TYPE_ICONS[item.item_type] || '•'} {item.name}
                </Text>
                {item.quantity && item.quantity > 1 && (
                  <Text color={colors.dimGray}> x{item.quantity}</Text>
                )}
              </Box>
            ))
          )}
        </Box>
        
        {/* Item details */}
        <Box flexDirection="column" width={35} marginLeft={2}>
          <NeonBox borderColor={colors.neonPurple}>
            {selectedItem ? (
              <Box flexDirection="column">
                <Text color={RARITY_COLORS[selectedItem.rarity] || colors.white} bold>
                  {selectedItem.name}
                </Text>
                <Text color={colors.dimGray} italic>
                  [{selectedItem.rarity}] {selectedItem.item_type}
                </Text>
                <Text color={colors.white} wrap="wrap">
                  {selectedItem.description}
                </Text>
                
                {/* Stats */}
                {selectedItem.attack_bonus && (
                  <Text color={colors.crimson}>
                    +{selectedItem.attack_bonus} {japanese.attack_stat}
                  </Text>
                )}
                {selectedItem.defense_bonus && (
                  <Text color={colors.electricBlue}>
                    +{selectedItem.defense_bonus} {japanese.defense_stat}
                  </Text>
                )}
                
                {/* Effects */}
                {selectedItem.effect?.heal && (
                  <Text color={colors.matrixGreen}>
                    Heals {selectedItem.effect.heal} HP
                  </Text>
                )}
                {selectedItem.effect?.buff_attack && (
                  <Text color={colors.neonOrange}>
                    +{selectedItem.effect.buff_attack} Attack
                  </Text>
                )}
                {selectedItem.effect?.buff_defense && (
                  <Text color={colors.electricBlue}>
                    +{selectedItem.effect.buff_defense} Defense
                  </Text>
                )}
              </Box>
            ) : (
              <Text color={colors.dimGray}>Select an item...</Text>
            )}
          </NeonBox>
        </Box>
      </Box>
      
      {/* Equipment display */}
      {activeTab === 'equipment' && (
        <Box flexDirection="column" marginTop={1}>
          <Text color={colors.neonCyan} bold>Currently Equipped:</Text>
          <Text color={colors.white}>
            ⚔ Weapon: {equipment.weapon?.name || 'None'}
          </Text>
          <Text color={colors.white}>
            🛡 Armor: {equipment.armor?.name || 'None'}
          </Text>
          <Text color={colors.white}>
            💍 Accessory: {equipment.accessory?.name || 'None'}
          </Text>
        </Box>
      )}
      
      {/* Controls */}
      <Box marginTop={1}>
        <Text color={colors.dimGray}>
          [↑↓] Select  [Enter/U] Use/Equip  [Tab] Switch Tab  [Q] Close
        </Text>
      </Box>
    </Box>
  );
};

export default InventoryView;

