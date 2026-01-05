import React, { useState, useEffect, useCallback } from 'react';
import { Box, Text, useApp, useInput } from 'ink';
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
        
      case 'update_players':
        setState(prev => ({ ...prev, players: command.players }));
        break;
        
      case 'update_combat_log':
        setState(prev => ({
          ...prev,
          combatLog: [...prev.combatLog, command.message],
        }));
        break;
        
      case 'set_progress':
        setState(prev => ({ ...prev, progress: command.progress }));
        break;
        
      case 'wait_for_continue':
        setState(prev => ({
          ...prev,
          waitingForInput: true,
          inputType: 'continue',
          inputPrompt: command.prompt || 'Press Enter to continue...',
        }));
        break;
        
      case 'exit':
        exit();
        break;
        
      default:
        // Unknown command
        break;
    }
  }, [exit]);
  
  // Send response to Python
  const sendResponse = useCallback((response: any) => {
    const json = JSON.stringify(response);
    process.stdout.write(json + '\n');
    setState(prev => ({ ...prev, waitingForInput: false }));
  }, []);
  
  // Handle user input
  useInput((input, key) => {
    if (!state.waitingForInput) return;
    
    switch (state.inputType) {
      case 'choice':
        if (input >= '1' && input <= '9') {
          const index = parseInt(input) - 1;
          if (index < (state.numChoices || 0)) {
            sendResponse({ type: 'choice', value: input, index });
          }
        } else if (key.return) {
          sendResponse({ type: 'choice', value: '1', index: 0 });
        }
        break;
        
      case 'combat':
        const actionMap: Record<string, string> = {
          'a': 'attack', 'd': 'defend', 'h': 'heal', 's': 'special',
        };
        if (actionMap[input.toLowerCase()]) {
          sendResponse({ type: 'combat_action', value: actionMap[input.toLowerCase()] });
        }
        break;
        
      case 'yesno':
        if (input.toLowerCase() === 'y' || input.toLowerCase() === 'yes') {
          sendResponse({ type: 'yesno', value: true });
        } else if (input.toLowerCase() === 'n' || input.toLowerCase() === 'no') {
          sendResponse({ type: 'yesno', value: false });
        }
        break;
        
      case 'continue':
        if (key.return || input) {
          sendResponse({ type: 'continue' });
        }
        break;
        
      default:
        break;
    }
  });
  
  // Handle screen-specific actions
  const handleMenuSelect = (optionId: string) => {
    sendResponse({ type: 'menu_select', value: optionId });
  };
  
  const handleCombatAction = (action: string) => {
    sendResponse({ type: 'combat_action', value: action });
  };
  
  // Render current screen
  const renderScreen = () => {
    switch (state.screen) {
      case 'title':
        return <TitleScreen />;
        
      case 'menu':
        return <MainMenu onSelect={handleMenuSelect} />;
        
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
            onAction={handleCombatAction}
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
      
      {/* Input prompt */}
      {state.waitingForInput && state.inputPrompt && state.inputType !== 'choice' && (
        <Box marginTop={1}>
          <Text color={colors.neonCyan}>{state.inputPrompt}</Text>
        </Box>
      )}
    </Box>
  );
};

export default App;

