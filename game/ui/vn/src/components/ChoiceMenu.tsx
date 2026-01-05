import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import clsx from 'clsx';

interface Choice {
  text: string;
  disabled?: boolean;
}

interface ChoiceMenuProps {
  choices: Choice[];
  onSelect: (index: number) => void;
  isVisible?: boolean;
}

/**
 * ChoiceMenu Component
 * 
 * Visual Novel style choice selection with:
 * - Animated appearance
 * - Hover effects
 * - Keyboard navigation support
 */
export const ChoiceMenu: React.FC<ChoiceMenuProps> = ({
  choices,
  onSelect,
  isVisible = true,
}) => {
  const [hoveredIndex, setHoveredIndex] = useState<number | null>(null);
  const [selectedIndex, setSelectedIndex] = useState<number | null>(null);

  const handleSelect = (index: number) => {
    if (choices[index]?.disabled) return;
    
    setSelectedIndex(index);
    // Slight delay for selection animation
    setTimeout(() => {
      onSelect(index);
    }, 200);
  };

  // Keyboard navigation
  React.useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (!isVisible) return;
      
      const currentIndex = hoveredIndex ?? 0;
      
      switch (e.key) {
        case 'ArrowUp':
          e.preventDefault();
          setHoveredIndex(Math.max(0, currentIndex - 1));
          break;
        case 'ArrowDown':
          e.preventDefault();
          setHoveredIndex(Math.min(choices.length - 1, currentIndex + 1));
          break;
        case 'Enter':
        case ' ':
          e.preventDefault();
          handleSelect(hoveredIndex ?? 0);
          break;
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isVisible, hoveredIndex, choices.length]);

  const containerVariants = {
    hidden: { opacity: 0 },
    visible: {
      opacity: 1,
      transition: {
        staggerChildren: 0.1,
      },
    },
    exit: {
      opacity: 0,
      transition: {
        duration: 0.2,
      },
    },
  };

  const itemVariants = {
    hidden: { opacity: 0, x: 20 },
    visible: { opacity: 1, x: 0 },
  };

  return (
    <AnimatePresence>
      {isVisible && (
        <motion.div
          variants={containerVariants}
          initial="hidden"
          animate="visible"
          exit="exit"
          className="absolute inset-0 flex items-center justify-center bg-black/30 backdrop-blur-sm"
        >
          <div className="flex flex-col gap-4 p-8">
            {choices.map((choice, index) => (
              <motion.button
                key={index}
                variants={itemVariants}
                onClick={() => handleSelect(index)}
                onMouseEnter={() => setHoveredIndex(index)}
                onMouseLeave={() => setHoveredIndex(null)}
                disabled={choice.disabled}
                className={clsx(
                  'choice-button',
                  hoveredIndex === index && 'bg-vn-secondary/20 border-vn-secondary scale-105',
                  selectedIndex === index && 'bg-vn-primary/30 border-vn-primary',
                  choice.disabled && 'opacity-50 cursor-not-allowed'
                )}
              >
                <span className={clsx(
                  'transition-colors duration-200',
                  hoveredIndex === index && 'text-vn-secondary'
                )}>
                  {choice.text}
                </span>
              </motion.button>
            ))}
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
};

export default ChoiceMenu;

