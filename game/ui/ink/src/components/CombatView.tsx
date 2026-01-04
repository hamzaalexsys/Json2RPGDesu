import React from 'react';
import { Box, Text } from 'ink';
import { colors, box, japanese, asciiArt, getHealthColor } from '../theme.js';
import { HealthBar } from './HealthBar.js';
import { PartyStatus } from './PlayerCard.js';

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

interface CombatViewProps {
  enemy: Enemy;
  players: Player[];
  combatLog: string[];
  currentPlayerIndex?: number;
}

/**
 * CombatView - Full combat screen with neon cyberpunk styling
 * 
 * Shows enemy status, party status, and combat log
 * with animated neon effects
 */
export const CombatView: React.FC<CombatViewProps> = ({
  enemy,
  players,
  combatLog,
  currentPlayerIndex = 0,
}) => {
  const enemyHealthColor = getHealthColor(enemy.health, enemy.maxHealth);
  
  return (
    <Box flexDirection="column">
      {/* Combat header */}
      <Box justifyContent="center" marginBottom={1}>
        <Text color={colors.crimson} bold>
          {box.topLeft}{box.horizontal.repeat(15)}
        </Text>
        <Text color={colors.neonPink} bold> ⚔ {japanese.combat} COMBAT ⚔ </Text>
        <Text color={colors.crimson} bold>
          {box.horizontal.repeat(15)}{box.topRight}
        </Text>
      </Box>
      
      {/* Enemy status */}
      <Box flexDirection="column" marginBottom={1}>
        <Box justifyContent="center">
          <Text color={colors.dimGray}>{box.darkShade.repeat(6)} </Text>
          <Text color={colors.crimson} bold>{enemy.name}</Text>
          <Text color={colors.dimGray}> {box.darkShade.repeat(6)}</Text>
        </Box>
        <Box justifyContent="center">
          <HealthBar 
            current={enemy.health} 
            max={enemy.maxHealth} 
            width={30}
            showNumbers={true}
          />
        </Box>
        {(enemy.attack || enemy.defense) && (
          <Box justifyContent="center">
            <Text color={colors.neonOrange}>ATK:{enemy.attack || '?'}</Text>
            <Text color={colors.dimGray}> | </Text>
            <Text color={colors.electricBlue}>DEF:{enemy.defense || '?'}</Text>
          </Box>
        )}
      </Box>
      
      {/* Divider */}
      <Box justifyContent="center" marginY={1}>
        <Text color={colors.neonCyan}>{asciiArt.dividerThin}</Text>
      </Box>
      
      {/* Party status */}
      <PartyStatus 
        players={players} 
        currentPlayerIndex={currentPlayerIndex}
      />
      
      {/* Combat log */}
      <Box flexDirection="column" marginTop={1}>
        <Box>
          <Text color={colors.neonPink}>✿</Text>
          <Text color={colors.neonCyan}> Combat Log 戦闘ログ </Text>
          <Text color={colors.neonPink}>✿</Text>
        </Box>
        <Box flexDirection="column" marginLeft={2}>
          {combatLog.slice(-5).map((log, index) => (
            <Box key={index}>
              <Text color={colors.dimGray}>{'>'} </Text>
              <Text color={colors.white}>{log}</Text>
            </Box>
          ))}
          {combatLog.length === 0 && (
            <Text color={colors.dimGray}>Waiting for action...</Text>
          )}
        </Box>
      </Box>
      
      {/* Bottom border */}
      <Box marginTop={1}>
        <Text color={colors.crimson}>
          {box.bottomLeft}{box.horizontal.repeat(50)}{box.bottomRight}
        </Text>
      </Box>
    </Box>
  );
};

/**
 * CombatResult - Victory or defeat screen
 */
interface CombatResultProps {
  victory: boolean;
  message?: string;
}

export const CombatResult: React.FC<CombatResultProps> = ({
  victory,
  message,
}) => {
  return (
    <Box flexDirection="column" alignItems="center">
      {victory ? (
        <>
          <Text color={colors.gold} bold>
            {asciiArt.victory}
          </Text>
          <Text color={colors.matrixGreen} bold>
            {japanese.victory} VICTORY! {japanese.victory}
          </Text>
        </>
      ) : (
        <>
          <Text color={colors.crimson} bold>
            {asciiArt.defeat}
          </Text>
          <Text color={colors.crimson} bold>
            {japanese.defeat} DEFEAT... {japanese.defeat}
          </Text>
        </>
      )}
      {message && (
        <Box marginTop={1}>
          <Text color={colors.white}>{message}</Text>
        </Box>
      )}
    </Box>
  );
};

export default CombatView;

