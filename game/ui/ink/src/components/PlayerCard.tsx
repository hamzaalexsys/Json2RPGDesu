import React from 'react';
import { Box, Text } from 'ink';
import { colors, box, japanese, getHealthColor } from '../theme.js';
import { CyberHealthBar } from './HealthBar.js';

interface Player {
  name: string;
  health: number;
  maxHealth: number;
  attack: number;
  defense: number;
  statusEffects: string[];
  isAlive: boolean;
}

interface PlayerCardProps {
  player: Player;
  compact?: boolean;
  selected?: boolean;
  showStats?: boolean;
}

/**
 * PlayerCard - Cyberpunk styled player status card
 * 
 * Displays player info with neon borders and
 * Japanese character decorations
 */
export const PlayerCard: React.FC<PlayerCardProps> = ({
  player,
  compact = false,
  selected = false,
  showStats = true,
}) => {
  const borderColor = selected ? colors.neonPink : 
                      player.isAlive ? colors.neonCyan : colors.dimGray;
  const healthColor = getHealthColor(player.health, player.maxHealth);
  
  if (compact) {
    return (
      <Box flexDirection="column">
        <Box>
          <Text color={borderColor}>{box.sTopLeft}{box.sHorizontal.repeat(16)}{box.sTopRight}</Text>
        </Box>
        <Box>
          <Text color={borderColor}>{box.sVertical}</Text>
          <Text color={player.isAlive ? colors.neonPink : colors.dimGray} bold>
            {' '}{player.name.slice(0, 10).padEnd(10)}
          </Text>
          <Text color={borderColor}>{' '.repeat(4)}{box.sVertical}</Text>
        </Box>
        <Box>
          <Text color={borderColor}>{box.sVertical} </Text>
          <Text color={healthColor} bold>
            {box.darkShade.repeat(Math.round((player.health / player.maxHealth) * 10))}
          </Text>
          <Text color={colors.dimGray}>
            {box.lightShade.repeat(10 - Math.round((player.health / player.maxHealth) * 10))}
          </Text>
          <Text color={borderColor}> {box.sVertical}</Text>
        </Box>
        <Box>
          <Text color={borderColor}>{box.sVertical}</Text>
          <Text color={healthColor}> HP:{player.health.toString().padStart(3)}</Text>
          <Text color={colors.dimGray}>/{player.maxHealth}</Text>
          <Text color={borderColor}> {box.sVertical}</Text>
        </Box>
        <Box>
          <Text color={borderColor}>{box.sBottomLeft}{box.sHorizontal.repeat(16)}{box.sBottomRight}</Text>
        </Box>
      </Box>
    );
  }
  
  return (
    <Box flexDirection="column">
      {/* Top border with name */}
      <Box>
        <Text color={borderColor}>{box.topLeft}{box.horizontal.repeat(2)}</Text>
        <Text color={colors.neonPink} bold> {player.name} </Text>
        <Text color={borderColor}>{box.horizontal.repeat(Math.max(0, 20 - player.name.length))}{box.topRight}</Text>
      </Box>
      
      {/* Health bar */}
      <Box>
        <Text color={borderColor}>{box.vertical} </Text>
        <CyberHealthBar current={player.health} max={player.maxHealth} width={12} />
        <Text color={borderColor}> {box.vertical}</Text>
      </Box>
      
      {/* Stats */}
      {showStats && (
        <Box>
          <Text color={borderColor}>{box.vertical} </Text>
          <Text color={colors.neonOrange}>⚔</Text>
          <Text color={colors.white}>{player.attack.toString().padStart(2)}</Text>
          <Text color={colors.dimGray}> │ </Text>
          <Text color={colors.electricBlue}>🛡</Text>
          <Text color={colors.white}>{player.defense.toString().padStart(2)}</Text>
          <Text color={borderColor}> {box.vertical}</Text>
        </Box>
      )}
      
      {/* Status effects */}
      {player.statusEffects.length > 0 && (
        <Box>
          <Text color={borderColor}>{box.vertical} </Text>
          <Text color={colors.neonPurple}>
            {player.statusEffects.join(', ').slice(0, 18)}
          </Text>
          <Text color={borderColor}> {box.vertical}</Text>
        </Box>
      )}
      
      {/* Alive indicator */}
      <Box>
        <Text color={borderColor}>{box.vertical} </Text>
        {player.isAlive ? (
          <Text color={colors.matrixGreen}>● ACTIVE アクティブ</Text>
        ) : (
          <Text color={colors.crimson}>✗ DOWN ダウン</Text>
        )}
        <Text color={borderColor}> {box.vertical}</Text>
      </Box>
      
      {/* Bottom border */}
      <Box>
        <Text color={borderColor}>{box.bottomLeft}{box.horizontal.repeat(24)}{box.bottomRight}</Text>
      </Box>
    </Box>
  );
};

/**
 * PartyStatus - Display all players in a row
 */
interface PartyStatusProps {
  players: Player[];
  currentPlayerIndex?: number;
}

export const PartyStatus: React.FC<PartyStatusProps> = ({
  players,
  currentPlayerIndex = -1,
}) => {
  return (
    <Box flexDirection="column">
      <Box marginBottom={1}>
        <Text color={colors.neonPink} bold>★ </Text>
        <Text color={colors.neonCyan}>PARTY STATUS パーティー</Text>
        <Text color={colors.neonPink} bold> ★</Text>
      </Box>
      <Box>
        {players.map((player, index) => (
          <Box key={player.name} marginRight={1}>
            <PlayerCard 
              player={player} 
              compact={true}
              selected={index === currentPlayerIndex}
            />
          </Box>
        ))}
      </Box>
    </Box>
  );
};

export default PlayerCard;

