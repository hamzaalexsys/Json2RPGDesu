import React, { useEffect, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';

type EffectType = 'fade' | 'flash' | 'shake' | 'vignette' | 'rain' | 'snow';

interface ScreenEffectsProps {
  effect?: EffectType | null;
  intensity?: number;
  duration?: number;
  onComplete?: () => void;
}

/**
 * ScreenEffects Component
 * 
 * Visual effects for the game screen:
 * - Fade in/out
 * - Screen flash
 * - Screen shake
 * - Vignette overlay
 * - Weather effects (rain, snow)
 */
export const ScreenEffects: React.FC<ScreenEffectsProps> = ({
  effect,
  intensity = 1,
  duration = 0.5,
  onComplete,
}) => {
  const [isActive, setIsActive] = useState(false);

  useEffect(() => {
    if (effect) {
      setIsActive(true);
      const timer = setTimeout(() => {
        setIsActive(false);
        onComplete?.();
      }, duration * 1000);
      return () => clearTimeout(timer);
    }
  }, [effect, duration, onComplete]);

  // Shake effect applied to parent container
  useEffect(() => {
    if (effect === 'shake' && isActive) {
      const root = document.getElementById('root');
      if (root) {
        root.classList.add('animate-shake');
        setTimeout(() => {
          root.classList.remove('animate-shake');
        }, duration * 1000);
      }
    }
  }, [effect, isActive, duration]);

  const renderEffect = () => {
    switch (effect) {
      case 'fade':
        return (
          <motion.div
            initial={{ opacity: 1 }}
            animate={{ opacity: 0 }}
            transition={{ duration }}
            className="absolute inset-0 bg-black pointer-events-none"
          />
        );

      case 'flash':
        return (
          <motion.div
            initial={{ opacity: intensity }}
            animate={{ opacity: 0 }}
            transition={{ duration: duration * 0.5 }}
            className="absolute inset-0 bg-white pointer-events-none"
          />
        );

      case 'vignette':
        return (
          <div
            className="absolute inset-0 pointer-events-none"
            style={{
              background: `radial-gradient(ellipse at center, transparent 0%, transparent 50%, rgba(0,0,0,${0.5 * intensity}) 100%)`,
            }}
          />
        );

      case 'rain':
        return (
          <div className="absolute inset-0 pointer-events-none overflow-hidden">
            {Array.from({ length: 100 }).map((_, i) => (
              <motion.div
                key={i}
                className="absolute w-0.5 h-8 bg-blue-300/30"
                style={{
                  left: `${Math.random() * 100}%`,
                  top: `-32px`,
                }}
                animate={{
                  y: ['0vh', '110vh'],
                }}
                transition={{
                  duration: 0.5 + Math.random() * 0.5,
                  repeat: Infinity,
                  delay: Math.random() * 2,
                  ease: 'linear',
                }}
              />
            ))}
          </div>
        );

      case 'snow':
        return (
          <div className="absolute inset-0 pointer-events-none overflow-hidden">
            {Array.from({ length: 50 }).map((_, i) => (
              <motion.div
                key={i}
                className="absolute w-2 h-2 rounded-full bg-white/50"
                style={{
                  left: `${Math.random() * 100}%`,
                  top: `-8px`,
                }}
                animate={{
                  y: ['0vh', '110vh'],
                  x: [0, Math.random() * 50 - 25],
                }}
                transition={{
                  duration: 3 + Math.random() * 2,
                  repeat: Infinity,
                  delay: Math.random() * 5,
                  ease: 'linear',
                }}
              />
            ))}
          </div>
        );

      default:
        return null;
    }
  };

  return (
    <AnimatePresence>
      {(isActive || effect === 'rain' || effect === 'snow' || effect === 'vignette') && (
        <div className="absolute inset-0 pointer-events-none z-50">
          {renderEffect()}
        </div>
      )}
    </AnimatePresence>
  );
};

export default ScreenEffects;

