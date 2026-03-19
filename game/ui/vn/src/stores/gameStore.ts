import { create } from 'zustand';
import { persist } from 'zustand/middleware';

// ============================================
// QUEST TYPES
// ============================================

export type QuestStatus = 'active' | 'completed' | 'failed';

export interface QuestObjective {
  id: string;
  description: string;
  currentProgress: number;
  requiredProgress: number;
  isOptional: boolean;
  isCompleted: boolean;
}

export interface Quest {
  id: string;
  name: string;
  description: string;
  objectives: QuestObjective[];
  status: QuestStatus;
  rewardXP: number;
  rewardGold: number;
  rewardItems: string[];
  isNew: boolean; // For showing "NEW" indicator
}

// ============================================
// Types for story data
// ============================================
interface VotingOption {
  text: string;
  scene: string;
}

interface VotingSystem {
  type: 'majority' | 'unanimous';
  options: VotingOption[];
  tie_breaker: 'random' | 'first' | 'revote';
}

interface RequiresVote {
  min_players: number;
  timeout?: number;
  success_scene: string;
  failure_scene: string;
}

interface Choice {
  text: string;
  next_scene?: string;
  combat?: any;
  success?: string;
  failure?: string;
  effect?: any;
  voting_system?: VotingSystem;
  requires_vote?: RequiresVote;
}

interface Scene {
  title?: string;
  description: {
    text: string;
    color?: string;
  };
  choices: Choice[];
  speaker?: string;
  speaker_expression?: string;
  characters_visible?: string[];
  character_positions?: Record<string, string>;
  character_expressions?: Record<string, string>;
  bgm?: string;
  bgm_action?: string;
  sfx?: string[];
  location_id?: string;
  cg_image?: string;
  is_cg_scene?: boolean;
  screen_effect?: string;
  transition_type?: string;
  voice?: string;
}

interface StoryConfig {
  title: string;
  author: string;
  version: string;
  setting: string;
  character_assets?: Record<string, Record<string, string>>;
  location_assets?: Record<string, Record<string, string>>;
  theme_music?: string;
  menu_music?: string;
  visual_novel_mode?: boolean;
  text_speed?: number;
  auto_advance?: boolean;
  auto_advance_delay?: number;
}

interface StoryData {
  config: StoryConfig;
  [sceneId: string]: Scene | StoryConfig;
}

export interface SaveSlot {
  id: number;
  timestamp: string;
  sceneId: string;
  sceneName: string;
  thumbnail?: string;
  playtime: number;
}

interface PlayerStats {
  health: number;
  maxHealth: number;
  attack: number;
  defense: number;
  experience: number;
  level: number;
  gold: number;
}

interface GameState {
  // Current state
  currentScreen: string;
  currentSceneId: string;
  isLoading: boolean;
  isAutoMode: boolean;
  isSkipping: boolean;
  
  // Story data
  story: StoryData | null;
  
  // Player state
  playerStats: PlayerStats;
  inventory: string[];
  achievements: string[];
  unlockedCGs: string[];
  flags: Record<string, boolean>;
  
  // Display state
  displayedText: string;
  isTextComplete: boolean;
  visibleCharacters: string[];
  currentSpeaker: string | null;
  currentExpression: string;
  
  // Character expression state (per-character expressions, tracked separately from scene)
  characterExpressions: Record<string, string>;
  
  // Expression selector UI state
  isExpressionSelectorOpen: boolean;
  expressionSelectorCharacter: string | null;
  
  // Settings
  textSpeed: number;
  bgmVolume: number;
  sfxVolume: number;
  voiceVolume: number;
  autoAdvanceDelay: number;
  
  // Playtime tracking
  playtime: number; // Total seconds played
  gameStartTime: number; // Timestamp when game started
  
  // Save data
  saveSlots: SaveSlot[];
  
  // History for backlog
  textHistory: Array<{ speaker: string | null; text: string; sceneId: string; sceneName: string; }>;
   
  // UI State
  isTextHistoryOpen: boolean;
  
  // Quest Journal State
  isQuestJournalOpen: boolean;
  quests: Quest[];
  
