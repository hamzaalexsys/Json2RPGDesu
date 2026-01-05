import { useState, useEffect, useCallback, useRef } from 'react';

interface UseTypewriterOptions {
  text: string;
  speed?: number; // Characters per second
  onComplete?: () => void;
  skipOnClick?: boolean;
}

interface UseTypewriterReturn {
  displayedText: string;
  isComplete: boolean;
  skip: () => void;
  reset: () => void;
}

/**
 * Typewriter Effect Hook
 * 
 * Creates a typing animation effect for text display.
 * Supports variable speed and skip functionality.
 */
export const useTypewriter = ({
  text,
  speed = 30,
  onComplete,
  skipOnClick = true,
}: UseTypewriterOptions): UseTypewriterReturn => {
  const [displayedText, setDisplayedText] = useState('');
  const [isComplete, setIsComplete] = useState(false);
  const indexRef = useRef(0);
  const intervalRef = useRef<number | null>(null);
  
  // Calculate interval from speed (chars per second)
  const interval = 1000 / speed;
  
  // Start/continue typing
  useEffect(() => {
    if (isComplete || !text) return;
    
    // Clear any existing interval
    if (intervalRef.current) {
      clearInterval(intervalRef.current);
    }
    
    // Reset if text changed
    if (indexRef.current > text.length) {
      indexRef.current = 0;
      setDisplayedText('');
    }
    
    intervalRef.current = window.setInterval(() => {
      if (indexRef.current < text.length) {
        // Handle special characters (show faster)
        let charsToAdd = 1;
        const currentChar = text[indexRef.current];
        
        // Speed up for spaces and punctuation
        if (currentChar === ' ') {
          charsToAdd = 1;
        } else if ([',', '.', '!', '?', ':', ';'].includes(currentChar)) {
          // Add slight pause after punctuation by not adding extra chars
          charsToAdd = 1;
        }
        
        indexRef.current += charsToAdd;
        setDisplayedText(text.substring(0, indexRef.current));
      } else {
        // Complete
        if (intervalRef.current) {
          clearInterval(intervalRef.current);
          intervalRef.current = null;
        }
        setIsComplete(true);
        onComplete?.();
      }
    }, interval);
    
    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
      }
    };
  }, [text, interval, isComplete, onComplete]);
  
  // Reset when text changes
  useEffect(() => {
    setDisplayedText('');
    setIsComplete(false);
    indexRef.current = 0;
  }, [text]);
  
  // Skip to end
  const skip = useCallback(() => {
    if (intervalRef.current) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
    setDisplayedText(text);
    setIsComplete(true);
    indexRef.current = text.length;
    onComplete?.();
  }, [text, onComplete]);
  
  // Reset
  const reset = useCallback(() => {
    if (intervalRef.current) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
    setDisplayedText('');
    setIsComplete(false);
    indexRef.current = 0;
  }, []);
  
  return {
    displayedText,
    isComplete,
    skip,
    reset,
  };
};

export default useTypewriter;

