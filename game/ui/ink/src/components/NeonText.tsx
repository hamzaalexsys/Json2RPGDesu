import React, { useState, useEffect } from 'react';
import { Text } from 'ink';
import { colors, getNeonColorCycle } from '../theme.js';

interface NeonTextProps {
  children: string;
  color?: string;
  animate?: boolean;
  glow?: boolean;
  bold?: boolean;
  dimmed?: boolean;
}

/**
 * NeonText - Glowing animated text with neon styling
 * 
 * Can pulse between neon colors for that authentic
 * 80s cyberpunk terminal feel
 */
export const NeonText: React.FC<NeonTextProps> = ({
  children,
  color = colors.neonCyan,
  animate = false,
  glow = false,
  bold = false,
  dimmed = false,
}) => {
  const [colorIndex, setColorIndex] = useState(0);
  
  useEffect(() => {
    if (!animate) return;
    
    const interval = setInterval(() => {
      setColorIndex(prev => prev + 1);
    }, 300);
    
    return () => clearInterval(interval);
  }, [animate]);
  
  const currentColor = animate ? getNeonColorCycle(colorIndex) : color;
  
  return (
    <Text 
      color={currentColor}
      bold={bold || glow}
      dimColor={dimmed}
    >
      {glow ? `✧ ${children} ✧` : children}
    </Text>
  );
};

/**
 * CyberText - Text with Japanese subtitle
 */
interface CyberTextProps {
  english: string;
  japanese: string;
  color?: string;
}

export const CyberText: React.FC<CyberTextProps> = ({
  english,
  japanese,
  color = colors.neonPink,
}) => {
  return (
    <Text>
      <Text color={color} bold>{english}</Text>
      <Text color={colors.neonCyan}> {japanese}</Text>
    </Text>
  );
};

export default NeonText;

