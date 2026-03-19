import React, { useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useGameStore } from '../stores/gameStore';

interface TextHistoryProps {
  isOpen: boolean;
  onClose: () => void;
}

/**
 * TextHistory Component
 * 
 * A scrollable overlay showing all previous dialogue (backlog):
 * - Displays speaker name (if any) and dialogue text
 * - Shows scene name as timestamp
 * - Scrollable with smooth scrolling
 * - Close via button, ESC key, or H key
 * - Does NOT advance the game
 */
export const TextHistory: React.FC<TextHistoryProps> = ({ isOpen, onClose }) => {
  const { textHistory, clearHistory } = useGameStore();
  const scrollRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom when opened
  useEffect(() => {
    if (isOpen && scrollRef.current) {
      setTimeout(() => {
        if (scrollRef.current) {
          scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
        }
      }, 100);
    }
  }, [isOpen, textHistory.length]);

  // Handle ESC key to close
  useEffect(() => {
    if (!isOpen) return;

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' || e.key === 'h' || e.key === 'H') {
        onClose();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  // Format scene name or index as "timestamp"
  const formatSceneMarker = (entry: { sceneName?: string; sceneId?: string }, index: number): string => {
    if (entry.sceneName && entry.sceneName !== entry.sceneId) {
      return entry.sceneName;
    }
    return `#${String(index + 1).padStart(3, '0')}`;
  };

  return (
    <AnimatePresence>
      {isOpen && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.2 }}
          className="absolute inset-0 z-50 flex items-center justify-center p-4 md:p-8"
          onClick={onClose}
        >
          {/* Backdrop */}
          <div className="absolute inset-0 bg-black/80" />

          {/* History Panel */}
          <motion.div
            initial={{ scale: 0.9, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            exit={{ scale: 0.9, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="relative w-full max-w-4xl h-[80vh] bg-vn-dark/95 border-2 border-vn-primary/50 rounded-lg overflow-hidden flex flex-col"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Header */}
            <div className="flex items-center justify-between px-6 py-4 bg-vn-darker/80 border-b border-vn-primary/30">
              <h2 className="text-xl font-bold text-vn-primary font-dialogue">
                📜 Text History
              </h2>
              <div className="flex items-center gap-3">
                {textHistory.length > 0 && (
                  <button
                    onClick={() => {
                      if (confirm('Clear all history?')) {
                        clearHistory();
                      }
                    }}
                    className="px-3 py-1 text-sm text-vn-muted hover:text-vn-secondary hover:bg-vn-dark/50 rounded transition-colors"
                    title="Clear History"
                  >
                    🗑️ Clear
                  </button>
                )}
                <button
                  onClick={onClose}
                  className="px-4 py-1 text-sm bg-vn-primary/20 hover:bg-vn-primary/40 text-vn-primary rounded transition-colors"
                >
                  ✕ Close
                </button>
              </div>
            </div>

            {/* Scrollable Content */}
            <div
              ref={scrollRef}
              className="flex-1 overflow-y-auto p-4 space-y-4 scroll-smooth"
              style={{
                scrollBehavior: 'smooth',
              }}
            >
              {textHistory.length === 0 ? (
                <div className="flex items-center justify-center h-full text-vn-muted">
                  <p className="text-lg">No history yet...</p>
                </div>
              ) : (
                textHistory.map((entry, index) => (
                  <motion.div
                    key={index}
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: index * 0.02 }}
                    className="p-4 bg-vn-dark/50 rounded-lg border border-vn-primary/20 hover:border-vn-primary/40 transition-colors"
                  >
                    {/* Speaker and Scene Marker */}
                    <div className="flex items-center justify-between mb-2">
                      {entry.speaker && (
                        <span className="speaker-name text-vn-primary font-bold">
                          {entry.speaker}
                        </span>
                      )}
                      <span className="text-xs text-vn-muted font-mono">
                        {formatSceneMarker(entry, index)}
                      </span>
                    </div>

                    {/* Dialogue Text */}
                    <p className="text-white/90 leading-relaxed font-dialogue whitespace-pre-wrap">
                      {entry.text}
                    </p>
                  </motion.div>
                ))
              )}
            </div>

            {/* Footer */}
            <div className="px-6 py-3 bg-vn-darker/80 border-t border-vn-primary/30 flex items-center justify-between text-sm text-vn-muted">
              <span>Press ESC or H to close</span>
              <span>{textHistory.length} entries</span>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
};

export default TextHistory;
