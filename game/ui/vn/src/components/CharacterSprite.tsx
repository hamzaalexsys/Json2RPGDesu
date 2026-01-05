import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import clsx from 'clsx';

type Position = 'left' | 'center' | 'right' | 'far-left' | 'far-right';

interface CharacterSpriteProps {
  characterId: string;
  imageSrc: string;
  position?: Position;
  expression?: string;
  isSpeaking?: boolean;
  isVisible?: boolean;
  scale?: number;
  flip?: boolean;
  className?: string;
}

/**
 * CharacterSprite Component
 * 
 * Displays a character sprite with:
 * - Position-based placement
 * - Speaking highlight effect
 * - Smooth enter/exit animations
 */
export const CharacterSprite: React.FC<CharacterSpriteProps> = ({
  characterId,
  imageSrc,
  position = 'center',
  isSpeaking = false,
  isVisible = true,
  scale = 1,
  flip = false,
  className,
}) => {
  // Position styles
  const positionStyles: Record<Position, string> = {
    'far-left': 'left-[5%]',
    'left': 'left-[15%]',
    'center': 'left-1/2 -translate-x-1/2',
    'right': 'right-[15%]',
    'far-right': 'right-[5%]',
  };

  const variants = {
    hidden: {
      opacity: 0,
      y: 50,
      scale: 0.9,
    },
    visible: {
      opacity: 1,
      y: 0,
      scale: scale,
      transition: {
        duration: 0.4,
        ease: 'easeOut',
      },
    },
    exit: {
      opacity: 0,
      y: 30,
      transition: {
        duration: 0.3,
      },
    },
  };

  return (
    <AnimatePresence>
      {isVisible && (
        <motion.div
          key={characterId}
          variants={variants}
          initial="hidden"
          animate="visible"
          exit="exit"
          className={clsx(
            'character-sprite absolute bottom-0',
            positionStyles[position],
            isSpeaking && 'speaking',
            className
          )}
          style={{
            transform: flip ? 'scaleX(-1)' : undefined,
          }}
        >
          <motion.img
            src={imageSrc}
            alt={characterId}
            className="h-[70vh] w-auto object-contain"
            animate={isSpeaking ? {
              filter: [
                'brightness(1.1) drop-shadow(0 0 30px rgba(255, 107, 157, 0.3))',
                'brightness(1.15) drop-shadow(0 0 40px rgba(255, 107, 157, 0.4))',
                'brightness(1.1) drop-shadow(0 0 30px rgba(255, 107, 157, 0.3))',
              ],
            } : {
              filter: 'brightness(0.9) drop-shadow(0 0 20px rgba(0, 0, 0, 0.5))',
            }}
            transition={isSpeaking ? {
              duration: 1,
              repeat: Infinity,
              ease: 'easeInOut',
            } : {
              duration: 0.3,
            }}
            draggable={false}
          />
        </motion.div>
      )}
    </AnimatePresence>
  );
};

export default CharacterSprite;

