/**
 * Game Event Emitter for React UI
 * 
 * Provides real-time event subscription for game state changes
 * including combat updates, scene changes, and quest progress.
 */

export type GameEventType =
    | 'combat_update'
    | 'combat_started'
    | 'combat_ended'
    | 'scene_change'
    | 'player_update'
    | 'player_damaged'
    | 'player_healed'
    | 'choice_available'
    | 'quest_update'
    | 'objective_completed'
    | 'message'
    | 'game_saved'
    | 'game_loaded'
    | 'error';

export interface GameEvent<T = any> {
    type: GameEventType;
    data: T;
    timestamp: number;
}

export interface CombatUpdateData {
    enemyName: string;
    enemyHealth: number;
    enemyMaxHealth: number;
    playerHealth: number;
    playerMaxHealth: number;
    currentTurn: number;
    roundNumber: number;
    lastAction: string;
}

export interface SceneChangeData {
    sceneId: string;
    title: string;
    description: string;
    availableChoices: string[];
}

export interface QuestUpdateData {
    type: 'objective_started' | 'objective_completed' | 'step_completed';
    objectiveId?: string;
    objectiveDescription?: string;
    stepTitle?: string;
    progress: number;
}

export interface PlayerUpdateData {
    name: string;
    health: number;
    maxHealth: number;
    attack: number;
    defense: number;
    statusEffects: string[];
}

type EventCallback<T = any> = (event: GameEvent<T>) => void;
type UnsubscribeFn = () => void;

/**
 * Event emitter for game state changes
 */
export class GameEventEmitter {
    private listeners: Map<GameEventType, Set<EventCallback>>;
    private globalListeners: Set<EventCallback>;
    private eventHistory: GameEvent[];
    private maxHistorySize: number;

    constructor(maxHistorySize: number = 100) {
        this.listeners = new Map();
        this.globalListeners = new Set();
        this.eventHistory = [];
        this.maxHistorySize = maxHistorySize;
    }

    /**
     * Subscribe to a specific event type
     */
    subscribe<T = any>(
        eventType: GameEventType,
        callback: EventCallback<T>
    ): UnsubscribeFn {
        if (!this.listeners.has(eventType)) {
            this.listeners.set(eventType, new Set());
        }

        this.listeners.get(eventType)!.add(callback as EventCallback);

        return () => {
            this.listeners.get(eventType)?.delete(callback as EventCallback);
        };
    }

    /**
     * Subscribe to all events
     */
    subscribeAll(callback: EventCallback): UnsubscribeFn {
        this.globalListeners.add(callback);

        return () => {
            this.globalListeners.delete(callback);
        };
    }

    /**
     * Emit an event to all subscribers
     */
    emit<T = any>(eventType: GameEventType, data: T): void {
        const event: GameEvent<T> = {
            type: eventType,
            data,
            timestamp: Date.now()
        };

        // Add to history
        this.eventHistory.push(event);
        if (this.eventHistory.length > this.maxHistorySize) {
            this.eventHistory.shift();
        }

        // Notify type-specific listeners
        const typeListeners = this.listeners.get(eventType);
        if (typeListeners) {
            typeListeners.forEach(callback => {
                try {
                    callback(event);
                } catch (e) {
                    console.error(`Event callback error for ${eventType}:`, e);
                }
            });
        }

        // Notify global listeners
        this.globalListeners.forEach(callback => {
            try {
                callback(event);
            } catch (e) {
                console.error('Global event callback error:', e);
            }
        });
    }

    /**
     * Get recent event history
     */
    getHistory(eventType?: GameEventType, limit?: number): GameEvent[] {
        let history = this.eventHistory;

        if (eventType) {
            history = history.filter(e => e.type === eventType);
        }

        if (limit) {
            history = history.slice(-limit);
        }

        return history;
    }

    /**
     * Clear all listeners
     */
    clear(): void {
        this.listeners.clear();
        this.globalListeners.clear();
    }

    /**
     * Clear event history
     */
    clearHistory(): void {
        this.eventHistory = [];
    }
}

// Singleton instance
let eventEmitterInstance: GameEventEmitter | null = null;

export function getEventEmitter(): GameEventEmitter {
    if (!eventEmitterInstance) {
        eventEmitterInstance = new GameEventEmitter();
    }
    return eventEmitterInstance;
}

export default GameEventEmitter;
