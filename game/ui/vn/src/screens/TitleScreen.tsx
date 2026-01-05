import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { useGameStore } from '../stores/gameStore';
import { useAudioManager } from '../hooks/useAudioManager';

/**
 * TitleScreen Component
 * 
 * Main menu with:
 * - Animated title
 * - New Game / Continue / Load / Settings / Gallery
 * - Background music
 */
export const TitleScreen: React.FC = () => {
  const { story, setScreen, saveSlots, loadGame, reset } = useGameStore();
  const { playBGM } = useAudioManager();
  const [hoveredItem, setHoveredItem] = useState<string | null>(null);

  const config = story?.config;
  const hasContinue = saveSlots.length > 0;

  useEffect(() => {
    // Play title/menu music
    if (config?.menu_music) {
      playBGM(config.menu_music);
    }
  }, [config?.menu_music, playBGM]);

  const handleNewGame = () => {
    reset();
    setScreen('game');
  };

  const handleContinue = () => {
    // Load most recent save
    const latestSave = saveSlots.sort((a, b) => 
      new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime()
    )[0];
    if (latestSave) {
      loadGame(latestSave.id);
    }
  };

  const menuItems = [
    { id: 'new', label: 'New Game', onClick: handleNewGame },
    { id: 'continue', label: 'Continue', onClick: handleContinue, disabled: !hasContinue },
    { id: 'load', label: 'Load', onClick: () => setScreen('menu') },
    { id: 'gallery', label: 'Gallery', onClick: () => setScreen('gallery') },
    { id: 'settings', label: 'Settings', onClick: () => setScreen('settings') },
  ];

  return (
    <div className="relative w-full h-full overflow-hidden">
      {/* Background */}
      <div
        className="absolute inset-0 bg-cover bg-center"
        style={{
          backgroundImage: config?.title_background 
            ? `url(${config.title_background})` 
            : 'linear-gradient(135deg, #0a0a0f 0%, #1a1a2e 50%, #0f3460 100%)',
        }}
      />
      
      {/* Gradient overlay */}
      <div className="absolute inset-0 bg-gradient-to-t from-vn-darker via-transparent to-vn-dark/50" />
      
      {/* Animated particles */}
      <div className="absolute inset-0 overflow-hidden pointer-events-none">
        {Array.from({ length: 30 }).map((_, i) => (
          <motion.div
            key={i}
            className="absolute w-1 h-1 bg-vn-primary/30 rounded-full"
            style={{
              left: `${Math.random() * 100}%`,
              top: `${Math.random() * 100}%`,
            }}
            animate={{
              y: [0, -30, 0],
              opacity: [0.3, 0.8, 0.3],
            }}
            transition={{
              duration: 3 + Math.random() * 2,
              repeat: Infinity,
              delay: Math.random() * 2,
            }}
          />
        ))}
      </div>
      
      {/* Content */}
      <div className="relative z-10 flex flex-col items-center justify-center h-full">
        {/* Title */}
        <motion.div
          initial={{ opacity: 0, y: -30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 1, delay: 0.2 }}
          className="mb-16 text-center"
        >
          <h1 className="font-display text-6xl md:text-8xl text-vn-primary tracking-wider mb-4"
              style={{ textShadow: '0 0 40px rgba(255, 107, 157, 0.5)' }}>
            {config?.title || 'Visual Novel'}
          </h1>
          {config?.author && (
            <p className="text-vn-muted text-lg font-body">
              by {config.author}
            </p>
          )}
        </motion.div>
        
        {/* Menu */}
        <motion.nav
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.5, delay: 0.8 }}
          className="flex flex-col items-center gap-2"
        >
          {menuItems.map((item, index) => (
            <motion.button
              key={item.id}
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: 1 + index * 0.1 }}
              onClick={item.onClick}
              onMouseEnter={() => setHoveredItem(item.id)}
              onMouseLeave={() => setHoveredItem(null)}
              disabled={item.disabled}
              className={`menu-item ${hoveredItem === item.id ? 'active' : ''} ${item.disabled ? 'opacity-30 cursor-not-allowed' : ''}`}
            >
              {item.label}
            </motion.button>
          ))}
        </motion.nav>
        
        {/* Version */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 2 }}
          className="absolute bottom-8 right-8 text-vn-muted/50 text-sm"
        >
          v{config?.version || '1.0.0'}
        </motion.div>
      </div>
    </div>
  );
};

export default TitleScreen;

