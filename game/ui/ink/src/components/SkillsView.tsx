import React, { useState } from 'react';
import { Box, Text, useInput } from 'ink';
import { colors, box, emoticons } from '../theme.js';
import { NeonBox } from './NeonBox.js';

interface SkillEffect {
  damage_multiplier?: number;
  heal?: number;
  buff_attack?: number;
  buff_defense?: number;
}

interface Skill {
  id: string;
  name: string;
  description: string;
  skill_type: 'active' | 'passive' | 'ultimate';
  category: string;
  cooldown: number;
  current_cooldown: number;
  level: number;
  max_level: number;
  is_unlocked: boolean;
  required_level: number;
  effect?: SkillEffect;
}

interface SkillsViewProps {
  skills: Skill[];
  skillPoints: number;
  playerLevel: number;
  onUseSkill?: (skillId: string) => void;
  onUnlockSkill?: (skillId: string) => void;
  onClose?: () => void;
}

const SKILL_TYPE_COLORS: Record<string, string> = {
  active: colors.neonCyan,
  passive: colors.matrixGreen,
  ultimate: colors.neonPurple,
};

const CATEGORY_ICONS: Record<string, string> = {
  combat: '⚔',
  defense: '🛡',
  support: '💚',
  utility: '🔧',
  special: '✨',
};

export const SkillsView: React.FC<SkillsViewProps> = ({
  skills,
  skillPoints,
  playerLevel,
  onUseSkill,
  onUnlockSkill,
  onClose,
}) => {
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [filterType, setFilterType] = useState<string | null>(null);
  
  const displaySkills = filterType 
    ? skills.filter(s => s.skill_type === filterType)
    : skills;
  
  useInput((input, key) => {
    if (key.escape || input === 'q') {
      onClose?.();
      return;
    }
    
    if (key.upArrow) {
      setSelectedIndex(prev => Math.max(0, prev - 1));
    }
    
    if (key.downArrow) {
      setSelectedIndex(prev => Math.min(displaySkills.length - 1, prev + 1));
    }
    
    if (input === '1') setFilterType(null);
    if (input === '2') setFilterType('active');
    if (input === '3') setFilterType('passive');
    if (input === '4') setFilterType('ultimate');
    
    if (key.return || input === 'u') {
      const skill = displaySkills[selectedIndex];
      if (skill) {
        if (!skill.is_unlocked && skillPoints > 0 && playerLevel >= skill.required_level) {
          onUnlockSkill?.(skill.id);
        } else if (skill.is_unlocked && skill.skill_type !== 'passive' && skill.current_cooldown === 0) {
          onUseSkill?.(skill.id);
        }
      }
    }
  });
  
  const selectedSkill = displaySkills[selectedIndex];
  
  return (
    <Box flexDirection="column">
      {/* Header */}
      <Box marginBottom={1}>
        <Text color={colors.neonPink} bold>
          {emoticons.sparkle} スキル SKILLS {emoticons.sparkle}
        </Text>
      </Box>
      
      {/* Skill points */}
      <Box marginBottom={1}>
        <Text color={colors.neonYellow}>
          ✦ Skill Points: {skillPoints} | Player Level: {playerLevel}
        </Text>
      </Box>
      
      {/* Filters */}
      <Box marginBottom={1}>
        <Text color={!filterType ? colors.neonCyan : colors.dimGray}>[1] All</Text>
        <Text> </Text>
        <Text color={filterType === 'active' ? colors.neonCyan : colors.dimGray}>[2] Active</Text>
        <Text> </Text>
        <Text color={filterType === 'passive' ? colors.neonCyan : colors.dimGray}>[3] Passive</Text>
        <Text> </Text>
        <Text color={filterType === 'ultimate' ? colors.neonCyan : colors.dimGray}>[4] Ultimate</Text>
      </Box>
      
      {/* Main content */}
      <Box flexDirection="row">
        {/* Skill list */}
        <Box flexDirection="column" width={35}>
          {displaySkills.map((skill, index) => (
            <Box key={skill.id}>
              <Text color={index === selectedIndex ? colors.neonPink : colors.white}>
                {index === selectedIndex ? box.arrowRight : ' '} 
              </Text>
              <Text color={skill.is_unlocked ? SKILL_TYPE_COLORS[skill.skill_type] : colors.dimGray}>
                {CATEGORY_ICONS[skill.category] || '•'} {skill.name}
              </Text>
              {skill.is_unlocked && (
                <>
                  <Text color={colors.dimGray}> Lv.{skill.level}</Text>
                  {skill.skill_type !== 'passive' && skill.current_cooldown > 0 && (
                    <Text color={colors.crimson}> (CD: {skill.current_cooldown})</Text>
                  )}
                </>
              )}
              {!skill.is_unlocked && (
                <Text color={colors.dimGray}> 🔒</Text>
              )}
            </Box>
          ))}
        </Box>
        
        {/* Skill details */}
        <Box flexDirection="column" width={40} marginLeft={2}>
          <NeonBox borderColor={SKILL_TYPE_COLORS[selectedSkill?.skill_type || 'active']}>
            {selectedSkill ? (
              <Box flexDirection="column">
                <Text color={SKILL_TYPE_COLORS[selectedSkill.skill_type]} bold>
                  {selectedSkill.name}
                </Text>
                <Text color={colors.dimGray} italic>
                  [{selectedSkill.skill_type}] {selectedSkill.category}
                </Text>
                <Text color={colors.white} wrap="wrap">
                  {selectedSkill.description}
                </Text>
                
                {/* Stats */}
                {selectedSkill.skill_type !== 'passive' && (
                  <Text color={colors.neonOrange}>
                    Cooldown: {selectedSkill.cooldown} turns
                  </Text>
                )}
                
                <Text color={colors.matrixGreen}>
                  Level: {selectedSkill.level}/{selectedSkill.max_level}
                </Text>
                
                {!selectedSkill.is_unlocked && (
                  <Text color={colors.crimson}>
                    Requires Level {selectedSkill.required_level}
                  </Text>
                )}
                
                {/* Effects */}
                {selectedSkill.effect && (
                  <Box flexDirection="column" marginTop={1}>
                    <Text color={colors.neonCyan}>Effects:</Text>
                    {selectedSkill.effect.damage_multiplier && (
                      <Text color={colors.crimson}>
                        Damage: x{selectedSkill.effect.damage_multiplier}
                      </Text>
                    )}
                    {selectedSkill.effect.heal && (
                      <Text color={colors.matrixGreen}>
                        Heal: {selectedSkill.effect.heal} HP
                      </Text>
                    )}
                  </Box>
                )}
              </Box>
            ) : (
              <Text color={colors.dimGray}>Select a skill...</Text>
            )}
          </NeonBox>
        </Box>
      </Box>
      
      {/* Controls */}
      <Box marginTop={1}>
        <Text color={colors.dimGray}>
          [↑↓] Select  [Enter/U] Use/Unlock  [1-4] Filter  [Q] Close
        </Text>
      </Box>
    </Box>
  );
};

export default SkillsView;