  // Voting State
  isVoting: boolean;
  votingOptions: VotingOption[];
  votingType: 'majority' | 'unanimous' | 'requires_vote' | null;
  voteCounts: Record<number, number>;
  hasVoted: boolean;
  myVote: number | null;
  votingTimeout: number | null;
  votingChoiceIndex: number | null; // The choice index that triggered voting
  requiresVoteData: RequiresVote | null;
  
  // Actions
  setScreen: (screen: string) => void;
  loadStory: (url: string) => Promise<void>;
  goToScene: (sceneId: string) => void;
  makeChoice: (choiceIndex: number) => void;
  setDisplayedText: (text: string) => void;
  completeText: () => void;
  toggleAutoMode: () => void;
  toggleSkipMode: () => void;
  updateSettings: (settings: Partial<{ textSpeed: number; bgmVolume: number; sfxVolume: number; voiceVolume: number; autoAdvanceDelay: number; }>) => void;
  saveGame: (slotId: number) => void;
  loadGame: (slotId: number) => void;
  getSaveSlot: (slotId: number) => SaveSlot | null;
  exportSaveData: (slotIds: number[]) => string;
  importSaveData: (jsonString: string, merge?: boolean) => { success: boolean; message: string; importedCount: number };
  getFullSaveData: (slotId: number) => object | null;
  unlockCG: (cgId: string) => void;
  unlockAchievement: (achievementId: string) => void;
  setFlag: (flag: string, value: boolean) => void;
  addToInventory: (itemId: string) => void;
  removeFromInventory: (itemId: string) => void;
  updatePlayerStats: (stats: Partial<PlayerStats>) => void;
  getCurrentScene: () => Scene | null;
  getPlaytime: () => number;
  reset: () => void;
  clearHistory: () => void;
  toggleTextHistory: () => void;
  
  // Expression Actions
  setCharacterExpression: (characterId: string, expression: string) => void;
  openExpressionSelector: (characterId: string) => void;
  closeExpressionSelector: () => void;
  cycleExpression: (direction: 1 | -1) => void;
  
  // Voting Actions
  startVoting: (options: VotingOption[], type: 'majority' | 'unanimous' | 'requires_vote', choiceIndex: number, requiresVoteData?: RequiresVote) => void;
  castVote: (optionIndex: number) => void;
  updateVoteCount: (optionIndex: number, count: number) => void;
  endVoting: () => void;
  
  // Quest Journal Actions
  toggleQuestJournal: () => void;
  addQuest: (quest: Omit<Quest, 'status' | 'isNew'>) => void;
  updateQuestProgress: (questId: string, objectiveId: string, progress: number) => void;
  completeQuest: (questId: string) => void;
  failQuest: (questId: string) => void;
  markQuestAsSeen: (questId: string) => void;
  getActiveQuests: () => Quest[];
  getCompletedQuests: () => Quest[];
  getFailedQuests: () => Quest[];
}

const initialPlayerStats: PlayerStats = {
  health: 100,
  maxHealth: 100,
  attack: 10,
  defense: 5,
  experience: 0,
  level: 1,
  gold: 0,
};

