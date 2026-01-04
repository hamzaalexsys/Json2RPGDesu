import React, { useState, useEffect } from 'react';
import { Text } from 'ink';
import { colors, glitchText, getRandomGlitch } from '../theme.js';

interface GlitchTextProps {
  children: string;
  intensity?: number;
  active?: boolean;
  color?: string;
  glitchColor?: string;
}

/**
 * GlitchText - Text that randomly glitches with cyberpunk effects
 * 
 * Characters randomly swap to glitch symbols creating
 * that corrupted data/hacker aesthetic
 */
export const GlitchText: React.FC<GlitchTextProps> = ({
  children,
  intensity = 0.1,
  active = true,
  color = colors.neonCyan,
  glitchColor = colors.neonPink,
}) => {
  const [displayText, setDisplayText] = useState(children);
  const [glitchPositions, setGlitchPositions] = useState<number[]>([]);
  
  useEffect(() => {
    if (!active) {
      setDisplayText(children);
      setGlitchPositions([]);
      return;
    }
    
    const interval = setInterval(() => {
      // Randomly glitch some characters
      const newText = children.split('').map((char, i) => {
        if (Math.random() < intensity) {
          return getRandomGlitch();
        }
        return char;
      }).join('');
      
      // Track which positions are glitched for coloring
      const positions: number[] = [];
      for (let i = 0; i < children.length; i++) {
        if (newText[i] !== children[i]) {
          positions.push(i);
        }
      }
      
      setDisplayText(newText);
      setGlitchPositions(positions);
    }, 100);
    
    return () => clearInterval(interval);
  }, [children, intensity, active]);
  
  // Render with glitched characters in different color
  return (
    <Text>
      {displayText.split('').map((char, i) => (
        <Text 
          key={i} 
          color={glitchPositions.includes(i) ? glitchColor : color}
          bold={glitchPositions.includes(i)}
        >
          {char}
        </Text>
      ))}
    </Text>
  );
};

/**
 * TypewriterText - Text that types out character by character
 */
interface TypewriterTextProps {
  children: string;
  speed?: number;
  color?: string;
  onComplete?: () => void;
}

export const TypewriterText: React.FC<TypewriterTextProps> = ({
  children,
  speed = 50,
  color = colors.neonCyan,
  onComplete,
}) => {
  const [displayedLength, setDisplayedLength] = useState(0);
  
  useEffect(() => {
    if (displayedLength >= children.length) {
      onComplete?.();
      return;
    }
    
    const timeout = setTimeout(() => {
      setDisplayedLength(prev => prev + 1);
    }, speed);
    
    return () => clearTimeout(timeout);
  }, [displayedLength, children.length, speed, onComplete]);
  
  return (
    <Text color={color}>
      {children.slice(0, displayedLength)}
      {displayedLength < children.length && (
        <Text color={colors.neonPink}>▌</Text>
      )}
    </Text>
  );
};

export default GlitchText;

