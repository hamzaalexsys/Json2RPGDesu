import React, { useState, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useGameStore } from '../stores/gameStore';

type MenuView = 'main' | 'save' | 'load' | 'settings';

/**
 * MenuScreen Component
 * 
 * Full in-game pause menu with:
 * - Resume (return to game)
 * - Save/Load functionality
 * - Settings access
 * - Quit to title
 * 
 * Can be accessed via ESC key during gameplay
 */
export const MenuScreen: React.FC = () => {
  const {
    saveSlots,
    saveGame,
    loadGame,
    setScreen,
    currentSceneId,
    textSpeed,
    bgmVolume,
    sfxVolume,
    voiceVolume,
    autoAdvanceDelay,
    updateSettings,
    story,
  } = useGameStore();
  
  const [menuView, setMenuView] = useState<MenuView>('main');
  const [selectedSlot, setSelectedSlot] = useState<number | null>(null);
  const [showQuitConfirm, setShowQuitConfirm] = useState(false);

  const MAX_SLOTS = 12;

  // Handle ESC key to close menu or go back
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        if (showQuitConfirm) {
          setShowQuitConfirm(false);
        } else if (menuView !== 'main') {
          setMenuView('main');
        } else {
          handleResume();
        }
      }
    };
    
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [menuView, showQuitConfirm]);

  const handleResume = useCallback(() => {
    setScreen('game');
  }, [setScreen]);

  const handleSave = (slotId: number) => {
    saveGame(slotId);
    setSelectedSlot(slotId);
    setTimeout(() => setSelectedSlot(null), 1000);
  };

  const handleLoad = (slotId: number) => {
    loadGame(slotId);
    setScreen('game');
  };

  const handleQuitToTitle = () => {
    setShowQuitConfirm(false);
    setScreen('title');
  };

  const formatDate = (isoString: string) => {
    const date = new Date(isoString);
    return date.toLocaleDateString() + ' ' + date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  };

  const slots = Array.from({ length: MAX_SLOTS }, (_, i) => {
    const save = saveSlots.find(s => s.id === i);
    return {
      id: i,
      isEmpty: !save,
      data: save,
    };
  });

  // Settings Slider Component
  const Slider: React.FC<{
    label: string;
    value: number;
    min: number;
    max: number;
    step?: number;
    unit?: string;
    onChange: (value: number) => void;
  }> = ({ label, value, min, max, step = 1, unit = '', onChange }) => (
    <div className="mb-6">
      <div className="flex justify-between mb-2">
        <label className="text-vn-text font-body">{label}</label>
        <span className="text-vn-secondary">{value}{unit}</span>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(parseFloat(e.target.value))}
        className="settings-slider w-full"
      />
    </div>
  );

  // Render main pause menu
  const renderMainMenu = () => (
    <motion.div
      key="main-menu"
      initial={{ opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
      exit={{ opacity: 0, scale: 0.95 }}
      className="flex flex-col items-center gap-4"
    >
      <h1 className="font-display text-5xl text-vn-primary mb-8">
        Paused
      </h1>
      
      {/* Menu Options */}
      {[
        { id: 'resume', label: 'Resume', onClick: handleResume, icon: '▶' },
        { id: 'save', label: 'Save', onClick: () => setMenuView('save'), icon: '💾' },
        { id: 'load', label: 'Load', onClick: () => setMenuView('load'), icon: '📂' },
        { id: 'settings', label: 'Settings', onClick: () => setMenuView('settings'), icon: '⚙' },
        { id: 'quit', label: 'Quit to Title', onClick: () => setShowQuitConfirm(true), icon: '🚪' },
      ].map((item, index) => (
        <motion.button
          key={item.id}
          initial={{ opacity: 0, x: -20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: index * 0.1 }}
          whileHover={{ scale: 1.05, x: 10 }}
          whileTap={{ scale: 0.95 }}
          onClick={item.onClick}
          className="w-64 px-8 py-4 bg-vn-dark/80 backdrop-blur-sm border border-vn-muted/30 rounded-lg text-vn-text hover:text-vn-primary hover:border-vn-primary/50 transition-all flex items-center gap-4"
        >
          <span className="text-xl">{item.icon}</span>
          <span className="font-display text-xl">{item.label}</span>
        </motion.button>
      ))}
      
      {/* Current scene indicator */}
      <p className="mt-8 text-vn-muted text-sm">
        Current Scene: {story?.[currentSceneId]?.title || currentSceneId}
      </p>
    </motion.div>
  );

  // Render save/load slots
  const renderSaveLoadView = (mode: 'save' | 'load') => (
    <motion.div
      key={`${mode}-view`}
      initial={{ opacity: 0, x: 50 }}
      animate={{ opacity: 1, x: 0 }}
      exit={{ opacity: 0, x: -50 }}
      className="w-full max-w-4xl"
    >
      {/* Header */}
      <div className="flex items-center justify-between mb-8">
        <h1 className="font-display text-4xl text-vn-primary">
          {mode === 'save' ? 'Save Game' : 'Load Game'}
        </h1>
        
        <motion.button
          whileHover={{ scale: 1.05 }}
          whileTap={{ scale: 0.95 }}
          onClick={() => setMenuView('main')}
          className="px-6 py-2 bg-vn-dark/60 border border-vn-muted/30 rounded-lg text-vn-muted hover:text-vn-primary hover:border-vn-primary/50 transition-colors"
        >
          ← Back
        </motion.button>
      </div>
      
      {/* Slots grid */}
      <div className="grid grid-cols-3 gap-4 max-h-[60vh] overflow-auto">
        {slots.map((slot, index) => (
          <motion.div
            key={slot.id}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: index * 0.03 }}
            onClick={() => {
              if (mode === 'save') {
                handleSave(slot.id);
              } else if (!slot.isEmpty) {
                handleLoad(slot.id);
              }
            }}
            className={`save-slot relative cursor-pointer p-4 bg-vn-dark/60 backdrop-blur-sm border rounded-lg transition-all ${
              slot.isEmpty 
                ? 'border-vn-muted/20 hover:border-vn-muted/50' 
                : 'border-vn-secondary/30 hover:border-vn-primary/50'
            } ${selectedSlot === slot.id ? 'border-vn-accent ring-2 ring-vn-accent/50' : ''}`}
          >
            {/* Thumbnail */}
            <div className="aspect-video bg-vn-darker rounded mb-3 flex items-center justify-center">
              {slot.isEmpty ? (
                <span className="text-vn-muted text-2xl">Empty</span>
              ) : (
                <span className="text-vn-secondary text-3xl">📖</span>
              )}
            </div>
            
            {/* Info */}
            <div className="text-sm">
              <p className="text-vn-secondary font-display">Slot {slot.id + 1}</p>
              {slot.data && (
                <>
                  <p className="text-vn-text truncate">{slot.data.sceneName || slot.data.sceneId}</p>
                  <p className="text-vn-muted text-xs">{formatDate(slot.data.timestamp)}</p>
                </>
              )}
            </div>
            
            {/* Save success indicator */}
            {selectedSlot === slot.id && mode === 'save' && (
              <motion.div
                initial={{ scale: 0 }}
                animate={{ scale: 1 }}
                className="absolute inset-0 flex items-center justify-center bg-vn-primary/20 backdrop-blur-sm rounded-lg"
              >
                <span className="text-vn-primary text-2xl font-display">✓ Saved</span>
              </motion.div>
            )}
          </motion.div>
        ))}
      </div>
    </motion.div>
  );

  // Render settings
  const renderSettings = () => (
    <motion.div
      key="settings-view"
      initial={{ opacity: 0, x: 50 }}
      animate={{ opacity: 1, x: 0 }}
      exit={{ opacity: 0, x: -50 }}
      className="w-full max-w-lg"
    >
      {/* Header */}
      <div className="flex items-center justify-between mb-8">
        <h1 className="font-display text-4xl text-vn-primary">Settings</h1>
        
        <motion.button
          whileHover={{ scale: 1.05 }}
          whileTap={{ scale: 0.95 }}
          onClick={() => setMenuView('main')}
          className="px-6 py-2 bg-vn-dark/60 border border-vn-muted/30 rounded-lg text-vn-muted hover:text-vn-primary hover:border-vn-primary/50 transition-colors"
        >
          ← Back
        </motion.button>
      </div>
      
      {/* Settings container */}
      <div className="bg-vn-dark/60 backdrop-blur-sm rounded-lg p-8 border border-vn-muted/20">
        {/* Audio Section */}
        <h2 className="text-vn-secondary text-lg font-display mb-4">Audio</h2>
        
        <Slider
          label="BGM Volume"
          value={Math.round(bgmVolume * 100)}
          min={0}
          max={100}
          unit="%"
          onChange={(v) => updateSettings({ bgmVolume: v / 100 })}
        />
        
        <Slider
          label="SFX Volume"
          value={Math.round(sfxVolume * 100)}
          min={0}
          max={100}
          unit="%"
          onChange={(v) => updateSettings({ sfxVolume: v / 100 })}
        />
        
        <Slider
          label="Voice Volume"
          value={Math.round(voiceVolume * 100)}
          min={0}
          max={100}
          unit="%"
          onChange={(v) => updateSettings({ voiceVolume: v / 100 })}
        />
        
        {/* Text Section */}
        <h2 className="text-vn-secondary text-lg font-display mb-4 mt-8">Text</h2>
        
        <Slider
          label="Text Speed"
          value={textSpeed}
          min={10}
          max={100}
          unit=" chars/sec"
          onChange={(v) => updateSettings({ textSpeed: v })}
        />
        
        <Slider
          label="Auto-Advance Delay"
          value={autoAdvanceDelay}
          min={0.5}
          max={5}
          step={0.5}
          unit="s"
          onChange={(v) => updateSettings({ autoAdvanceDelay: v })}
        />
      </div>
    </motion.div>
  );

  // Render quit confirmation
  const renderQuitConfirm = () => (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 flex items-center justify-center z-50 bg-black/50 backdrop-blur-sm"
      onClick={() => setShowQuitConfirm(false)}
    >
      <motion.div
        initial={{ scale: 0.9, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        exit={{ scale: 0.9, opacity: 0 }}
        onClick={(e) => e.stopPropagation()}
        className="bg-vn-dark/95 backdrop-blur-md border border-vn-muted/30 rounded-xl p-8 max-w-md"
      >
        <h2 className="font-display text-2xl text-vn-primary mb-4 text-center">
          Quit to Title?
        </h2>
        <p className="text-vn-muted text-center mb-8">
          Any unsaved progress will be lost.
        </p>
        
        <div className="flex gap-4">
          <motion.button
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={() => setShowQuitConfirm(false)}
            className="flex-1 px-6 py-3 bg-vn-dark/60 border border-vn-muted/30 rounded-lg text-vn-muted hover:text-vn-text hover:border-vn-muted/50 transition-colors"
          >
            Cancel
          </motion.button>
          <motion.button
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={handleQuitToTitle}
            className="flex-1 px-6 py-3 bg-vn-primary/20 border border-vn-primary/50 rounded-lg text-vn-primary hover:bg-vn-primary/30 transition-colors"
          >
            Quit
          </motion.button>
        </div>
      </motion.div>
    </motion.div>
  );

  return (
    <div className="relative w-full h-full bg-vn-darker overflow-hidden">
      {/* Blurred game background effect */}
      <div className="absolute inset-0 bg-vn-gradient" />
      <div className="absolute inset-0 bg-black/60 backdrop-blur-md" />
      
      {/* Content */}
      <div className="relative z-10 flex flex-col items-center justify-center h-full p-8">
        <AnimatePresence mode="wait">
          {menuView === 'main' && renderMainMenu()}
          {menuView === 'save' && renderSaveLoadView('save')}
          {menuView === 'load' && renderSaveLoadView('load')}
          {menuView === 'settings' && renderSettings()}
        </AnimatePresence>
      </div>
      
      {/* Quit confirmation overlay */}
      <AnimatePresence>
        {showQuitConfirm && renderQuitConfirm()}
      </AnimatePresence>
      
      {/* ESC hint */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 1 }}
        className="absolute bottom-4 left-1/2 transform -translate-x-1/2 text-vn-muted/50 text-sm"
      >
        Press ESC to {menuView === 'main' ? 'resume' : 'go back'}
      </motion.div>
    </div>
  );
};

export default MenuScreen;
