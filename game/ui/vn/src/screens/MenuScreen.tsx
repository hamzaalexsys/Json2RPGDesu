import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useGameStore } from '../stores/gameStore';

type Tab = 'save' | 'load';

/**
 * MenuScreen Component
 * 
 * Save/Load menu with:
 * - Multiple save slots
 * - Screenshot thumbnails
 * - Timestamps
 */
export const MenuScreen: React.FC = () => {
  const { saveSlots, saveGame, loadGame, setScreen, currentSceneId } = useGameStore();
  const [activeTab, setActiveTab] = useState<Tab>('save');
  const [selectedSlot, setSelectedSlot] = useState<number | null>(null);

  const MAX_SLOTS = 12;

  const handleSave = (slotId: number) => {
    saveGame(slotId);
    setSelectedSlot(slotId);
    setTimeout(() => setSelectedSlot(null), 1000);
  };

  const handleLoad = (slotId: number) => {
    loadGame(slotId);
    setScreen('game');
  };

  const handleBack = () => {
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

  return (
    <div className="relative w-full h-full bg-vn-darker overflow-hidden">
      {/* Background */}
      <div className="absolute inset-0 bg-vn-gradient" />
      
      {/* Content */}
      <div className="relative z-10 flex flex-col h-full p-8">
        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <h1 className="font-display text-4xl text-vn-primary">
            {activeTab === 'save' ? 'Save Game' : 'Load Game'}
          </h1>
          
          {/* Tabs */}
          <div className="flex gap-2">
            {(['save', 'load'] as Tab[]).map((tab) => (
              <motion.button
                key={tab}
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={() => setActiveTab(tab)}
                className={`px-6 py-2 rounded-lg font-display text-lg transition-colors ${
                  activeTab === tab
                    ? 'bg-vn-primary/20 text-vn-primary border border-vn-primary'
                    : 'bg-vn-dark/60 text-vn-muted border border-vn-muted/30 hover:border-vn-secondary'
                }`}
              >
                {tab.charAt(0).toUpperCase() + tab.slice(1)}
              </motion.button>
            ))}
          </div>
        </div>
        
        {/* Slots grid */}
        <div className="flex-1 overflow-auto">
          <div className="grid grid-cols-3 gap-4">
            <AnimatePresence mode="wait">
              {slots.map((slot, index) => (
                <motion.div
                  key={slot.id}
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: index * 0.05 }}
                  onClick={() => {
                    if (activeTab === 'save') {
                      handleSave(slot.id);
                    } else if (!slot.isEmpty) {
                      handleLoad(slot.id);
                    }
                  }}
                  className={`save-slot ${slot.isEmpty ? 'empty' : ''} ${
                    selectedSlot === slot.id ? 'border-vn-accent' : ''
                  }`}
                >
                  {/* Thumbnail */}
                  <div className="aspect-video bg-vn-darker rounded mb-3 flex items-center justify-center">
                    {slot.isEmpty ? (
                      <span className="text-vn-muted text-2xl">Empty</span>
                    ) : (
                      <span className="text-vn-muted text-lg">📖</span>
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
                  {selectedSlot === slot.id && activeTab === 'save' && (
                    <motion.div
                      initial={{ scale: 0 }}
                      animate={{ scale: 1 }}
                      className="absolute inset-0 flex items-center justify-center bg-vn-primary/20 rounded-lg"
                    >
                      <span className="text-vn-primary text-2xl">✓ Saved</span>
                    </motion.div>
                  )}
                </motion.div>
              ))}
            </AnimatePresence>
          </div>
        </div>
        
        {/* Back button */}
        <motion.button
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
          onClick={handleBack}
          className="mt-4 px-8 py-4 bg-vn-dark/60 border border-vn-muted/30 rounded-lg text-vn-muted hover:text-vn-primary hover:border-vn-primary/50 transition-colors"
        >
          Back to Title
        </motion.button>
      </div>
    </div>
  );
};

export default MenuScreen;

