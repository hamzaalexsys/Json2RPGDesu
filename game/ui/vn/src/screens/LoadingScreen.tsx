import React from 'react';
import { motion } from 'framer-motion';

/**
 * LoadingScreen Component
 * 
 * Simple loading screen with spinner
 */
export const LoadingScreen: React.FC = () => {
  return (
    <div className="w-full h-full flex flex-col items-center justify-center bg-vn-darker">
      {/* Spinner */}
      <div className="vn-spinner mb-8" />
      
      {/* Loading text */}
      <motion.p
        animate={{ opacity: [0.5, 1, 0.5] }}
        transition={{ duration: 1.5, repeat: Infinity }}
        className="text-vn-muted font-body text-lg"
      >
        Loading...
      </motion.p>
    </div>
  );
};

export default LoadingScreen;

