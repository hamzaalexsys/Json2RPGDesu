import React from 'react';
import { motion } from 'framer-motion';
import { useGameStore } from '../stores/gameStore';

interface QuickMenuProps {
  onSave?: () => void;
  onLoad?: () => void;
  onExport?: () => void;
  onImport?: () => void;
  onSettings?: () => void;
  onHistory?: () => void;
  onQuests?: () => void;
}

/**
 * QuickMenu Component
 * 
 * Quick access buttons for common VN actions:
 * - Auto mode toggle
 * - Skip toggle
 * - Save/Load
 * - Settings
 * - History/Backlog
 */
export const QuickMenu: React.FC<QuickMenuProps> = ({
  onSave,
  onLoad,
  onExport,
  onImport,
  onSettings,
  onHistory,
  onQuests,
}) => {
  const { isAutoMode, isSkipping, toggleAutoMode, toggleSkipMode } = useGameStore();

  const buttons = [
    { label: 'AUTO', isActive: isAutoMode, onClick: toggleAutoMode },
    { label: 'SKIP', isActive: isSkipping, onClick: toggleSkipMode },
    { label: 'SAVE', onClick: onSave },
    { label: 'LOAD', onClick: onLoad },
    { label: 'EXPORT', onClick: onExport },
    { label: 'IMPORT', onClick: onImport },
    { label: 'QUEST', onClick: onQuests },
    { label: 'LOG', onClick: onHistory },
    { label: '⚙', onClick: onSettings },
  ];

  return (
    <div className="quick-menu">
      {buttons.map((btn, index) => (
        <motion.button
          key={btn.label}
          whileHover={{ scale: 1.1 }}
          whileTap={{ scale: 0.95 }}
          onClick={btn.onClick}
          className={`quick-menu-btn ${btn.isActive ? 'border-vn-primary text-vn-primary' : ''}`}
        >
          {btn.label}
        </motion.button>
      ))}
    </div>
  );
};

/**
 * AutoIndicator Component
 * Shows when auto-advance is enabled
 */
export const AutoIndicator: React.FC = () => {
  const isAutoMode = useGameStore(state => state.isAutoMode);
  
  if (!isAutoMode) return null;
  
  return (
    <motion.div
      initial={{ opacity: 0, x: 20 }}
      animate={{ opacity: 1, x: 0 }}
      exit={{ opacity: 0, x: 20 }}
      className="auto-indicator"
    >
      AUTO
    </motion.div>
  );
};

/**
 * SkipIndicator Component
 * Shows when skip mode is enabled
 */
export const SkipIndicator: React.FC = () => {
  const isSkipping = useGameStore(state => state.isSkipping);
  
  if (!isSkipping) return null;
  
  return (
    <motion.div
      initial={{ opacity: 0, x: 20 }}
      animate={{ opacity: 1, x: 0 }}
      exit={{ opacity: 0, x: 20 }}
      className="skip-indicator"
    >
      SKIP ▶▶
    </motion.div>
  );
};

export default QuickMenu;

