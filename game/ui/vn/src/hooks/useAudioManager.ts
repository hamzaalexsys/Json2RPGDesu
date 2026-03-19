import { useCallback, useEffect, useRef } from 'react';
import { Howl, Howler } from 'howler';
import { useGameStore } from '../stores/gameStore';

interface AudioTrack {
  id: string;
  howl: Howl;
  type: 'bgm' | 'sfx' | 'voice';
}

/**
 * Audio Manager Hook
 * 
 * Manages all audio playback for the Visual Novel:
 * - Background music with crossfade
 * - Sound effects
 * - Voice lines (optional)
 */
export const useAudioManager = () => {
  const bgmVolume = useGameStore(state => state.bgmVolume);
  const sfxVolume = useGameStore(state => state.sfxVolume);
  const voiceVolume = useGameStore(state => state.voiceVolume);
  
  // Track refs to persist across renders
  const currentBgm = useRef<AudioTrack | null>(null);
  const sfxTracks = useRef<Map<string, AudioTrack>>(new Map());
  const voiceTrack = useRef<AudioTrack | null>(null);
  
  // Preloaded sounds
  const preloadedSounds = useRef<Map<string, Howl>>(new Map());
  
  /**
   * Initialize the audio system
   */
  const initializeAudio = useCallback(() => {
    // Set global volume
    Howler.volume(1.0);
    
    console.log('[AudioManager] Initialized');
  }, []);
  
  /**
   * Update volumes when settings change
   */
  useEffect(() => {
    if (currentBgm.current) {
      currentBgm.current.howl.volume(bgmVolume);
    }
  }, [bgmVolume]);
  
  /**
   * Preload an audio file
   */
  const preloadAudio = useCallback((src: string, type: 'bgm' | 'sfx' | 'voice' = 'sfx') => {
    if (preloadedSounds.current.has(src)) return;
    
    const howl = new Howl({
      src: [src],
      preload: true,
      volume: type === 'bgm' ? bgmVolume : type === 'voice' ? voiceVolume : sfxVolume,
      loop: type === 'bgm',
    });
    
    preloadedSounds.current.set(src, howl);
  }, [bgmVolume, sfxVolume, voiceVolume]);

  /**
   * Preload a voice file for faster playback
   */
  const preloadVoice = useCallback((src: string) => {
    preloadAudio(src, 'voice');
  }, [preloadAudio]);
  
  /**
   * Play background music with optional crossfade
   */
  const playBGM = useCallback((src: string, fadeIn: number = 1000) => {
    // If same BGM is already playing, do nothing
    if (currentBgm.current?.id === src) return;
    
    // Fade out current BGM
    if (currentBgm.current) {
      const oldBgm = currentBgm.current;
      oldBgm.howl.fade(bgmVolume, 0, fadeIn);
      setTimeout(() => {
        oldBgm.howl.stop();
        oldBgm.howl.unload();
      }, fadeIn);
    }
    
    // Get preloaded or create new
    let howl = preloadedSounds.current.get(src);
    if (!howl) {
      howl = new Howl({
        src: [src],
        loop: true,
        volume: 0,
      });
    } else {
      howl.volume(0);
    }
    
    // Play and fade in
    howl.play();
    howl.fade(0, bgmVolume, fadeIn);
    
    currentBgm.current = {
      id: src,
      howl,
      type: 'bgm',
    };
    
    console.log('[AudioManager] Playing BGM:', src);
  }, [bgmVolume]);
  
  /**
   * Stop background music with fade out
   */
  const stopBGM = useCallback((fadeOut: number = 1000) => {
    if (!currentBgm.current) return;
    
    const bgm = currentBgm.current;
    bgm.howl.fade(bgmVolume, 0, fadeOut);
    setTimeout(() => {
      bgm.howl.stop();
    }, fadeOut);
    
    currentBgm.current = null;
    console.log('[AudioManager] Stopped BGM');
  }, [bgmVolume]);
  
  /**
   * Play a sound effect
   */
  const playSFX = useCallback((src: string, volume?: number) => {
    // Get preloaded or create new
    let howl = preloadedSounds.current.get(src);
    if (!howl) {
      howl = new Howl({
        src: [src],
        volume: volume ?? sfxVolume,
      });
    }
    
    howl.volume(volume ?? sfxVolume);
    howl.play();
    
    console.log('[AudioManager] Playing SFX:', src);
  }, [sfxVolume]);
  
  /**
   * Play voice line (stops any currently playing voice)
   */
  const playVoice = useCallback((src: string) => {
    // Stop current voice
    if (voiceTrack.current) {
      voiceTrack.current.howl.stop();
    }
    
    const howl = new Howl({
      src: [src],
      volume: voiceVolume,
      onend: () => {
        voiceTrack.current = null;
      },
    });
    
    howl.play();
    voiceTrack.current = {
      id: src,
      howl,
      type: 'voice',
    };
    
    console.log('[AudioManager] Playing voice:', src);
  }, [voiceVolume]);
  
  /**
   * Stop voice playback
   */
  const stopVoice = useCallback(() => {
    if (voiceTrack.current) {
      voiceTrack.current.howl.stop();
      voiceTrack.current = null;
    }
  }, []);
  
  /**
   * Play ambient sound loop
   */
  const playAmbient = useCallback((src: string, volume: number = 0.3) => {
    const id = `ambient_${src}`;
    
    // Check if already playing
    if (sfxTracks.current.has(id)) return;
    
    const howl = new Howl({
      src: [src],
      loop: true,
      volume: volume * sfxVolume,
    });
    
    howl.play();
    sfxTracks.current.set(id, { id, howl, type: 'sfx' });
    
    console.log('[AudioManager] Playing ambient:', src);
  }, [sfxVolume]);
  
  /**
   * Stop ambient sound
   */
  const stopAmbient = useCallback((src: string, fadeOut: number = 500) => {
    const id = `ambient_${src}`;
    const track = sfxTracks.current.get(id);
    
    if (track) {
      track.howl.fade(track.howl.volume(), 0, fadeOut);
      setTimeout(() => {
        track.howl.stop();
        track.howl.unload();
        sfxTracks.current.delete(id);
      }, fadeOut);
    }
  }, []);
  
  /**
   * Stop all audio
   */
  const stopAll = useCallback(() => {
    stopBGM(500);
    stopVoice();
    
    // Stop all ambient sounds
    sfxTracks.current.forEach(track => {
      track.howl.stop();
      track.howl.unload();
    });
    sfxTracks.current.clear();
    
    console.log('[AudioManager] Stopped all audio');
  }, [stopBGM, stopVoice]);
  
  /**
   * Cleanup on unmount
   */
  useEffect(() => {
    return () => {
      stopAll();
      preloadedSounds.current.forEach(howl => howl.unload());
      preloadedSounds.current.clear();
    };
  }, [stopAll]);
  
  return {
    initializeAudio,
    preloadAudio,
    playBGM,
    stopBGM,
    playSFX,
    playVoice,
    stopVoice,
    playAmbient,
    stopAmbient,
    stopAll,
  };
};

export default useAudioManager;

