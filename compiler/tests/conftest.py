"""
Pytest configuration and fixtures for compiler tests.
"""

import pytest
import json
import tempfile
from pathlib import Path
from typing import Dict, Any


@pytest.fixture
def sample_story() -> Dict[str, Any]:
    """Sample valid story data for testing."""
    return {
        "config": {
            "colors": {
                "dialogue": "cyan",
                "combat": "red",
                "success": "green"
            }
        },
        "start": {
            "title": "The Beginning",
            "description": {
                "text": "Your adventure begins here.",
                "color": "dialogue"
            },
            "choices": [
                {"text": "Go north", "next_scene": "forest"},
                {"text": "Go south", "next_scene": "village"}
            ]
        },
        "forest": {
            "title": "Dark Forest",
            "description": {
                "text": "You enter a dark forest.",
                "color": "spooky"
            },
            "choices": [
                {"text": "Fight the wolf", "combat": {
                    "name": "Wolf",
                    "health": 30,
                    "attack": 8,
                    "defense": 3,
                    "color": "red"
                }, "success": "treasure", "failure": "start"},
                {"text": "Run back", "next_scene": "start"}
            ]
        },
        "village": {
            "title": "Peaceful Village",
            "description": {
                "text": "You arrive at a peaceful village.",
                "color": "dialogue"
            },
            "choices": [
                {"text": "Talk to elder", "next_scene": "elder_dialogue"},
                {"text": "Leave", "next_scene": "end"}
            ]
        },
        "elder_dialogue": {
            "title": "Village Elder",
            "description": {
                "text": "The elder greets you warmly.",
                "color": "dialogue"
            },
            "choices": [
                {"text": "Ask for quest", "next_scene": "quest_start", "effect": {"buff_attack": 2}},
                {"text": "Leave", "next_scene": "village"}
            ]
        },
        "quest_start": {
            "title": "Quest Begins",
            "description": {
                "text": "You accept the quest!",
                "color": "success"
            },
            "choices": [
                {"text": "Continue", "next_scene": "end"}
            ]
        },
        "treasure": {
            "title": "Treasure Found",
            "description": {
                "text": "You found treasure!",
                "color": "treasure"
            },
            "choices": [
                {"text": "Take it and leave", "next_scene": "end", "effect": {"heal": 20}}
            ]
        }
    }


@pytest.fixture
def invalid_story() -> Dict[str, Any]:
    """Story with validation errors."""
    return {
        "config": {},
        "start": {
            "description": {"text": "Start here", "color": "dialogue"},
            "choices": [
                {"text": "Go to missing scene", "next_scene": "nonexistent"}
            ]
        },
        "orphan": {
            "description": {"text": "Orphan scene", "color": "dialogue"},
            "choices": [
                {"text": "Continue", "next_scene": "end"}
            ]
        }
    }


@pytest.fixture
def sample_entities() -> list:
    """Sample entity data."""
    return [
        {
            "id": "hero",
            "type": "character",
            "name": "The Hero",
            "properties": {"role": "protagonist"}
        },
        {
            "id": "village",
            "type": "location",
            "name": "Peaceful Village",
            "properties": {"atmosphere": "calm"}
        },
        {
            "id": "elder",
            "type": "character",
            "name": "Village Elder",
            "properties": {"role": "quest_giver"}
        },
        {
            "id": "wolf",
            "type": "enemy",
            "name": "Wild Wolf",
            "properties": {"difficulty": "easy"}
        }
    ]


@pytest.fixture
def sample_relationships() -> list:
    """Sample relationship data."""
    return [
        {
            "id": "hero_located_village",
            "source": "hero",
            "target": "village",
            "type": "located_at",
            "bidirectional": False
        },
        {
            "id": "elder_located_village",
            "source": "elder",
            "target": "village",
            "type": "located_at",
            "bidirectional": False
        },
        {
            "id": "elder_mentor_hero",
            "source": "elder",
            "target": "hero",
            "type": "mentor_of",
            "bidirectional": False
        }
    ]


@pytest.fixture
def sample_chunks() -> list:
    """Sample text chunks."""
    return [
        {
            "id": "chunk_001",
            "content": "The hero arrived at the peaceful village. The elder greeted them warmly."
        },
        {
            "id": "chunk_002",
            "content": "In the dark forest, a wild wolf prowled. It was known to attack travelers."
        },
        {
            "id": "chunk_003",
            "content": "The village elder offered a quest. Complete it and earn great rewards."
        }
    ]


@pytest.fixture
def temp_dir():
    """Create a temporary directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def temp_story_file(temp_dir, sample_story) -> Path:
    """Create a temporary story file."""
    story_path = temp_dir / "test_story.json"
    with open(story_path, 'w') as f:
        json.dump(sample_story, f)
    return story_path

