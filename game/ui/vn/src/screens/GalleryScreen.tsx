import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useGameStore } from '../stores/gameStore';

type Tab = 'cg' | 'music' | 'achievements';

/**
 * GalleryScreen Component
 * 
 * Gallery/Extras screen with:
 * - CG gallery (unlocked illustrations)
 * - Music room (unlocked BGM)
 * - Achievements list
 */
export const GalleryScreen: React.FC = () => {
  const { unlockedCGs, achievements, setScreen } = useGameStore();
  const [activeTab, setActiveTab] = useState<Tab>('cg');
  const [selectedCG, setSelectedCG] = useState<string | null>(null);

  // Placeholder data - would come from story config
  const allCGs = [
    { id: 'cg_01', name: 'First Meeting', src: '/assets/cg/cg_01.png' },
    { id: 'cg_02', name: 'The Battle', src: '/assets/cg/cg_02.png' },
    { id: 'cg_03', name: 'Goodbye', src: '/assets/cg/cg_03.png' },
    // More CGs would be loaded from story
  ];

  const allTracks = [
    { id: 'bgm_main', name: 'Main Theme', src: '/assets/audio/main_theme.mp3' },
    { id: 'bgm_battle', name: 'Battle', src: '/assets/audio/battle.mp3' },
    { id: 'bgm_calm', name: 'Peaceful', src: '/assets/audio/calm.mp3' },
  ];

  const allAchievements = [
    { id: 'ach_start', name: 'First Steps', description: 'Begin your journey', icon: '🏁' },
    { id: 'ach_win', name: 'Victor', description: 'Win your first battle', icon: '⚔️' },
    { id: 'ach_end', name: 'The End', description: 'Reach an ending', icon: '🎭' },
  ];

  const handleBack = () => {
    setScreen('title');
  };

  const tabs: { id: Tab; label: string; icon: string }[] = [
    { id: 'cg', label: 'Gallery', icon: '🖼️' },
    { id: 'music', label: 'Music', icon: '🎵' },
    { id: 'achievements', label: 'Achievements', icon: '🏆' },
  ];

  return (
    <div className="relative w-full h-full bg-vn-darker overflow-hidden">
      {/* Background */}
      <div className="absolute inset-0 bg-vn-gradient" />
      
      {/* Content */}
      <div className="relative z-10 flex flex-col h-full p-8">
        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <h1 className="font-display text-4xl text-vn-primary">Gallery</h1>
          
          {/* Tabs */}
          <div className="flex gap-2">
            {tabs.map((tab) => (
              <motion.button
                key={tab.id}
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={() => setActiveTab(tab.id)}
                className={`px-6 py-2 rounded-lg font-display text-lg transition-colors flex items-center gap-2 ${
                  activeTab === tab.id
                    ? 'bg-vn-primary/20 text-vn-primary border border-vn-primary'
                    : 'bg-vn-dark/60 text-vn-muted border border-vn-muted/30 hover:border-vn-secondary'
                }`}
              >
                <span>{tab.icon}</span>
                {tab.label}
              </motion.button>
            ))}
          </div>
        </div>
        
        {/* Content area */}
        <div className="flex-1 overflow-auto">
          {/* CG Gallery */}
          {activeTab === 'cg' && (
            <div className="gallery-grid">
              {allCGs.map((cg) => {
                const isUnlocked = unlockedCGs.includes(cg.id);
                return (
                  <motion.div
                    key={cg.id}
                    whileHover={isUnlocked ? { scale: 1.05 } : {}}
                    onClick={() => isUnlocked && setSelectedCG(cg.src)}
                    className={`gallery-item ${!isUnlocked ? 'locked' : ''}`}
                  >
                    {isUnlocked ? (
                      <img src={cg.src} alt={cg.name} className="w-full h-full object-cover" />
                    ) : null}
                    <div className="absolute bottom-0 left-0 right-0 p-2 bg-gradient-to-t from-black/80 to-transparent">
                      <p className="text-white text-sm truncate">{isUnlocked ? cg.name : '???'}</p>
                    </div>
                  </motion.div>
                );
              })}
            </div>
          )}
          
          {/* Music Room */}
          {activeTab === 'music' && (
            <div className="space-y-2">
              {allTracks.map((track) => (
                <motion.div
                  key={track.id}
                  whileHover={{ backgroundColor: 'rgba(0, 212, 255, 0.1)' }}
                  className="flex items-center gap-4 p-4 bg-vn-dark/60 rounded-lg border border-vn-muted/20 cursor-pointer"
                >
                  <span className="text-2xl">🎵</span>
                  <div className="flex-1">
                    <p className="text-vn-text font-body">{track.name}</p>
                    <p className="text-vn-muted text-sm">Click to play</p>
                  </div>
                  <span className="text-vn-secondary">▶</span>
                </motion.div>
              ))}
            </div>
          )}
          
          {/* Achievements */}
          {activeTab === 'achievements' && (
            <div className="space-y-2">
              {allAchievements.map((ach) => {
                const isUnlocked = achievements.includes(ach.id);
                return (
                  <motion.div
                    key={ach.id}
                    className={`flex items-center gap-4 p-4 bg-vn-dark/60 rounded-lg border ${
                      isUnlocked ? 'border-vn-accent/50' : 'border-vn-muted/20 opacity-50'
                    }`}
                  >
                    <span className="text-3xl">{isUnlocked ? ach.icon : '🔒'}</span>
                    <div className="flex-1">
                      <p className={`font-display ${isUnlocked ? 'text-vn-accent' : 'text-vn-muted'}`}>
                        {isUnlocked ? ach.name : '???'}
                      </p>
                      <p className="text-vn-muted text-sm">
                        {isUnlocked ? ach.description : 'Achievement locked'}
                      </p>
                    </div>
                    {isUnlocked && <span className="text-vn-accent">✓</span>}
                  </motion.div>
                );
              })}
            </div>
          )}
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
      
      {/* CG Viewer Modal */}
      <AnimatePresence>
        {selectedCG && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setSelectedCG(null)}
            className="absolute inset-0 z-50 bg-black/90 flex items-center justify-center cursor-pointer"
          >
            <motion.img
              initial={{ scale: 0.8 }}
              animate={{ scale: 1 }}
              exit={{ scale: 0.8 }}
              src={selectedCG}
              alt="CG"
              className="max-w-full max-h-full object-contain"
            />
            <p className="absolute bottom-8 text-vn-muted">Click anywhere to close</p>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};

export default GalleryScreen;

