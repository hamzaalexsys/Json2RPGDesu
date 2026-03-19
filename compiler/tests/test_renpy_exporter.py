"""Tests for the Ren'Py exporter backend."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw

from compiler.exporters.renpy_exporter import RenPyExporter
from compiler.utils.image_postprocessing import image_has_transparency


def _write_png(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        bytes.fromhex(
            "89504e470d0a1a0a0000000d4948445200000001000000010804000000b51c0c02"
            "0000000b49444154789c6360000002000154a24f5d0000000049454e44ae426082"
        )
    )


def _write_sprite_png(path: Path, fill: tuple[int, int, int, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGBA", (360, 540), (188, 188, 188, 255))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((88, 42, 272, 500), radius=42, fill=fill)
    draw.ellipse((120, 82, 240, 196), fill=(255, 229, 213, 255))
    image.save(path, format="PNG")


def _write_background_png(path: Path, fill: tuple[int, int, int, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGBA", (1600, 900), fill)
    image.save(path, format="PNG")


def _build_story(asset_root: Path) -> dict:
    luna_neutral = asset_root / "luna_neutral.png"
    luna_happy = asset_root / "luna_happy.png"
    kai_neutral = asset_root / "kai_neutral.png"
    forest_bg = asset_root / "forest_bg.png"
    forest_night = asset_root / "forest_night.png"
    title_bg = asset_root / "title_bg.png"
    menu_bg = asset_root / "menu_bg.png"
    _write_sprite_png(luna_neutral, (108, 177, 235, 255))
    _write_sprite_png(luna_happy, (136, 208, 155, 255))
    _write_sprite_png(kai_neutral, (233, 173, 96, 255))
    _write_background_png(forest_bg, (44, 62, 96, 255))
    _write_background_png(forest_night, (22, 33, 56, 255))
    _write_background_png(title_bg, (28, 37, 60, 255))
    _write_background_png(menu_bg, (16, 26, 42, 255))

    return {
        "config": {
            "title": "Luna Trial",
            "author": "Json2RPGDesu",
            "version": "0.1.0",
            "title_background": str(title_bg),
            "menu_background": str(menu_bg),
            "style_guide": {
                "art_style": "anime",
                "style_prompt": "moonlit fantasy with calm silver blues",
                "color_palette": ["#D8B06D", "#6AA7E8", "#F4ECE2"],
            },
            "character_assets": {
                "luna": {
                    "neutral": str(luna_neutral),
                    "happy": str(luna_happy),
                    "surprised": str(asset_root / "missing_luna_surprised.png"),
                },
                "kai": {
                    "neutral": str(kai_neutral),
                },
            },
            "location_assets": {
                "forest_clearing": {
                    "default": str(forest_bg),
                    "night": str(forest_night),
                    "rain": str(asset_root / "missing_forest_rain.png"),
                }
            },
        },
        "start": {
            "title": "Forest Arrival",
            "description": {
                "text": "Luna welcomes you to the forest clearing.\n\nKai watches from the trees.",
            },
            "speaker": "luna",
            "speaker_expression": "happy",
            "location_id": "forest_clearing",
            "characters_visible": ["luna", "kai"],
            "character_positions": {"luna": "left", "kai": "right"},
            "character_expressions": {
                "luna": "happy",
                "kai": "neutral",
            },
            "assets": {"background_variant": "night"},
            "choices": [
                {"text": "Ask Luna about the forest", "next_scene": "luna_path"},
                {"text": "Walk with Kai", "next_scene": "kai_path"},
            ],
        },
        "luna_path": {
            "title": "Luna's Path",
            "description": {"text": "Luna tells you about the forest's hidden magic."},
            "speaker": "luna",
            "speaker_expression": "neutral",
            "location_id": "forest_clearing",
            "characters_visible": ["luna"],
            "character_positions": {"luna": "center"},
            "character_expressions": {"luna": "neutral"},
            "choices": [{"text": "Continue", "next_scene": "end"}],
        },
        "kai_path": {
            "title": "Kai's Path",
            "description": {"text": "Kai invites you to follow his trail deeper into the woods."},
            "speaker": "kai",
            "speaker_expression": "neutral",
            "location_id": "forest_clearing",
            "characters_visible": ["kai"],
            "character_positions": {"kai": "center"},
            "character_expressions": {"kai": "neutral"},
            "choices": [{"text": "Continue", "next_scene": "end"}],
        },
    }


def _build_template_project(template_root: Path) -> None:
    game_dir = template_root / "game"
    (game_dir / "gui").mkdir(parents=True, exist_ok=True)
    (game_dir / "gui.rpy").write_text("# template gui\n", encoding="utf-8")
    (game_dir / "screens.rpy").write_text("# template screens\n", encoding="utf-8")
    _write_png(game_dir / "gui" / "window_icon.png")
    (template_root / "project.json").write_text(
        json.dumps({"display_name": "Template Project"}, indent=2),
        encoding="utf-8",
    )


def test_scene_label_generation_is_stable():
    exporter = RenPyExporter(sdk_path="C:/RenPy/renpy-8.5.2-sdk")

    assert exporter.scene_label("start") == "scene_start"
    assert exporter.scene_label("Forest Clearing") == "scene_forest_clearing"
    assert exporter.scene_label("123 ending") == "scene_123_ending"


def test_export_creates_project_scaffold_and_script(tmp_path):
    template_root = tmp_path / "template"
    _build_template_project(template_root)

    exporter = RenPyExporter(
        sdk_path="C:/RenPy/renpy-8.5.2-sdk",
        template_project=template_root,
    )
    story = _build_story(tmp_path / "assets")

    result = exporter.export_story(
        story=story,
        output_dir=tmp_path / "out",
        project_name="Smoke Test",
    )

    assert result.project_dir.exists()
    assert result.script_path.exists()
    assert result.options_path.exists()
    assert result.project_json_path.exists()
    assert result.story_path.exists()
    assert result.placeholder_image_path.exists()
    assert (result.game_dir / "gui.rpy").exists()
    assert (result.game_dir / "screens.rpy").exists()

    script = result.script_path.read_text(encoding="utf-8")
    gui_text = (result.game_dir / "gui.rpy").read_text(encoding="utf-8")
    screens_text = (result.game_dir / "screens.rpy").read_text(encoding="utf-8")
    assert "label start:" in script
    assert "jump scene_start" in script
    assert "label scene_luna_path:" in script
    assert 'define narrator = Character(None)' in script
    assert 'define luna = Character(_("Luna"))' in script
    assert 'scene bg forest_clearing_night' in script
    assert 'show luna happy at vn_left' in script
    assert 'show kai neutral at vn_right' in script
    assert "zoom 0.405" in script
    assert 'menu:' in script
    assert 'jump scene_luna_path' in script
    assert 'jump scene_kai_path' in script
    assert 'narrator "The End."' in script
    assert result.black_fallback_scenes == []
    assert 'define gui.main_menu_background = "assets/ui/title_background.png"' in gui_text
    assert 'define gui.game_menu_background = "assets/ui/menu_background.png"' in gui_text
    assert "screen scrollable_passage(speaker, body):" in screens_text
    assert "background Frame(Solid(gui.dialogue_panel_color), 26, 26)" in screens_text
    assert "scrollbars 'vertical'" in screens_text

    exported_story = json.loads(result.story_path.read_text(encoding="utf-8"))
    assert exported_story["config"]["character_assets"]["luna"]["neutral"] == "assets/characters/luna/neutral.png"
    assert exported_story["config"]["character_assets"]["luna"]["happy"] == "assets/characters/luna/happy.png"
    assert exported_story["config"]["character_assets"]["luna"]["surprised"] == "assets/placeholders/placeholder.png"
    assert exported_story["config"]["location_assets"]["forest_clearing"]["default"] == "assets/backgrounds/forest_clearing/default.png"
    assert exported_story["config"]["location_assets"]["forest_clearing"]["night"] == "assets/backgrounds/forest_clearing/night.png"
    assert exported_story["config"]["location_assets"]["forest_clearing"]["rain"] == "assets/placeholders/placeholder.png"
    assert exported_story["config"]["title_background"] == "assets/ui/title_background.png"
    assert exported_story["config"]["menu_background"] == "assets/ui/menu_background.png"
    assert result.placeholder_assets == ["assets/placeholders/placeholder.png"]
    assert any("placeholder" in warning.lower() for warning in result.warnings)

    sprite_path = result.game_dir / exported_story["config"]["character_assets"]["luna"]["neutral"]
    background_path = result.game_dir / exported_story["config"]["location_assets"]["forest_clearing"]["default"]
    night_path = result.game_dir / exported_story["config"]["location_assets"]["forest_clearing"]["night"]
    title_path = result.game_dir / exported_story["config"]["title_background"]
    assert sprite_path.exists()
    assert image_has_transparency(sprite_path)
    assert Image.open(sprite_path).size == (1024, 1536)
    assert Image.open(background_path).size == (1280, 720)
    assert Image.open(night_path).size == (1280, 720)
    assert Image.open(title_path).size == (1280, 720)


def test_export_reports_black_fallback_for_non_terminal_scene(tmp_path):
    template_root = tmp_path / "template"
    _build_template_project(template_root)

    exporter = RenPyExporter(
        sdk_path="C:/RenPy/renpy-8.5.2-sdk",
        template_project=template_root,
    )
    story = {
        "config": {"title": "Black Fallback"},
        "start": {
            "title": "Missing Visuals",
            "description": {"text": "Only text is available here."},
            "choices": [{"text": "Continue", "next_scene": "end"}],
        },
    }

    result = exporter.export_story(
        story=story,
        output_dir=tmp_path / "out",
        project_name="Black Fallback",
    )

    script = result.script_path.read_text(encoding="utf-8")
    assert "scene black" in script
    assert result.black_fallback_scenes == ["start"]
    assert any("fell back to black backgrounds" in warning.lower() for warning in result.warnings)


def test_export_uses_scrollable_passage_for_long_text(tmp_path):
    template_root = tmp_path / "template"
    _build_template_project(template_root)

    exporter = RenPyExporter(
        sdk_path="C:/RenPy/renpy-8.5.2-sdk",
        template_project=template_root,
    )
    story = _build_story(tmp_path / "assets")
    story["start"]["description"]["text"] = (
        "Luna begins a longer explanation about the hidden moon path and the old promise "
        "she made to guard it from careless travelers. " * 8
    ) + "\n\nKai listens from the shadows, waiting for your answer."

    result = exporter.export_story(
        story=story,
        output_dir=tmp_path / "out",
        project_name="Long Text",
    )

    script = result.script_path.read_text(encoding="utf-8")
    assert 'call screen scrollable_passage("Luna",' in script


def test_export_copies_asset_manifest_into_project(tmp_path):
    template_root = tmp_path / "template"
    _build_template_project(template_root)

    source_root = tmp_path / "source"
    source_root.mkdir(parents=True, exist_ok=True)
    manifest_path = source_root / "smoke_story.assets.json"
    manifest_path.write_text(
        json.dumps(
            {
                "story_id": "smoke_story",
                "generated_at": "2026-03-19T00:00:00",
                "image_provider": "openrouter",
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    exporter = RenPyExporter(
        sdk_path="C:/RenPy/renpy-8.5.2-sdk",
        template_project=template_root,
    )
    story = _build_story(tmp_path / "assets")
    story["config"]["style_guide"] = {
        "art_style": "anime",
        "style_prompt": "soft moonlit fantasy",
    }
    story["config"]["asset_manifest_path"] = "smoke_story.assets.json"

    result = exporter.export_story(
        story=story,
        output_dir=tmp_path / "out",
        project_name="Manifest Test",
        source_story_path=source_root / "smoke_story.json",
    )

    assert result.asset_manifest_path is not None
    assert result.asset_manifest_path.exists()

    exported_story = json.loads(result.story_path.read_text(encoding="utf-8"))
    assert exported_story["config"]["style_guide"]["art_style"] == "anime"
    assert exported_story["config"]["asset_manifest_path"] == "assets/manifests/smoke_story.assets.json"
    assert json.loads(result.asset_manifest_path.read_text(encoding="utf-8"))["story_id"] == "smoke_story"


def test_cli_command_builders_use_windows_sdk_layout(tmp_path):
    sdk_root = tmp_path / "renpy-sdk"
    python_exe = sdk_root / "lib" / "py3-windows-x86_64" / "python.exe"
    renpy_script = sdk_root / "renpy.py"
    python_exe.parent.mkdir(parents=True, exist_ok=True)
    python_exe.touch()
    renpy_script.touch()

    exporter = RenPyExporter(sdk_path=sdk_root)
    project_dir = tmp_path / "project"
    resolved_project_dir = project_dir.resolve()

    lint = exporter.build_cli_command(project_dir, "lint")
    compile_cmd = exporter.build_cli_command(project_dir, "compile")
    distribute = exporter.build_cli_command(project_dir, "distribute")

    assert lint.args == [str(python_exe), str(renpy_script), str(resolved_project_dir), "lint"]
    assert compile_cmd.args == [str(python_exe), str(renpy_script), str(resolved_project_dir), "compile"]
    assert distribute.args == [
        str(python_exe),
        str(renpy_script),
        "launcher",
        "distribute",
        str(resolved_project_dir),
    ]


def test_distribution_cleanup_removes_stale_artifacts_for_project(tmp_path):
    exporter = RenPyExporter(sdk_path="C:/RenPy/renpy-8.5.2-sdk")
    project_dir = tmp_path / "out" / "smoke_test"
    dist_dir = tmp_path / "dist"
    dist_dir.mkdir(parents=True, exist_ok=True)

    stale_zip = dist_dir / "smoke_test-1.0.0-pc.zip"
    stale_folder = dist_dir / "smoke_test-1.0.0-pc"
    unrelated_zip = dist_dir / "other_project-1.0.0-pc.zip"
    stale_zip.write_text("old zip", encoding="utf-8")
    stale_folder.mkdir()
    unrelated_zip.write_text("keep me", encoding="utf-8")

    removed = exporter.cleanup_distribution_artifacts(project_dir, dist_dir)

    assert sorted(path.name for path in removed) == ["smoke_test-1.0.0-pc", "smoke_test-1.0.0-pc.zip"]
    assert not stale_zip.exists()
    assert not stale_folder.exists()
    assert unrelated_zip.exists()


def test_export_tolerates_locked_project_log_during_clean(tmp_path):
    template_root = tmp_path / "template"
    _build_template_project(template_root)

    exporter = RenPyExporter(
        sdk_path="C:/RenPy/renpy-8.5.2-sdk",
        template_project=template_root,
    )
    story = _build_story(tmp_path / "assets")
    project_dir = tmp_path / "out" / "smoke_test"
    project_dir.mkdir(parents=True, exist_ok=True)
    (project_dir / "log.txt").write_text("locked", encoding="utf-8")

    with patch("compiler.exporters.renpy_exporter.shutil.rmtree", side_effect=PermissionError("log.txt is locked")):
        result = exporter.export_story(
            story=story,
            output_dir=tmp_path / "out",
            project_name="Smoke Test",
            clean=True,
        )

    assert result.script_path.exists()
    assert any("refreshing generated files in place" in warning.lower() for warning in result.warnings)
