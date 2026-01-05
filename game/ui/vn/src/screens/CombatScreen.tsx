import React, { useState, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useGameStore } from '../stores/gameStore';
import { useAudioManager } from '../hooks/useAudioManager';

interface Enemy {
  name: string;
  health: number;
  maxHealth: number;
  attack: number;
  defense: number;
}

type CombatAction = 'attack' | 'defend' | 'skill' | 'item' | 'flee';

/**
 * CombatScreen Component
 * 
 * Visual Novel style turn-based combat:
 * - Enemy display with health bar
 * - Player stats
 * - Action menu
 * - Combat log
 * - Victory/Defeat handling
 */
export const CombatScreen: React.FC = () => {
  const { playerStats, updatePlayerStats, setScreen, goToScene } = useGameStore();
  const { playSFX, playBGM, stopBGM } = useAudioManager();
  
  // Combat state
  const [enemy, setEnemy] = useState<Enemy>({
    name: 'Enemy',
    health: 100,
    maxHealth: 100,
    attack: 15,
    defense: 5,
  });
  
  const [combatLog, setCombatLog] = useState<string[]>([]);
  const [isPlayerTurn, setIsPlayerTurn] = useState(true);
  const [isDefending, setIsDefending] = useState(false);
  const [combatResult, setCombatResult] = useState<'victory' | 'defeat' | null>(null);
  const [showActionMenu, setShowActionMenu] = useState(true);
  
  // Play battle music on mount
  useEffect(() => {
    playBGM('/assets/audio/battle.mp3');
    addLog(`A wild ${enemy.name} appears!`);
    
    return () => {
      stopBGM();
    };
  }, []);
  
  const addLog = (message: string) => {
    setCombatLog(prev => [...prev.slice(-4), message]);
  };
  
  // Calculate damage
  const calculateDamage = (attackStat: number, defenseStat: number, defending: boolean = false) => {
    const baseDamage = Math.max(1, attackStat - defenseStat);
    const variance = Math.floor(Math.random() * 5) - 2; // -2 to +2
    const damage = Math.max(1, baseDamage + variance);
    return defending ? Math.floor(damage / 2) : damage;
  };
  
  // Player attack
  const handleAttack = useCallback(() => {
    setShowActionMenu(false);
    setIsDefending(false);
    
    const damage = calculateDamage(playerStats.attack, enemy.defense);
    const isCritical = Math.random() < 0.1;
    const finalDamage = isCritical ? damage * 2 : damage;
    
    playSFX('/assets/audio/attack.mp3');
    
    setTimeout(() => {
      if (isCritical) {
        addLog(`Critical hit! You deal ${finalDamage} damage!`);
        playSFX('/assets/audio/critical.mp3');
      } else {
        addLog(`You attack for ${finalDamage} damage!`);
      }
      
      setEnemy(prev => {
        const newHealth = Math.max(0, prev.health - finalDamage);
        if (newHealth <= 0) {
          handleVictory();
        }
        return { ...prev, health: newHealth };
      });
      
      // Enemy turn after delay
      if (enemy.health - finalDamage > 0) {
        setTimeout(() => enemyTurn(), 1000);
      }
    }, 500);
  }, [playerStats.attack, enemy.defense, enemy.health, playSFX]);
  
  // Player defend
  const handleDefend = useCallback(() => {
    setShowActionMenu(false);
    setIsDefending(true);
    addLog('You take a defensive stance!');
    
    setTimeout(() => enemyTurn(), 500);
  }, []);
  
  // Enemy turn
  const enemyTurn = useCallback(() => {
    setIsPlayerTurn(false);
    
    const damage = calculateDamage(enemy.attack, playerStats.defense, isDefending);
    
    setTimeout(() => {
      playSFX('/assets/audio/hit.mp3');
      addLog(`${enemy.name} attacks for ${damage} damage!`);
      
      updatePlayerStats({
        health: Math.max(0, playerStats.health - damage),
      });
      
      if (playerStats.health - damage <= 0) {
        handleDefeat();
      } else {
        setIsPlayerTurn(true);
        setShowActionMenu(true);
        setIsDefending(false);
      }
    }, 800);
  }, [enemy, playerStats, isDefending, playSFX, updatePlayerStats]);
  
  // Victory
  const handleVictory = () => {
    setCombatResult('victory');
    playSFX('/assets/audio/victory.mp3');
    addLog(`Victory! You defeated ${enemy.name}!`);
    
    // Award XP and gold
    updatePlayerStats({
      experience: playerStats.experience + 25,
      gold: playerStats.gold + 10,
    });
  };
  
  // Defeat
  const handleDefeat = () => {
    setCombatResult('defeat');
    playSFX('/assets/audio/defeat.mp3');
    addLog('You have been defeated...');
  };
  
  // Handle flee
  const handleFlee = useCallback(() => {
    const success = Math.random() > 0.5;
    
    if (success) {
      addLog('You successfully fled!');
      setTimeout(() => setScreen('game'), 1000);
    } else {
      addLog('Failed to escape!');
      setShowActionMenu(false);
      setTimeout(() => enemyTurn(), 500);
    }
  }, [setScreen, enemyTurn]);
  
  // Continue after combat
  const handleContinue = () => {
    if (combatResult === 'victory') {
      // Navigate to success scene
      setScreen('game');
    } else {
      // Navigate to failure scene or game over
      setScreen('title');
    }
  };
  
  // Health bar component
  const HealthBar: React.FC<{ current: number; max: number; color: string }> = ({ current, max, color }) => (
    <div className="w-full h-4 bg-vn-dark/50 rounded-full overflow-hidden border border-vn-muted/30">
      <motion.div
        className={`h-full ${color}`}
        initial={{ width: '100%' }}
        animate={{ width: `${(current / max) * 100}%` }}
        transition={{ duration: 0.3 }}
      />
    </div>
  );
  
  return (
    <div className="relative w-full h-full bg-vn-darker overflow-hidden">
      {/* Battle background */}
      <div className="absolute inset-0 bg-gradient-to-b from-red-900/20 to-vn-darker" />
      
      {/* Enemy section */}
      <div className="absolute top-8 left-1/2 -translate-x-1/2 w-96 text-center">
        {/* Enemy sprite placeholder */}
        <motion.div
          animate={combatResult === null ? { y: [0, -5, 0] } : {}}
          transition={{ duration: 2, repeat: Infinity }}
          className="w-48 h-48 mx-auto mb-4 bg-vn-dark/50 rounded-lg border border-red-500/30 flex items-center justify-center"
        >
          <span className="text-6xl">👹</span>
        </motion.div>
        
        <h2 className="text-2xl font-display text-red-400 mb-2">{enemy.name}</h2>
        <HealthBar current={enemy.health} max={enemy.maxHealth} color="bg-red-500" />
        <p className="text-sm text-vn-muted mt-1">{enemy.health} / {enemy.maxHealth}</p>
      </div>
      
      {/* Combat log */}
      <div className="absolute top-8 right-8 w-64 p-4 bg-vn-dark/80 rounded-lg border border-vn-muted/30">
        <h3 className="text-vn-secondary text-sm mb-2">Combat Log</h3>
        <div className="space-y-1">
          <AnimatePresence mode="popLayout">
            {combatLog.map((log, i) => (
              <motion.p
                key={`${log}-${i}`}
                initial={{ opacity: 0, x: 20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0 }}
                className="text-sm text-vn-muted"
              >
                {log}
              </motion.p>
            ))}
          </AnimatePresence>
        </div>
      </div>
      
      {/* Player section */}
      <div className="absolute bottom-8 left-8 w-64 p-4 bg-vn-dark/80 rounded-lg border border-vn-primary/30">
        <h3 className="text-vn-primary font-display mb-3">Player</h3>
        <div className="space-y-2">
          <div>
            <p className="text-sm text-vn-muted mb-1">HP</p>
            <HealthBar current={playerStats.health} max={playerStats.maxHealth} color="bg-green-500" />
            <p className="text-xs text-vn-muted mt-1">{playerStats.health} / {playerStats.maxHealth}</p>
          </div>
          <div className="flex gap-4 text-sm">
            <span className="text-vn-muted">ATK: <span className="text-white">{playerStats.attack}</span></span>
            <span className="text-vn-muted">DEF: <span className="text-white">{playerStats.defense}</span></span>
          </div>
          {isDefending && (
            <p className="text-sm text-vn-secondary">🛡️ Defending</p>
          )}
        </div>
      </div>
      
      {/* Action menu */}
      <AnimatePresence>
        {showActionMenu && isPlayerTurn && !combatResult && (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 20 }}
            className="absolute bottom-8 right-8 w-48"
          >
            <div className="bg-vn-dark/90 rounded-lg border border-vn-secondary/30 overflow-hidden">
              {[
                { label: '⚔️ Attack', action: handleAttack },
                { label: '🛡️ Defend', action: handleDefend },
                { label: '🏃 Flee', action: handleFlee },
              ].map((item, i) => (
                <motion.button
                  key={item.label}
                  whileHover={{ backgroundColor: 'rgba(0, 212, 255, 0.1)' }}
                  onClick={item.action}
                  className="w-full px-4 py-3 text-left text-white hover:text-vn-secondary transition-colors border-b border-vn-muted/20 last:border-0"
                >
                  {item.label}
                </motion.button>
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
      
      {/* Turn indicator */}
      {!combatResult && (
        <div className="absolute bottom-4 left-1/2 -translate-x-1/2">
          <p className="text-vn-accent font-display">
            {isPlayerTurn ? "Your Turn" : "Enemy Turn"}
          </p>
        </div>
      )}
      
      {/* Combat result overlay */}
      <AnimatePresence>
        {combatResult && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="absolute inset-0 bg-black/70 flex items-center justify-center"
          >
            <motion.div
              initial={{ scale: 0.8, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              className="text-center"
            >
              <h2 className={`text-6xl font-display mb-8 ${
                combatResult === 'victory' ? 'text-vn-accent' : 'text-red-500'
              }`}>
                {combatResult === 'victory' ? 'Victory!' : 'Defeat...'}
              </h2>
              
              {combatResult === 'victory' && (
                <div className="mb-8 text-vn-muted">
                  <p>+25 EXP</p>
                  <p>+10 Gold</p>
                </div>
              )}
              
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={handleContinue}
                className="px-8 py-3 bg-vn-primary/20 border border-vn-primary rounded-lg text-vn-primary hover:bg-vn-primary/30 transition-colors"
              >
                Continue
              </motion.button>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};

export default CombatScreen;

