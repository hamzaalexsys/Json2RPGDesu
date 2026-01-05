import React from 'react';
import { motion } from 'framer-motion';
import { useGameStore } from '../stores/gameStore';

/**
 * SettingsScreen Component
 * 
 * Settings panel with:
 * - Volume controls (BGM, SFX, Voice)
 * - Text speed
 * - Auto-advance delay
 * - Display options
 */
export const SettingsScreen: React.FC = () => {
  const {
    textSpeed,
    bgmVolume,
    sfxVolume,
    voiceVolume,
    autoAdvanceDelay,
    updateSettings,
    setScreen,
  } = useGameStore();

  const handleBack = () => {
    setScreen('title');
  };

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
        className="settings-slider"
      />
    </div>
  );

  return (
    <div className="relative w-full h-full bg-vn-darker overflow-hidden">
      {/* Background */}
      <div className="absolute inset-0 bg-vn-gradient" />
      
      {/* Content */}
      <div className="relative z-10 flex flex-col items-center justify-center h-full p-8">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="w-full max-w-lg"
        >
          {/* Title */}
          <h1 className="font-display text-4xl text-vn-primary text-center mb-12">
            Settings
          </h1>
          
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
          
          {/* Back button */}
          <motion.button
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            onClick={handleBack}
            className="w-full mt-8 px-8 py-4 bg-vn-dark/60 border border-vn-muted/30 rounded-lg text-vn-muted hover:text-vn-primary hover:border-vn-primary/50 transition-colors"
          >
            Back
          </motion.button>
        </motion.div>
      </div>
    </div>
  );
};

export default SettingsScreen;

