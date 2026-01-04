import React, { useState, useEffect } from 'react';
import { Box, Text } from 'ink';
import { colors, box, getNeonColorCycle } from '../theme.js';

interface NeonBoxProps {
  children: React.ReactNode;
  title?: string;
  width?: number;
  borderColor?: string;
  animate?: boolean;
  style?: 'double' | 'single' | 'heavy';
  padding?: number;
}

/**
 * NeonBox - A glowing bordered box with cyberpunk styling
 * 
 * Features neon-colored borders that can pulse/animate
 * with optional Japanese-styled corner decorations
 */
export const NeonBox: React.FC<NeonBoxProps> = ({
  children,
  title,
  width,
  borderColor = colors.neonCyan,
  animate = false,
  style = 'double',
  padding = 1,
}) => {
  const [colorIndex, setColorIndex] = useState(0);
  
  // Animate border color
  useEffect(() => {
    if (!animate) return;
    
    const interval = setInterval(() => {
      setColorIndex(prev => prev + 1);
    }, 500);
    
    return () => clearInterval(interval);
  }, [animate]);
  
  const currentColor = animate ? getNeonColorCycle(colorIndex) : borderColor;
  
  // Select box characters based on style
  const chars = style === 'double' 
    ? { tl: box.topLeft, tr: box.topRight, bl: box.bottomLeft, br: box.bottomRight, h: box.horizontal, v: box.vertical }
    : style === 'heavy'
    ? { tl: box.hTopLeft, tr: box.hTopRight, bl: box.hBottomLeft, br: box.hBottomRight, h: box.hHorizontal, v: box.hVertical }
    : { tl: box.sTopLeft, tr: box.sTopRight, bl: box.sBottomLeft, br: box.sBottomRight, h: box.sHorizontal, v: box.sVertical };
  
  return (
    <Box flexDirection="column" width={width}>
      {/* Top border with optional title */}
      <Box>
        <Text color={currentColor}>
          {chars.tl}
          {title ? (
            <>
              {chars.h.repeat(2)}
              <Text color={colors.neonPink}> {title} </Text>
              {chars.h.repeat(Math.max(0, (width || 40) - title.length - 8))}
            </>
          ) : (
            chars.h.repeat((width || 40) - 2)
          )}
          {chars.tr}
        </Text>
      </Box>
      
      {/* Content */}
      <Box flexDirection="column" paddingX={padding}>
        <Box>
          <Text color={currentColor}>{chars.v}</Text>
          <Box flexGrow={1} paddingX={1}>
            {children}
          </Box>
          <Text color={currentColor}>{chars.v}</Text>
        </Box>
      </Box>
      
      {/* Bottom border */}
      <Box>
        <Text color={currentColor}>
          {chars.bl}
          {chars.h.repeat((width || 40) - 2)}
          {chars.br}
        </Text>
      </Box>
    </Box>
  );
};

export default NeonBox;

