/**
 * Cyberpunk Neon Theme for Json2RPGDesu
 * 
 * 80s Japanese PC aesthetic inspired by PC-98, MSX, Sharp X68000
 * Neon colors, glowing effects, and katakana styling
 */

// ═══════════════════════════════════════════════════════════════
// COLOR PALETTE - Neon Cyberpunk
// ═══════════════════════════════════════════════════════════════

export const colors = {
  // Primary Neon
  neonPink: '#FF00FF',
  neonCyan: '#00FFFF',
  hotPink: '#FF1493',
  electricBlue: '#00BFFF',
  
  // Secondary
  matrixGreen: '#00FF00',
  neonOrange: '#FF4500',
  neonYellow: '#FFD700',
  neonPurple: '#9400D3',
  
  // Accent
  gold: '#FFD700',
  crimson: '#DC143C',
  lime: '#32CD32',
  
  // Base
  black: '#000000',
  darkGray: '#1a1a1a',
  dimGray: '#333333',
  white: '#FFFFFF',
  
  // Health colors
  healthFull: '#00FF00',
  healthHigh: '#7FFF00',
  healthMedium: '#FFD700',
  healthLow: '#FF4500',
  healthCritical: '#FF0000',
  
  // Status colors
  success: '#00FF00',
  warning: '#FFD700',
  error: '#FF0000',
  info: '#00FFFF',
};

// ═══════════════════════════════════════════════════════════════
// JAPANESE CHARACTERS - Katakana/Kanji for UI
// ═══════════════════════════════════════════════════════════════

export const japanese = {
  // Menu items
  newGame: 'ニューゲーム',
  loadGame: 'ロードゲーム',
  settings: 'セッティング',
  credits: 'クレジット',
  exit: '終了',
  
  // Combat
  combat: '戦闘',
  attack: 'アタック',
  defend: 'ディフェンド',
  heal: 'ヒール',
  special: 'スペシャル',
  victory: '勝利',
  defeat: '敗北',
  
  // Status
  hp: 'ヒットポイント',
  attack_stat: '攻撃',
  defense_stat: '防御',
  
  // General
  player: 'プレイヤー',
  enemy: '敵',
  loading: 'ローディング',
  continue: '続ける',
  
  // Decorative
  star: '★',
  flower: '✿',
  heart: '♥',
  diamond: '◆',
  
  // Game title
  title: 'ジェイソン2アールピージーデス',
};

// ═══════════════════════════════════════════════════════════════
// BOX DRAWING CHARACTERS - Neon Frames
// ═══════════════════════════════════════════════════════════════

export const box = {
  // Double line (main frames)
  topLeft: '╔',
  topRight: '╗',
  bottomLeft: '╚',
  bottomRight: '╝',
  horizontal: '═',
  vertical: '║',
  teeDown: '╦',
  teeUp: '╩',
  teeRight: '╠',
  teeLeft: '╣',
  cross: '╬',
  
  // Single line (inner elements)
  sTopLeft: '┌',
  sTopRight: '┐',
  sBottomLeft: '└',
  sBottomRight: '┘',
  sHorizontal: '─',
  sVertical: '│',
  
  // Heavy line
  hTopLeft: '┏',
  hTopRight: '┓',
  hBottomLeft: '┗',
  hBottomRight: '┛',
  hHorizontal: '━',
  hVertical: '┃',
  
  // Block characters for health bars
  fullBlock: '█',
  darkShade: '▓',
  mediumShade: '▒',
  lightShade: '░',
  
  // Arrows and indicators
  arrowRight: '▶',
  arrowLeft: '◀',
  arrowUp: '▲',
  arrowDown: '▼',
  bullet: '●',
  diamond: '◆',
};

// ═══════════════════════════════════════════════════════════════
// ASCII ART - Title and decorative elements
// ═══════════════════════════════════════════════════════════════

