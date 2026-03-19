"""Tests for live-image manifest validation in compile_story.py."""

from __future__ import annotations

import json

from compile_story import _validate_live_image_manifest


def test_validate_live_image_manifest_accepts_live_manifest(tmp_path):
    story_path = tmp_path / "story.json"
    manifest_path = tmp_path / "story.assets.json"
    manifest_path.write_text(
        json.dumps(
            {
                "all_image_assets_live": True,
                "used_placeholder_images": False,
                "missing_image_keys": [],
                "non_live_image_keys": [],
            }
        ),
        encoding="utf-8",
    )

    story = {"config": {"asset_manifest_path": "story.assets.json"}}

    assert _validate_live_image_manifest(story, story_path) is None


def test_validate_live_image_manifest_rejects_missing_or_non_live_assets(tmp_path):
    story_path = tmp_path / "story.json"
    manifest_path = tmp_path / "story.assets.json"
    manifest_path.write_text(
        json.dumps(
            {
                "all_image_assets_live": False,
                "used_placeholder_images": True,
                "missing_image_keys": ["location:forest:night"],
                "non_live_image_keys": ["character:luna:happy"],
            }
        ),
        encoding="utf-8",
    )

    story = {"config": {"asset_manifest_path": "story.assets.json"}}

    message = _validate_live_image_manifest(story, story_path)
    assert message is not None
    assert "missing required image assets" in message.lower()
    assert "location:forest:night" in message
