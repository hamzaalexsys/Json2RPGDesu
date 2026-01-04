import React from 'react';
import { Box, Text } from 'ink';
import { colors, box, asciiArt } from '../theme.js';
import { NeonBox } from '../components/NeonBox.js';
import { PartyStatus } from '../components/PlayerCard.js';
import { ProgressBar } from '../components/HealthBar.js';
import { TypewriterText } from '../components/GlitchText.js';

interface Scene {
  title: string;
  description: string;
  color?: string;
}

interface Choice {
  text: string;
  index: number;
}

interface Player {
  name: string;
  health: number;
  maxHealth: number;
  attack: number;
  defense: number;
  statusEffects: string[];
  isAlive: boolean;
}

interface GameScreenProps {
  scene: Scene;
  choices: Choice[];
  players: Player[];
  progress: number;
  currentPlayerName?: string;
  onChoiceSelect?: (index: number) => void;
}

/**
 * GameScreen - Main gameplay screen
 * 
 * Displays current scene, choices, and party status
 * with cyberpunk neon styling
 */
export const GameScreen: React.FC<GameScreenProps> = ({
  scene,
  choices,
  players,
  progress,
  currentPlayerName,
  onChoiceSelect,
}) => {
  return (
    <Box flexDirection="column">
      {/* Scene title header */}
      <Box marginBottom={1}>
        <Text color={colors.neonPink}>
          {box.topLeft}{box.horizontal.repeat(3)}
        </Text>
        <Text color={colors.neonCyan} bold> ❀ {scene.title} ❀ </Text>
        <Text color={colors.neonPink}>
          {box.horizontal.repeat(Math.max(0, 40 - scene.title.length))}{box.topRight}
        </Text>
      </Box>
      
      {/* Scene description */}
      <Box flexDirection="column" marginBottom={1} paddingX={2}>
        <Text color={scene.color ? scene.color : colors.white}>
          {scene.description}
        </Text>
      </Box>
      
      {/* Divider */}
      <Box marginY={1}>
        <Text color={colors.neonCyan}>{asciiArt.dividerThin}</Text>
      </Box>
      
      {/* Party status */}
      <PartyStatus players={players} />
      
      {/* Divider */}
      <Box marginY={1}>
        <Text color={colors.neonCyan}>{asciiArt.dividerThin}</Text>
      </Box>
      
      {/* Choices section */}
      <Box flexDirection="column">
        <Box marginBottom={1}>
          <Text color={colors.matrixGreen} bold>Available Choices:</Text>
        </Box>
        
        {choices.map((choice, index) => (
          <Box key={index} marginLeft={2}>
            <Text color={colors.gold}>[{index + 1}]</Text>
            <Text color={colors.neonCyan}> ➤ </Text>
            <Text color={colors.white}>{choice.text}</Text>
          </Box>
        ))}
      </Box>
      
      {/* Current player indicator */}
      {currentPlayerName && (
        <Box marginTop={1}>
          <Text color={colors.neonPink}>★ </Text>
          <Text color={colors.neonCyan}>{currentPlayerName}</Text>
          <Text color={colors.white}>'s turn to decide!</Text>
        </Box>
      )}
      
      {/* Progress bar */}
      <Box marginTop={2}>
        <ProgressBar progress={progress} label="Story Progress" />
      </Box>
      
      {/* Bottom border */}
      <Box marginTop={1}>
        <Text color={colors.neonPink}>
          {box.bottomLeft}{box.horizontal.repeat(55)}{box.bottomRight}
        </Text>
      </Box>
    </Box>
  );
};

/**
 * SceneDisplay - Just the scene description with typing effect
 */
interface SceneDisplayProps {
  title: string;
  description: string;
  onComplete?: () => void;
}

export const SceneDisplay: React.FC<SceneDisplayProps> = ({
  title,
  description,
  onComplete,
}) => {
  return (
    <Box flexDirection="column">
      <Box marginBottom={1}>
        <Text color={colors.neonPink} bold>【 </Text>
        <Text color={colors.neonCyan} bold>{title}</Text>
        <Text color={colors.neonPink} bold> 】</Text>
      </Box>
      
      <Box paddingX={2}>
        <TypewriterText 
          speed={30} 
          color={colors.white}
          onComplete={onComplete}
        >
          {description}
        </TypewriterText>
      </Box>
    </Box>
  );
};

export default GameScreen;

