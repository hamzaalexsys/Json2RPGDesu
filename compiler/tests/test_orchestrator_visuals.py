"""Tests for canonical VN scene planning and manifest persistence."""

from __future__ import annotations

import json
from pathlib import Path

from compiler.config import CompilerConfig
from compiler.orchestrator import Orchestrator
from compiler.schemas.game_schema import AssetManifest


def _make_orchestrator(tmp_path: Path) -> Orchestrator:
    config = CompilerConfig()
    config.checkpoint.enabled = False
    config.image_gen.enabled = False
    config.sound_gen.enabled = False
    config.output_path = tmp_path / "out"
    config.assets_path = tmp_path / "assets"
    config.output_path.mkdir(parents=True, exist_ok=True)
    config.assets_path.mkdir(parents=True, exist_ok=True)
    return Orchestrator(config=config)


def test_visual_planner_populates_scene_fields_and_minimal_asset_requirements(tmp_path):
    orchestrator = _make_orchestrator(tmp_path)
    orchestrator._entity_names = {
        "luna": "Luna",
        "kai": "Kai",
        "moonlit_forest_clearing": "Moonlit Forest Clearing",
        "forest_edge": "Forest Edge",
    }
    orchestrator._ontology = {
        "entities": [
            {
                "id": "moonlit_forest_clearing",
                "type": "location",
                "name": "Moonlit Forest Clearing",
                "description": "A moonlit clearing in the woods.",
            },
            {
                "id": "forest_edge",
                "type": "location",
                "name": "Forest Edge",
                "description": "The edge of the forest near the road home.",
            },
            {
                "id": "luna",
                "type": "person",
                "name": "Luna",
                "description": "A gentle forest spirit with silver hair.",
            },
            {
                "id": "kai",
                "type": "person",
                "name": "Kai",
                "description": "A weary traveler trying to find the road home.",
            },
        ],
        "relationships": [
            {"type": "located_at", "source": "luna", "target": "moonlit_forest_clearing"},
            {"type": "located_at", "source": "kai", "target": "forest_edge"},
        ],
    }
    orchestrator._linking_info = {
        "location_to_scene": {
            "moonlit_forest_clearing": "moonlit_forest_clearing_main",
            "forest_edge": "forest_edge_main",
        }
    }
    orchestrator._scenes = {
        "config": {},
        "start": {
            "title": "Beginning",
            "description": {"text": "Your adventure begins."},
            "choices": [{"text": "Begin", "next_scene": "moonlit_forest_clearing_main"}],
        },
        "moonlit_forest_clearing_main": {
            "title": "Moonlit Clearing",
            "description": {"text": "You see Luna waiting in the moonlit clearing."},
            "choices": [{"text": "Talk to Luna", "next_scene": "dialogue_luna_greeting"}],
            "metadata": {"location_id": "moonlit_forest_clearing"},
            "npcs": ["luna"],
        },
        "dialogue_luna_greeting": {
            "title": "Talking to Luna",
            "description": {"text": "Luna: Welcome, traveler, to this moonlit clearing."},
            "choices": [{"text": "Continue", "next_scene": "forest_edge_main"}],
            "metadata": {"npc_id": "luna", "location_scene": "moonlit_forest_clearing_main"},
        },
        "forest_edge_main": {
            "title": "Forest Edge",
            "description": {"text": "Kai waits at the forest edge, weary but kind."},
            "choices": [{"text": "Continue", "next_scene": "end"}],
            "metadata": {"location_id": "forest_edge"},
            "npcs": ["kai"],
        },
        "end": {
            "title": "The End",
            "description": {"text": "Your journey ends here."},
            "choices": [],
        },
    }

    orchestrator._plan_visual_novel_scenes()
    requirements = orchestrator._build_scene_asset_requirements()

    start_scene = orchestrator._scenes["start"]
    luna_scene = orchestrator._scenes["dialogue_luna_greeting"]
    kai_scene = orchestrator._scenes["forest_edge_main"]

    assert start_scene["location_id"] == "moonlit_forest_clearing"
    assert luna_scene["location_id"] == "moonlit_forest_clearing"
    assert luna_scene["speaker"] == "luna"
    assert luna_scene["speaker_expression"] == "happy"
    assert luna_scene["characters_visible"] == ["luna"]
    assert luna_scene["character_positions"] == {"luna": "center"}
    assert luna_scene["assets"]["background_variant"] == "night"

    assert kai_scene["location_id"] == "forest_edge"
    assert kai_scene["speaker"] == "kai"
    assert kai_scene["speaker_expression"] == "sad"
    assert kai_scene["characters_visible"] == ["kai"]

    characters = {item["id"]: item for item in requirements["characters"]}
    locations = {item["id"]: item for item in requirements["locations"]}
    assert characters["luna"]["expressions"] == ["happy"]
    assert characters["kai"]["expressions"] == ["sad"]
    assert locations["moonlit_forest_clearing"]["variants"] == ["night"]
    assert locations["forest_edge"]["variants"] == ["default"]


