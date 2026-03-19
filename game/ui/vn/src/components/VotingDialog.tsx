import React, { useEffect, useState, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useGameStore } from '../stores/gameStore';

interface VotingDialogProps {
  isOpen: boolean;
  onClose: () => void;
}

/**
 * VotingDialog Component
 * 
 * Modal overlay for multiplayer voting on choices:
 * - Displays voting options with vote counts
 * - Shows timer if there's a timeout
 * - Visual feedback for player's own vote
 * - Animated vote reveal/results
 */
export const VotingDialog: React.FC<VotingDialogProps> = ({
  isOpen,
  onClose,
}) => {
  const {
    votingOptions,
    votingType,
    voteCounts,
    hasVoted,
    myVote,
    votingTimeout,
    requiresVoteData,
    castVote,
    endVoting,
  } = useGameStore();

  const [timeRemaining, setTimeRemaining] = useState<number | null>(null);
  const [showResults, setShowResults] = useState(false);

  // Get the total number of votes
  const totalVotes = Object.values(voteCounts).reduce((sum, count) => sum + count, 0);

  // Determine voting type display
  const getVotingTypeLabel = () => {
    switch (votingType) {
      case 'majority':
        return 'Majority Vote';
      case 'unanimous':
        return 'Unanimous Vote';
      case 'requires_vote':
        return `Agreement (${requiresVoteData?.min_players || 2}+ needed)`;
      default:
        return 'Vote';
    }
  };

  // Calculate the winning option (for display)
  const getWinningOption = useCallback(() => {
    const counts = Object.entries(voteCounts);
    if (counts.length === 0) return -1;
    
    const maxVotes = Math.max(...Object.values(voteCounts));
    const winners = counts.filter(([_, count]) => count === maxVotes);
    
    // If tie, return first winner (random would be handled server-side)
    if (winners.length > 1) return -1;
    
    return parseInt(winners[0][0]);
  }, [voteCounts]);

  // Timer effect
  useEffect(() => {
    if (!isOpen || votingTimeout === null) return;
    
    setTimeRemaining(votingTimeout);
    
    const timer = setInterval(() => {
      setTimeRemaining((prev) => {
        if (prev === null || prev <= 1) {
          clearInterval(timer);
          // Show results when timer ends
          setShowResults(true);
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    
    return () => clearInterval(timer);
  }, [isOpen, votingTimeout]);

  // Handle voting option click
  const handleVote = (optionIndex: number) => {
    if (hasVoted) return;
    castVote(optionIndex);
  };

  // Handle close/proceed after results
  const handleProceed = () => {
    endVoting();
    onClose();
  };

  // Calculate percentages for vote bars
  const getPercentage = (votes: number) => {
    if (totalVotes === 0) return 0;
    return Math.round((votes / totalVotes) * 100);
  };

  // Get the winning option for highlighting
  const winningOption = getWinningOption();

  if (!isOpen) return null;

  return (
    <AnimatePresence>
      <motion.div
        className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        onClick={handleProceed}
      >
        <motion.div
          className="w-full max-w-lg mx-4 bg-gradient-to-b from-purple-900 to-indigo-900 rounded-2xl shadow-2xl border-2 border-purple-500/50 overflow-hidden"
          initial={{ scale: 0.8, y: 20 }}
          animate={{ scale: 1, y: 0 }}
          exit={{ scale: 0.8, y: 20 }}
          onClick={(e) => e.stopPropagation()}
        >
          {/* Header */}
          <div className="bg-purple-800/80 px-6 py-4 border-b border-purple-500/30">
            <div className="flex items-center justify-between">
              <h2 className="text-2xl font-bold text-white drop-shadow-lg">
                {getVotingTypeLabel()}
              </h2>
              {timeRemaining !== null && (
                <div className={`flex items-center gap-2 px-3 py-1 rounded-full ${
                  timeRemaining <= 5 ? 'bg-red-500/80 animate-pulse' : 'bg-purple-700/80'
                }`}>
                  <svg className="w-5 h-5 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                  <span className="text-white font-mono font-bold">{timeRemaining}s</span>
                </div>
              )}
            </div>
            <p className="text-purple-200 text-sm mt-1">
              {votingType === 'majority' && 'Most votes wins'}
              {votingType === 'unanimous' && 'Everyone must agree'}
              {votingType === 'requires_vote' && `${requiresVoteData?.min_players || 2}+ players must agree to proceed`}
            </p>
          </div>

          {/* Vote Status */}
          <div className="px-6 py-3 bg-purple-900/50">
            <div className="flex items-center justify-between">
              <span className="text-purple-200">
                {hasVoted ? 'You have voted!' : 'Cast your vote:'}
              </span>
              <span className="text-purple-300 text-sm">
                {totalVotes} vote{totalVotes !== 1 ? 's' : ''} cast
              </span>
            </div>
          </div>

          {/* Voting Options */}
          <div className="p-6 space-y-4">
            {votingOptions.map((option, index) => {
              const votes = voteCounts[index] || 0;
              const percentage = getPercentage(votes);
              const isMyVote = myVote === index;
              const isWinning = showResults && winningOption === index;
              const isTie = showResults && winningOption === -1 && votes > 0;

              return (
                <motion.button
                  key={index}
                  className={`w-full relative overflow-hidden rounded-xl transition-all duration-300 ${
                    hasVoted 
                      ? 'cursor-default' 
                      : 'hover:scale-[1.02] hover:shadow-lg cursor-pointer'
                  } ${
                    isMyVote 
                      ? 'ring-2 ring-cyan-400 bg-cyan-900/40' 
                      : isWinning 
                        ? 'ring-2 ring-yellow-400 bg-yellow-900/30'
                        : isTie
                          ? 'ring-2 ring-orange-400 bg-orange-900/30'
                          : 'bg-purple-800/40 hover:bg-purple-700/50'
                  }`}
                  onClick={() => handleVote(index)}
                  disabled={hasVoted}
                  whileHover={!hasVoted ? { scale: 1.02 } : undefined}
                  whileTap={!hasVoted ? { scale: 0.98 } : undefined}
                >
                  {/* Vote Bar Background */}
                  <motion.div
                    className="absolute inset-0 bg-gradient-to-r from-purple-600/30 to-cyan-600/30"
                    initial={{ width: 0 }}
                    animate={{ width: showResults ? `${percentage}%` : '0%' }}
                    transition={{ duration: 0.8, ease: 'easeOut' }}
                  />

                  {/* Content */}
                  <div className="relative p-4 flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      {/* Option Letter */}
                      <div className={`w-10 h-10 rounded-full flex items-center justify-center font-bold text-lg ${
                        isMyVote 
                          ? 'bg-cyan-500 text-white'
                          : isWinning
                            ? 'bg-yellow-500 text-white'
                            : 'bg-purple-600 text-purple-200'
                      }`}>
                        {String.fromCharCode(65 + index)}
                      </div>
                      
                      {/* Option Text */}
                      <span className={`text-lg font-medium ${
                        isMyVote 
                          ? 'text-cyan-200'
                          : isWinning
                            ? 'text-yellow-200'
                            : 'text-white'
                      }`}>
                        {option.text}
                      </span>
                    </div>

                    {/* Vote Count & Percentage */}
                    <div className="flex items-center gap-3">
                      {showResults && (
                        <motion.div
                          initial={{ opacity: 0, scale: 0 }}
                          animate={{ opacity: 1, scale: 1 }}
                          className="text-right"
                        >
                          <span className={`text-2xl font-bold ${
                            isWinning 
                              ? 'text-yellow-400'
                              : isTie
                                ? 'text-orange-400'
                                : 'text-purple-200'
                          }`}>
                            {votes}
                          </span>
                          <span className="text-purple-300 text-sm ml-1">
                            ({percentage}%)
                          </span>
                        </motion.div>
                      )}

                      {/* My Vote Indicator */}
                      {isMyVote && (
                        <motion.div
                          initial={{ scale: 0 }}
                          animate={{ scale: 1 }}
                          className="w-6 h-6 bg-cyan-400 rounded-full flex items-center justify-center"
                        >
                          <svg className="w-4 h-4 text-cyan-900" fill="currentColor" viewBox="0 0 20 20">
                            <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
                          </svg>
                        </motion.div>
                      )}

                      {/* Winner Trophy */}
                      {showResults && isWinning && !isTie && (
                        <motion.div
                          initial={{ scale: 0, rotate: -180 }}
                          animate={{ scale: 1, rotate: 0 }}
                          transition={{ type: 'spring', stiffness: 200 }}
                          className="text-2xl"
                        >
                          🏆
                        </motion.div>
                      )}
                    </div>
                  </div>
                </motion.button>
              );
            })}
          </div>

          {/* Footer */}
          <div className="px-6 py-4 bg-purple-900/60 border-t border-purple-500/30">
            {showResults ? (
              <motion.button
                className="w-full py-3 bg-gradient-to-r from-cyan-500 to-purple-500 hover:from-cyan-400 hover:to-purple-400 rounded-xl font-bold text-white shadow-lg"
                onClick={handleProceed}
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ delay: 0.5 }}
              >
                Continue
              </motion.button>
            ) : hasVoted ? (
              <div className="text-center text-purple-200 py-2">
                Waiting for other players...
              </div>
            ) : null}
          </div>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
};
