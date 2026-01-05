import React, { useState } from 'react';
import { Box, Text, useInput } from 'ink';
import { colors, box, emoticons, createHealthBar } from '../theme.js';
import { NeonBox } from './NeonBox.js';

interface Achievement {
  id: string;
  name: string;
  description: string;
  category: string;
  rarity: string;
  icon: string;
  current_progress: number;
  max_progress: number;
  is_unlocked: boolean;
  unlocked_at?: string;
  is_secret: boolean;
  hint?: string;
  reward_xp: number;
}

interface AchievementsViewProps {
  achievements: Achievement[];
  stats?: {
    total: number;
    unlocked: number;
    percent: number;
  };
  onClose?: () => void;
}

const RARITY_COLORS: Record<string, string> = {
  common: colors.white,
  uncommon: colors.matrixGreen,
  rare: colors.electricBlue,
  epic: colors.neonPurple,
  legendary: colors.gold,
};

const CATEGORY_COLORS: Record<string, string> = {
  story: colors.neonCyan,
  combat: colors.crimson,
  exploration: colors.matrixGreen,
  collection: colors.neonYellow,
  secret: colors.neonPurple,
  challenge: colors.neonOrange,
};

export const AchievementsView: React.FC<AchievementsViewProps> = ({
  achievements,
  stats,
  onClose,
}) => {
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [filterCategory, setFilterCategory] = useState<string | null>(null);
  const [showUnlocked, setShowUnlocked] = useState<boolean | null>(null);
  
  // Filter achievements
  let displayAchievements = achievements;
  if (filterCategory) {
    displayAchievements = displayAchievements.filter(a => a.category === filterCategory);
  }
  if (showUnlocked !== null) {
    displayAchievements = displayAchievements.filter(a => a.is_unlocked === showUnlocked);
  }
  
  useInput((input, key) => {
    if (key.escape || input === 'q') {
      onClose?.();
      return;
    }
    
    if (key.upArrow) {
      setSelectedIndex(prev => Math.max(0, prev - 1));
    }
    
    if (key.downArrow) {
      setSelectedIndex(prev => Math.min(displayAchievements.length - 1, prev + 1));
    }
    
    // Category filters
    if (input === '1') setFilterCategory(null);
    if (input === '2') setFilterCategory('story');
    if (input === '3') setFilterCategory('combat');
    if (input === '4') setFilterCategory('exploration');
    if (input === '5') setFilterCategory('collection');
    
    // Unlock filter
    if (input === 'u') {
      setShowUnlocked(prev => prev === null ? true : prev === true ? false : null);
    }
  });
  
  const selectedAchievement = displayAchievements[selectedIndex];
  
  return (
    <Box flexDirection="column">
      {/* Header */}
      <Box marginBottom={1}>
        <Text color={colors.gold} bold>
          {emoticons.sparkle} アチーブメント ACHIEVEMENTS {emoticons.sparkle}
        </Text>
      </Box>
      
      {/* Stats */}
      {stats && (
        <Box marginBottom={1}>
          <Text color={colors.neonCyan}>
            🏆 Unlocked: {stats.unlocked}/{stats.total} ({stats.percent.toFixed(1)}%)
          </Text>
        </Box>
      )}
      
      {/* Filters */}
      <Box marginBottom={1}>
        <Text color={!filterCategory ? colors.neonCyan : colors.dimGray}>[1] All</Text>
        <Text> </Text>
        <Text color={filterCategory === 'story' ? colors.neonCyan : colors.dimGray}>[2] Story</Text>
        <Text> </Text>
        <Text color={filterCategory === 'combat' ? colors.neonCyan : colors.dimGray}>[3] Combat</Text>
        <Text> </Text>
        <Text color={filterCategory === 'exploration' ? colors.neonCyan : colors.dimGray}>[4] Exploration</Text>
        <Text> </Text>
        <Text color={filterCategory === 'collection' ? colors.neonCyan : colors.dimGray}>[5] Collection</Text>
      </Box>
      
      {/* Main content */}
      <Box flexDirection="row">
        {/* Achievement list */}
        <Box flexDirection="column" width={40}>
          {displayAchievements.length === 0 ? (
            <Text color={colors.dimGray}>No achievements found...</Text>
          ) : (
            displayAchievements.map((achievement, index) => (
              <Box key={achievement.id}>
                <Text color={index === selectedIndex ? colors.neonPink : colors.white}>
                  {index === selectedIndex ? box.arrowRight : ' '} 
                </Text>
                <Text color={achievement.is_unlocked ? RARITY_COLORS[achievement.rarity] : colors.dimGray}>
                  {achievement.is_unlocked ? achievement.icon : '🔒'} 
                </Text>
                <Text color={achievement.is_unlocked ? colors.white : colors.dimGray}>
                  {achievement.is_secret && !achievement.is_unlocked ? '???' : achievement.name}
                </Text>
                {!achievement.is_unlocked && achievement.max_progress > 1 && (
                  <Text color={colors.dimGray}>
                    {' '}({achievement.current_progress}/{achievement.max_progress})
                  </Text>
                )}
              </Box>
            ))
          )}
        </Box>
        
        {/* Achievement details */}
        <Box flexDirection="column" width={35} marginLeft={2}>
          <NeonBox borderColor={CATEGORY_COLORS[selectedAchievement?.category || 'story']}>
            {selectedAchievement ? (
              <Box flexDirection="column">
                <Text color={selectedAchievement.is_unlocked ? colors.gold : colors.dimGray} bold>
                  {selectedAchievement.icon} {selectedAchievement.is_secret && !selectedAchievement.is_unlocked ? '???' : selectedAchievement.name}
                </Text>
                <Text color={CATEGORY_COLORS[selectedAchievement.category]}>
                  [{selectedAchievement.category}] [{selectedAchievement.rarity}]
                </Text>
                
                {(selectedAchievement.is_unlocked || !selectedAchievement.is_secret) && (
                  <Text color={colors.white} wrap="wrap">
                    {selectedAchievement.description}
                  </Text>
                )}
                
                {selectedAchievement.is_secret && !selectedAchievement.is_unlocked && selectedAchievement.hint && (
                  <Text color={colors.dimGray} italic>
                    Hint: {selectedAchievement.hint}
                  </Text>
                )}
                
                {/* Progress bar */}
                {selectedAchievement.max_progress > 1 && (
                  <Box flexDirection="column" marginTop={1}>
                    <Text color={colors.neonCyan}>
                      Progress: {selectedAchievement.current_progress}/{selectedAchievement.max_progress}
                    </Text>
                    <Text color={selectedAchievement.is_unlocked ? colors.matrixGreen : colors.neonOrange}>
                      {createHealthBar(selectedAchievement.current_progress, selectedAchievement.max_progress, 20)}
                    </Text>
                  </Box>
                )}
                
                {/* Reward */}
                {selectedAchievement.reward_xp > 0 && (
                  <Text color={colors.neonYellow}>
                    Reward: {selectedAchievement.reward_xp} XP
                  </Text>
                )}
                
                {/* Unlock date */}
                {selectedAchievement.is_unlocked && selectedAchievement.unlocked_at && (
                  <Text color={colors.dimGray}>
                    Unlocked: {new Date(selectedAchievement.unlocked_at).toLocaleDateString()}
                  </Text>
                )}
              </Box>
            ) : (
              <Text color={colors.dimGray}>Select an achievement...</Text>
            )}
          </NeonBox>
        </Box>
      </Box>
      
      {/* Controls */}
      <Box marginTop={1}>
        <Text color={colors.dimGray}>
          [↑↓] Select  [1-5] Filter Category  [U] Toggle Unlock Status  [Q] Close
        </Text>
      </Box>
    </Box>
  );
};

export default AchievementsView;

