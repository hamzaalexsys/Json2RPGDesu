import React, { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useGameStore } from '../stores/gameStore';
import type { SaveSlot } from '../stores/gameStore';

type DialogMode = 'save' | 'load' | 'export' | 'import';

interface SaveLoadDialogProps {
  isOpen: boolean;
  mode: DialogMode;
  onClose: () => void;
}

/**
 * SaveLoadDialog Component
 * 
 * Modal dialog for saving and loading game progress:
 * - Displays 8 save slots with metadata
 * - Shows timestamp, scene name, and playtime
 * - Supports both save and load modes
 * - Supports export/import functionality
 * - Animated open/close transitions
 */
export const SaveLoadDialog: React.FC<SaveLoadDialogProps> = ({
  isOpen,
  mode: initialMode,
  onClose,
}) => {
  const [mode, setMode] = useState<DialogMode>(initialMode);
  const { 
    saveSlots, 
    saveGame, 
    loadGame, 
    getSaveSlot,
    currentSceneId,
    getCurrentScene,
    exportSaveData,
    importSaveData,
  } = useGameStore();

  const [selectedSlot, setSelectedSlot] = useState<number | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [selectedSlots, setSelectedSlots] = useState<Set<number>>(new Set());
  const [feedback, setFeedback] = useState<{ type: 'success' | 'error'; message: string } | null>(null);
  const [isExportMode, setIsExportMode] = useState(false);
  const [isImportMode, setIsImportMode] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Generate 8 save slots
  const totalSlots = 8;

  // Sync mode with props
  useEffect(() => {
    setMode(initialMode);
    setIsExportMode(initialMode === 'export');
    setIsImportMode(initialMode === 'import');
  }, [initialMode]);

  // Get slot data for a specific slot number
  const getSlotData = (slotId: number): SaveSlot | null => {
    const slot = saveSlots.find(s => s.id === slotId);
    if (slot) return slot;
    
    // Check localStorage for saved data
    const savedData = localStorage.getItem(`vn_save_${slotId}`);
    if (savedData) {
      try {
        const data = JSON.parse(savedData);
        return {
          id: slotId,
          timestamp: data.timestamp,
          sceneId: data.sceneId,
          sceneName: data.sceneName,
          playtime: data.playtime || 0,
          thumbnail: data.thumbnail,
        };
      } catch {
        return null;
      }
    }
    return null;
  };

  // Format playtime as HH:MM:SS
  const formatPlaytime = (seconds: number): string => {
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const secs = seconds % 60;
    
    if (hours > 0) {
      return `${hours}:${String(minutes).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
    }
    return `${minutes}:${String(secs).padStart(2, '0')}`;
  };

  // Format timestamp for display
  const formatTimestamp = (isoString: string): string => {
    const date = new Date(isoString);
    return date.toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  // Handle slot click
  const handleSlotClick = (slotId: number) => {
    const slotData = getSlotData(slotId);
    
    if (mode === 'save') {
      // Save to the slot (overwrite if exists)
      setIsSaving(true);
      saveGame(slotId);
      setTimeout(() => setIsSaving(false), 500);
    } else {
      // Load from slot (only if data exists)
      if (slotData) {
        loadGame(slotId);
        onClose();
      }
    }
  };

  // Handle checkbox toggle for export selection
  const handleCheckboxToggle = (slotId: number) => {
    setSelectedSlots(prev => {
      const newSet = new Set(prev);
      if (newSet.has(slotId)) {
        newSet.delete(slotId);
      } else {
        newSet.add(slotId);
      }
      return newSet;
    });
  };

  // Handle select all for export
  const handleSelectAll = () => {
    if (selectedSlots.size === totalSlots) {
      setSelectedSlots(new Set());
    } else {
      setSelectedSlots(new Set(Array.from({ length: totalSlots }, (_, i) => i)));
    }
  };

  // Handle export
  const handleExport = () => {
    const slotsToExport = selectedSlots.size > 0 
      ? Array.from(selectedSlots) 
      : Array.from({ length: totalSlots }, (_, i) => i);
    
    // Only export slots that have data
    const slotsWithData = slotsToExport.filter(slotId => getSlotData(slotId) !== null);
    
    if (slotsWithData.length === 0) {
      setFeedback({ type: 'error', message: 'No save slots to export!' });
      return;
    }

    try {
      const jsonData = exportSaveData(slotsWithData);
      
      // Create download
      const blob = new Blob([jsonData], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `save_backup_${new Date().toISOString().slice(0, 10)}.json`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      
      setFeedback({ type: 'success', message: `Exported ${slotsWithData.length} save slot(s)!` });
      setTimeout(() => setFeedback(null), 3000);
    } catch (error) {
      setFeedback({ type: 'error', message: 'Failed to export saves!' });
    }
  };

  // Handle import file selection
  const handleImportClick = () => {
    fileInputRef.current?.click();
  };

  // Handle file import
  const handleFileImport = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    try {
      const text = await file.text();
      const result = importSaveData(text, true); // Merge mode by default
      
      if (result.success) {
        setFeedback({ type: 'success', message: result.message });
      } else {
        setFeedback({ type: 'error', message: result.message });
      }
      setTimeout(() => setFeedback(null), 3000);
    } catch (error) {
      setFeedback({ type: 'error', message: 'Failed to read save file!' });
      setTimeout(() => setFeedback(null), 3000);
    }

    // Reset file input
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  // Handle mode switch
  const handleModeSwitch = (newMode: DialogMode) => {
    setMode(newMode);
    setIsExportMode(newMode === 'export');
    setIsImportMode(newMode === 'import');
    setSelectedSlots(new Set());
    setFeedback(null);
  };

  // Handle keyboard shortcuts
  useEffect(() => {
    if (!isOpen) return;

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
      } else if (e.key >= '1' && e.key <= '8' && mode !== 'export' && mode !== 'import') {
        const slotId = parseInt(e.key) - 1;
        handleSlotClick(slotId);
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, mode, onClose]);

  // Reset selection when dialog opens
  useEffect(() => {
    if (isOpen) {
      setSelectedSlot(null);
      setSelectedSlots(new Set());
      setFeedback(null);
    }
  }, [isOpen]);

  // Animation variants
  const overlayVariants = {
    hidden: { opacity: 0 },
    visible: { opacity: 1 },
    exit: { opacity: 0 },
  };

  const dialogVariants = {
    hidden: { opacity: 0, scale: 0.9, y: 20 },
    visible: { 
      opacity: 1, 
      scale: 1, 
      y: 0,
      transition: { type: 'spring', stiffness: 300, damping: 25 }
    },
    exit: { 
      opacity: 0, 
      scale: 0.9, 
      y: 20,
      transition: { duration: 0.2 }
    },
  };

  const slotVariants = {
    hidden: { opacity: 0, x: -20 },
    visible: (i: number) => ({
      opacity: 1,
      x: 0,
      transition: { delay: i * 0.05, duration: 0.2 }
    }),
  };

  // Get title based on mode
  const getTitle = () => {
    switch (mode) {
      case 'save': return 'Save Game';
      case 'load': return 'Load Game';
      case 'export': return 'Export Saves';
      case 'import': return 'Import Saves';
      default: return 'Save/Load';
    }
  };

  // Count filled slots
  const filledSlotsCount = Array.from({ length: totalSlots }, (_, i) => i).filter(
    slotId => getSlotData(slotId) !== null
  ).length;

  return (
    <AnimatePresence>
      {isOpen && (
        <motion.div
          variants={overlayVariants}
          initial="hidden"
          animate="visible"
          exit="exit"
          transition={{ duration: 0.2 }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm"
          onClick={onClose}
        >
          <motion.div
            variants={dialogVariants}
            initial="hidden"
            animate="visible"
            exit="exit"
            transition={{ duration: 0.3 }}
            className="w-[90%] max-w-3xl max-h-[80vh] bg-vn-dark border border-vn-primary/30 rounded-lg overflow-hidden shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Header */}
            <div className="flex items-center justify-between px-6 py-4 bg-gradient-to-r from-vn-darker to-vn-dark border-b border-vn-primary/20">
              <h2 className="text-2xl font-display text-vn-primary">
                {getTitle()}
              </h2>
              <div className="flex items-center gap-2">
                {/* Mode tabs */}
                {!isExportMode && !isImportMode && (
                  <div className="flex gap-1 mr-4">
                    <button
                      onClick={() => handleModeSwitch('save')}
                      className={`px-3 py-1 text-sm rounded transition-colors ${
                        mode === 'save' 
                          ? 'bg-vn-primary text-vn-darker' 
                          : 'text-vn-muted hover:text-vn-primary'
                      }`}
                    >
                      Save
                    </button>
                    <button
                      onClick={() => handleModeSwitch('load')}
                      className={`px-3 py-1 text-sm rounded transition-colors ${
                        mode === 'load' 
                          ? 'bg-vn-primary text-vn-darker' 
                          : 'text-vn-muted hover:text-vn-primary'
                      }`}
                    >
                      Load
                    </button>
                  </div>
                )}
                {/* Export/Import buttons */}
                <button
                  onClick={() => handleModeSwitch('export')}
                  className={`px-3 py-1 text-sm rounded transition-colors ${
                    isExportMode 
                      ? 'bg-vn-secondary text-vn-darker' 
                      : 'text-vn-muted hover:text-vn-secondary'
                  }`}
                >
                  Export
                </button>
                <button
                  onClick={() => handleModeSwitch('import')}
                  className={`px-3 py-1 text-sm rounded transition-colors ${
                    isImportMode 
                      ? 'bg-vn-secondary text-vn-darker' 
                      : 'text-vn-muted hover:text-vn-secondary'
                  }`}
                >
                  Import
                </button>
                <button
                  onClick={onClose}
                  className="w-8 h-8 flex items-center justify-center text-vn-muted hover:text-vn-primary transition-colors ml-2"
                >
                  ✕
                </button>
              </div>
            </div>

            {/* Feedback message */}
            <AnimatePresence>
              {feedback && (
                <motion.div
                  initial={{ opacity: 0, y: -10 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -10 }}
                  className={`px-6 py-2 text-sm ${
                    feedback.type === 'success' 
                      ? 'bg-green-900/50 text-green-400' 
                      : 'bg-red-900/50 text-red-400'
                  }`}
                >
                  {feedback.message}
                </motion.div>
              )}
            </AnimatePresence>

            {/* Export mode controls */}
            {isExportMode && (
              <div className="px-6 py-3 bg-vn-darker/50 border-b border-vn-primary/10">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-4">
                    <label className="flex items-center gap-2 text-sm text-vn-muted">
                      <input
                        type="checkbox"
                        checked={selectedSlots.size === totalSlots}
                        onChange={handleSelectAll}
                        className="w-4 h-4 rounded border-vn-primary/30 bg-vn-darker text-vn-primary focus:ring-vn-primary"
                      />
                      Select All ({filledSlotsCount} filled)
                    </label>
                  </div>
                  <button
                    onClick={handleExport}
                    disabled={filledSlotsCount === 0}
                    className="px-4 py-2 bg-vn-secondary text-vn-darker rounded hover:bg-vn-secondary/80 disabled:opacity-50 disabled:cursor-not-allowed transition-colors text-sm font-medium"
                  >
                    Download JSON
                  </button>
                </div>
              </div>
            )}

            {/* Import mode controls */}
            {isImportMode && (
              <div className="px-6 py-3 bg-vn-darker/50 border-b border-vn-primary/10">
                <div className="flex items-center justify-between">
                  <p className="text-sm text-vn-muted">
                    Import save slots from a JSON file. Existing slots will be preserved.
                  </p>
                  <button
                    onClick={handleImportClick}
                    className="px-4 py-2 bg-vn-secondary text-vn-darker rounded hover:bg-vn-secondary/80 transition-colors text-sm font-medium"
                  >
                    Choose File
                  </button>
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept=".json"
                    onChange={handleFileImport}
                    className="hidden"
                  />
                </div>
              </div>
            )}

            {/* Slot Grid */}
            <div className="p-4 overflow-y-auto max-h-[60vh]">
              <div className="grid grid-cols-2 gap-3">
                {Array.from({ length: totalSlots }, (_, i) => i).map((slotId) => {
                  const slotData = getSlotData(slotId);
                  const isEmpty = !slotData;
                  const isSelected = selectedSlot === slotId;
                  const isChecked = selectedSlots.has(slotId);

                  return (
                    <motion.button
                      key={slotId}
                      variants={slotVariants}
                      custom={slotId}
                      initial="hidden"
                      animate="visible"
                      onClick={() => {
                        if (isExportMode) {
                          handleCheckboxToggle(slotId);
                        } else {
                          handleSlotClick(slotId);
                        }
                      }}
                      onMouseEnter={() => setSelectedSlot(slotId)}
                      onMouseLeave={() => setSelectedSlot(null)}
                      disabled={mode === 'load' && isEmpty}
                      className={`
                        relative p-4 text-left transition-all duration-200
                        ${isEmpty 
                          ? 'bg-vn-darker/50 border border-vn-muted/20 hover:border-vn-primary/30' 
                          : 'bg-vn-dark border border-vn-primary/20 hover:border-vn-primary hover:shadow-lg hover:shadow-vn-primary/10'
                        }
                        ${isSelected && !isEmpty ? 'border-vn-primary bg-vn-primary/5' : ''}
                        ${mode === 'load' && isEmpty ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'}
                        ${isExportMode && isChecked ? 'ring-2 ring-vn-secondary bg-vn-secondary/10' : ''}
                        rounded-lg group
                      `}
                    >
                      {/* Export checkbox */}
                      {isExportMode && !isEmpty && (
                        <div className="absolute top-2 right-2">
                          <input
                            type="checkbox"
                            checked={isChecked}
                            onChange={() => handleCheckboxToggle(slotId)}
                            onClick={(e) => e.stopPropagation()}
                            className="w-4 h-4 rounded border-vn-secondary/30 bg-vn-darker text-vn-secondary focus:ring-vn-secondary"
                          />
                        </div>
                      )}

                      {/* Slot Number */}
                      <div className="absolute top-2 left-2 text-xs font-mono text-vn-muted">
                        {String(slotId + 1).padStart(2, '0')}
                      </div>

                      {isEmpty ? (
                        /* Empty State */
                        <div className="flex items-center justify-center h-16 text-vn-muted/50">
                          <span className="text-sm">Empty</span>
                        </div>
                      ) : (
                        /* Filled State */
                        <div className="space-y-2">
                          {/* Scene Name */}
                          <div className="font-medium text-vn-text truncate pr-8">
                            {slotData?.sceneName || slotData?.sceneId || 'Unknown Scene'}
                          </div>
                          
                          {/* Timestamp & Playtime */}
                          <div className="flex items-center justify-between text-xs text-vn-muted">
                            <span>{formatTimestamp(slotData?.timestamp || '')}</span>
                            {slotData?.playtime !== undefined && slotData.playtime > 0 && (
                              <span className="text-vn-secondary">
                                {formatPlaytime(slotData.playtime)}
                              </span>
                            )}
                          </div>

                          {/* Hover indicator */}
                          <motion.div
                            initial={{ opacity: 0 }}
                            animate={{ opacity: isSelected ? 1 : 0 }}
                            className="absolute bottom-2 right-2 text-vn-primary text-xs"
                          >
                            {mode === 'save' ? 'Overwrite' : mode === 'load' ? 'Load' : isExportMode ? (isChecked ? 'Selected' : 'Click to select') : ''}
                          </motion.div>
                        </div>
                      )}
                    </motion.button>
                  );
                })}
              </div>
            </div>

            {/* Footer hint */}
            <div className="px-6 py-3 bg-vn-darker/50 border-t border-vn-primary/10 flex items-center justify-between text-xs text-vn-muted">
              {isExportMode ? (
                <>
                  <span>{selectedSlots.size} slot(s) selected</span>
                  <span>ESC to close</span>
                </>
              ) : isImportMode ? (
                <>
                  <span>Select a .json file to import</span>
                  <span>ESC to close</span>
                </>
              ) : (
                <>
                  <span>Press 1-8 to quick select</span>
                  <span>ESC to close</span>
                </>
              )}
            </div>

            {/* Saving indicator */}
            <AnimatePresence>
              {isSaving && (
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  className="absolute inset-0 flex items-center justify-center bg-black/50"
                >
                  <div className="text-vn-primary text-lg font-display">
                    Saving...
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
};
