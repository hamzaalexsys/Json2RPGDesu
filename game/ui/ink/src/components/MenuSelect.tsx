import React, { useState } from 'react';
import { Box, Text, useInput } from 'ink';
import { colors, box, japanese } from '../theme.js';

interface MenuItem {
  label: string;
  japanese?: string;
  value: string;
  description?: string;
}

interface MenuSelectProps {
  items: MenuItem[];
  onSelect: (value: string) => void;
  title?: string;
  showNumbers?: boolean;
}

/**
 * MenuSelect - Cyberpunk neon menu with Japanese labels
 * 
 * Navigate with arrow keys, select with Enter
 * Features pulsing selection indicator
 */
export const MenuSelect: React.FC<MenuSelectProps> = ({
  items,
  onSelect,
  title,
  showNumbers = true,
}) => {
  const [selectedIndex, setSelectedIndex] = useState(0);
  
  useInput((input, key) => {
    if (key.upArrow) {
      setSelectedIndex(prev => (prev - 1 + items.length) % items.length);
    } else if (key.downArrow) {
      setSelectedIndex(prev => (prev + 1) % items.length);
    } else if (key.return) {
      onSelect(items[selectedIndex].value);
    } else if (input >= '1' && input <= '9') {
      const index = parseInt(input) - 1;
      if (index < items.length) {
        onSelect(items[index].value);
      }
    }
  });
  
  return (
    <Box flexDirection="column">
      {title && (
        <Box marginBottom={1}>
          <Text color={colors.neonCyan}>{box.topLeft}{box.horizontal.repeat(title.length + 6)}{box.topRight}</Text>
        </Box>
      )}
      {title && (
        <Box marginBottom={1}>
          <Text color={colors.neonCyan}>{box.vertical}  </Text>
          <Text color={colors.neonPink} bold>{title}</Text>
          <Text color={colors.neonCyan}>  {box.vertical}</Text>
        </Box>
      )}
      {title && (
        <Box marginBottom={1}>
          <Text color={colors.neonCyan}>{box.bottomLeft}{box.horizontal.repeat(title.length + 6)}{box.bottomRight}</Text>
        </Box>
      )}
      
      {items.map((item, index) => {
        const isSelected = index === selectedIndex;
        
        return (
          <Box key={item.value} marginY={0}>
            {/* Selection indicator */}
            <Text color={isSelected ? colors.neonPink : colors.dimGray}>
              {isSelected ? box.arrowRight : ' '}{' '}
            </Text>
            
            {/* Number */}
            {showNumbers && (
              <Text color={isSelected ? colors.neonCyan : colors.dimGray}>
                [{index + 1}]{' '}
              </Text>
            )}
            
            {/* Label */}
            <Text 
              color={isSelected ? colors.neonPink : colors.white}
              bold={isSelected}
            >
              {item.label}
            </Text>
            
            {/* Japanese */}
            {item.japanese && (
              <Text color={isSelected ? colors.neonCyan : colors.dimGray}>
                {' '}{item.japanese}
              </Text>
            )}
            
            {/* Description on selected */}
            {isSelected && item.description && (
              <Text color={colors.dimGray}>
                {' '}- {item.description}
              </Text>
            )}
          </Box>
        );
      })}
      
      <Box marginTop={1}>
        <Text color={colors.dimGray}>
          Use ↑↓ arrows or numbers to select, Enter to confirm
        </Text>
      </Box>
    </Box>
  );
};

/**
 * CombatActionMenu - Quick action selection for combat
 */
interface CombatActionMenuProps {
  playerName: string;
  onSelect: (action: string) => void;
}

export const CombatActionMenu: React.FC<CombatActionMenuProps> = ({
  playerName,
  onSelect,
}) => {
  const actions = [
    { key: 'a', label: 'ATTACK', japanese: japanese.attack, color: colors.neonOrange },
    { key: 'd', label: 'DEFEND', japanese: japanese.defend, color: colors.electricBlue },
    { key: 'h', label: 'HEAL', japanese: japanese.heal, color: colors.matrixGreen },
    { key: 's', label: 'SPECIAL', japanese: japanese.special, color: colors.neonPurple },
  ];
  
  useInput((input) => {
    const action = actions.find(a => a.key === input.toLowerCase());
    if (action) {
      onSelect(action.label.toLowerCase());
    }
  });
  
  return (
    <Box flexDirection="column">
      <Box marginBottom={1}>
        <Text color={colors.neonPink} bold>{playerName}</Text>
        <Text color={colors.neonCyan}>'s turn! What will you do?</Text>
      </Box>
      
      <Box>
        {actions.map((action, index) => (
          <Box key={action.key} marginRight={2}>
            <Text color={action.color} bold>[{action.key.toUpperCase()}]</Text>
            <Text color={colors.white}>{action.label}</Text>
            <Text color={colors.dimGray}> {action.japanese}</Text>
          </Box>
        ))}
      </Box>
    </Box>
  );
};

export default MenuSelect;

