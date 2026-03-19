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
  SaveLoadDialog,
  TextHistory,
  QuestJournal,
  VotingDialog,
  ExpressionSelector,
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
    isTextHistoryOpen,
    toggleTextHistory,
    isVoting,
    votingOptions,
    votingType,
    startVoting,
    endVoting,
    votingChoiceIndex,
    requiresVoteData,
    // Expression selector state
    isExpressionSelectorOpen,
    expressionSelectorCharacter,
    characterExpressions: storeCharacterExpressions,
    openExpressionSelector,
    closeExpressionSelector,
    cycleExpression,
  } = useGameStore();
   
  const { playBGM, stopBGM, playSFX, playAmbient, stopAmbient, playVoice } = useAudioManager();
   
  const [isTextComplete, setIsTextComplete] = useState(false);
  const [showChoices, setShowChoices] = useState(false);
  const [currentEffect, setCurrentEffect] = useState<string | null>(null);
    
  // Save/Load dialog state
  const [isSaveLoadDialogOpen, setIsSaveLoadDialogOpen] = useState(false);
  const [saveLoadMode, setSaveLoadMode] = useState<'save' | 'load' | 'export' | 'import'>('save');
   
  // Text History state (local override for better control)
  const [isHistoryOpen, setIsHistoryOpen] = useState(false);
  
  // Quest Journal state (local override for better control)
  const [isQuestJournalOpen, setIsQuestJournalOpen] = useState(false);
    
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
    
    // Handle voice line - play automatically when scene has a speaker with voice
    if (scene.speaker && scene.voice) {
      try {
        playVoice(scene.voice);
      } catch (error) {
        console.warn('[GameScreen] Failed to play voice line:', error);
      }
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
  
  // Keyboard shortcuts (Q for Quest Journal)
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      // Don't trigger shortcuts when typing in input fields
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      
      // Q key - Open Quest Journal
      if (e.key === 'q' || e.key === 'Q') {
        // Only toggle if not typing in a text field
        setIsQuestJournalOpen(prev => !prev);
      }
    };
    
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);
  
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
    const choice = scene?.choices[index];
    if (!choice) {
      setShowChoices(false);
      makeChoice(index);
      return;
    }
    
    // Check for voting system or requires_vote
    if (choice.voting_system) {
      // Start voting with voting system options
      setShowChoices(false);
      const votingOptions = choice.voting_system.options.map(opt => ({
        text: opt.text,
        scene: opt.scene,
      }));
      startVoting(votingOptions, 'majority', index);
      return;
    }
    
    if (choice.requires_vote) {
      // Start voting for requires_vote
      setShowChoices(false);
      // For requires_vote, we show agree/disagree options
      const votingOptions = [
        { text: 'Agree', scene: choice.requires_vote.success_scene },
        { text: 'Disagree', scene: choice.requires_vote.failure_scene },
      ];
      startVoting(votingOptions, 'requires_vote', index, choice.requires_vote);
      return;
    }
    
    // Normal choice
    setShowChoices(false);
    makeChoice(index);
  }, [scene, makeChoice, startVoting]);
  
  // Keyboard handler
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      // Don't handle shortcuts if dialog is open or choices are shown
      if (isSaveLoadDialogOpen || showChoices) return;
      
      if (e.key === 'Enter' || e.key === ' ') {
        if (!showChoices) {
          handleAdvance();
        }
      } else if (e.key === 'Escape') {
        setScreen('menu');
      } else if (e.key === 's' || e.key === 'S') {
        // Open save dialog
        setSaveLoadMode('save');
        setIsSaveLoadDialogOpen(true);
      } else if (e.key === 'l' || e.key === 'L') {
        // Open load dialog
        setSaveLoadMode('load');
        setIsSaveLoadDialogOpen(true);
      } else if (e.key === 'x' || e.key === 'X') {
        // Open export dialog
        setSaveLoadMode('export');
        setIsSaveLoadDialogOpen(true);
      } else if (e.key === 'i' || e.key === 'I') {
        // Open import dialog
        setSaveLoadMode('import');
        setIsSaveLoadDialogOpen(true);
      } else if (e.key === 'h' || e.key === 'H') {
        // Open text history
        setIsHistoryOpen(true);
      } else if (e.key === 'e' || e.key === 'E') {
        // Toggle expression selector for current speaker
        if (scene?.speaker) {
          if (isExpressionSelectorOpen) {
            closeExpressionSelector();
          } else {
            openExpressionSelector(scene.speaker);
          }
        }
      } else if (isExpressionSelectorOpen && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) {
        // Cycle expressions when selector is open
        cycleExpression(e.key === 'ArrowRight' ? 1 : -1);
      } else if (isExpressionSelectorOpen && e.key === 'Escape') {
        // Close expression selector
        closeExpressionSelector();
      }
    };
    
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [handleAdvance, showChoices, setScreen, isSaveLoadDialogOpen]);
  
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
  // Merge scene expressions with store expressions (store takes precedence for manual changes)
  const sceneCharacterExpressions = scene.character_expressions || {};
  const effectiveCharacterExpressions = {
    ...sceneCharacterExpressions,
    ...storeCharacterExpressions
  };
  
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
              const expression = effectiveCharacterExpressions[charId] || 'neutral';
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
      
      {/* Choice Menu - Hide when voting is active */}
      <ChoiceMenu
        choices={scene.choices.map(c => ({ text: c.text }))}
        onSelect={handleChoice}
        isVisible={showChoices && !isVoting}
      />
      
      {/* Indicators */}
      <AutoIndicator />
      <SkipIndicator />
      
      {/* Quick Menu */}
      <QuickMenu
        onSave={() => {
          setSaveLoadMode('save');
          setIsSaveLoadDialogOpen(true);
        }}
        onLoad={() => {
          setSaveLoadMode('load');
          setIsSaveLoadDialogOpen(true);
        }}
        onExport={() => {
          setSaveLoadMode('export');
          setIsSaveLoadDialogOpen(true);
        }}
        onImport={() => {
          setSaveLoadMode('import');
          setIsSaveLoadDialogOpen(true);
        }}
        onSettings={() => setScreen('settings')}
        onHistory={() => setIsHistoryOpen(true)}
        onQuests={() => setIsQuestJournalOpen(true)}
      />
      
      {/* Save/Load Dialog */}
      <SaveLoadDialog
        isOpen={isSaveLoadDialogOpen}
        mode={saveLoadMode}
        onClose={() => setIsSaveLoadDialogOpen(false)}
      />
      
      {/* Text History Overlay */}
      <TextHistory
        isOpen={isHistoryOpen}
        onClose={() => setIsHistoryOpen(false)}
      />
      
      {/* Quest Journal Overlay */}
      <QuestJournal
        isOpen={isQuestJournalOpen}
        onClose={() => setIsQuestJournalOpen(false)}
      />
       
      {/* Voting Dialog */}
      <VotingDialog
        isOpen={isVoting}
        onClose={() => {
          // When voting dialog closes, proceed based on results
          const choice = scene.choices[votingChoiceIndex ?? 0];
          if (choice) {
            if (choice.voting_system) {
              // Navigate to winning scene (handled by voting logic)
              const winningIndex = Object.entries(useGameStore.getState().voteCounts)
                .sort(([,a], [,b]) => b - a)[0]?.[0];
              const winningOption = choice.voting_system.options[parseInt(winningIndex ?? '0')];
              if (winningOption) {
                goToScene(winningOption.scene);
              }
            } else if (choice.requires_vote) {
              // Handle requires_vote result
              const totalVotes = Object.values(useGameStore.getState().voteCounts)
                .reduce((sum, count) => sum + (count || 0), 0);
              const success = totalVotes >= (choice.requires_vote.min_players);
              goToScene(success ? choice.requires_vote.success_scene : choice.requires_vote.failure_scene);
            }
          }
          endVoting();
        }}
      />
      
      {/* Expression Selector */}
      <ExpressionSelector
        isOpen={isExpressionSelectorOpen}
        characterId={expressionSelectorCharacter}
        onClose={closeExpressionSelector}
      />
    </div>
  );
};

export default GameScreen;

