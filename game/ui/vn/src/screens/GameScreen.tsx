import React, { useEffect, useState, useCallback } from 'react';
import { AnimatePresence } from 'framer-motion';
import { useGameStore } from '../stores/gameStore';
import { useAudioManager } from '../hooks/useAudioManager';
import {
  DialogueBox,
  CharacterSprite,
  BackgroundLayer,
  ChoiceMenu,
  ScreenEffects,
  QuickMenu,
  AutoIndicator,
  SkipIndicator,
} from '../components';

/**
 * GameScreen Component
 * 
 * Main gameplay screen for the Visual Novel:
 * - Background display
 * - Character sprites
 * - Dialogue box with typewriter effect
 * - Choice menu
 * - Screen effects
 * - Quick menu
 */
export const GameScreen: React.FC = () => {
  const {
    story,
    currentSceneId,
    getCurrentScene,
    makeChoice,
    goToScene,
    isAutoMode,
    autoAdvanceDelay,
    textSpeed,
    setScreen,
  } = useGameStore();
  
  const { playBGM, stopBGM, playSFX, playAmbient, stopAmbient } = useAudioManager();
  
  const [isTextComplete, setIsTextComplete] = useState(false);
  const [showChoices, setShowChoices] = useState(false);
  const [currentEffect, setCurrentEffect] = useState<string | null>(null);
  
  const scene = getCurrentScene();
  const config = story?.config;
  
  // Get asset paths from config
  const getCharacterSprite = useCallback((characterId: string, expression: string = 'neutral') => {
    const charAssets = config?.character_assets?.[characterId];
    if (!charAssets) return '';
    return charAssets[expression] || charAssets['neutral'] || '';
  }, [config]);
  
  const getBackgroundImage = useCallback((locationId: string, variant: string = 'default') => {
    const locAssets = config?.location_assets?.[locationId];
    if (!locAssets) return '';
    return locAssets[variant] || locAssets['default'] || locAssets['day'] || '';
  }, [config]);
  
  // Handle scene changes
  useEffect(() => {
    if (!scene) {
      // No scene - possibly end of game
      if (currentSceneId === 'end') {
        setScreen('title');
      }
      return;
    }
    
    // Reset state for new scene
    setIsTextComplete(false);
    setShowChoices(false);
    
    // Handle BGM
    if (scene.bgm && scene.bgm_action !== 'continue') {
      if (scene.bgm_action === 'stop') {
        stopBGM();
      } else {
        playBGM(scene.bgm);
      }
    }
    
    // Handle ambient sound
    if (scene.location_id) {
      // Could play location-specific ambient
    }
    
    // Handle SFX
    if (scene.sfx && scene.sfx.length > 0) {
      scene.sfx.forEach(sfx => playSFX(sfx));
    }
    
    // Handle screen effects
    if (scene.screen_effect) {
      setCurrentEffect(scene.screen_effect);
    }
    
    // Handle CG unlock
    if (scene.is_cg_scene && scene.cg_image) {
      useGameStore.getState().unlockCG(scene.cg_image);
    }
    
  }, [scene, currentSceneId, playBGM, stopBGM, playSFX, setScreen]);
  
  // Auto advance
  useEffect(() => {
    if (!isAutoMode || !isTextComplete || showChoices) return;
    
    const timer = setTimeout(() => {
      handleAdvance();
    }, autoAdvanceDelay * 1000);
    
    return () => clearTimeout(timer);
  }, [isAutoMode, isTextComplete, showChoices, autoAdvanceDelay]);
  
  // Handle text complete
  const handleTextComplete = useCallback(() => {
    setIsTextComplete(true);
    
    // Show choices if scene has multiple or after text completes
    if (scene && scene.choices.length > 1) {
      setTimeout(() => setShowChoices(true), 300);
    }
  }, [scene]);
  
  // Handle dialogue advance (click)
  const handleAdvance = useCallback(() => {
    if (!scene) return;
    
    if (!isTextComplete) {
      // Skip to end of text
      setIsTextComplete(true);
      return;
    }
    
    // If single choice (continue button essentially), auto-advance
    if (scene.choices.length === 1 && !showChoices) {
      const choice = scene.choices[0];
      if (choice.next_scene) {
        goToScene(choice.next_scene);
      } else {
        makeChoice(0);
      }
    } else if (!showChoices) {
      setShowChoices(true);
    }
  }, [scene, isTextComplete, showChoices, goToScene, makeChoice]);
  
  // Handle choice selection
  const handleChoice = useCallback((index: number) => {
    setShowChoices(false);
    makeChoice(index);
  }, [makeChoice]);
  
  // Keyboard handler
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Enter' || e.key === ' ') {
        if (!showChoices) {
          handleAdvance();
        }
      } else if (e.key === 'Escape') {
        setScreen('menu');
      }
    };
    
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [handleAdvance, showChoices, setScreen]);
  
  if (!scene || !story) {
    return (
      <div className="w-full h-full flex items-center justify-center bg-vn-darker">
        <p className="text-vn-muted">Loading...</p>
      </div>
    );
  }
  
  // Determine background
  const backgroundSrc = scene.cg_image && scene.is_cg_scene
    ? scene.cg_image
    : scene.location_id
    ? getBackgroundImage(scene.location_id)
    : '';
  
  // Determine visible characters
  const charactersToShow = scene.characters_visible || [];
  const characterPositions = scene.character_positions || {};
  const characterExpressions = scene.character_expressions || {};
  
  return (
    <div className="relative w-full h-full overflow-hidden bg-vn-darker">
      {/* Background Layer */}
      <BackgroundLayer
        src={backgroundSrc || '/assets/backgrounds/default.png'}
        transition={(scene.transition_type as any) || 'fade'}
      />
      
      {/* Screen Effects */}
      <ScreenEffects
        effect={currentEffect as any}
        onComplete={() => setCurrentEffect(null)}
      />
      
      {/* Character Sprites (hidden if CG scene) */}
      {!scene.is_cg_scene && (
        <div className="absolute inset-0 pointer-events-none">
          <AnimatePresence>
            {charactersToShow.map(charId => {
              const position = (characterPositions[charId] || 'center') as any;
              const expression = characterExpressions[charId] || 'neutral';
              const isSpeaking = charId === scene.speaker;
              const spriteSrc = getCharacterSprite(charId, isSpeaking ? scene.speaker_expression : expression);
              
              return (
                <CharacterSprite
                  key={charId}
                  characterId={charId}
                  imageSrc={spriteSrc}
                  position={position}
                  isSpeaking={isSpeaking}
                />
              );
            })}
          </AnimatePresence>
        </div>
      )}
      
      {/* Dialogue Box */}
      {!showChoices && (
        <DialogueBox
          speaker={scene.speaker}
          text={scene.description.text}
          textSpeed={textSpeed}
          onTextComplete={handleTextComplete}
          onClick={handleAdvance}
        />
      )}
      
      {/* Choice Menu */}
      <ChoiceMenu
        choices={scene.choices.map(c => ({ text: c.text }))}
        onSelect={handleChoice}
        isVisible={showChoices}
      />
      
      {/* Indicators */}
      <AutoIndicator />
      <SkipIndicator />
      
      {/* Quick Menu */}
      <QuickMenu
        onSave={() => {/* TODO: Open save dialog */}}
        onLoad={() => setScreen('menu')}
        onSettings={() => setScreen('settings')}
        onHistory={() => {/* TODO: Open history */}}
      />
    </div>
  );
};

export default GameScreen;

