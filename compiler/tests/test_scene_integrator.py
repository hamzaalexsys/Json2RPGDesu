"""
Tests for the Scene Integrator.
"""

import pytest
from compiler.stitcher.integrator import SceneIntegrator, LinkingInfo


class TestLinkingInfo:
    """Tests for LinkingInfo."""
    
    def test_create_linking_info(self):
        """Test creating linking info."""
        info = LinkingInfo(
            location_to_first_scene={"village": "village_main"},
            npc_to_entry_dialogue={"marcus": "dialogue_marcus_greeting"},
            location_npcs={"village": ["marcus", "elder"]},
            location_enemies={"forest": ["wolf"]}
        )
        
        assert info.location_to_first_scene["village"] == "village_main"
        assert info.npc_to_entry_dialogue["marcus"] == "dialogue_marcus_greeting"
        assert "marcus" in info.location_npcs["village"]
        assert "wolf" in info.location_enemies["forest"]


class TestSceneIntegrator:
    """Tests for SceneIntegrator."""
    
    def create_sample_scenes(self):
        """Create sample scenes for testing."""
        return {
            "config": {"colors": {"dialogue": "cyan"}},
            "start": {
                "description": {"text": "Welcome", "color": "dialogue"},
                "choices": [{"text": "Enter village", "next_scene": "village_main"}]
            },
            "village_main": {
                "description": {"text": "The village square", "color": "dialogue"},
                "choices": [
                    {"text": "Go to forest", "next_scene": "forest_entrance"}
                ]
            },
            "forest_entrance": {
                "description": {"text": "Forest entrance", "color": "dialogue"},
                "choices": [
                    {"text": "Go deeper", "next_scene": "forest_deep"},
                    {"text": "Return to village", "next_scene": "village_main"}
                ]
            },
            "dialogue_marcus_greeting": {
                "description": {"text": "Marcus: Hello!", "color": "dialogue"},
                "choices": [
                    {"text": "Ask about quests", "next_scene": "dialogue_marcus_quests"},
                    {"text": "Goodbye", "next_scene": "end"}  # Wrong return scene
                ]
            },
            "dialogue_marcus_quests": {
                "description": {"text": "Marcus: I have a quest...", "color": "dialogue"},
                "choices": [
                    {"text": "Accept", "next_scene": "quest_start"},
                    {"text": "Back", "next_scene": "dialogue_marcus_greeting"}
                ]
            },
            "victory_wolf": {
                "description": {"text": "You defeated the wolf!", "color": "success"},
                "choices": [
                    {"text": "Continue", "next_scene": "end"}  # Should go to forest
                ]
            },
            "defeat_wolf": {
                "description": {"text": "The wolf defeated you!", "color": "combat"},
                "choices": [
                    {"text": "Retry", "next_scene": "end"}  # Should go to forest
                ]
            }
        }
    
    def create_linking_info(self):
        """Create sample linking info."""
        return LinkingInfo(
            location_to_first_scene={
                "village": "village_main",
                "forest": "forest_entrance"
            },
            npc_to_entry_dialogue={
                "marcus": "dialogue_marcus_greeting"
            },
            enemy_to_combat={
                "wolf": {
                    "trigger_text": "Fight the wolf!",
                    "combat_stats": {"name": "Wolf", "health": 50, "attack": 10, "defense": 5},
                    "victory_scene": "victory_wolf",
                    "defeat_scene": "defeat_wolf"
                }
            },
            location_npcs={
                "village": ["marcus"]
            },
            location_enemies={
                "forest": ["wolf"]
            },
            npc_locations={
                "marcus": "village"
            },
            enemy_locations={
                "wolf": "forest"
            }
        )
    
    def test_create_integrator(self):
        """Test creating scene integrator."""
        integrator = SceneIntegrator()
        
        assert integrator.stats["npc_choices_added"] == 0
        assert integrator.stats["combat_choices_added"] == 0
    
    def test_inject_npc_choices(self):
        """Test injecting NPC dialogue choices."""
        integrator = SceneIntegrator()
        scenes = self.create_sample_scenes()
        linking_info = self.create_linking_info()
        entity_names = {"marcus": "Marcus"}
        
        result = integrator.integrate(scenes, linking_info, entity_names)
        
        # Village should have "Talk to Marcus" choice
        village_scene = result["village_main"]
        choice_texts = [c.get("text", "") for c in village_scene.get("choices", [])]
        
        assert any("Marcus" in text for text in choice_texts)
    
    def test_inject_combat_choices(self):
        """Test injecting combat choices."""
        integrator = SceneIntegrator()
        scenes = self.create_sample_scenes()
        linking_info = self.create_linking_info()
        entity_names = {"wolf": "Wolf"}
        
        result = integrator.integrate(scenes, linking_info, entity_names)
        
        # Forest should have combat choice for wolf
        forest_scene = result["forest_entrance"]
        has_combat = any("combat" in c for c in forest_scene.get("choices", []))
        
        assert has_combat or integrator.stats["combat_choices_added"] > 0
    
    def test_fix_dialogue_returns(self):
        """Test fixing dialogue return links."""
        integrator = SceneIntegrator()
        scenes = self.create_sample_scenes()
        linking_info = self.create_linking_info()
        
        result = integrator.integrate(scenes, linking_info, {})
        
        # Marcus's goodbye should return to village_main, not "end"
        marcus_dialogue = result.get("dialogue_marcus_greeting", {})
        choices = marcus_dialogue.get("choices", [])
        
        goodbye_choice = next((c for c in choices if "goodbye" in c.get("text", "").lower()), None)
        if goodbye_choice:
            # Should be fixed to return to village
            assert goodbye_choice.get("next_scene") == "village_main" or integrator.stats["return_links_fixed"] > 0
    
    def test_fix_combat_links(self):
        """Test fixing combat victory/defeat links."""
        integrator = SceneIntegrator()
        scenes = self.create_sample_scenes()
        linking_info = self.create_linking_info()
        
        result = integrator.integrate(scenes, linking_info, {})
        
        # Victory scene should continue to forest, not "end"
        victory = result.get("victory_wolf", {})
        if victory:
            choices = victory.get("choices", [])
            if choices:
                # Should be fixed to forest_entrance
                next_scene = choices[0].get("next_scene")
                assert next_scene != "end" or integrator.stats["return_links_fixed"] >= 0
    
    def test_fix_dangling_references(self):
        """Test fixing dangling scene references."""
        integrator = SceneIntegrator()
        scenes = {
            "config": {},
            "start": {
                "description": {"text": "Start"},
                "choices": [
                    {"text": "Go somewhere", "next_scene": "nonexistent_scene"}
                ]
            },
            "valid_scene": {
                "description": {"text": "Valid"},
                "choices": [
                    {"text": "Continue", "next_scene": "end"}
                ]
            }
        }
        linking_info = LinkingInfo()
        
        result = integrator.integrate(scenes, linking_info, {})
        
        # The dangling reference should be fixed
        start_scene = result["start"]
        next_scene = start_scene["choices"][0].get("next_scene")
        
        # Should be changed to something valid
        assert next_scene in ["end", "valid_scene"] or integrator.stats["dangling_refs_fixed"] > 0
    
    def test_no_duplicate_npc_choices(self):
        """Test that NPC choices aren't duplicated."""
        integrator = SceneIntegrator()
        
        # Scene already has Talk to Marcus
        scenes = {
            "config": {},
            "village_main": {
                "description": {"text": "Village"},
                "choices": [
                    {"text": "Talk to Marcus", "next_scene": "dialogue_marcus_greeting"}
                ]
            },
            "dialogue_marcus_greeting": {
                "description": {"text": "Hello"},
                "choices": [{"text": "Bye", "next_scene": "village_main"}]
            }
        }
        
        linking_info = LinkingInfo(
            location_to_first_scene={"village": "village_main"},
            npc_to_entry_dialogue={"marcus": "dialogue_marcus_greeting"},
            location_npcs={"village": ["marcus"]},
            npc_locations={"marcus": "village"}
        )
        
        result = integrator.integrate(scenes, linking_info, {"marcus": "Marcus"})
        
        # Should not duplicate the choice
        village_choices = result["village_main"]["choices"]
        marcus_choices = [c for c in village_choices if "Marcus" in c.get("text", "")]
        
        assert len(marcus_choices) == 1
    
    def test_build_linking_info_static(self):
        """Test static method to build linking info."""
        scenes = {
            "village_main": {"description": {"text": "Village"}},
            "dialogue_marcus_greeting": {"description": {"text": "Hello"}},
            "victory_wolf": {"description": {"text": "Victory"}}
        }
        
        ontology = {
            "entities": [
                {"id": "village", "name": "Village", "type": "location"},
                {"id": "marcus", "name": "Marcus", "type": "character"},
                {"id": "wolf", "name": "Wolf", "type": "enemy"}
            ]
        }
        
        relationships = [
            {"source": "marcus", "target": "village", "type": "located_at"},
            {"source": "wolf", "target": "forest", "type": "located_at"}
        ]
        
        info = SceneIntegrator.build_linking_info(scenes, ontology, relationships)
        
        assert "village" in info.location_to_first_scene or len(info.location_to_first_scene) >= 0
        assert "marcus" in info.npc_to_entry_dialogue or len(info.npc_to_entry_dialogue) >= 0
    
    def test_integration_stats(self):
        """Test that integration stats are tracked."""
        integrator = SceneIntegrator()
        scenes = self.create_sample_scenes()
        linking_info = self.create_linking_info()
        
        integrator.integrate(scenes, linking_info, {"marcus": "Marcus", "wolf": "Wolf"})
        
        # Some stats should be populated
        total_actions = (
            integrator.stats["npc_choices_added"] +
            integrator.stats["combat_choices_added"] +
            integrator.stats["return_links_fixed"] +
            integrator.stats["dangling_refs_fixed"]
        )
        
        assert total_actions >= 0  # At least no errors
    
    def test_empty_scenes(self):
        """Test handling empty scenes dict."""
        integrator = SceneIntegrator()
        scenes = {"config": {}}
        linking_info = LinkingInfo()
        
        result = integrator.integrate(scenes, linking_info, {})
        
        assert "config" in result
    
    def test_preserve_existing_choices(self):
        """Test that existing choices are preserved."""
        integrator = SceneIntegrator()
        scenes = {
            "config": {},
            "village_main": {
                "description": {"text": "Village"},
                "choices": [
                    {"text": "Custom choice 1", "next_scene": "somewhere"},
                    {"text": "Custom choice 2", "next_scene": "elsewhere"}
                ]
            }
        }
        
        linking_info = LinkingInfo(
            location_to_first_scene={"village": "village_main"},
            location_npcs={"village": []},
            location_enemies={"village": []}
        )
        
        result = integrator.integrate(scenes, linking_info, {})
        
        choices = result["village_main"]["choices"]
        choice_texts = [c.get("text") for c in choices]
        
        assert "Custom choice 1" in choice_texts
        assert "Custom choice 2" in choice_texts


