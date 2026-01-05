"""
Combat system for turn-based battles.

This module provides the combat mechanics including:
- Turn order management
- Damage calculation
- Victory/defeat conditions
- Combat actions
"""

from enum import Enum, auto
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Callable, TYPE_CHECKING
import random

from game.core.events import EventSystem, EventType
from game.core.config import ConfigManager

if TYPE_CHECKING:
    from game.entities.player import Player
    from game.entities.enemy import Enemy


class CombatAction(Enum):
    """Available combat actions."""
    ATTACK = auto()
    DEFEND = auto()
    HEAL = auto()
    SPECIAL = auto()
    FLEE = auto()
    USE_SKILL = auto()
    USE_ITEM = auto()


# Import EnemyBehavior from enemy module for consistency
from game.entities.enemy import EnemyBehavior


@dataclass
class CombatResult:
    """Result of a combat action."""
    action: CombatAction
    actor_name: str
    target_name: str = ""
    damage: int = 0
    healed: int = 0
    success: bool = True
    critical: bool = False
    message: str = ""


@dataclass 
class CombatState:
    """Current state of a combat encounter."""
    players: List[Any] = field(default_factory=list)
    enemies: List[Any] = field(default_factory=list)
    current_turn: int = 0
    round_number: int = 1
    combat_log: List[str] = field(default_factory=list)
    is_active: bool = False
    player_turn_index: int = 0
    
    def get_current_player(self) -> Optional[Any]:
        """Get the player whose turn it is."""
        alive_players = [p for p in self.players if p.is_alive]
        if not alive_players:
            return None
        return alive_players[self.player_turn_index % len(alive_players)]
    
    def advance_turn(self) -> None:
        """Advance to the next turn."""
        self.current_turn += 1
        alive_players = [p for p in self.players if p.is_alive]
        if alive_players:
            self.player_turn_index = (self.player_turn_index + 1) % len(alive_players)
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Serialize combat state for saving.
        
        Returns:
            Dictionary that can be JSON-serialized
        """
        return {
            'players': [self._serialize_combatant(p) for p in self.players],
            'enemies': [self._serialize_combatant(e) for e in self.enemies],
            'current_turn': self.current_turn,
            'round_number': self.round_number,
            'combat_log': list(self.combat_log),
            'is_active': self.is_active,
            'player_turn_index': self.player_turn_index
        }
    
    def _serialize_combatant(self, combatant: Any) -> Dict[str, Any]:
        """Serialize a player or enemy for saving."""
        data = {
            'name': combatant.name,
            'health': combatant.health,
            'max_health': combatant.max_health,
            'attack': combatant.attack,
            'defense': combatant.defense,
            'is_alive': combatant.is_alive
        }
        
        # Add player-specific fields if present
        if hasattr(combatant, 'status_effects'):
            data['status_effects'] = list(combatant.status_effects)
        if hasattr(combatant, 'temp_modifiers'):
            data['temp_modifiers'] = dict(combatant._temp_modifiers) if hasattr(combatant, '_temp_modifiers') else {}
        
        # Add enemy-specific fields if present
        if hasattr(combatant, 'behavior'):
            data['behavior'] = combatant.behavior
        if hasattr(combatant, 'color'):
            data['color'] = combatant.color
            
        return data
    
    @classmethod
    def from_dict(
        cls, 
        data: Dict[str, Any], 
        player_factory: Callable[[Dict], Any],
        enemy_factory: Callable[[Dict], Any]
    ) -> 'CombatState':
        """
        Deserialize combat state from save data.
        
        Args:
            data: Serialized combat state
            player_factory: Function to create Player from dict
            enemy_factory: Function to create Enemy from dict
            
        Returns:
            Restored CombatState
        """
        state = cls(
            current_turn=data.get('current_turn', 0),
            round_number=data.get('round_number', 1),
            combat_log=list(data.get('combat_log', [])),
            is_active=data.get('is_active', False),
            player_turn_index=data.get('player_turn_index', 0)
        )
        
        # Restore players and enemies using factories
        state.players = [player_factory(p) for p in data.get('players', [])]
        state.enemies = [enemy_factory(e) for e in data.get('enemies', [])]
        
        return state


class CombatSystem:
    """
    Manages turn-based combat encounters.
    
    Handles:
    - Combat initialization and cleanup
    - Turn order management
    - Action processing
    - Victory/defeat conditions
    - Combat events
    
    Example:
        combat = CombatSystem(event_system, config_manager)
        combat.start_combat(players, enemy)
        
        while combat.is_active():
            player = combat.get_current_player()
            result = combat.execute_action(player, CombatAction.ATTACK, enemy)
            if result.success:
                print(f"Hit for {result.damage}!")
    """
    
    def __init__(self, event_system: Optional[EventSystem] = None,
                 config_manager: Optional[ConfigManager] = None):
        """
        Initialize the combat system.
        
        Args:
            event_system: Optional event system for emitting combat events
            config_manager: Optional config manager for combat settings
        """
        self._events = event_system
        self._config = config_manager or ConfigManager()
        self._state: Optional[CombatState] = None
        self._temp_defense_buffs: Dict[str, int] = {}
    
    @property
    def state(self) -> Optional[CombatState]:
        """Get the current combat state."""
        return self._state
    
    @property
    def combat_log(self) -> List[str]:
        """Get the combat log."""
        return self._state.combat_log if self._state else []
    
    def is_active(self) -> bool:
        """Check if combat is currently active."""
        return self._state is not None and self._state.is_active
    
    def start_combat(self, players: List[Any], enemies: List[Any]) -> bool:
        """
        Start a new combat encounter.
        
        Args:
            players: List of player characters
            enemies: List of enemy characters (can be a single enemy)
            
        Returns:
            True if combat started successfully
        """
        if not players or not enemies:
            return False
        
        # Ensure enemies is a list
        if not isinstance(enemies, list):
            enemies = [enemies]
        
        self._state = CombatState(
            players=list(players),
            enemies=list(enemies),
            is_active=True
        )
        self._temp_defense_buffs.clear()
        
        if self._events:
            self._events.emit(EventType.COMBAT_STARTED, {
                'players': [p.name for p in players],
                'enemies': [e.name for e in enemies]
            })
        
        self._log_message(f"Combat started!")
        return True
    
    def end_combat(self, victory: bool = False) -> Dict[str, Any]:
        """
        End the current combat encounter.
        
        Args:
            victory: Whether players won the combat
            
        Returns:
            Dictionary with combat results
        """
        if not self._state:
            return {'victory': False}
        
        result = {
            'victory': victory,
            'rounds': self._state.round_number,
            'combat_log': self._state.combat_log.copy()
        }
        
        # Clear temp buffs
        for player in self._state.players:
            if player.name in self._temp_defense_buffs:
                player.remove_temp_modifier('defense', self._temp_defense_buffs[player.name])
        self._temp_defense_buffs.clear()
        
        self._state.is_active = False
        
        if self._events:
            self._events.emit(EventType.COMBAT_ENDED, {
                'victory': victory,
                'rounds': result['rounds']
            })
        
        return result
    
    def get_current_player(self) -> Optional[Any]:
        """Get the player whose turn it is."""
        if not self._state:
            return None
        return self._state.get_current_player()
    
    def get_primary_enemy(self) -> Optional[Any]:
        """Get the primary (first alive) enemy."""
        if not self._state:
            return None
        alive_enemies = [e for e in self._state.enemies if e.is_alive]
        return alive_enemies[0] if alive_enemies else None
    
    def execute_action(self, actor: Any, action: CombatAction,
                       target: Optional[Any] = None) -> CombatResult:
        """
        Execute a combat action.
        
        Args:
            actor: The character performing the action
            action: The action to perform
            target: Optional target for the action
            
        Returns:
            CombatResult with action outcome
        """
        if not self._state or not self._state.is_active:
            return CombatResult(action=action, actor_name=actor.name, success=False,
                              message="No active combat")
        
        # Clear previous defend buff for this actor
        if actor.name in self._temp_defense_buffs:
            actor.remove_temp_modifier('defense', self._temp_defense_buffs[actor.name])
            del self._temp_defense_buffs[actor.name]
        
        if action == CombatAction.ATTACK:
            return self._execute_attack(actor, target)
        elif action == CombatAction.DEFEND:
            return self._execute_defend(actor)
        elif action == CombatAction.HEAL:
            return self._execute_heal(actor)
        elif action == CombatAction.SPECIAL:
            return self._execute_special(actor, target)
        elif action == CombatAction.FLEE:
            return self._execute_flee(actor)
        
        return CombatResult(action=action, actor_name=actor.name, success=False,
                          message="Unknown action")
    
    def _execute_attack(self, attacker: Any, target: Any) -> CombatResult:
        """Execute an attack action."""
        if not target:
            target = self.get_primary_enemy()
        if not target:
            return CombatResult(
                action=CombatAction.ATTACK,
                actor_name=attacker.name,
                success=False,
                message="No target available"
            )
        
        config = self._config.combat
        roll = attacker.roll_dice(20)
        
        # Check for hit
        if roll < config.base_hit_chance:
            self._log_message(f"{attacker.name} missed!")
            return CombatResult(
                action=CombatAction.ATTACK,
                actor_name=attacker.name,
                target_name=target.name,
                damage=0,
                success=False,
                message=f"{attacker.name} missed!"
            )
        
        # Calculate damage
        is_critical = roll >= config.critical_threshold
        base_damage = attacker.attack + attacker.roll_dice(self._config.player.damage_dice_sides)
        if is_critical:
            base_damage = int(base_damage * 1.5)
        
        actual_damage = target.take_damage(base_damage)
        
        msg = f"{attacker.name} hits {target.name} for {actual_damage} damage!"
        if is_critical:
            msg += " CRITICAL HIT!"
        
        self._log_message(msg)
        
        if self._events:
            self._events.emit(EventType.ATTACK_PERFORMED, {
                'attacker': attacker.name,
                'target': target.name,
                'damage': actual_damage,
                'critical': is_critical
            })
        
        # Check if target died
        if not target.is_alive:
            self._log_message(f"{target.name} has been defeated!")
            if self._events:
                self._events.emit(EventType.PLAYER_DIED if hasattr(target, 'inventory') else EventType.COMBAT_ENDED, {
                    'name': target.name
                })
        
        return CombatResult(
            action=CombatAction.ATTACK,
            actor_name=attacker.name,
            target_name=target.name,
            damage=actual_damage,
            success=True,
            critical=is_critical,
            message=msg
        )
    
    def _execute_defend(self, defender: Any) -> CombatResult:
        """Execute a defend action."""
        config = self._config.combat
        defense_bonus = config.defend_bonus
        
        defender.add_temp_modifier('defense', defense_bonus)
        self._temp_defense_buffs[defender.name] = defense_bonus
        
        msg = f"{defender.name} is defending (+{defense_bonus} defense this turn)!"
        self._log_message(msg)
        
        return CombatResult(
            action=CombatAction.DEFEND,
            actor_name=defender.name,
            success=True,
            message=msg
        )
    
    def _execute_heal(self, healer: Any) -> CombatResult:
        """Execute a heal action."""
        heal_amount = self._config.player.base_heal_amount
        actual_healed = healer.heal(heal_amount)
        
        msg = f"{healer.name} heals for {actual_healed} HP!"
        self._log_message(msg)
        
        if self._events:
            self._events.emit(EventType.PLAYER_HEALED, {
                'player': healer.name,
                'amount': actual_healed
            })
        
        return CombatResult(
            action=CombatAction.HEAL,
            actor_name=healer.name,
            healed=actual_healed,
            success=True,
            message=msg
        )
    
    def _execute_special(self, attacker: Any, target: Any) -> CombatResult:
        """Execute a special attack action."""
        if not target:
            target = self.get_primary_enemy()
        if not target:
            return CombatResult(
                action=CombatAction.SPECIAL,
                actor_name=attacker.name,
                success=False,
                message="No target available"
            )
        
        config = self._config.combat
        base_damage = attacker.attack + config.special_attack_bonus
        actual_damage = target.take_damage(base_damage)
        
        msg = f"{attacker.name} uses SPECIAL ATTACK on {target.name} for {actual_damage} damage!"
        self._log_message(msg)
        
        # Check if target died
        if not target.is_alive:
            self._log_message(f"{target.name} has been defeated!")
        
        return CombatResult(
            action=CombatAction.SPECIAL,
            actor_name=attacker.name,
            target_name=target.name,
            damage=actual_damage,
            success=True,
            message=msg
        )
    
    def _execute_flee(self, actor: Any) -> CombatResult:
        """Execute a flee action."""
        # 50% chance to escape
        if random.random() < 0.5:
            msg = f"{actor.name} escaped from battle!"
            self._log_message(msg)
            self.end_combat(victory=False)
            return CombatResult(
                action=CombatAction.FLEE,
                actor_name=actor.name,
                success=True,
                message=msg
            )
        else:
            msg = f"{actor.name} failed to escape!"
            self._log_message(msg)
            return CombatResult(
                action=CombatAction.FLEE,
                actor_name=actor.name,
                success=False,
                message=msg
            )
    
    def execute_enemy_turn(self, enemy: Any, target: Optional[Any] = None) -> CombatResult:
        """
        Execute an enemy's turn using behavior-based AI.
        
        Args:
            enemy: The enemy taking the turn
            target: Optional target (defaults to AI-selected target)
            
        Returns:
            CombatResult with action outcome
        """
        if not self._state:
            return CombatResult(
                action=CombatAction.ATTACK,
                actor_name=enemy.name,
                success=False,
                message="No active combat"
            )
        
        alive_players = [p for p in self._state.players if p.is_alive]
        if not alive_players:
            return CombatResult(
                action=CombatAction.ATTACK,
                actor_name=enemy.name,
                success=False,
                message="No targets available"
            )
        
        # Get enemy behavior
        behavior = getattr(enemy, 'behavior', EnemyBehavior.RANDOM.value)
        if isinstance(behavior, str):
            try:
                behavior = EnemyBehavior(behavior)
            except ValueError:
                behavior = EnemyBehavior.RANDOM
        
        # Calculate HP percentage
        hp_percent = enemy.health / max(enemy.max_health, 1)
        
        # Determine action and target based on behavior
        action, selected_target = self._ai_decide_action(
            enemy, behavior, hp_percent, alive_players
        )
        
        # Use provided target if specified, otherwise use AI selection
        final_target = target or selected_target
        
        # Execute the chosen action
        if action == 'attack':
            return self._enemy_attack(enemy, final_target)
        elif action == 'defend':
            return self._execute_defend(enemy)
        elif action == 'heal':
            return self._execute_heal(enemy)
        elif action == 'special':
            return self._enemy_special_attack(enemy, final_target)
        elif action == 'flee':
            return self._execute_flee(enemy)
        else:
            return self._enemy_attack(enemy, final_target)
    
    def _ai_decide_action(
        self,
        enemy: Any,
        behavior: EnemyBehavior,
        hp_percent: float,
        alive_players: List[Any]
    ) -> tuple[str, Any]:
        """
        AI decision making based on enemy behavior.
        
        Args:
            enemy: The enemy
            behavior: Enemy behavior pattern
            hp_percent: Enemy HP percentage (0-1)
            alive_players: List of alive players
            
        Returns:
            Tuple of (action_name, selected_target)
        """
        # Default to random target
        target = random.choice(alive_players)
        
        if behavior == EnemyBehavior.AGGRESSIVE:
            # Always attack, target highest attack player
            target = max(alive_players, key=lambda p: getattr(p, 'attack', 0))
            return 'attack', target
        
        elif behavior == EnemyBehavior.DEFENSIVE:
            # Defend when HP < 40%, heal when HP < 30%
            if hp_percent < 0.30:
                return 'heal', enemy
            if hp_percent < 0.40:
                return 'defend', enemy
            # Otherwise attack weakest
            target = min(alive_players, key=lambda p: p.health)
            return 'attack', target
        
        elif behavior == EnemyBehavior.TACTICAL:
            # Target lowest HP player, use abilities strategically
            target = min(alive_players, key=lambda p: p.health)
            
            # Use special if available and HP > 50%
            if hp_percent > 0.50 and random.random() < 0.3:
                return 'special', target
            
            # Defend if taking heavy damage recently
            if hp_percent < 0.50 and random.random() < 0.2:
                return 'defend', enemy
            
            return 'attack', target
        
        elif behavior == EnemyBehavior.BERSERKER:
            # More aggressive at low HP
            if hp_percent < 0.30:
                # Enraged - always attack with bonus
                target = random.choice(alive_players)
                return 'special', target
            return 'attack', target
        
        elif behavior == EnemyBehavior.COWARD:
            # Try to flee when HP low
            if hp_percent < 0.25:
                if random.random() < 0.5:
                    return 'flee', None
            if hp_percent < 0.50:
                return 'defend', enemy
            return 'attack', target
        
        elif behavior == EnemyBehavior.BOSS:
            # Phase-based behavior
            phase = self._get_boss_phase(hp_percent)
            
            if phase == 3:  # < 25% HP - desperate attacks
                target = random.choice(alive_players)
                return 'special', target
            elif phase == 2:  # < 50% HP - tactical
                if random.random() < 0.3:
                    return 'special', min(alive_players, key=lambda p: p.health)
                if random.random() < 0.2:
                    return 'heal', enemy
                return 'attack', random.choice(alive_players)
            else:  # Phase 1 - normal attacks
                return 'attack', random.choice(alive_players)
        
        elif behavior == EnemyBehavior.SUPPORT:
            # Would heal allies if we had multi-enemy support
            # For now, self-heal and defend
            if hp_percent < 0.50:
                return 'heal', enemy
            if random.random() < 0.3:
                return 'defend', enemy
            return 'attack', target
        
        # EnemyBehavior.RANDOM or fallback
        actions = ['attack', 'attack', 'attack', 'defend', 'heal']
        return random.choice(actions), target
    
    def _get_boss_phase(self, hp_percent: float) -> int:
        """Get boss phase based on HP percentage."""
        if hp_percent < 0.25:
            return 3
        if hp_percent < 0.50:
            return 2
        return 1
    
    def _enemy_special_attack(self, enemy: Any, target: Any) -> CombatResult:
        """Execute an enemy special attack with bonus damage."""
        if not target:
            target = random.choice([p for p in self._state.players if p.is_alive])
        
        config = self._config.combat
        
        # Special attacks have higher base damage
        base_damage = int(enemy.attack * 1.5) + random.randint(3, 10)
        actual_damage = target.take_damage(base_damage)
        
        msg = f"{enemy.name} uses a SPECIAL ATTACK on {target.name} for {actual_damage} damage!"
        self._log_message(msg)
        
        if self._events:
            self._events.emit(EventType.ATTACK_PERFORMED, {
                'attacker': enemy.name,
                'target': target.name,
                'damage': actual_damage,
                'special': True
            })
        
        if not target.is_alive:
            self._log_message(f"{target.name} has fallen!")
            if self._events:
                self._events.emit(EventType.PLAYER_DIED, {'player': target.name})
        
        return CombatResult(
            action=CombatAction.SPECIAL,
            actor_name=enemy.name,
            target_name=target.name,
            damage=actual_damage,
            success=True,
            message=msg
        )
    
    def _enemy_attack(self, enemy: Any, target: Any) -> CombatResult:
        """Execute an enemy attack."""
        config = self._config.combat
        roll = random.randint(1, 20)
        
        if roll < config.base_enemy_hit_chance:
            msg = f"{enemy.name} missed {target.name}!"
            self._log_message(msg)
            return CombatResult(
                action=CombatAction.ATTACK,
                actor_name=enemy.name,
                target_name=target.name,
                damage=0,
                success=False,
                message=msg
            )
        
        base_damage = enemy.attack + random.randint(1, 6)
        actual_damage = target.take_damage(base_damage)
        
        msg = f"{enemy.name} hits {target.name} for {actual_damage} damage!"
        self._log_message(msg)
        
        if self._events:
            self._events.emit(EventType.PLAYER_DAMAGED, {
                'player': target.name,
                'damage': actual_damage,
                'attacker': enemy.name
            })
        
        if not target.is_alive:
            self._log_message(f"{target.name} has fallen!")
            if self._events:
                self._events.emit(EventType.PLAYER_DIED, {'player': target.name})
        
        return CombatResult(
            action=CombatAction.ATTACK,
            actor_name=enemy.name,
            target_name=target.name,
            damage=actual_damage,
            success=True,
            message=msg
        )
    
    def check_victory(self) -> Optional[bool]:
        """
        Check for victory or defeat conditions.
        
        Returns:
            True if players won, False if enemies won, None if combat continues
        """
        if not self._state:
            return None
        
        players_alive = any(p.is_alive for p in self._state.players)
        enemies_alive = any(e.is_alive for e in self._state.enemies)
        
        if not enemies_alive:
            return True  # Victory
        if not players_alive:
            return False  # Defeat
        
        return None  # Combat continues
    
    def advance_turn(self) -> None:
        """Advance to the next turn."""
        if self._state:
            self._state.advance_turn()
    
    def _log_message(self, message: str) -> None:
        """Add a message to the combat log."""
        if self._state:
            self._state.combat_log.append(message)
    
    def get_action_from_string(self, action_str: str) -> CombatAction:
        """
        Convert a string to a CombatAction.
        
        Args:
            action_str: String like 'attack', 'defend', etc.
            
        Returns:
            Corresponding CombatAction
        """
        mapping = {
            'attack': CombatAction.ATTACK,
            'a': CombatAction.ATTACK,
            'defend': CombatAction.DEFEND,
            'd': CombatAction.DEFEND,
            'heal': CombatAction.HEAL,
            'h': CombatAction.HEAL,
            'special': CombatAction.SPECIAL,
            's': CombatAction.SPECIAL,
            'flee': CombatAction.FLEE,
            'f': CombatAction.FLEE
        }
        return mapping.get(action_str.lower(), CombatAction.ATTACK)
    
    def save_state(self) -> Optional[Dict[str, Any]]:
        """
        Get serialized combat state for saving mid-combat.
        
        Returns:
            Dictionary with combat state, or None if no active combat
        """
        if not self._state:
            return None
        
        return {
            'combat_state': self._state.to_dict(),
            'temp_defense_buffs': dict(self._temp_defense_buffs)
        }
    
    def restore_state(
        self, 
        data: Dict[str, Any],
        player_factory: Callable[[Dict], Any],
        enemy_factory: Callable[[Dict], Any]
    ) -> bool:
        """
        Restore combat from serialized state.
        
        Args:
            data: Serialized combat data from save_state()
            player_factory: Function to create Player from dict
            enemy_factory: Function to create Enemy from dict
            
        Returns:
            True if restoration was successful
        """
        if not data:
            return False
        
        try:
            combat_state_data = data.get('combat_state', {})
            self._state = CombatState.from_dict(
                combat_state_data, 
                player_factory, 
                enemy_factory
            )
            self._temp_defense_buffs = dict(data.get('temp_defense_buffs', {}))
            
            # Re-apply temp defense buffs to players
            for player in self._state.players:
                if player.name in self._temp_defense_buffs:
                    buff = self._temp_defense_buffs[player.name]
                    player.add_temp_modifier('defense', buff)
            
            return True
        except Exception:
            return False

