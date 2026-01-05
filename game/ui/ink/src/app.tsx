import React, { useState, useEffect, useCallback } from 'react';
import { Box, Text, useApp } from 'ink';
import { colors, emoticons } from './theme.js';
import { TitleScreen } from './screens/TitleScreen.js';
import { MainMenu } from './screens/MainMenu.js';
import { GameScreen } from './screens/GameScreen.js';
import { CombatScreen } from './screens/CombatScreen.js';
import { CreditsScreen } from './screens/CreditsScreen.js';
import { NeonText } from './components/NeonText.js';

// Game state types
type ScreenType = 'title' | 'menu' | 'game' | 'combat' | 'credits' | 'loading';

interface Player {
  name: string;
  health: number;
  maxHealth: number;
  attack: number;
  defense: number;
  statusEffects: string[];
  isAlive: boolean;
}

interface Scene {
  title: string;
  description: string;
  color?: string;
}

interface Choice {
  text: string;
  index: number;
}

interface Enemy {
  name: string;
  health: number;
  maxHealth: number;
  attack?: number;
  defense?: number;
}

interface GameState {
  screen: ScreenType;
  scene?: Scene;
  choices: Choice[];
  players: Player[];
  enemy?: Enemy;
  combatLog: string[];
  currentPlayerIndex: number;
  progress: number;
  message?: string;
  messageType?: string;
  isPlayerTurn: boolean;
  waitingForInput: boolean;
  inputType?: 'choice' | 'text' | 'yesno' | 'combat' | 'continue';
  inputPrompt?: string;
  numChoices?: number;
}

interface AppProps {
  onCommand?: (command: any) => void;
}

/**
 * Main App Component
 *
 * Manages game state and renders appropriate screens
 * Communicates with Python backend via stdin/stdout
 * User input is sent from Python, not captured locally
 */
export const App: React.FC<AppProps> = ({ onCommand }) => {
  const { exit } = useApp();

  const [state, setState] = useState<GameState>({
    screen: 'title',
    choices: [],
    players: [],
    combatLog: [],
    currentPlayerIndex: 0,
    progress: 0,
    isPlayerTurn: true,
    waitingForInput: false,
  });

  // Listen for commands from Python via stdin
  useEffect(() => {
    const handleData = (data: Buffer) => {
      const lines = data.toString().trim().split('\n');
      for (const line of lines) {
        try {
          const command = JSON.parse(line);
          handleCommand(command);
        } catch (e) {
          // Not JSON, ignore
        }
      }
    };

    process.stdin.on('data', handleData);
    return () => {
      process.stdin.off('data', handleData);
    };
  }, []);

  // Handle commands from Python
  const handleCommand = useCallback((command: any) => {
    switch (command.type) {
      case 'set_screen':
        setState(prev => ({ ...prev, screen: command.screen }));
        break;

      case 'display_title':
        setState(prev => ({ ...prev, screen: 'title' }));
        break;

      case 'display_menu':
        setState(prev => ({
          ...prev,
          screen: 'menu',
          waitingForInput: true,
          inputType: 'choice',
          numChoices: command.options?.length || 5,
        }));
        break;

      case 'display_scene':
        setState(prev => ({
          ...prev,
          screen: 'game',
          scene: command.scene,
          players: command.players || prev.players,
        }));
        break;

      case 'display_choices':
        setState(prev => ({
          ...prev,
          choices: command.choices.map((text: string, index: number) => ({ text, index })),
          waitingForInput: true,
          inputType: 'choice',
          numChoices: command.choices.length,
        }));
        break;

      case 'display_combat':
        setState(prev => ({
          ...prev,
          screen: 'combat',
          enemy: command.enemy,
          players: command.players || prev.players,
          combatLog: command.combatLog || [],
          currentPlayerIndex: command.currentPlayerIndex || 0,
          isPlayerTurn: true,
        }));
        break;

      case 'display_message':
        setState(prev => ({
          ...prev,
          message: command.message,
          messageType: command.messageType,
        }));
        break;

      case 'get_input':
        setState(prev => ({
          ...prev,
          waitingForInput: true,
          inputType: command.inputType,
          inputPrompt: command.prompt,
          numChoices: command.numChoices,
        }));
        break;

      case 'set_colors':
        // Could be used to adjust theming
        break;

      case 'animate_attack':
      case 'loading':
      case 'update_players':
      case 'update_combat_log':
      case 'set_progress':
      case 'wait_for_continue':
        // These are visual updates, handled by display methods
        break;

      case 'exit':
        exit();
        break;

      default:
        // Unknown command
        break;
    }
  }, [exit]);

  // Render current screen
  const renderScreen = () => {
    switch (state.screen) {
      case 'title':
        return <TitleScreen />;

      case 'menu':
        return <MainMenu onSelect={() => {}} />;

      case 'game':
        return (
          <GameScreen
            scene={state.scene || { title: 'Loading...', description: '' }}
            choices={state.choices}
            players={state.players}
            progress={state.progress}
            currentPlayerName={state.players[state.currentPlayerIndex]?.name}
          />
        );

      case 'combat':
        return (
          <CombatScreen
            enemy={state.enemy || { name: 'Unknown', health: 100, maxHealth: 100 }}
            players={state.players}
            combatLog={state.combatLog}
            currentPlayerIndex={state.currentPlayerIndex}
            isPlayerTurn={state.isPlayerTurn}
            onAction={() => {}}
          />
        );

      case 'credits':
        return <CreditsScreen />;

      case 'loading':
        return (
          <Box flexDirection="column" alignItems="center">
            <NeonText animate glow>Loading... ローディング</NeonText>
          </Box>
        );

      default:
        return <TitleScreen />;
    }
  };

  return (
    <Box flexDirection="column">
      {/* Message display */}
      {state.message && (
        <Box marginBottom={1}>
          <Text color={
            state.messageType === 'error' ? colors.crimson :
            state.messageType === 'success' ? colors.matrixGreen :
            state.messageType === 'warning' ? colors.gold :
            colors.neonCyan
          }>
            {emoticons.sparkle} {state.message}
          </Text>
        </Box>
      )}

      {/* Main screen */}
      {renderScreen()}

      {/* Input prompt - show that we're waiting for Python input */}
      {state.waitingForInput && state.inputPrompt && (
        <Box marginTop={1}>
          <Text color={colors.neonCyan}>{state.inputPrompt}</Text>
        </Box>
      )}
    </Box>
  );
};

export default App;