export const asciiArt = {
  title: `
     ██╗███████╗ ██████╗ ███╗   ██╗██████╗ ██████╗ ██████╗  ██████╗ 
     ██║██╔════╝██╔═══██╗████╗  ██║╚════██╗██╔══██╗██╔══██╗██╔════╝ 
     ██║███████╗██║   ██║██╔██╗ ██║ █████╔╝██████╔╝██████╔╝██║  ███╗
██   ██║╚════██║██║   ██║██║╚██╗██║██╔═══╝ ██╔══██╗██╔═══╝ ██║   ██║
╚█████╔╝███████║╚██████╔╝██║ ╚████║███████╗██║  ██║██║     ╚██████╔╝
 ╚════╝ ╚══════╝ ╚═════╝ ╚═╝  ╚═══╝╚══════╝╚═╝  ╚═╝╚═╝      ╚═════╝ 
`,
  
  titleSmall: `
░░█ █▀ █▀█ █▄ █ ▀█ █▀█ █▀█ █▀▀
█▄█ ▄█ █▄█ █ ▀█ █▄ █▀▄ █▀▀ █▄█
`,

  subtitle: `デス ★ DESU`,
  
  combat: `
╔═══════════════════════════════╗
║   ⚔  戦闘 COMBAT MODE ⚔     ║
╚═══════════════════════════════╝
`,

  victory: `
★═══════════════════════════★
║    勝利 VICTORY! 勝利      ║
★═══════════════════════════★
`,

  defeat: `
†═══════════════════════════†
║    敗北 DEFEAT... 敗北     ║
†═══════════════════════════†
`,

  credits: `
╔═══════════════════════════════════════╗
║     クレジット CREDITS クレジット       ║
╚═══════════════════════════════════════╝
`,
  
  divider: '═══════════════════════════════════════',
  dividerThin: '───────────────────────────────────────',
  dividerDots: '･ ･ ･ ･ ･ ･ ･ ･ ･ ･ ･ ･ ･ ･ ･ ･ ･ ･ ･',
  
  corners: {
    topLeft: '╔══',
    topRight: '══╗',
    bottomLeft: '╚══',
    bottomRight: '══╝',
  },
};

// ═══════════════════════════════════════════════════════════════
// EMOTICONS - Kawaii/Cyberpunk style
// ═══════════════════════════════════════════════════════════════

export const emoticons = {
  happy: '(◕‿◕)',
  excited: '(★^O^★)',
  attack: '(ง •̀ω•́)ง',
  defend: '(｀・ω・´)',
  hurt: '(>_<)',
  victory: '٩(◕‿◕｡)۶',
  defeat: '(╥﹏╥)',
  thinking: '(◕‿◕✿)',
  waiting: '(｡･ω･｡)',
  sparkle: '✧･ﾟ: *✧',
  neon: '【ネオン】',
  cyber: '【サイバー】',
};

// ═══════════════════════════════════════════════════════════════
// GLITCH CHARACTERS - For glitch effects
// ═══════════════════════════════════════════════════════════════

export const glitchChars = [
  '█', '▓', '▒', '░', '╳', '╱', '╲', 
  '▀', '▄', '▌', '▐', '■', '□', '▪', '▫',
  '◢', '◣', '◤', '◥', '◆', '◇', '○', '●',
  'ア', 'イ', 'ウ', 'エ', 'オ', 'カ', 'キ', 'ク',
  '0', '1', '@', '#', '$', '%', '&', '*',
];

// ═══════════════════════════════════════════════════════════════
// HELPER FUNCTIONS
// ═══════════════════════════════════════════════════════════════

/**
 * Get health bar color based on percentage
 */
export function getHealthColor(current: number, max: number): string {
  const ratio = current / max;
  if (ratio >= 0.75) return colors.healthFull;
  if (ratio >= 0.5) return colors.healthHigh;
  if (ratio >= 0.25) return colors.healthMedium;
  if (ratio > 0) return colors.healthLow;
  return colors.healthCritical;
}

/**
 * Create a health bar string
 */
export function createHealthBar(current: number, max: number, width: number = 20): string {
  const filled = Math.round((current / max) * width);
  const empty = width - filled;
  return box.fullBlock.repeat(filled) + box.lightShade.repeat(empty);
}

/**
 * Get a random glitch character
 */
export function getRandomGlitch(): string {
  return glitchChars[Math.floor(Math.random() * glitchChars.length)];
}

/**
 * Apply glitch effect to text
 */
export function glitchText(text: string, intensity: number = 0.1): string {
  return text
    .split('')
    .map(char => Math.random() < intensity ? getRandomGlitch() : char)
    .join('');
}

/**
 * Create neon box frame
 */
export function createNeonBox(content: string[], width: number): string[] {
  const lines: string[] = [];
  const innerWidth = width - 2;
  
  // Top border
  lines.push(box.topLeft + box.horizontal.repeat(innerWidth) + box.topRight);
  
  // Content lines
  for (const line of content) {
    const padding = innerWidth - line.length;
    const paddedLine = line + ' '.repeat(Math.max(0, padding));
    lines.push(box.vertical + paddedLine.slice(0, innerWidth) + box.vertical);
  }
  
  // Bottom border
  lines.push(box.bottomLeft + box.horizontal.repeat(innerWidth) + box.bottomRight);
  
  return lines;
}

/**
 * Cycle through neon colors for animation
 */
export function getNeonColorCycle(index: number): string {
  const neonColors = [
    colors.neonPink,
    colors.neonCyan,
    colors.hotPink,
    colors.electricBlue,
    colors.matrixGreen,
    colors.neonOrange,
  ];
  return neonColors[index % neonColors.length];
}

export default {
  colors,
  japanese,
  box,
  asciiArt,
  emoticons,
  glitchChars,
  getHealthColor,
  createHealthBar,
  getRandomGlitch,
  glitchText,
  createNeonBox,
  getNeonColorCycle,
};


