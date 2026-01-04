import React, { useState, useEffect } from 'react';
import { Box, Text, useInput } from 'ink';
import { colors, box, japanese, asciiArt, getNeonColorCycle } from '../theme.js';
import { CombatView, CombatResult } from '../components/CombatView.js';
import { CombatActionMenu } from '../components/MenuSelect.js';

interface Enemy {
  name: string;
  health: number;
  maxHealth: number;
  attack?: number;
  defense?: number;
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

interface CombatScreenProps {
  enemy: Enemy;
  players: Player[];
  combatLog: string[];
  currentPlayerIndex: number;
  isPlayerTurn: boolean;
  onAction?: (action: string) => void;
}

/**
 * CombatScreen - Full combat interface
 * 
 * Shows enemy, party, combat log, and action menu
 * with animated neon effects
 */
export const CombatScreen: React.FC<CombatScreenProps> = ({
  enemy,
  players,
  combatLog,
  currentPlayerIndex,
  isPlayerTurn,
  onAction,
}) => {
  const [colorIndex, setColorIndex] = useState(0);
  
  // Animate border
  useEffect(() => {
    const interval = setInterval(() => {
      setColorIndex(prev => prev + 1);
    }, 400);
    return () => clearInterval(interval);
  }, []);
  
  // Handle action input
  useInput((input) => {
    if (!isPlayerTurn || !onAction) return;
    
    const actionMap: Record<string, string> = {
      'a': 'attack',
      'd': 'defend',
      'h': 'heal',
      's': 'special',
    };
    
    if (actionMap[input.toLowerCase()]) {
      onAction(actionMap[input.toLowerCase()]);
    }
  });
  
  const borderColor = getNeonColorCycle(colorIndex);
  const currentPlayer = players[currentPlayerIndex];
  
  return (
    <Box flexDirection="column">
      {/* Combat header with animation */}
      <Box>
        <Text color={borderColor}>
          {box.topLeft}{box.horizontal.repeat(18)}
        </Text>
        <Text color={colors.crimson} bold> ⚔ </Text>
        <Text color={colors.neonPink} bold>{japanese.combat}</Text>
        <Text color={colors.white} bold> COMBAT </Text>
        <Text color={colors.neonPink} bold>{japanese.combat}</Text>
        <Text color={colors.crimson} bold> ⚔ </Text>
        <Text color={borderColor}>
          {box.horizontal.repeat(18)}{box.topRight}
        </Text>
      </Box>
      
      {/* Main combat view */}
      <CombatView
        enemy={enemy}
        players={players}
        combatLog={combatLog}
        currentPlayerIndex={currentPlayerIndex}
      />
      
      {/* Action menu (only when player's turn) */}
      {isPlayerTurn && currentPlayer && (
        <Box marginTop={1} flexDirection="column">
          <Box>
            <Text color={colors.neonCyan}>{box.teeRight}{box.horizontal.repeat(50)}{box.teeLeft}</Text>
          </Box>
          <CombatActionMenu 
            playerName={currentPlayer.name}
            onSelect={(action) => onAction?.(action)}
          />
        </Box>
      )}
      
      {/* Bottom border */}
      <Box marginTop={1}>
        <Text color={borderColor}>
          {box.bottomLeft}{box.horizontal.repeat(55)}{box.bottomRight}
        </Text>
      </Box>
    </Box>
  );
};

/**
 * AttackAnimation - Animated attack display
 */
interface AttackAnimationProps {
  attacker: string;
  defender: string;
  damage: number;
  isHit: boolean;
}

export const AttackAnimation: React.FC<AttackAnimationProps> = ({
  attacker,
  defender,
  damage,
  isHit,
}) => {
  const [frame, setFrame] = useState(0);
  
  const frames = [
    `${attacker} (ﾉ*ΦωΦ)ﾉ✧ ${defender}`,
    `${attacker}  ~(>_<~)  ${defender}`,
    `${attacker}   ≧◉ᴥ◉≦   ${defender}`,
  ];
  
  useEffect(() => {
    if (frame >= frames.length) return;
    
    const timeout = setTimeout(() => {
      setFrame(prev => prev + 1);
    }, 200);
    
    return () => clearTimeout(timeout);
  }, [frame, frames.length]);
  
  return (
    <Box flexDirection="column" alignItems="center">
      <Text color={colors.neonCyan} bold>
        {frames[Math.min(frame, frames.length - 1)]}
      </Text>
      
      {frame >= frames.length && (
        <Box marginTop={1}>
          {isHit ? (
            <Text color={colors.crimson} bold>
              Nyah! -{damage} HP!
            </Text>
          ) : (
            <Text color={colors.neonCyan}>
              UwU... Miss!
            </Text>
          )}
        </Box>
      )}
    </Box>
  );
};

export default CombatScreen;

