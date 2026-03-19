import React, { useEffect, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useGameStore, Quest, QuestStatus } from '../stores/gameStore';

type FilterType = 'all' | 'active' | 'completed' | 'failed';

interface QuestJournalProps {
  isOpen: boolean;
  onClose: () => void;
}

/**
 * QuestJournal Component
 * 
 * A modal/overlay showing active and completed quests:
 * - Display quest name, description, objectives, and progress
 * - Show quest status (active, completed, failed)
 * - Allow filtering by status
 * - Close via button, ESC key, or Q key
 * - Does NOT advance the game
 */
export const QuestJournal: React.FC<QuestJournalProps> = ({ isOpen, onClose }) => {
  const { quests, markQuestAsSeen } = useGameStore();
  const [filter, setFilter] = useState<FilterType>('all');
  const [expandedQuests, setExpandedQuests] = useState<Set<string>>(new Set());

  // Mark new quests as seen when journal opens
  useEffect(() => {
    if (isOpen) {
      quests.forEach(quest => {
        if (quest.isNew) {
          markQuestAsSeen(quest.id);
        }
      });
    }
  }, [isOpen, quests, markQuestAsSeen]);

  // Handle ESC key to close
  useEffect(() => {
    if (!isOpen) return;

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' || e.key === 'q' || e.key === 'Q') {
        onClose();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  // Filter quests based on selected filter
  const filteredQuests = quests.filter(quest => {
    if (filter === 'all') return true;
    return quest.status === filter;
  });

  // Toggle quest expansion
  const toggleQuestExpanded = (questId: string) => {
    setExpandedQuests(prev => {
      const newSet = new Set(prev);
      if (newSet.has(questId)) {
        newSet.delete(questId);
      } else {
        newSet.add(questId);
      }
      return newSet;
    });
  };

  // Get status badge color
  const getStatusBadge = (status: QuestStatus) => {
    switch (status) {
      case 'active':
        return 'bg-vn-primary text-vn-dark';
      case 'completed':
        return 'bg-green-600 text-white';
      case 'failed':
        return 'bg-red-600 text-white';
      default:
        return 'bg-gray-600 text-white';
    }
  };

  // Calculate quest progress percentage
  const getQuestProgress = (quest: Quest): number => {
    if (!quest.objectives.length) return 0;
    const completed = quest.objectives.filter(o => o.isCompleted).length;
    return Math.round((completed / quest.objectives.length) * 100);
  };

  // Count active objectives
  const getActiveObjectivesCount = (quest: Quest): { completed: number; total: number } => {
    const total = quest.objectives.length;
    const completed = quest.objectives.filter(o => o.isCompleted).length;
    return { completed, total };
  };

  // Filter counts
  const filterCounts = {
    all: quests.length,
    active: quests.filter(q => q.status === 'active').length,
    completed: quests.filter(q => q.status === 'completed').length,
    failed: quests.filter(q => q.status === 'failed').length,
  };

  return (
    <AnimatePresence>
      {isOpen && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.2 }}
          className="absolute inset-0 z-50 flex items-center justify-center p-4 md:p-8"
          onClick={onClose}
        >
          {/* Backdrop */}
          <div className="absolute inset-0 bg-black/80" />

          {/* Quest Journal Panel */}
          <motion.div
            initial={{ scale: 0.9, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            exit={{ scale: 0.9, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="relative w-full max-w-3xl h-[80vh] bg-vn-dark/95 border-2 border-vn-primary/50 rounded-lg overflow-hidden flex flex-col"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Header */}
            <div className="flex items-center justify-between px-6 py-4 border-b border-vn-primary/30 bg-vn-dark/50">
              <div className="flex items-center gap-3">
                <h2 className="text-2xl font-bold text-vn-primary font-serif">Quest Journal</h2>
                <span className="text-sm text-vn-text-secondary">(Press Q or ESC to close)</span>
              </div>
              <button
                onClick={onClose}
                className="px-4 py-2 text-vn-text hover:text-vn-primary transition-colors"
              >
                ✕
              </button>
            </div>

            {/* Filter Tabs */}
            <div className="flex gap-2 px-6 py-3 border-b border-vn-primary/20 bg-vn-dark/30">
              {(['all', 'active', 'completed', 'failed'] as FilterType[]).map((f) => (
                <button
                  key={f}
                  onClick={() => setFilter(f)}
                  className={`px-4 py-2 rounded-lg text-sm font-medium transition-all ${
                    filter === f
                      ? 'bg-vn-primary text-vn-dark'
                      : 'bg-vn-dark border border-vn-primary/30 text-vn-text hover:border-vn-primary/60'
                  }`}
                >
                  {f.charAt(0).toUpperCase() + f.slice(1)}
                  <span className="ml-2 opacity-60">({filterCounts[f]})</span>
                </button>
              ))}
            </div>

            {/* Quest List */}
            <div className="flex-1 overflow-y-auto p-4 space-y-3">
              {filteredQuests.length === 0 ? (
                <div className="flex flex-col items-center justify-center h-full text-vn-text-secondary">
                  <div className="text-6xl mb-4">📜</div>
                  <p className="text-lg">No quests to display</p>
                  <p className="text-sm mt-2">
                    {filter === 'all' 
                      ? 'Your quest log is empty.' 
                      : `No ${filter} quests.`}
                  </p>
                </div>
              ) : (
                filteredQuests.map((quest) => {
                  const isExpanded = expandedQuests.has(quest.id);
                  const progress = getQuestProgress(quest);
                  const objCount = getActiveObjectivesCount(quest);

                  return (
                    <motion.div
                      key={quest.id}
                      initial={{ opacity: 0, y: 10 }}
                      animate={{ opacity: 1, y: 0 }}
                      className="bg-vn-dark/50 border border-vn-primary/20 rounded-lg overflow-hidden"
                    >
                      {/* Quest Header - Clickable */}
                      <div
                        onClick={() => toggleQuestExpanded(quest.id)}
                        className="flex items-center justify-between p-4 cursor-pointer hover:bg-vn-primary/5 transition-colors"
                      >
                        <div className="flex items-center gap-3 flex-1">
                          {/* Quest Icon */}
                          <div className="w-10 h-10 rounded-full bg-vn-primary/20 flex items-center justify-center text-xl">
                            {quest.status === 'completed' ? '✓' : quest.status === 'failed' ? '✗' : '!'}
                          </div>
                          
                          {/* Quest Info */}
                          <div className="flex-1">
                            <div className="flex items-center gap-2">
                              <h3 className="font-bold text-vn-text">{quest.name}</h3>
                              {quest.isNew && (
                                <span className="px-2 py-0.5 text-xs font-bold bg-vn-primary text-vn-dark rounded">
                                  NEW
                                </span>
                              )}
                            </div>
                            <p className="text-sm text-vn-text-secondary line-clamp-1">
                              {quest.description || 'No description available.'}
                            </p>
                          </div>
                        </div>

                        <div className="flex items-center gap-4">
                          {/* Status Badge */}
                          <span className={`px-3 py-1 rounded-full text-xs font-bold uppercase ${getStatusBadge(quest.status)}`}>
                            {quest.status}
                          </span>
                          
                          {/* Progress */}
                          <div className="flex items-center gap-2">
                            <div className="w-24 h-2 bg-vn-dark rounded-full overflow-hidden">
                              <div 
                                className={`h-full transition-all ${
                                  quest.status === 'completed' 
                                    ? 'bg-green-500' 
                                    : quest.status === 'failed'
                                    ? 'bg-red-500'
                                    : 'bg-vn-primary'
                                }`}
                                style={{ width: `${progress}%` }}
                              />
                            </div>
                            <span className="text-xs text-vn-text-secondary w-12">
                              {objCount.completed}/{objCount.total}
                            </span>
                          </div>

                          {/* Expand Icon */}
                          <span className={`text-vn-text-secondary transition-transform ${isExpanded ? 'rotate-180' : ''}`}>
                            ▼
                          </span>
                        </div>
                      </div>

                      {/* Expanded Content */}
                      <AnimatePresence>
                        {isExpanded && (
                          <motion.div
                            initial={{ height: 0, opacity: 0 }}
                            animate={{ height: 'auto', opacity: 1 }}
                            exit={{ height: 0, opacity: 0 }}
                            transition={{ duration: 0.2 }}
                            className="border-t border-vn-primary/20"
                          >
                            <div className="p-4 space-y-4">
                              {/* Description */}
                              {quest.description && (
                                <div>
                                  <h4 className="text-sm font-bold text-vn-primary mb-1">Description</h4>
                                  <p className="text-vn-text-secondary text-sm">{quest.description}</p>
                                </div>
                              )}

                              {/* Objectives */}
                              <div>
                                <h4 className="text-sm font-bold text-vn-primary mb-2">Objectives</h4>
                                <div className="space-y-2">
                                  {quest.objectives.map((objective, index) => (
                                    <div 
                                      key={objective.id}
                                      className={`flex items-start gap-3 p-3 rounded-lg ${
                                        objective.isCompleted 
                                          ? 'bg-green-900/20 border border-green-500/30' 
                                          : 'bg-vn-dark/50 border border-vn-primary/10'
                                      }`}
                                    >
                                      {/* Checkbox */}
                                      <div className={`mt-0.5 w-5 h-5 rounded-full flex items-center justify-center ${
                                        objective.isCompleted 
                                          ? 'bg-green-500 text-white' 
                                          : 'bg-vn-dark border border-vn-primary/30'
                                      }`}>
                                        {objective.isCompleted && '✓'}
                                      </div>
                                      
                                      <div className="flex-1">
                                        <p className={`text-sm ${
                                          objective.isCompleted 
                                            ? 'text-green-400 line-through' 
                                            : 'text-vn-text'
                                        }`}>
                                          {objective.description}
                                        </p>
                                        
                                        {/* Progress bar for objectives with progress tracking */}
                                        {objective.requiredProgress > 1 && (
                                          <div className="mt-2 flex items-center gap-2">
                                            <div className="flex-1 h-1.5 bg-vn-dark rounded-full overflow-hidden">
                                              <div 
                                                className="h-full bg-vn-primary"
                                                style={{ 
                                                  width: `${Math.min(100, (objective.currentProgress / objective.requiredProgress) * 100)}%` 
                                                }}
                                              />
                                            </div>
                                            <span className="text-xs text-vn-text-secondary">
                                              {objective.currentProgress}/{objective.requiredProgress}
                                            </span>
                                          </div>
                                        )}
                                        
                                        {objective.isOptional && (
                                          <span className="text-xs text-vn-text-secondary italic">(Optional)</span>
                                        )}
                                      </div>
                                    </div>
                                  ))}
                                </div>
                              </div>

                              {/* Rewards */}
                              {(quest.rewardXP > 0 || quest.rewardGold > 0 || quest.rewardItems.length > 0) && (
                                <div>
                                  <h4 className="text-sm font-bold text-vn-primary mb-2">Rewards</h4>
                                  <div className="flex flex-wrap gap-2">
                                    {quest.rewardXP > 0 && (
                                      <span className="px-3 py-1 bg-yellow-900/30 border border-yellow-500/30 rounded text-yellow-400 text-sm">
                                        +{quest.rewardXP} XP
                                      </span>
                                    )}
                                    {quest.rewardGold > 0 && (
                                      <span className="px-3 py-1 bg-yellow-900/30 border border-yellow-500/30 rounded text-yellow-400 text-sm">
                                        +{quest.rewardGold} Gold
                                      </span>
                                    )}
                                    {quest.rewardItems.map((itemId) => (
                                      <span 
                                        key={itemId}
                                        className="px-3 py-1 bg-vn-primary/20 border border-vn-primary/30 rounded text-vn-text text-sm"
                                      >
                                        {itemId}
                                      </span>
                                    ))}
                                  </div>
                                </div>
                              )}
                            </div>
                          </motion.div>
                        )}
                      </AnimatePresence>
                    </motion.div>
                  );
                })
              )}
            </div>

            {/* Footer */}
            <div className="px-6 py-3 border-t border-vn-primary/20 bg-vn-dark/30">
              <div className="flex items-center justify-between text-sm text-vn-text-secondary">
                <span>Total Quests: {quests.length}</span>
                <span>Active: {filterCounts.active} | Completed: {filterCounts.completed} | Failed: {filterCounts.failed}</span>
              </div>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
};

export default QuestJournal;
