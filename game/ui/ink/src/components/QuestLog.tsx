import React, { useState } from 'react';
import { Box, Text, useInput } from 'ink';
import { colors, box, emoticons } from '../theme.js';
import { NeonBox } from './NeonBox.js';

interface QuestObjective {
  id: string;
  description: string;
  is_complete: boolean;
  optional?: boolean;
}

interface Quest {
  id: string;
  name: string;
  description: string;
  objectives: QuestObjective[];
  is_active: boolean;
  is_complete: boolean;
  reward_xp?: number;
  reward_gold?: number;
  reward_items?: string[];
}

interface QuestLogProps {
  quests: Quest[];
  onSelectQuest?: (questId: string) => void;
  onClose?: () => void;
}

export const QuestLog: React.FC<QuestLogProps> = ({
  quests,
  onSelectQuest,
  onClose,
}) => {
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [showCompleted, setShowCompleted] = useState(false);
  
  // Filter and sort quests
  const activeQuests = quests.filter(q => q.is_active && !q.is_complete);
  const completedQuests = quests.filter(q => q.is_complete);
  
  const displayQuests = showCompleted ? completedQuests : activeQuests;
  
  useInput((input, key) => {
    if (key.escape || input === 'q') {
      onClose?.();
      return;
    }
    
    if (key.upArrow) {
      setSelectedIndex(prev => Math.max(0, prev - 1));
    }
    
    if (key.downArrow) {
      setSelectedIndex(prev => Math.min(displayQuests.length - 1, prev + 1));
    }
    
    if (key.tab) {
      setShowCompleted(prev => !prev);
      setSelectedIndex(0);
    }
    
    if (key.return) {
      const quest = displayQuests[selectedIndex];
      if (quest) {
        onSelectQuest?.(quest.id);
      }
    }
  });
  
  const selectedQuest = displayQuests[selectedIndex];
  
  // Calculate total progress
  const calculateProgress = (quest: Quest) => {
    if (quest.objectives.length === 0) return 100;
    const completed = quest.objectives.filter(o => o.is_complete).length;
    return Math.round((completed / quest.objectives.length) * 100);
  };
  
  return (
    <Box flexDirection="column">
      {/* Header */}
      <Box marginBottom={1}>
        <Text color={colors.neonCyan} bold>
          {emoticons.sparkle} クエスト QUEST LOG {emoticons.sparkle}
        </Text>
      </Box>
      
      {/* Stats */}
      <Box marginBottom={1}>
        <Text color={colors.matrixGreen}>
          Active: {activeQuests.length}
        </Text>
        <Text> | </Text>
        <Text color={colors.gold}>
          Completed: {completedQuests.length}
        </Text>
      </Box>
      
      {/* Tabs */}
      <Box marginBottom={1}>
        <Text 
          color={!showCompleted ? colors.neonCyan : colors.dimGray}
          underline={!showCompleted}
        >
          [Active Quests]
        </Text>
        <Text> | </Text>
        <Text 
          color={showCompleted ? colors.neonCyan : colors.dimGray}
          underline={showCompleted}
        >
          [Completed]
        </Text>
        <Text color={colors.dimGray}> (Tab to switch)</Text>
      </Box>
      
      {/* Main content */}
      <Box flexDirection="row">
        {/* Quest list */}
        <Box flexDirection="column" width={35}>
          {displayQuests.length === 0 ? (
            <Text color={colors.dimGray}>
              {showCompleted ? 'No completed quests.' : 'No active quests.'}
            </Text>
          ) : (
            displayQuests.map((quest, index) => (
              <Box key={quest.id}>
                <Text color={index === selectedIndex ? colors.neonPink : colors.white}>
                  {index === selectedIndex ? box.arrowRight : ' '} 
                </Text>
                <Text color={quest.is_complete ? colors.gold : colors.neonCyan}>
                  {quest.is_complete ? '✓ ' : '◈ '}
                </Text>
                <Text color={quest.is_complete ? colors.dimGray : colors.white}>
                  {quest.name}
                </Text>
                {!quest.is_complete && (
                  <Text color={colors.dimGray}>
                    {' '}({calculateProgress(quest)}%)
                  </Text>
                )}
              </Box>
            ))
          )}
        </Box>
        
        {/* Quest details */}
        <Box flexDirection="column" width={40} marginLeft={2}>
          <NeonBox borderColor={selectedQuest?.is_complete ? colors.gold : colors.neonCyan}>
            {selectedQuest ? (
              <Box flexDirection="column">
                <Text color={selectedQuest.is_complete ? colors.gold : colors.neonCyan} bold>
                  {selectedQuest.name}
                </Text>
                <Text color={colors.white} wrap="wrap">
                  {selectedQuest.description}
                </Text>
                
                {/* Objectives */}
                <Box flexDirection="column" marginTop={1}>
                  <Text color={colors.neonPink} bold>Objectives:</Text>
                  {selectedQuest.objectives.map((obj, i) => (
                    <Box key={obj.id}>
                      <Text color={obj.is_complete ? colors.matrixGreen : colors.white}>
                        {obj.is_complete ? '✓' : '○'} {obj.description}
                      </Text>
                      {obj.optional && (
                        <Text color={colors.dimGray}> (optional)</Text>
                      )}
                    </Box>
                  ))}
                </Box>
                
                {/* Rewards */}
                {(selectedQuest.reward_xp || selectedQuest.reward_gold) && (
                  <Box flexDirection="column" marginTop={1}>
                    <Text color={colors.gold} bold>Rewards:</Text>
                    {selectedQuest.reward_xp && (
                      <Text color={colors.neonCyan}>• {selectedQuest.reward_xp} XP</Text>
                    )}
                    {selectedQuest.reward_gold && (
                      <Text color={colors.gold}>• {selectedQuest.reward_gold} Gold</Text>
                    )}
                    {selectedQuest.reward_items?.map((item, i) => (
                      <Text key={i} color={colors.neonPurple}>• {item}</Text>
                    ))}
                  </Box>
                )}
              </Box>
            ) : (
              <Text color={colors.dimGray}>Select a quest...</Text>
            )}
          </NeonBox>
        </Box>
      </Box>
      
      {/* Controls */}
      <Box marginTop={1}>
        <Text color={colors.dimGray}>
          [↑↓] Select  [Tab] Switch Active/Completed  [Enter] Track Quest  [Q] Close
        </Text>
      </Box>
    </Box>
  );
};

export default QuestLog;

