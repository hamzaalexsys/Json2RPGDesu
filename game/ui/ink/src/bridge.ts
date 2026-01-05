/**
 * Python-Node Bridge
 * 
 * Handles IPC communication between Python game engine
 * and React Ink UI via JSON over stdin/stdout
 */

import * as readline from 'readline';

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

/**
 * Bridge class for bidirectional communication
 */
export class PythonBridge {
  private rl: readline.Interface;
  private commandHandlers: Map<string, (command: BridgeCommand) => void>;
  private responseCallbacks: Map<string, (response: BridgeResponse) => void>;
  
  constructor() {
    this.commandHandlers = new Map();
    this.responseCallbacks = new Map();
    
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
      const command: BridgeCommand = JSON.parse(line);
      
      // Check for response handler first
      const callback = this.responseCallbacks.get(command.type);
      if (callback) {
        callback(command as BridgeResponse);
        return;
      }
      
      // Check for command handler
      const handler = this.commandHandlers.get(command.type);
      if (handler) {
        handler(command);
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


