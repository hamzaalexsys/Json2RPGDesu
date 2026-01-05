import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';

type TransitionType = 'fade' | 'slide' | 'dissolve' | 'none';

interface BackgroundLayerProps {
  src: string;
  transition?: TransitionType;
  duration?: number;
  overlay?: string; // Optional color overlay
  blur?: number;
}

/**
 * BackgroundLayer Component
 * 
 * Displays scene backgrounds with transition effects
 */
export const BackgroundLayer: React.FC<BackgroundLayerProps> = ({
  src,
  transition = 'fade',
  duration = 1,
  overlay,
  blur = 0,
}) => {
  const [currentSrc, setCurrentSrc] = useState(src);
  const [isTransitioning, setIsTransitioning] = useState(false);

  useEffect(() => {
    if (src !== currentSrc) {
      setIsTransitioning(true);
      const timer = setTimeout(() => {
        setCurrentSrc(src);
        setIsTransitioning(false);
      }, duration * 500); // Half duration for crossfade
      return () => clearTimeout(timer);
    }
  }, [src, currentSrc, duration]);

  const getTransitionVariants = () => {
    switch (transition) {
      case 'slide':
        return {
          initial: { x: '100%' },
          animate: { x: 0 },
          exit: { x: '-100%' },
        };
      case 'dissolve':
        return {
          initial: { opacity: 0, scale: 1.1 },
          animate: { opacity: 1, scale: 1 },
          exit: { opacity: 0, scale: 0.95 },
        };
      case 'none':
        return {
          initial: {},
          animate: {},
          exit: {},
        };
      case 'fade':
      default:
        return {
          initial: { opacity: 0 },
          animate: { opacity: 1 },
          exit: { opacity: 0 },
        };
    }
  };

  const variants = getTransitionVariants();

  return (
    <div className="absolute inset-0 overflow-hidden">
      <AnimatePresence mode="wait">
        <motion.div
          key={currentSrc}
          variants={variants}
          initial="initial"
          animate="animate"
          exit="exit"
          transition={{ duration }}
          className="absolute inset-0"
        >
          {/* Background image */}
          <div
            className="absolute inset-0 bg-cover bg-center"
            style={{
              backgroundImage: `url(${currentSrc})`,
              filter: blur > 0 ? `blur(${blur}px)` : undefined,
            }}
          />
          
          {/* Optional overlay */}
          {overlay && (
            <div
              className="absolute inset-0"
              style={{ backgroundColor: overlay }}
            />
          )}
        </motion.div>
      </AnimatePresence>
      
      {/* Transition overlay for smoother effect */}
      <AnimatePresence>
        {isTransitioning && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 0.5 }}
            exit={{ opacity: 0 }}
            transition={{ duration: duration / 2 }}
            className="absolute inset-0 bg-black"
          />
        )}
      </AnimatePresence>
    </div>
  );
};

export default BackgroundLayer;

