/**
 * Python-Node Bridge
 * 
 * Handles IPC communication between Python game engine
 * and React Ink UI via JSON over stdin/stdout
 * 
 * Enhanced with event subscription for real-time updates.
 */

import * as readline from 'readline';
import { GameEventEmitter, getEventEmitter, GameEventType } from './events.js';

export interface BridgeCommand {
  type: string;
  [key: string]: any;
}

export interface BridgeResponse {
  type: string;
  value?: any;
  index?: number;
  cancelled?: boolean;
}

export interface BridgeEvent {
  type: 'event';
  eventType: GameEventType;
  data: any;
}

/**
 * Bridge class for bidirectional communication
 */
export class PythonBridge {
  private rl: readline.Interface;
  private commandHandlers: Map<string, (command: BridgeCommand) => void>;
  private responseCallbacks: Map<string, (response: BridgeResponse) => void>;
  private eventEmitter: GameEventEmitter;

  constructor() {
    this.commandHandlers = new Map();
    this.responseCallbacks = new Map();
    this.eventEmitter = getEventEmitter();

    // Set up readline for stdin
    this.rl = readline.createInterface({
      input: process.stdin,
      output: process.stdout,
      terminal: false,
    });

    // Listen for incoming commands
    this.rl.on('line', (line) => {
      this.handleIncoming(line);
    });
  }

  /**
   * Handle incoming line from Python
   */
  private handleIncoming(line: string): void {
    try {
      const message = JSON.parse(line);

      // Handle event messages for real-time updates
      if (message.type === 'event' && message.eventType) {
        this.eventEmitter.emit(message.eventType, message.data);
        return;
      }

      // Check for response handler first
      const callback = this.responseCallbacks.get(message.type);
      if (callback) {
        callback(message as BridgeResponse);
        return;
      }

      // Check for command handler
      const handler = this.commandHandlers.get(message.type);
      if (handler) {
        handler(message);
      }
    } catch (e) {
      // Invalid JSON, ignore
    }
  }

  /**
   * Send a command to Python
   */
  send(command: BridgeCommand): void {
    const json = JSON.stringify(command);
    process.stdout.write(json + '\n');
  }

  /**
   * Send a response to Python
   */
  respond(response: BridgeResponse): void {
    const json = JSON.stringify(response);
    process.stdout.write(json + '\n');
  }

  /**
   * Register a command handler
   */
  on(commandType: string, handler: (command: BridgeCommand) => void): void {
    this.commandHandlers.set(commandType, handler);
  }

  /**
   * Subscribe to a game event type (for React components)
   */
  subscribe<T = any>(
    eventType: GameEventType,
    callback: (data: T) => void
  ): () => void {
    return this.eventEmitter.subscribe(eventType, (event) => {
      callback(event.data);
    });
  }

  /**
   * Subscribe to all game events
   */
  subscribeAll(callback: (eventType: GameEventType, data: any) => void): () => void {
    return this.eventEmitter.subscribeAll((event) => {
      callback(event.type, event.data);
    });
  }

  /**
   * Get the event emitter for direct access
   */
  getEventEmitter(): GameEventEmitter {
    return this.eventEmitter;
  }

  /**
   * Wait for a specific response type
   */
  waitFor(responseType: string): Promise<BridgeResponse> {
    return new Promise((resolve) => {
      this.responseCallbacks.set(responseType, (response) => {
        this.responseCallbacks.delete(responseType);
        resolve(response);
      });
    });
  }

  /**
   * Close the bridge
   */
  close(): void {
    this.rl.close();
    this.eventEmitter.clear();
  }
}

// Singleton instance
let bridgeInstance: PythonBridge | null = null;

/**
 * Get or create the bridge instance
 */
export function getBridge(): PythonBridge {
  if (!bridgeInstance) {
    bridgeInstance = new PythonBridge();
  }
  return bridgeInstance;
}

export default PythonBridge;

