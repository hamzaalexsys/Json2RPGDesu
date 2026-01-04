import React, { useState, useEffect } from 'react';
import { Box, Text } from 'ink';
import { colors, asciiArt, japanese, box, getNeonColorCycle } from '../theme.js';
import { GlitchText } from '../components/GlitchText.js';

interface TitleScreenProps {
  onContinue?: () => void;
}

/**
 * TitleScreen - Cyberpunk neon title screen
 * 
 * Features animated ASCII art title, glitch effects,
 * and Japanese subtitle with pulsing neon colors
 */
export const TitleScreen: React.FC<TitleScreenProps> = ({ onContinue }) => {
  const [colorIndex, setColorIndex] = useState(0);
  const [showPrompt, setShowPrompt] = useState(true);
  
  // Animate colors
  useEffect(() => {
    const colorInterval = setInterval(() => {
      setColorIndex(prev => prev + 1);
    }, 500);
    
    const blinkInterval = setInterval(() => {
      setShowPrompt(prev => !prev);
    }, 800);
    
    return () => {
      clearInterval(colorInterval);
      clearInterval(blinkInterval);
    };
  }, []);
  
  const primaryColor = getNeonColorCycle(colorIndex);
  const secondaryColor = getNeonColorCycle(colorIndex + 2);
  
  return (
    <Box flexDirection="column" alignItems="center">
      {/* Top decorative border */}
      <Box>
        <Text color={primaryColor}>
          {box.topLeft}{box.horizontal.repeat(60)}{box.topRight}
        </Text>
      </Box>
      
      {/* Scanline effect header */}
      <Box>
        <Text color={colors.dimGray}>
          {box.lightShade.repeat(62)}
        </Text>
      </Box>
      
      {/* Main title ASCII art */}
      <Box flexDirection="column" alignItems="center" marginY={1}>
        {asciiArt.titleSmall.split('\n').map((line, index) => (
          <Text key={index} color={primaryColor} bold>
            {line}
          </Text>
        ))}
      </Box>
      
      {/* Glitching subtitle */}
      <Box marginY={1}>
        <GlitchText intensity={0.05} color={secondaryColor}>
          ═══════════════════════════════════════
        </GlitchText>
      </Box>
      
      {/* Japanese title */}
      <Box>
        <Text color={colors.neonPink} bold>★ </Text>
        <Text color={colors.neonCyan}>{japanese.title}</Text>
        <Text color={colors.neonPink} bold> ★</Text>
      </Box>
      
      {/* Subtitle */}
      <Box marginTop={1}>
        <Text color={colors.gold}>{asciiArt.subtitle}</Text>
      </Box>
      
      {/* Decorative line */}
      <Box marginY={1}>
        <Text color={secondaryColor}>
          ✧･ﾟ: *✧･ﾟ:* CYBERPUNK RPG *:･ﾟ✧*:･ﾟ✧
        </Text>
      </Box>
      
      {/* Description */}
      <Box marginY={1}>
        <Text color={colors.dimGray}>
          A Kawaii Interactive Anime-Inspired Adventure
        </Text>
      </Box>
      
      {/* Version and credits */}
      <Box marginTop={1}>
        <Text color={colors.dimGray}>v2.0.0 </Text>
        <Text color={colors.neonPurple}>│</Text>
        <Text color={colors.dimGray}> 80年代ネオン</Text>
      </Box>
      
      {/* Scanline effect footer */}
      <Box marginTop={1}>
        <Text color={colors.dimGray}>
          {box.lightShade.repeat(62)}
        </Text>
      </Box>
      
      {/* Bottom border */}
      <Box>
        <Text color={primaryColor}>
          {box.bottomLeft}{box.horizontal.repeat(60)}{box.bottomRight}
        </Text>
      </Box>
      
      {/* Press any key prompt */}
      <Box marginTop={2}>
        {showPrompt && (
          <Text color={colors.neonCyan}>
            {'>'} Press any key to continue... 続ける {'<'}
          </Text>
        )}
      </Box>
    </Box>
  );
};

export default TitleScreen;

