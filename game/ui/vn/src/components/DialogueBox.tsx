import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useTypewriter } from '../hooks/useTypewriter';
import clsx from 'clsx';

interface DialogueBoxProps {
  speaker?: string | null;
  text: string;
  textSpeed?: number;
  onTextComplete?: () => void;
  onClick?: () => void;
  isVisible?: boolean;
}

/**
 * DialogueBox Component
 * 
 * Visual Novel style dialogue box with:
 * - Speaker name display
 * - Typewriter text effect
 * - Click to advance indicator
 */
export const DialogueBox: React.FC<DialogueBoxProps> = ({
  speaker,
  text,
  textSpeed = 30,
  onTextComplete,
  onClick,
  isVisible = true,
}) => {
  const { displayedText, isComplete, skip } = useTypewriter({
    text,
    speed: textSpeed,
    onComplete: onTextComplete,
  });

  const handleClick = () => {
    if (!isComplete) {
      skip();
    } else {
      onClick?.();
    }
  };

  return (
    <AnimatePresence>
      {isVisible && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: 20 }}
          transition={{ duration: 0.3 }}
          className="absolute bottom-0 left-0 right-0 p-4"
          onClick={handleClick}
        >
          {/* Dialogue box container */}
          <div className="dialogue-box p-6 mx-auto max-w-5xl cursor-pointer">
            {/* Speaker name */}
            {speaker && (
              <div className="mb-2">
                <span className="speaker-name">{speaker}</span>
              </div>
            )}
            
            {/* Dialogue text */}
            <div className="relative">
              <p className="text-lg leading-relaxed text-white font-dialogue min-h-[4rem]">
                {displayedText}
                {/* Typewriter cursor */}
                {!isComplete && (
                  <span className="typewriter-cursor" />
                )}
              </p>
              
              {/* Click to continue indicator */}
              {isComplete && (
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  className="absolute bottom-0 right-0 flex items-center gap-2 text-vn-secondary text-sm"
                >
                  <span>Click to continue</span>
                  <motion.span
                    animate={{ y: [0, 4, 0] }}
                    transition={{ repeat: Infinity, duration: 0.8 }}
                  >
                    ▼
                  </motion.span>
                </motion.div>
              )}
            </div>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
};

export default DialogueBox;

