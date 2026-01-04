import React from 'react';
import { Box, Text } from 'ink';
import { colors, box, getHealthColor, createHealthBar } from '../theme.js';

interface HealthBarProps {
  current: number;
  max: number;
  width?: number;
  showNumbers?: boolean;
  showLabel?: boolean;
  label?: string;
  animate?: boolean;
}

/**
 * HealthBar - Neon-styled health bar with gradient coloring
 * 
 * Color shifts from green to red as health decreases
 * With cyberpunk block characters for the bar
 */
export const HealthBar: React.FC<HealthBarProps> = ({
  current,
  max,
  width = 20,
  showNumbers = true,
  showLabel = false,
  label = 'HP',
  animate = false,
}) => {
  const healthColor = getHealthColor(current, max);
  const percentage = Math.round((current / max) * 100);
  const filledWidth = Math.round((current / max) * width);
  const emptyWidth = width - filledWidth;
  
  return (
    <Box>
      {showLabel && (
        <Text color={colors.neonCyan}>{label}: </Text>
      )}
      <Text color={colors.dimGray}>[</Text>
      <Text color={healthColor} bold>
        {box.fullBlock.repeat(filledWidth)}
      </Text>
      <Text color={colors.dimGray}>
        {box.lightShade.repeat(emptyWidth)}
      </Text>
      <Text color={colors.dimGray}>]</Text>
      {showNumbers && (
        <Text color={healthColor}> {current}/{max}</Text>
      )}
    </Box>
  );
};

/**
 * CyberHealthBar - Enhanced health bar with Japanese styling
 */
interface CyberHealthBarProps extends HealthBarProps {
  playerName?: string;
}

export const CyberHealthBar: React.FC<CyberHealthBarProps> = ({
  current,
  max,
  width = 15,
  playerName,
  ...props
}) => {
  const healthColor = getHealthColor(current, max);
  const filledWidth = Math.round((current / max) * width);
  const emptyWidth = width - filledWidth;
  
  return (
    <Box flexDirection="column">
      {playerName && (
        <Box>
          <Text color={colors.neonPink} bold>{playerName}</Text>
          <Text color={colors.neonCyan}> ★</Text>
        </Box>
      )}
      <Box>
        <Text color={healthColor} bold>
          {box.darkShade.repeat(filledWidth)}
        </Text>
        <Text color={colors.dimGray}>
          {box.lightShade.repeat(emptyWidth)}
        </Text>
        <Text color={colors.white}> {current}</Text>
        <Text color={colors.dimGray}>/</Text>
        <Text color={colors.neonCyan}>{max}</Text>
      </Box>
    </Box>
  );
};

/**
 * ProgressBar - Generic progress bar for loading/completion
 */
interface ProgressBarProps {
  progress: number;  // 0-100
  width?: number;
  label?: string;
  color?: string;
}

export const ProgressBar: React.FC<ProgressBarProps> = ({
  progress,
  width = 30,
  label = 'Progress',
  color = colors.neonCyan,
}) => {
  const clampedProgress = Math.max(0, Math.min(100, progress));
  const filledWidth = Math.round((clampedProgress / 100) * width);
  const emptyWidth = width - filledWidth;
  
  return (
    <Box>
      <Text color={colors.neonPink}>{label}: </Text>
      <Text color={colors.dimGray}>[</Text>
      <Text color={color}>{'✿'.repeat(filledWidth)}</Text>
      <Text color={colors.dimGray}>{'·'.repeat(emptyWidth)}</Text>
      <Text color={colors.dimGray}>]</Text>
      <Text color={color}> {clampedProgress.toFixed(1)}%</Text>
    </Box>
  );
};

export default HealthBar;