export const useGameStore = create<GameState>()(
  persist(
    (set, get) => ({
      // Initial state
      currentScreen: 'title',
      currentSceneId: 'start',
      isLoading: false,
      isAutoMode: false,
      isSkipping: false,
      
      story: null,
      
      playerStats: { ...initialPlayerStats },
      inventory: [],
      achievements: [],
      unlockedCGs: [],
      flags: {},
      
      displayedText: '',
      isTextComplete: false,
      visibleCharacters: [],
      currentSpeaker: null,
      currentExpression: 'neutral',
      
      // Character expression state
      characterExpressions: {},
      
      // Expression selector UI state
      isExpressionSelectorOpen: false,
      expressionSelectorCharacter: null,
      
      textSpeed: 30,
      bgmVolume: 0.7,
      sfxVolume: 0.8,
      voiceVolume: 1.0,
      autoAdvanceDelay: 2.0,
      
      // Playtime tracking
      playtime: 0,
      gameStartTime: Date.now(),
      
      saveSlots: [],
      textHistory: [],
      isTextHistoryOpen: false,
      
      // Quest Journal state
      isQuestJournalOpen: false,
      quests: [],
      
      // Voting state
      isVoting: false,
      votingOptions: [],
      votingType: null,
      voteCounts: {},
      hasVoted: false,
      myVote: null,
      votingTimeout: null,
      votingChoiceIndex: null,
      requiresVoteData: null,
      
      // Actions
      setScreen: (screen) => set({ currentScreen: screen }),
      
      loadStory: async (url) => {
        set({ isLoading: true });
        try {
          const response = await fetch(url);
          const data = await response.json();
          set({ 
            story: data,
            isLoading: false,
            currentSceneId: 'start',
          });
        } catch (error) {
          console.error('Failed to load story:', error);
          set({ isLoading: false });
          throw error;
        }
      },
      
      goToScene: (sceneId) => {
        const { story, getCurrentScene } = get();
        if (!story) return;
        
        // Add current text to history before moving
        const currentScene = getCurrentScene();
        if (currentScene) {
          set((state) => ({
            textHistory: [
              ...state.textHistory,
              {
                speaker: currentScene.speaker || null,
                text: currentScene.description.text,
                sceneId: state.currentSceneId,
                sceneName: currentScene.title || state.currentSceneId,
              }
            ].slice(-100), // Keep last 100 entries
          }));
        }
        
        // Check if scene exists
        if (sceneId === 'end' || story[sceneId]) {
          set({ 
            currentSceneId: sceneId,
            displayedText: '',
            isTextComplete: false,
          });
          
          // Handle end scene
          if (sceneId === 'end') {
            set({ currentScreen: 'title' });
          }
        } else {
          console.warn(`Scene not found: ${sceneId}`);
        }
      },
      
      makeChoice: (choiceIndex) => {
        const scene = get().getCurrentScene();
        if (!scene || !scene.choices[choiceIndex]) return;
        
        const choice = scene.choices[choiceIndex];
        
        // Apply effects if any
        if (choice.effect) {
          const { playerStats } = get();
          const newStats = { ...playerStats };
          
          if (choice.effect.heal) {
            newStats.health = Math.min(newStats.maxHealth, newStats.health + choice.effect.heal);
          }
          if (choice.effect.damage) {
            newStats.health = Math.max(0, newStats.health - choice.effect.damage);
          }
          if (choice.effect.buff_attack) {
            newStats.attack += choice.effect.buff_attack;
          }
          if (choice.effect.buff_defense) {
            newStats.defense += choice.effect.buff_defense;
          }
          
          set({ playerStats: newStats });
        }
        
        // Handle combat
        if (choice.combat) {
          set({ 
            currentScreen: 'combat',
            // Store combat data in a way combat screen can access
          });
          return;
        }
        
        // Navigate to next scene
        if (choice.next_scene) {
          get().goToScene(choice.next_scene);
        }
      },
      
      setDisplayedText: (text) => set({ displayedText: text }),
      
      completeText: () => set({ isTextComplete: true }),
      
      toggleAutoMode: () => set((state) => ({ 
        isAutoMode: !state.isAutoMode,
        isSkipping: false, // Disable skip when toggling auto
      })),
      
      toggleSkipMode: () => set((state) => ({ 
        isSkipping: !state.isSkipping,
        isAutoMode: false, // Disable auto when skipping
      })),
      
      updateSettings: (settings) => set((state) => ({
        ...state,
        ...settings,
      })),
      
      saveGame: (slotId) => {
        const { currentSceneId, playerStats, inventory, flags, achievements, playtime } = get();
        const scene = get().getCurrentScene();
        
        const saveData: SaveSlot = {
          id: slotId,
          timestamp: new Date().toISOString(),
          sceneId: currentSceneId,
          sceneName: scene?.title || currentSceneId,
          playtime: playtime,
        };
        
        set((state) => {
          const newSlots = [...state.saveSlots];
          const existingIndex = newSlots.findIndex(s => s.id === slotId);
          if (existingIndex >= 0) {
            newSlots[existingIndex] = saveData;
          } else {
            newSlots.push(saveData);
          }
          return { saveSlots: newSlots };
        });
        
        // Also save to localStorage with full state
        localStorage.setItem(`vn_save_${slotId}`, JSON.stringify({
          ...saveData,
          playerStats,
          inventory,
          flags,
          achievements,
        }));
      },
      
      loadGame: (slotId) => {
        const savedData = localStorage.getItem(`vn_save_${slotId}`);
        if (!savedData) return;
        
        try {
          const data = JSON.parse(savedData);
          set({
            currentSceneId: data.sceneId,
            playerStats: data.playerStats || initialPlayerStats,
            inventory: data.inventory || [],
            flags: data.flags || {},
            achievements: data.achievements || [],
            playtime: data.playtime || 0,
            gameStartTime: Date.now(),
            currentScreen: 'game',
          });
        } catch (error) {
          console.error('Failed to load save:', error);
        }
      },
      
      getSaveSlot: (slotId) => {
        const { saveSlots } = get();
        const slot = saveSlots.find(s => s.id === slotId);
        if (slot) return slot;
        
        // Check localStorage
        const savedData = localStorage.getItem(`vn_save_${slotId}`);
        if (savedData) {
          try {
            const data = JSON.parse(savedData);
            return {
              id: slotId,
              timestamp: data.timestamp,
              sceneId: data.sceneId,
              sceneName: data.sceneName,
              playtime: data.playtime || 0,
              thumbnail: data.thumbnail,
            };
          } catch {
            return null;
          }
        }
        return null;
      },

      // Get full save data (including player stats, inventory, flags, etc.)
      getFullSaveData: (slotId) => {
        const savedData = localStorage.getItem(`vn_save_${slotId}`);
        if (savedData) {
          try {
            return JSON.parse(savedData);
          } catch {
            return null;
          }
        }
        return null;
      },

      // Export save data to JSON string
      exportSaveData: (slotIds) => {
        const exportedSlots: Array<{ slotId: number; data: object }> = [];
        
        for (const slotId of slotIds) {
          const fullData = get().getFullSaveData(slotId);
          if (fullData) {
            exportedSlots.push({
              slotId,
              data: fullData,
            });
          }
        }
        
        const exportObj = {
          version: '1.0',
          exportedAt: new Date().toISOString(),
          app: 'Json2RPGDesu',
          slots: exportedSlots,
        };
        
        return JSON.stringify(exportObj, null, 2);
      },

      // Import save data from JSON string
      importSaveData: (jsonString, merge = true) => {
        try {
          const importData = JSON.parse(jsonString);
          
          // Validate import data structure
          if (!importData.slots || !Array.isArray(importData.slots)) {
            return { success: false, message: 'Invalid save file format: missing slots array', importedCount: 0 };
          }
          
          if (importData.app !== 'Json2RPGDesu') {
            return { success: false, message: 'Invalid save file: not a Json2RPGDesu save', importedCount: 0 };
          }
          
          let importedCount = 0;
          
          for (const slot of importData.slots) {
            if (slot.slotId === undefined || !slot.data) continue;
            
            const slotId = slot.slotId;
            
            if (merge) {
              // Merge: only import if slot is empty or we want to overwrite
              const existingData = localStorage.getItem(`vn_save_${slotId}`);
              if (!existingData) {
                localStorage.setItem(`vn_save_${slotId}`, JSON.stringify(slot.data));
                importedCount++;
              } else {
                // For merge mode, skip existing slots
                console.log(`Slot ${slotId + 1} already exists, skipping (use replace mode to overwrite)`);
              }
            } else {
              // Replace: overwrite existing slots
              localStorage.setItem(`vn_save_${slotId}`, JSON.stringify(slot.data));
              importedCount++;
            }
          }
          
          // Update saveSlots state
          if (importedCount > 0) {
            set((state) => {
              const newSlots = [...state.saveSlots];
              for (const slot of importData.slots) {
                const slotId = slot.slotId;
                if (slot.data && typeof slot.data === 'object') {
                  const saveData = slot.data as SaveSlot;
                  const existingIndex = newSlots.findIndex(s => s.id === slotId);
                  const slotInfo: SaveSlot = {
                    id: slotId,
                    timestamp: saveData.timestamp,
                    sceneId: saveData.sceneId,
                    sceneName: saveData.sceneName,
                    playtime: saveData.playtime || 0,
                    thumbnail: saveData.thumbnail,
                  };
                  if (existingIndex >= 0) {
                    newSlots[existingIndex] = slotInfo;
                  } else {
                    newSlots.push(slotInfo);
                  }
                }
              }
              return { saveSlots: newSlots };
            });
          }
          
          const mode = merge ? 'merge' : 'replace';
          return {
            success: true,
            message: `Successfully imported ${importedCount} slot(s) (${mode} mode)`,
            importedCount
          };
        } catch (error) {
          console.error('Import error:', error);
          return { success: false, message: 'Failed to parse save file: invalid JSON', importedCount: 0 };
        }
      },
      
      getPlaytime: () => {
        const { playtime, gameStartTime, currentScreen } = get();
        if (currentScreen !== 'game') return playtime;
        // Add elapsed time since game started
        const elapsed = Math.floor((Date.now() - gameStartTime) / 1000);
        return playtime + elapsed;
      },
      
      unlockCG: (cgId) => set((state) => ({
        unlockedCGs: state.unlockedCGs.includes(cgId) 
          ? state.unlockedCGs 
          : [...state.unlockedCGs, cgId],
      })),
      
      unlockAchievement: (achievementId) => set((state) => ({
        achievements: state.achievements.includes(achievementId)
          ? state.achievements
          : [...state.achievements, achievementId],
      })),
      
      setFlag: (flag, value) => set((state) => ({
        flags: { ...state.flags, [flag]: value },
      })),
      
      addToInventory: (itemId) => set((state) => ({
        inventory: [...state.inventory, itemId],
      })),
      
      removeFromInventory: (itemId) => set((state) => ({
        inventory: state.inventory.filter(id => id !== itemId),
      })),
      
      updatePlayerStats: (stats) => set((state) => ({
        playerStats: { ...state.playerStats, ...stats },
      })),
      
      getCurrentScene: () => {
        const { story, currentSceneId } = get();
        if (!story || currentSceneId === 'end') return null;
        return story[currentSceneId] as Scene;
      },
      
      reset: () => set({
        currentSceneId: 'start',
        playerStats: { ...initialPlayerStats },
        inventory: [],
        flags: {},
        displayedText: '',
        isTextComplete: false,
        textHistory: [],
      }),
      
      clearHistory: () => set({ textHistory: [] }),
      
      toggleTextHistory: () => set((state) => ({
        isTextHistoryOpen: !state.isTextHistoryOpen
      })),
      
      // Expression Actions
      setCharacterExpression: (characterId, expression) => set((state) => ({
        characterExpressions: {
          ...state.characterExpressions,
          [characterId]: expression,
        },
      })),
      
      openExpressionSelector: (characterId) => set({
        isExpressionSelectorOpen: true,
        expressionSelectorCharacter: characterId,
      }),
      
      closeExpressionSelector: () => set({
        isExpressionSelectorOpen: false,
        expressionSelectorCharacter: null,
      }),
      
      cycleExpression: (direction) => {
        const { expressionSelectorCharacter, characterExpressions, story } = get();
        if (!expressionSelectorCharacter || !story?.config?.character_assets) return;
        
        const charAssets = story.config.character_assets[expressionSelectorCharacter];
        if (!charAssets) return;
        
        // Get available expressions for this character
        const availableExpressions = Object.keys(charAssets).filter(expr =>
          charAssets[expr] && charAssets[expr].length > 0
        );
        
        if (availableExpressions.length === 0) return;
        
        // Get current expression index
        const currentExpression = characterExpressions[expressionSelectorCharacter] || 'neutral';
        let currentIndex = availableExpressions.indexOf(currentExpression);
        if (currentIndex === -1) currentIndex = 0;
        
        // Calculate new index with wraparound
        let newIndex = currentIndex + direction;
        if (newIndex < 0) newIndex = availableExpressions.length - 1;
        if (newIndex >= availableExpressions.length) newIndex = 0;
        
        const newExpression = availableExpressions[newIndex];
        
        set((state) => ({
          characterExpressions: {
            ...state.characterExpressions,
            [expressionSelectorCharacter]: newExpression,
          },
        }));
      },
      
      // Voting Actions
      startVoting: (options, type, choiceIndex, requiresVoteData) => {
        // Initialize vote counts
        const voteCounts: Record<number, number> = {};
        options.forEach((_, index) => {
          voteCounts[index] = 0;
        });
        
        set({
          isVoting: true,
          votingOptions: options,
          votingType: type,
          voteCounts,
          hasVoted: false,
          myVote: null,
          votingChoiceIndex: choiceIndex,
          requiresVoteData: requiresVoteData || null,
          votingTimeout: requiresVoteData?.timeout || null,
        });
      },
      
      castVote: (optionIndex) => {
        const { hasVoted, myVote, voteCounts } = get();
        if (hasVoted) return; // Already voted
        
        // Update vote counts (add 1 for the local player)
        const newVoteCounts = { ...voteCounts };
        newVoteCounts[optionIndex] = (newVoteCounts[optionIndex] || 0) + 1;
        
        set({
          hasVoted: true,
          myVote: optionIndex,
          voteCounts: newVoteCounts,
        });
      },
      
      updateVoteCount: (optionIndex, count) => {
        set((state) => ({
          voteCounts: {
            ...state.voteCounts,
            [optionIndex]: count,
          },
        }));
      },
      
      endVoting: () => {
        set({
          isVoting: false,
          votingOptions: [],
          votingType: null,
          voteCounts: {},
          hasVoted: false,
          myVote: null,
          votingTimeout: null,
          votingChoiceIndex: null,
          requiresVoteData: null,
        });
      },
      
      // Quest Journal Actions
      toggleQuestJournal: () => set((state) => ({
        isQuestJournalOpen: !state.isQuestJournalOpen
      })),
      
      addQuest: (questData) => set((state) => {
        // Check if quest already exists
        const exists = state.quests.some(q => q.id === questData.id);
        if (exists) return state;
        
        const newQuest: Quest = {
          ...questData,
          status: 'active',
          isNew: true,
        };
        
        return {
          quests: [...state.quests, newQuest],
        };
      }),
      
      updateQuestProgress: (questId, objectiveId, progress) => set((state) => ({
        quests: state.quests.map(quest => {
          if (quest.id !== questId) return quest;
          
          const updatedObjectives = quest.objectives.map(obj => {
            if (obj.id !== objectiveId) return obj;
            
            const newProgress = Math.min(progress, obj.requiredProgress);
            const isNowCompleted = newProgress >= obj.requiredProgress;
            
            return {
              ...obj,
              currentProgress: newProgress,
              isCompleted: isNowCompleted,
            };
          });
          
          // Check if all required objectives are completed
          const requiredObjectives = updatedObjectives.filter(o => !o.isOptional);
          const allCompleted = requiredObjectives.every(o => o.isCompleted);
          
          // Auto-complete quest if all objectives done
          let newStatus = quest.status;
          if (allCompleted && quest.status === 'active') {
            newStatus = 'completed';
          }
          
          return {
            ...quest,
            objectives: updatedObjectives,
            status: newStatus,
          };
        }),
      })),
      
      completeQuest: (questId) => set((state) => ({
        quests: state.quests.map(quest => {
          if (quest.id !== questId) return quest;
          return {
            ...quest,
            status: 'completed' as QuestStatus,
          };
        }),
      })),
      
      failQuest: (questId) => set((state) => ({
        quests: state.quests.map(quest => {
          if (quest.id !== questId) return quest;
          return {
            ...quest,
            status: 'failed' as QuestStatus,
          };
        }),
      })),
      
      markQuestAsSeen: (questId) => set((state) => ({
        quests: state.quests.map(quest => {
          if (quest.id !== questId) return quest;
          return {
            ...quest,
            isNew: false,
          };
        }),
      })),
      
      getActiveQuests: () => {
        const state = useGameStore.getState();
        return state.quests.filter(q => q.status === 'active');
      },
      
      getCompletedQuests: () => {
        const state = useGameStore.getState();
        return state.quests.filter(q => q.status === 'completed');
      },
      
      getFailedQuests: () => {
        const state = useGameStore.getState();
        return state.quests.filter(q => q.status === 'failed');
      },
    }),
    {
      name: 'vn-game-storage',
      partialize: (state) => ({
        // Only persist these fields
        saveSlots: state.saveSlots,
        unlockedCGs: state.unlockedCGs,
        achievements: state.achievements,
        textSpeed: state.textSpeed,
        bgmVolume: state.bgmVolume,
        sfxVolume: state.sfxVolume,
        voiceVolume: state.voiceVolume,
        autoAdvanceDelay: state.autoAdvanceDelay,
      }),
    }
  )
);

