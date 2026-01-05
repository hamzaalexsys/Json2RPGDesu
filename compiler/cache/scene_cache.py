"""
Scene Cache for Incremental Generation.

Caches successfully generated scenes to avoid re-generating them
when a compilation fails partway through or when making minor changes.
"""

import json
import hashlib
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class CacheEntry:
    """A single cache entry for a scene."""
    scene_id: str
    content_hash: str
    scene_data: Dict[str, Any]
    created_at: str
    dependencies: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'scene_id': self.scene_id,
            'content_hash': self.content_hash,
            'scene_data': self.scene_data,
            'created_at': self.created_at,
            'dependencies': self.dependencies
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'CacheEntry':
        return cls(
            scene_id=data['scene_id'],
            content_hash=data['content_hash'],
            scene_data=data['scene_data'],
            created_at=data['created_at'],
            dependencies=data.get('dependencies', [])
        )


class SceneCache:
    """
    Cache for generated scenes with content-based invalidation.
    
    Scenes are cached based on a hash of their inputs (location data,
    context, related entities). If inputs haven't changed, the cached
    scene can be reused.
    
    Example:
        cache = SceneCache(cache_dir)
        
        # Check for cached scene
        content_hash = cache.compute_content_hash(location, context)
        cached = cache.get_scene("forest_clearing", content_hash)
        
        if cached:
            scene = cached
        else:
            scene = await generate_scene(location, context)
            cache.save_scene("forest_clearing", content_hash, scene)
    """
    
    def __init__(self, cache_dir: Path):
        """
        Initialize the scene cache.
        
        Args:
            cache_dir: Directory to store cache files
        """
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        self._cache_file = self.cache_dir / "scene_cache.json"
        self._cache: Dict[str, CacheEntry] = {}
        
        self._load_cache()
    
    def _load_cache(self) -> None:
        """Load cache from disk."""
        if self._cache_file.exists():
            try:
                with open(self._cache_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                for scene_id, entry_data in data.items():
                    self._cache[scene_id] = CacheEntry.from_dict(entry_data)
                
                logger.info(f"Loaded {len(self._cache)} cached scenes")
            except Exception as e:
                logger.warning(f"Failed to load scene cache: {e}")
                self._cache = {}
    
    def _save_cache(self) -> None:
        """Persist cache to disk."""
        try:
            data = {
                scene_id: entry.to_dict()
                for scene_id, entry in self._cache.items()
            }
            
            # Atomic write
            temp_file = self._cache_file.with_suffix('.tmp')
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            temp_file.replace(self._cache_file)
        except Exception as e:
            logger.warning(f"Failed to save scene cache: {e}")
    
    def compute_content_hash(
        self,
        location: Dict[str, Any],
        context: Dict[str, Any],
        related_entities: Optional[List[Dict[str, Any]]] = None
    ) -> str:
        """
        Compute a content hash for cache key generation.
        
        Args:
            location: Location data for the scene
            context: Quest/narrative context
            related_entities: Related NPCs, enemies, items
            
        Returns:
            SHA256 hash of the inputs
        """
        hash_input = {
            'location': {
                'id': location.get('id', ''),
                'name': location.get('name', ''),
                'description': location.get('description', ''),
                'type': location.get('type', '')
            },
            'context': {
                'chapter_id': context.get('chapter_id', ''),
                'quest_step_id': context.get('quest_step_id', ''),
                'objectives': context.get('objectives', [])
            },
            'entities': sorted([
                e.get('id', '') for e in (related_entities or [])
            ])
        }
        
        hash_str = json.dumps(hash_input, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(hash_str.encode('utf-8')).hexdigest()[:16]
    
    def get_scene(self, scene_id: str, content_hash: str) -> Optional[Dict[str, Any]]:
        """
        Get a cached scene if content hash matches.
        
        Args:
            scene_id: ID of the scene to retrieve
            content_hash: Expected content hash
            
        Returns:
            Cached scene data if valid, None otherwise
        """
        entry = self._cache.get(scene_id)
        
        if entry and entry.content_hash == content_hash:
            logger.debug(f"Cache hit for scene: {scene_id}")
            return entry.scene_data
        
        if entry:
            logger.debug(f"Cache miss (hash mismatch) for scene: {scene_id}")
        else:
            logger.debug(f"Cache miss (not found) for scene: {scene_id}")
        
        return None
    
    def save_scene(
        self,
        scene_id: str,
        content_hash: str,
        scene_data: Dict[str, Any],
        dependencies: Optional[List[str]] = None
    ) -> None:
        """
        Cache a generated scene.
        
        Args:
            scene_id: ID of the scene
            content_hash: Hash of inputs used to generate scene
            scene_data: The generated scene data
            dependencies: IDs of scenes this scene depends on
        """
        entry = CacheEntry(
            scene_id=scene_id,
            content_hash=content_hash,
            scene_data=scene_data,
            created_at=datetime.now().isoformat(),
            dependencies=dependencies or []
        )
        
        self._cache[scene_id] = entry
        self._save_cache()
        
        logger.debug(f"Cached scene: {scene_id}")
    
    def invalidate(self, scene_id: str) -> None:
        """
        Remove a cached scene.
        
        Args:
            scene_id: ID of the scene to invalidate
        """
        if scene_id in self._cache:
            del self._cache[scene_id]
            self._save_cache()
            logger.debug(f"Invalidated scene cache: {scene_id}")
    
    def invalidate_dependents(self, scene_id: str) -> int:
        """
        Invalidate all scenes that depend on the given scene.
        
        Args:
            scene_id: ID of the scene whose dependents should be invalidated
            
        Returns:
            Number of scenes invalidated
        """
        to_invalidate = []
        
        for cached_id, entry in self._cache.items():
            if scene_id in entry.dependencies:
                to_invalidate.append(cached_id)
        
        for cached_id in to_invalidate:
            del self._cache[cached_id]
        
        if to_invalidate:
            self._save_cache()
            logger.debug(f"Invalidated {len(to_invalidate)} dependent scenes")
        
        return len(to_invalidate)
    
    def clear(self) -> None:
        """Clear all cached scenes."""
        self._cache.clear()
        if self._cache_file.exists():
            self._cache_file.unlink()
        logger.info("Scene cache cleared")
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics.
        
        Returns:
            Dictionary with cache stats
        """
        return {
            'cached_scenes': len(self._cache),
            'scene_ids': list(self._cache.keys()),
            'cache_file': str(self._cache_file),
            'cache_file_exists': self._cache_file.exists()
        }
    
    def validate_cached_scene(
        self,
        scene_id: str,
        current_hash: str,
        available_entities: set
    ) -> bool:
        """
        Validate that a cached scene is still usable.
        
        Checks:
        - Hash matches
        - Referenced entities still exist
        
        Args:
            scene_id: ID of scene to validate
            current_hash: Current content hash for the scene
            available_entities: Set of currently available entity IDs
            
        Returns:
            True if cache entry is valid
        """
        entry = self._cache.get(scene_id)
        
        if not entry:
            return False
        
        if entry.content_hash != current_hash:
            return False
        
        # Check that any referenced entities still exist
        scene_data = entry.scene_data
        
        # Check NPCs
        for npc in scene_data.get('npcs', []):
            npc_id = npc if isinstance(npc, str) else npc.get('id', '')
            if npc_id and npc_id not in available_entities:
                logger.debug(f"Cache invalid: NPC {npc_id} no longer exists")
                return False
        
        # Check enemies
        for enemy in scene_data.get('enemies', []):
            enemy_id = enemy if isinstance(enemy, str) else enemy.get('id', '')
            if enemy_id and enemy_id not in available_entities:
                logger.debug(f"Cache invalid: Enemy {enemy_id} no longer exists")
                return False
        
        return True