def test_save_story_writes_asset_manifest_sidecar(tmp_path):
    orchestrator = _make_orchestrator(tmp_path)
    orchestrator._generated_style_guide = {
        "art_style": "anime",
        "style_prompt": "soft moonlit fantasy",
        "negative_prompt": "blurry",
        "color_palette": ["#112233"],
        "character_style_tags": ["expressive"],
        "background_style_tags": ["moonlit"],
        "lighting_preference": "silver moonlight",
    }
    orchestrator._generated_asset_manifest = AssetManifest(
        story_id="smoke_story",
        generated_at="2026-03-19T00:00:00",
        art_style="anime",
        style_prompt="soft moonlit fantasy",
        color_palette=["#112233"],
        image_provider="openrouter",
        image_model="google/gemini-3.1-flash-image-preview",
    )

    story = {
        "config": {"title": "Smoke Story"},
        "start": {
            "title": "Start",
            "description": {"text": "Hello."},
            "choices": [{"text": "Continue", "next_scene": "end"}],
        },
    }

    story_path = orchestrator.save_story(story, filename="smoke_story.json", output_dir=tmp_path / "out")

    saved_story = json.loads(story_path.read_text(encoding="utf-8"))
    manifest_path = story_path.with_name("smoke_story.assets.json")
    manifest_payload = json.loads(manifest_path.read_text(encoding="utf-8"))

    assert manifest_path.exists()
    assert saved_story["config"]["asset_manifest_path"] == "smoke_story.assets.json"
    assert saved_story["config"]["style_guide"]["art_style"] == "anime"
    assert manifest_payload["story_id"] == "smoke_story"
    assert manifest_payload["image_provider"] == "openrouter"


def test_asset_manifest_normalizes_logical_provenance_keys(tmp_path):
    orchestrator = _make_orchestrator(tmp_path)
    luna_path = tmp_path / "luna.png"
    forest_path = tmp_path / "forest.png"
    luna_path.write_bytes(b"not-a-real-png-but-present")
    forest_path.write_bytes(b"not-a-real-png-but-present")

    orchestrator._visual_asset_requirements = {
        "characters": [{"id": "luna", "expressions": ["neutral"]}],
        "locations": [{"id": "forest_edge", "variants": ["default"]}],
        "story_references": [],
    }
    orchestrator._generated_asset_provenance = {
        "neutral": {
            "logical_key": "character:luna:neutral",
            "asset_type": "character_expression",
            "path": str(luna_path),
            "placeholder": False,
        },
        "default": {
            "logical_key": "location:forest_edge:default",
            "asset_type": "location_background",
            "path": str(forest_path),
            "placeholder": False,
        },
    }

    manifest = orchestrator._build_asset_manifest(
        story_title="Smoke Story",
        style_guide=None,
        image_result=None,
        sound_result=None,
        asset_stats={"images_generated": 2, "audio_generated": 0, "errors": []},
    )

    assert manifest.all_image_assets_live is True
    assert manifest.missing_image_keys == []
    assert sorted(manifest.asset_provenance.keys()) == [
        "character:luna:neutral",
        "location:forest_edge:default",
    ]
