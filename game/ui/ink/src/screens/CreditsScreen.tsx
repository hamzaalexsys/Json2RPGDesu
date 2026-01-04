import React, { useState, useEffect } from 'react';
import { Box, Text } from 'ink';
import { colors, box, japanese, asciiArt, getNeonColorCycle } from '../theme.js';

interface CreditsScreenProps {
  onBack?: () => void;
}

/**
 * CreditsScreen - Animated credits display
 * 
 * Shows credits with scrolling/animated neon effects
 * and Japanese styling
 */
export const CreditsScreen: React.FC<CreditsScreenProps> = ({ onBack }) => {
  const [colorIndex, setColorIndex] = useState(0);
  
  useEffect(() => {
    const interval = setInterval(() => {
      setColorIndex(prev => prev + 1);
    }, 500);
    return () => clearInterval(interval);
  }, []);
  
  const borderColor = getNeonColorCycle(colorIndex);
  
  const credits = [
    { role: 'Game Engine', name: 'Json2RPGDesu Team', japanese: 'ゲームエンジン' },
    { role: 'UI Design', name: 'Cyberpunk Division', japanese: 'UIデザイン' },
    { role: 'Story System', name: 'Narrative Core', japanese: 'ストーリー' },
    { role: 'Special Thanks', name: 'Python & React Communities', japanese: 'スペシャルサンクス' },
  ];
  
  return (
    <Box flexDirection="column" alignItems="center">
      {/* Header */}
      <Box>
        <Text color={borderColor}>
          {box.topLeft}{box.horizontal.repeat(44)}{box.topRight}
        </Text>
      </Box>
      <Box>
        <Text color={borderColor}>{box.vertical}</Text>
        <Text color={colors.neonPink} bold>      </Text>
        <Text color={colors.gold}>{japanese.credits}</Text>
        <Text color={colors.neonCyan} bold> CREDITS </Text>
        <Text color={colors.gold}>{japanese.credits}</Text>
        <Text color={colors.neonPink} bold>      </Text>
        <Text color={borderColor}>{box.vertical}</Text>
      </Box>
      <Box>
        <Text color={borderColor}>
          {box.teeRight}{box.horizontal.repeat(44)}{box.teeLeft}
        </Text>
      </Box>
      
      {/* Credits list */}
      {credits.map((credit, index) => (
        <Box key={index} flexDirection="column" marginY={1}>
          <Box>
            <Text color={borderColor}>{box.vertical}  </Text>
            <Text color={colors.neonCyan} bold>{credit.role}</Text>
            <Text color={colors.dimGray}> {credit.japanese}</Text>
            <Text color={borderColor}>
              {' '.repeat(Math.max(0, 30 - credit.role.length - credit.japanese.length))}{box.vertical}
            </Text>
          </Box>
          <Box>
            <Text color={borderColor}>{box.vertical}    </Text>
            <Text color={colors.neonPink}>{credit.name}</Text>
            <Text color={borderColor}>
              {' '.repeat(Math.max(0, 36 - credit.name.length))}{box.vertical}
            </Text>
          </Box>
        </Box>
      ))}
      
      {/* Decorative */}
      <Box marginY={1}>
        <Text color={borderColor}>{box.vertical}</Text>
        <Text color={colors.gold}>
          {' '.repeat(10)}✧･ﾟ: *✧･ﾟ:* ★ *:･ﾟ✧*:･ﾟ✧{' '.repeat(10)}
        </Text>
        <Text color={borderColor}>{box.vertical}</Text>
      </Box>
      
      {/* Thank you message */}
      <Box>
        <Text color={borderColor}>{box.vertical}</Text>
        <Text color={colors.matrixGreen}>
          {' '.repeat(8)}(｡◕‿◕｡) Arigatou! Thank you! (｡◕‿◕｡){' '.repeat(4)}
        </Text>
        <Text color={borderColor}>{box.vertical}</Text>
      </Box>
      
      {/* Footer */}
      <Box>
        <Text color={borderColor}>
          {box.bottomLeft}{box.horizontal.repeat(44)}{box.bottomRight}
        </Text>
      </Box>
      
      {/* Back prompt */}
      <Box marginTop={2}>
        <Text color={colors.dimGray}>Press any key to return...</Text>
      </Box>
    </Box>
  );
};

export default CreditsScreen;

