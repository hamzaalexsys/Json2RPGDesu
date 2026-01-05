"""
Scene Integrator - Links room, dialogue, and combat scenes together.

This is the critical missing component that ensures all scenes
are connected in the story graph.
"""

import logging
from typing import Dict, List, Any, Optional, Set, Tuple
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class LinkingInfo:
    """Information needed to link scenes together."""
    # Map of location_id -> first scene ID for that location
    location_to_first_scene: Dict[str, str] = field(default_factory=dict)
    
    # Map of npc_id -> entry dialogue scene ID
    npc_to_entry_dialogue: Dict[str, str] = field(default_factory=dict)
    
    # Map of enemy_id -> combat encounter scene/choice info
    enemy_to_combat: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    
    # Map of location_id -> list of NPC IDs at that location
    location_npcs: Dict[str, List[str]] = field(default_factory=dict)
    
    # Map of location_id -> list of enemy IDs at that location
    location_enemies: Dict[str, List[str]] = field(default_factory=dict)
    
    # Map of npc_id -> location_id where they are
    npc_locations: Dict[str, str] = field(default_factory=dict)
    
    # Map of enemy_id -> location_id where they are
    enemy_locations: Dict[str, str] = field(default_factory=dict)


class SceneIntegrator:
    """
    Integrates room, dialogue, and combat scenes together.
    
    The key problem this solves:
    - Room Builder creates location scenes
    - NPC Spawner creates dialogue scenes  
    - Combat Designer creates combat/victory/defeat scenes
    BUT they are not connected to each other!
    
    This integrator:
    1. Injects "Talk to NPC" choices into room scenes
    2. Ensures dialogue scenes return to correct room scenes
    3. Injects combat choices into room scenes where enemies are
    4. Links victory/defeat scenes properly
    
    Example:
        integrator = SceneIntegrator()
        
        # After all scenes are generated:
        integrated_scenes = integrator.integrate(
            scenes=all_scenes,
            linking_info=linking_info
        )
    """
    
    def __init__(self):
        """Initialize the integrator."""
        self.stats = {
            "npc_choices_added": 0,
            "combat_choices_added": 0,
            "return_links_fixed": 0,
            "dangling_refs_fixed": 0
        }
    
    def integrate(
        self,
        scenes: Dict[str, Any],
        linking_info: LinkingInfo,
        entity_names: Optional[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        """
        Integrate all scenes together.
        
        Args:
            scenes: All generated scenes
            linking_info: Information about how to link scenes
            entity_names: Optional map of entity_id -> display name
            
        Returns:
            Integrated scenes dictionary
        """
        self.stats = {
            "npc_choices_added": 0,
            "combat_choices_added": 0,
            "return_links_fixed": 0,
            "dangling_refs_fixed": 0
        }
        
        result = dict(scenes)
        entity_names = entity_names or {}
        
        logger.info("Starting scene integration...")
        logger.debug(f"  Scenes: {len(result)}")
        logger.debug(f"  Location->Scene mappings: {len(linking_info.location_to_first_scene)}")
        logger.debug(f"  NPC->Dialogue mappings: {len(linking_info.npc_to_entry_dialogue)}")
        logger.debug(f"  Enemy->Combat mappings: {len(linking_info.enemy_to_combat)}")
        
        # Step 1: Inject NPC dialogue choices into room scenes
        result = self._inject_npc_choices(result, linking_info, entity_names)
        
        # Step 2: Inject combat choices into room scenes
        result = self._inject_combat_choices(result, linking_info, entity_names)
        
        # Step 3: Fix dialogue scene return links
        result = self._fix_dialogue_returns(result, linking_info)
        
        # Step 4: Fix combat scene links (victory/defeat)
        result = self._fix_combat_links(result, linking_info)
        
        # Step 5: Fix any remaining dangling references
        result = self._fix_dangling_references(result)
        
        logger.info(f"Scene integration complete:")
        logger.info(f"  - NPC choices added: {self.stats['npc_choices_added']}")
        logger.info(f"  - Combat choices added: {self.stats['combat_choices_added']}")
        logger.info(f"  - Return links fixed: {self.stats['return_links_fixed']}")
        logger.info(f"  - Dangling refs fixed: {self.stats['dangling_refs_fixed']}")
        
        return result
    
    def _inject_npc_choices(
        self,
        scenes: Dict[str, Any],
        linking_info: LinkingInfo,
        entity_names: Dict[str, str]
    ) -> Dict[str, Any]:
        """
        Inject "Talk to NPC" choices into room scenes.
        
        For each location that has NPCs, add choices to talk to them.
        """
        for location_id, npc_ids in linking_info.location_npcs.items():
            # Get the main scene for this location
            main_scene_id = linking_info.location_to_first_scene.get(location_id)
            
            if not main_scene_id or main_scene_id not in scenes:
                logger.debug(f"No main scene for location {location_id}, skipping NPC injection")
                continue
            
            scene = scenes[main_scene_id]
            if not isinstance(scene, dict):
                continue
            
            if "choices" not in scene:
                scene["choices"] = []
            
            for npc_id in npc_ids:
                # Get the entry dialogue scene for this NPC
                dialogue_scene_id = linking_info.npc_to_entry_dialogue.get(npc_id)
                
                if not dialogue_scene_id or dialogue_scene_id not in scenes:
                    logger.debug(f"No dialogue scene for NPC {npc_id}, skipping")
                    continue
                
                # Check if a choice to talk to this NPC already exists
                npc_name = entity_names.get(npc_id, npc_id.replace("_", " ").title())
                already_exists = any(
                    npc_name.lower() in choice.get("text", "").lower() or
                    dialogue_scene_id == choice.get("next_scene")
                    for choice in scene.get("choices", [])
                )
                
                if already_exists:
                    continue
                
                # Add the "Talk to NPC" choice
                talk_choice = {
                    "text": f"Talk to {npc_name}",
                    "next_scene": dialogue_scene_id
                }
                
                # Insert before "continue" or "leave" type choices
                insert_idx = len(scene["choices"])
                for i, choice in enumerate(scene["choices"]):
                    choice_text = choice.get("text", "").lower()
                    if any(word in choice_text for word in ["continue", "leave", "go back", "return"]):
                        insert_idx = i
                        break
                
                scene["choices"].insert(insert_idx, talk_choice)
                self.stats["npc_choices_added"] += 1
                logger.debug(f"Added 'Talk to {npc_name}' choice to {main_scene_id}")
        
        return scenes
    
    def _inject_combat_choices(
        self,
        scenes: Dict[str, Any],
        linking_info: LinkingInfo,
        entity_names: Dict[str, str]
    ) -> Dict[str, Any]:
        """
        Inject combat choices into room scenes where enemies are.
        
        This adds choices like "Fight the Wolf!" that trigger combat.
        """
        for location_id, enemy_ids in linking_info.location_enemies.items():
            # Get the main scene for this location
            main_scene_id = linking_info.location_to_first_scene.get(location_id)
            
            if not main_scene_id or main_scene_id not in scenes:
                logger.debug(f"No main scene for location {location_id}, skipping combat injection")
                continue
            
            scene = scenes[main_scene_id]
            if not isinstance(scene, dict):
                continue
            
            if "choices" not in scene:
                scene["choices"] = []
            
            for enemy_id in enemy_ids:
                # Get combat info for this enemy
                combat_info = linking_info.enemy_to_combat.get(enemy_id, {})
                
                if not combat_info:
                    logger.debug(f"No combat info for enemy {enemy_id}, skipping")
                    continue
                
                enemy_name = entity_names.get(enemy_id, enemy_id.replace("_", " ").title())
                
                # Check if a combat choice already exists
                already_exists = any(
                    "combat" in choice or
                    enemy_name.lower() in choice.get("text", "").lower()
                    for choice in scene.get("choices", [])
                )
                
                if already_exists:
                    continue
                
                # Create combat choice
                combat_choice = {
                    "text": combat_info.get("trigger_text", f"Fight the {enemy_name}!"),
                    "combat": combat_info.get("combat_stats", {
                        "name": enemy_name,
                        "health": 50,
                        "attack": 10,
                        "defense": 5,
                        "color": "red"
                    }),
                    "success": combat_info.get("victory_scene", f"victory_{enemy_id}"),
                    "failure": combat_info.get("defeat_scene", f"defeat_{enemy_id}")
                }
                
                # Insert near the beginning (combat is usually important)
                scene["choices"].insert(0, combat_choice)
                self.stats["combat_choices_added"] += 1
                logger.debug(f"Added combat choice for {enemy_name} to {main_scene_id}")
        
        return scenes
    
    def _fix_dialogue_returns(
        self,
        scenes: Dict[str, Any],
        linking_info: LinkingInfo
    ) -> Dict[str, Any]:
        """
        Fix dialogue scene return links to go back to correct room scenes.
        
        Dialogue scenes should return to the room scene where the NPC is.
        """
        for npc_id, dialogue_scene_id in linking_info.npc_to_entry_dialogue.items():
            # Get the location of this NPC
            location_id = linking_info.npc_locations.get(npc_id)
            if not location_id:
                continue
            
            # Get the return scene (main scene for the location)
            return_scene_id = linking_info.location_to_first_scene.get(location_id)
            if not return_scene_id:
                continue
            
            # Fix all dialogue scenes for this NPC
            for scene_id, scene in scenes.items():
                if not isinstance(scene, dict):
                    continue
                
                # Check if this is a dialogue scene for this NPC
                if not scene_id.startswith(f"dialogue_{npc_id}"):
                    continue
                
                # Fix return choices
                for choice in scene.get("choices", []):
                    choice_text = choice.get("text", "").lower()
                    next_scene = choice.get("next_scene", "")
                    
                    # If it's a return/goodbye choice pointing to wrong place
                    if any(word in choice_text for word in ["end conversation", "goodbye", "leave", "back"]):
                        if next_scene != return_scene_id:
                            choice["next_scene"] = return_scene_id
                            self.stats["return_links_fixed"] += 1
                            logger.debug(f"Fixed return link in {scene_id}: {next_scene} -> {return_scene_id}")
        
        return scenes
    
    def _fix_combat_links(
        self,
        scenes: Dict[str, Any],
        linking_info: LinkingInfo
    ) -> Dict[str, Any]:
        """
        Fix victory and defeat scene links.
        
        Victory should lead to continued exploration.
        Defeat should allow retry or alternate path.
        """
        for enemy_id, combat_info in linking_info.enemy_to_combat.items():
            victory_scene_id = combat_info.get("victory_scene", f"victory_{enemy_id}")
            defeat_scene_id = combat_info.get("defeat_scene", f"defeat_{enemy_id}")
            
            # Get the location of this enemy
            location_id = linking_info.enemy_locations.get(enemy_id)
            if not location_id:
                continue
            
            # Get the return scene
            return_scene_id = linking_info.location_to_first_scene.get(location_id, "end")
            
            # Fix victory scene
            if victory_scene_id in scenes:
                victory_scene = scenes[victory_scene_id]
                if isinstance(victory_scene, dict):
                    for choice in victory_scene.get("choices", []):
                        if choice.get("next_scene") == "end" or not choice.get("next_scene"):
                            # Find a better destination than "end"
                            better_dest = self._find_continuation_scene(
                                scenes, location_id, linking_info
                            )
                            if better_dest:
                                choice["next_scene"] = better_dest
                                self.stats["return_links_fixed"] += 1
            
            # Fix defeat scene
            if defeat_scene_id in scenes:
                defeat_scene = scenes[defeat_scene_id]
                if isinstance(defeat_scene, dict):
                    for choice in defeat_scene.get("choices", []):
                        if choice.get("next_scene") == "end":
                            # Retry should go back to the combat location
                            if "retry" in choice.get("text", "").lower():
                                choice["next_scene"] = return_scene_id
                                self.stats["return_links_fixed"] += 1
        
        return scenes
    
    def _find_continuation_scene(
        self,
        scenes: Dict[str, Any],
        current_location_id: str,
        linking_info: LinkingInfo
    ) -> Optional[str]:
        """
        Find a scene to continue to after victory.
        
        Looks for connected locations or progression scenes.
        """
        # First, try to find the current location's scene
        current_scene = linking_info.location_to_first_scene.get(current_location_id)
        if current_scene and current_scene in scenes:
            return current_scene
        
        # Try to find any valid scene
        for scene_id in scenes:
            if scene_id not in ["config", "start", "end"]:
                return scene_id
        
        return None
    
    def _fix_dangling_references(
        self,
        scenes: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Fix any remaining dangling scene references.
        
        Any reference to a non-existent scene is redirected to a valid scene.
        """
        valid_scene_ids = set(scenes.keys()) | {"start", "end"}
        
        for scene_id, scene in scenes.items():
            if scene_id == "config" or not isinstance(scene, dict):
                continue
            
            for choice in scene.get("choices", []):
                # Check next_scene
                next_scene = choice.get("next_scene", "")
                if next_scene and next_scene not in valid_scene_ids:
                    # Try to find a close match
                    new_target = self._find_similar_scene(next_scene, valid_scene_ids)
                    choice["next_scene"] = new_target
                    self.stats["dangling_refs_fixed"] += 1
                    logger.debug(f"Fixed dangling ref in {scene_id}: {next_scene} -> {new_target}")
                
                # Check success/failure for combat
                for key in ["success", "failure"]:
                    target = choice.get(key, "")
                    if target and target not in valid_scene_ids:
                        new_target = self._find_similar_scene(target, valid_scene_ids)
                        choice[key] = new_target
                        self.stats["dangling_refs_fixed"] += 1
        
        return scenes
    
    def _find_similar_scene(
        self,
        target: str,
        valid_ids: Set[str]
    ) -> str:
        """
        Find a similar scene ID or return 'end' as fallback.
        """
        # Try prefix match
        prefix = target.rsplit("_", 1)[0] if "_" in target else target
        for valid_id in valid_ids:
            if valid_id.startswith(prefix) and valid_id not in ["config", "start"]:
                return valid_id
        
        # Try to find any scene with similar words
        target_words = set(target.lower().split("_"))
        for valid_id in valid_ids:
            valid_words = set(valid_id.lower().split("_"))
            if target_words & valid_words:  # Any common words
                if valid_id not in ["config", "start"]:
                    return valid_id
        
        return "end"
    
    @staticmethod
    def build_linking_info(
        scenes: Dict[str, Any],
        ontology: Dict[str, Any],
        relationships: List[Dict[str, Any]]
    ) -> LinkingInfo:
        """
        Build LinkingInfo from generated scenes and ontology.
        
        Args:
            scenes: All generated scenes
            ontology: Ontology with entities
            relationships: Entity relationships
            
        Returns:
            LinkingInfo for integration
        """
        info = LinkingInfo()
        
        entities = ontology.get("entities", [])
        
        # Build entity lookup by type
        locations = [e for e in entities if e.get("type") == "location"]
        characters = [e for e in entities if e.get("type") == "character"]
        enemies = [e for e in entities if e.get("type") == "enemy"]
        
        # Map locations to their first scene
        for location in locations:
            loc_id = location.get("id", "")
            
            # Find scenes for this location
            for scene_id in scenes:
                if scene_id.startswith(loc_id) and scene_id not in ["config"]:
                    info.location_to_first_scene[loc_id] = scene_id
                    break
        
        # Map NPCs to their dialogue entry scenes
        for character in characters:
            char_id = character.get("id", "")
            
            # Find dialogue scenes for this character
            dialogue_prefix = f"dialogue_{char_id}"
            for scene_id in scenes:
                if scene_id.startswith(dialogue_prefix):
                    info.npc_to_entry_dialogue[char_id] = scene_id
                    break
        
        # Map enemies to combat info
        for enemy in enemies:
            enemy_id = enemy.get("id", "")
            enemy_name = enemy.get("name", enemy_id)
            
            # Find victory/defeat scenes
            victory_scene = f"victory_{enemy_id}"
            defeat_scene = f"defeat_{enemy_id}"
            
            # Check if scenes exist
            if victory_scene not in scenes:
                # Try alternate naming
                for scene_id in scenes:
                    if scene_id.startswith("victory_") and enemy_id in scene_id:
                        victory_scene = scene_id
                        break
            
            if defeat_scene not in scenes:
                for scene_id in scenes:
                    if scene_id.startswith("defeat_") and enemy_id in scene_id:
                        defeat_scene = scene_id
                        break
            
            info.enemy_to_combat[enemy_id] = {
                "trigger_text": f"Fight the {enemy_name}!",
                "combat_stats": enemy.get("properties", {}).get("combat_stats", {
                    "name": enemy_name,
                    "health": 50,
                    "attack": 10,
                    "defense": 5,
                    "color": "red"
                }),
                "victory_scene": victory_scene,
                "defeat_scene": defeat_scene
            }
        
        # Build location -> NPCs/enemies mappings from relationships
        for rel in relationships:
            if rel.get("type") == "located_at":
                source_id = rel.get("source", "")
                target_id = rel.get("target", "")  # target is the location
                
                # Check if source is a character
                source_entity = next((e for e in entities if e.get("id") == source_id), None)
                if source_entity:
                    entity_type = source_entity.get("type")
                    
                    if entity_type == "character":
                        if target_id not in info.location_npcs:
                            info.location_npcs[target_id] = []
                        if source_id not in info.location_npcs[target_id]:
                            info.location_npcs[target_id].append(source_id)
                        info.npc_locations[source_id] = target_id
                    
                    elif entity_type == "enemy":
                        if target_id not in info.location_enemies:
                            info.location_enemies[target_id] = []
                        if source_id not in info.location_enemies[target_id]:
                            info.location_enemies[target_id].append(source_id)
                        info.enemy_locations[source_id] = target_id
        
        return info


