#!/usr/bin/env node
/**
 * Json2RPGDesu - React Ink Entry Point
 * 
 * Cyberpunk Neon Terminal UI
 * 80s Japanese PC Aesthetic
 */

import React from 'react';
import { render } from 'ink';
import App from './app.js';

// Check if stdin is in a mode where we can use raw mode
const stdin = process.stdin;
const isTTY = stdin.isTTY;

// Render the app with options to handle non-interactive terminals
const { waitUntilExit } = render(<App />, {
  // Don't fail if stdin isn't a TTY - just disable input
  exitOnCtrlC: true,
});

// Wait for app to exit
waitUntilExit().then(() => {
  process.exit(0);
}).catch((error) => {
  // Handle raw mode not supported gracefully
  if (error.message?.includes('Raw mode is not supported')) {
    console.error('\n✗ This terminal does not support interactive mode.');
    console.error('  Try running in an interactive terminal (not piped).');
    process.exit(1);
  }
  console.error('Error:', error);
  process.exit(1);
});

