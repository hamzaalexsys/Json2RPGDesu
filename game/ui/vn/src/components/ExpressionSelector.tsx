import React, { useMemo } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useGameStore } from '../stores/gameStore';

/**
 * ExpressionSelector Component
 * 
 * A small popup/dropdown to select character expressions.
 * Shows available expressions for the current speaker and allows cycling.
 */
interface ExpressionSelectorProps {
  isOpen: boolean;
  characterId: string | null;
  onClose: () => void;
}

export const ExpressionSelector: React.FC<ExpressionSelectorProps> = ({
  isOpen,
  characterId,
  onClose,
}) => {
  const { story, characterExpressions, setCharacterExpression, cycleExpression } = useGameStore();
  
  // Get available expressions for the character
  const availableExpressions = useMemo(() => {
    if (!characterId || !story?.config?.character_assets) return [];
    
    const charAssets = story.config.character_assets[characterId];
    if (!charAssets) return [];
    
    // Find all expressions that have valid image paths
    return Object.entries(charAssets)
      .filter(([key, value]) => {
        // Filter for portrait_* keys or additional_expressions
        if (key.startsWith('portrait_') && value && value.length > 0) {
          return true;
        }
        return false;
      })
      .map(([key]) => {
        // Extract expression name from key (e.g., "portrait_happy" -> "happy")
        return key.replace('portrait_', '');
      });
  }, [characterId, story]);
  
  // Get current expression for the character
  const currentExpression = characterId ? (characterId === 'neutral' ? 'neutral' : (characterExpressions[characterId] || 'neutral')) : 'neutral';
  
  // Handle expression click
  const handleExpressionClick = (expression: string) => {
    if (characterId) {
      setCharacterExpression(characterId, expression);
    }
  };
  
  // Handle cycling
  const handleCyclePrev = (e: React.MouseEvent) => {
    e.stopPropagation();
    cycleExpression(-1);
  };
  
  const handleCycleNext = (e: React.MouseEvent) => {
    e.stopPropagation();
    cycleExpression(1);
  };
  
  // Don't render if not open or no character
  if (!isOpen || !characterId || availableExpressions.length === 0) {
    return null;
  }
  
  // Get current index for display
  const currentIndex = availableExpressions.indexOf(currentExpression);
  
  return (
    <AnimatePresence>
      {isOpen && (
        <motion.div
          initial={{ opacity: 0, scale: 0.9, y: 10 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.9, y: 10 }}
          transition={{ duration: 0.15 }}
          className="absolute bottom-24 left-1/2 -translate-x-1/2 z-50"
          onClick={(e) => e.stopPropagation()}
        >
          <div className="bg-vn-dark/95 backdrop-blur-sm rounded-lg shadow-xl border border-vn-accent/30 p-3 min-w-[200px]">
            {/* Header with character name */}
            <div className="text-center text-vn-muted text-xs mb-2 uppercase tracking-wider">
              Expression
            </div>
            
            {/* Current expression display */}
            <div className="flex items-center justify-between gap-2 mb-3">
              <button
                onClick={handleCyclePrev}
                className="w-8 h-8 flex items-center justify-center rounded-full bg-vn-dark hover:bg-vn-accent/20 text-vn-light transition-colors"
                title="Previous expression"
              >
                ◀
              </button>
              
              <div className="flex-1 text-center">
                <span className="text-lg font-medium text-vn-light capitalize">
                  {currentExpression}
                </span>
                <div className="text-xs text-vn-muted">
                  {currentIndex + 1} / {availableExpressions.length}
                </div>
              </div>
              
              <button
                onClick={handleCycleNext}
                className="w-8 h-8 flex items-center justify-center rounded-full bg-vn-dark hover:bg-vn-accent/20 text-vn-light transition-colors"
                title="Next expression"
              >
                ▶
              </button>
            </div>
            
            {/* Expression grid */}
            <div className="grid grid-cols-4 gap-1">
              {availableExpressions.map((expr) => (
                <button
                  key={expr}
                  onClick={() => handleExpressionClick(expr)}
                  className={`
                    px-2 py-1.5 rounded text-xs capitalize transition-all
                    ${expr === currentExpression
                      ? 'bg-vn-accent text-white shadow-md'
                      : 'bg-vn-darker text-vn-muted hover:bg-vn-accent/20 hover:text-vn-light'
                    }
                  `}
                  title={expr}
                >
                  {expr.substring(0, 3)}
                </button>
              ))}
            </div>
            
            {/* Close hint */}
            <div className="text-center text-vn-muted/50 text-[10px] mt-2">
              Press E or click to close
            </div>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
};

export default ExpressionSelector;
