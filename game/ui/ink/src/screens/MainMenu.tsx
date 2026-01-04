import React, { useState, useEffect } from 'react';
import { Box, Text, useInput } from 'ink';
import { colors, box, japanese, getNeonColorCycle } from '../theme.js';

interface MenuOption {
  id: string;
  label: string;
  japanese: string;
  description: string;
}

interface MainMenuProps {
  onSelect: (optionId: string) => void;
}

const menuOptions: MenuOption[] = [
  { id: 'new', label: 'NEW GAME', japanese: japanese.newGame, description: 'Start a new adventure' },
  { id: 'load', label: 'LOAD GAME', japanese: japanese.loadGame, description: 'Continue your journey' },
  { id: 'settings', label: 'SETTINGS', japanese: japanese.settings, description: 'Adjust preferences' },
  { id: 'credits', label: 'CREDITS', japanese: japanese.credits, description: 'View the team' },
  { id: 'exit', label: 'EXIT', japanese: japanese.exit, description: 'Goodbye!' },
];

/**
 * MainMenu - Cyberpunk styled main menu
 * 
 * Neon-lit menu with Japanese labels and
 * animated selection indicator
 */
export const MainMenu: React.FC<MainMenuProps> = ({ onSelect }) => {
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [colorIndex, setColorIndex] = useState(0);
  
  // Animate border color
  useEffect(() => {
    const interval = setInterval(() => {
      setColorIndex(prev => prev + 1);
    }, 600);
    return () => clearInterval(interval);
  }, []);
  
  useInput((input, key) => {
    if (key.upArrow) {
      setSelectedIndex(prev => (prev - 1 + menuOptions.length) % menuOptions.length);
    } else if (key.downArrow) {
      setSelectedIndex(prev => (prev + 1) % menuOptions.length);
    } else if (key.return) {
      onSelect(menuOptions[selectedIndex].id);
    } else if (input >= '1' && input <= '5') {
      const index = parseInt(input) - 1;
      if (index < menuOptions.length) {
        setSelectedIndex(index);
        onSelect(menuOptions[index].id);
      }
    }
  });
  
  const borderColor = getNeonColorCycle(colorIndex);
  
  return (
    <Box flexDirection="column" alignItems="center">
      {/* Menu title */}
      <Box marginBottom={1}>
        <Text color={borderColor}>
          {box.topLeft}{box.horizontal.repeat(40)}{box.topRight}
        </Text>
      </Box>
      <Box marginBottom={1}>
        <Text color={borderColor}>{box.vertical}</Text>
        <Text color={colors.neonPink} bold>      メインメニュー </Text>
        <Text color={colors.neonCyan} bold>MAIN MENU</Text>
        <Text color={colors.neonPink} bold>      </Text>
        <Text color={borderColor}>{box.vertical}</Text>
      </Box>
      <Box marginBottom={1}>
        <Text color={borderColor}>
          {box.teeRight}{box.horizontal.repeat(40)}{box.teeLeft}
        </Text>
      </Box>
      
      {/* Menu options */}
      {menuOptions.map((option, index) => {
        const isSelected = index === selectedIndex;
        const optionColor = isSelected ? colors.neonPink : colors.white;
        
        return (
          <Box key={option.id}>
            <Text color={borderColor}>{box.vertical} </Text>
            
            {/* Selection indicator */}
            <Text color={isSelected ? colors.neonCyan : colors.black}>
              {isSelected ? box.arrowRight : ' '}
            </Text>
            
            {/* Number */}
            <Text color={isSelected ? colors.gold : colors.dimGray}>
              [{index + 1}]
            </Text>
            
            {/* Label */}
            <Text color={optionColor} bold={isSelected}>
              {' '}{option.label.padEnd(12)}
            </Text>
            
            {/* Japanese */}
            <Text color={isSelected ? colors.neonCyan : colors.dimGray}>
              {option.japanese}
            </Text>
            
            {/* Padding */}
            <Text color={borderColor}>
              {' '.repeat(Math.max(0, 10 - option.japanese.length))}{box.vertical}
            </Text>
          </Box>
        );
      })}
      
      {/* Bottom border */}
      <Box marginTop={0}>
        <Text color={borderColor}>
          {box.bottomLeft}{box.horizontal.repeat(40)}{box.bottomRight}
        </Text>
      </Box>
      
      {/* Description of selected item */}
      <Box marginTop={1}>
        <Text color={colors.dimGray}>
          {menuOptions[selectedIndex].description}
        </Text>
      </Box>
      
      {/* Controls hint */}
      <Box marginTop={1}>
        <Text color={colors.dimGray}>
          ↑↓ Navigate │ Enter/1-5 Select
        </Text>
      </Box>
    </Box>
  );
};

export default MainMenu;

