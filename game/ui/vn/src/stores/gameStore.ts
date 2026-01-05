import { create } from 'zustand';
import { persist } from 'zustand/middleware';

// Types for story data
interface Choice {
  text: string;
  next_scene?: string;
  combat?: any;
  success?: string;
  failure?: string;
  effect?: any;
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

interface SaveSlot {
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
  
  // Settings
  textSpeed: number;
  bgmVolume: number;
  sfxVolume: number;
  voiceVolume: number;
  autoAdvanceDelay: number;
  
  // Save data
  saveSlots: SaveSlot[];
  
  // History for backlog
  textHistory: Array<{ speaker: string | null; text: string; }>;
  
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
  unlockCG: (cgId: string) => void;
  unlockAchievement: (achievementId: string) => void;
  setFlag: (flag: string, value: boolean) => void;
  addToInventory: (itemId: string) => void;
  removeFromInventory: (itemId: string) => void;
  updatePlayerStats: (stats: Partial<PlayerStats>) => void;
  getCurrentScene: () => Scene | null;
  reset: () => void;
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
      
      textSpeed: 30,
      bgmVolume: 0.7,
      sfxVolume: 0.8,
      voiceVolume: 1.0,
      autoAdvanceDelay: 2.0,
      
      saveSlots: [],
      textHistory: [],
      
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
                text: currentScene.description.text 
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
        const { currentSceneId, playerStats, inventory, flags, achievements } = get();
        const scene = get().getCurrentScene();
        
        const saveData: SaveSlot = {
          id: slotId,
          timestamp: new Date().toISOString(),
          sceneId: currentSceneId,
          sceneName: scene?.title || currentSceneId,
          playtime: 0, // TODO: Track playtime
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
            currentScreen: 'game',
          });
        } catch (error) {
          console.error('Failed to load save:', error);
        }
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

