import React, { useEffect } from 'react';
import { useGameStore } from './stores/gameStore';
import { useAudioManager } from './hooks/useAudioManager';
import TitleScreen from './screens/TitleScreen';
import GameScreen from './screens/GameScreen';
import MenuScreen from './screens/MenuScreen';
import CombatScreen from './screens/CombatScreen';
import GalleryScreen from './screens/GalleryScreen';
import SettingsScreen from './screens/SettingsScreen';
import LoadingScreen from './screens/LoadingScreen';

type Screen = 
  | 'loading'
  | 'title'
  | 'game'
  | 'menu'
  | 'combat'
  | 'gallery'
  | 'settings';

/**
 * Main Visual Novel Application
 * 
 * Manages screen routing and global state
 */
const App: React.FC = () => {
  const { currentScreen, isLoading, loadStory } = useGameStore();
  const { initializeAudio } = useAudioManager();

  useEffect(() => {
    // Initialize audio system on mount
    initializeAudio();
    
    // Try to load story from default location
    loadStory('/assets/story.json').catch(() => {
      console.log('No story found at default location');
    });
  }, [initializeAudio, loadStory]);

  // Render loading screen while loading
  if (isLoading) {
    return <LoadingScreen />;
  }

  // Render appropriate screen
  const renderScreen = () => {
    switch (currentScreen as Screen) {
      case 'loading':
        return <LoadingScreen />;
      case 'title':
        return <TitleScreen />;
      case 'game':
        return <GameScreen />;
      case 'menu':
        return <MenuScreen />;
      case 'combat':
        return <CombatScreen />;
      case 'gallery':
        return <GalleryScreen />;
      case 'settings':
        return <SettingsScreen />;
      default:
        return <TitleScreen />;
    }
  };

  return (
    <div className="w-screen h-screen bg-vn-darker overflow-hidden no-select">
      {renderScreen()}
    </div>
  );
};

export default App;

