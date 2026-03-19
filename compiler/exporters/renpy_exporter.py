"""Export canonical story JSON into a minimal Ren'Py project."""

from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
from datetime import datetime
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Optional, Sequence

from compiler.utils.image_postprocessing import (
    image_has_transparency,
    normalize_cover_image,
    postprocess_character_sprite,
)


_PLACEHOLDER_PNG_BASE64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/"
    "x8AAwMCAO6Kp9EAAAAASUVORK5CYII="
)


@dataclass
class RenPyCLICommand:
    """A prepared Ren'Py CLI invocation."""

    args: list[str]
    cwd: Path


@dataclass
class RenPyExportResult:
    """Artifacts produced by the exporter."""

    project_dir: Path
    game_dir: Path
    story_path: Path
    script_path: Path
    options_path: Path
    project_json_path: Path
    placeholder_image_path: Path
    asset_manifest_path: Path | None = None
    copied_assets: dict[str, str] = field(default_factory=dict)
    placeholder_assets: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    scene_labels: dict[str, str] = field(default_factory=dict)
    black_fallback_scenes: list[str] = field(default_factory=list)


class RenPyExporter:
    """
    Export canonical story JSON into a runnable Ren'Py project.

    The exporter intentionally keeps the contract small:
    - preserve canonical story JSON
    - normalize asset paths into the project
    - emit a minimal script.rpy that can be linted, compiled, and launched
    - provide helpers for Ren'Py CLI invocations
    """

    def __init__(
        self,
        sdk_path: Optional[str | Path] = None,
        template_project: Optional[str | Path] = None,
        placeholder_png_bytes: bytes | None = None,
    ) -> None:
        sdk_value = sdk_path or os.getenv("RENPY_SDK_PATH")
        self.sdk_path = Path(sdk_value).expanduser() if sdk_value else None
        self.template_project = (
            Path(template_project).expanduser()
            if template_project is not None
            else (self.sdk_path / "the_question" if self.sdk_path else None)
        )
        self.placeholder_png_bytes = (
            placeholder_png_bytes
            if placeholder_png_bytes is not None
            else base64.b64decode(_PLACEHOLDER_PNG_BASE64)
        )

    @staticmethod
    def sanitize_identifier(value: str, prefix: str = "item") -> str:
        """Convert an arbitrary string into a Ren'Py-safe identifier."""
        normalized = re.sub(r"[^a-zA-Z0-9_]+", "_", value.strip().lower())
        normalized = re.sub(r"_+", "_", normalized).strip("_")
        if not normalized:
            normalized = prefix
        if normalized[0].isdigit():
            normalized = f"{prefix}_{normalized}"
        return normalized

    @classmethod
    def scene_label(cls, scene_id: str) -> str:
        """Generate a stable label name for a scene id."""
        safe = cls.sanitize_identifier(scene_id, prefix="scene")
        if safe == "start":
            return "scene_start"
        return safe if safe.startswith("scene_") else f"scene_{safe}"

    @classmethod
    def character_var(cls, character_id: str) -> str:
        """Generate a stable character variable name."""
        return cls.sanitize_identifier(character_id, prefix="char")

    @staticmethod
    def _story_config(story: Mapping[str, Any]) -> dict[str, Any]:
        config = story.get("config", {})
        return config if isinstance(config, dict) else {}

    @staticmethod
    def _normalize_hex_color(value: str, fallback: str) -> str:
        """Normalize loose palette values into #RRGGBB form."""
        if not isinstance(value, str):
            return fallback
        value = value.strip()
        if not value:
            return fallback
        if not value.startswith("#"):
            value = f"#{value}"
        if re.fullmatch(r"#[0-9a-fA-F]{3}", value):
            return "#" + "".join(ch * 2 for ch in value[1:])
        if re.fullmatch(r"#[0-9a-fA-F]{6}", value):
            return value.lower()
        return fallback

    @classmethod
    def _mix_hex_colors(cls, primary: str, secondary: str, ratio: float) -> str:
        """Mix two colors in RGB space."""
        ratio = max(0.0, min(1.0, ratio))
        primary = cls._normalize_hex_color(primary, "#000000")
        secondary = cls._normalize_hex_color(secondary, "#000000")
        a = tuple(int(primary[index:index + 2], 16) for index in (1, 3, 5))
        b = tuple(int(secondary[index:index + 2], 16) for index in (1, 3, 5))
        mixed = tuple(int((1.0 - ratio) * x + ratio * y) for x, y in zip(a, b))
        return "#{:02x}{:02x}{:02x}".format(*mixed)

    @classmethod
    def _hex_with_alpha(cls, value: str, alpha: int) -> str:
        """Append an alpha channel to a hex color."""
        base = cls._normalize_hex_color(value, "#000000")
        alpha = max(0, min(255, int(alpha)))
        return f"{base}{alpha:02x}"

    @classmethod
    def _build_theme(cls, story: Mapping[str, Any]) -> dict[str, str]:
        """Create a story-themed UI palette from the persisted style guide."""
        style_guide = cls._story_config(story).get("style_guide", {})
        palette = []
        if isinstance(style_guide, dict):
            palette = [
                cls._normalize_hex_color(item, "")
                for item in style_guide.get("color_palette", [])
                if isinstance(item, str)
            ]
            palette = [item for item in palette if item]

        accent = palette[0] if len(palette) > 0 else "#d9b36c"
        secondary = palette[1] if len(palette) > 1 else "#7fb9ff"
        tertiary = palette[2] if len(palette) > 2 else "#f1ead9"
        base_panel = cls._mix_hex_colors("#071018", accent, 0.16)
        soft_panel = cls._mix_hex_colors(base_panel, secondary, 0.18)
        text = cls._mix_hex_colors(tertiary, "#ffffff", 0.35)
        muted = cls._mix_hex_colors(text, "#7d8794", 0.45)
        stroke = cls._mix_hex_colors(accent, "#ffffff", 0.18)
        return {
            "accent": accent,
            "secondary": secondary,
            "tertiary": tertiary,
            "text": text,
            "muted": muted,
            "panel_fill": cls._hex_with_alpha(base_panel, 225),
            "panel_soft": cls._hex_with_alpha(soft_panel, 210),
            "panel_strong": cls._hex_with_alpha(cls._mix_hex_colors(base_panel, "#000000", 0.28), 236),
            "namebox_fill": cls._hex_with_alpha(cls._mix_hex_colors(accent, "#0b1018", 0.72), 235),
            "choice_idle": cls._hex_with_alpha(cls._mix_hex_colors(base_panel, accent, 0.18), 228),
            "choice_hover": cls._hex_with_alpha(cls._mix_hex_colors(accent, "#ffffff", 0.1), 244),
            "stroke": stroke,
            "menu_overlay": cls._hex_with_alpha("#050a10", 138),
            "game_overlay": cls._hex_with_alpha("#071018", 168),
            "text_shadow": cls._hex_with_alpha("#05070b", 210),
            "scroll_track": cls._hex_with_alpha(cls._mix_hex_colors(base_panel, "#000000", 0.35), 204),
            "scroll_thumb": cls._hex_with_alpha(accent, 232),
        }

    @classmethod
    def _scene_items(cls, story: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
        return {
            scene_id: scene
            for scene_id, scene in story.items()
            if scene_id != "config" and isinstance(scene, dict)
        }

    @staticmethod
    def _is_absolute_or_exists(path_value: str | Path) -> bool:
        path = Path(path_value)
        return path.is_absolute() or path.exists()

    def _write_text(self, path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")

    def _write_json(self, path: Path, data: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    @staticmethod
    def _escape_quoted_text(value: str) -> str:
        """Escape text for a Ren'Py quoted string."""
        return value.replace("\\", "\\\\").replace('"', '\\"')

    def _copy_tree_if_present(self, source: Path, destination: Path) -> bool:
        if not source.exists():
            return False
        if source.is_dir():
            shutil.copytree(source, destination, dirs_exist_ok=True)
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
        return True

    def _copy_template_scaffold(self, project_dir: Path, warnings: list[str]) -> None:
        """Copy generic Ren'Py template files when available."""
        if not self.template_project:
            warnings.append("No Ren'Py template project configured; generating a minimal scaffold.")
            return

        template_game = self.template_project / "game"
        template_project_json = self.template_project / "project.json"

        copied_any = False
        for relative in ["gui.rpy", "screens.rpy"]:
            source = template_game / relative
            if self._copy_tree_if_present(source, project_dir / "game" / relative):
                copied_any = True

        gui_dir = template_game / "gui"
        if self._copy_tree_if_present(gui_dir, project_dir / "game" / "gui"):
            copied_any = True

        if self._copy_tree_if_present(template_project_json, project_dir / "project.json"):
            copied_any = True

        if not copied_any:
            warnings.append(
                "Ren'Py template scaffold was not found; only generated files will be present."
            )

    def _placeholder_asset_path(self, project_dir: Path) -> Path:
        path = project_dir / "game" / "assets" / "placeholders" / "placeholder.png"
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(self.placeholder_png_bytes)
        return path

    def _clean_project_dir(self, project_dir: Path, warnings: list[str]) -> None:
        """Best-effort cleanup that tolerates locked files like Ren'Py log.txt on Windows."""
        if not project_dir.exists():
            return

        try:
            shutil.rmtree(project_dir)
            return
        except PermissionError as exc:
            warnings.append(
                f"Could not fully remove existing project directory ({exc}); refreshing generated files in place."
            )

        for relative in [
            Path("game") / "assets",
            Path("game") / "script.rpy",
            Path("game") / "options.rpy",
            Path("game") / "story.json",
            Path("game") / "gui.rpy",
            Path("game") / "screens.rpy",
            Path("project.json"),
        ]:
            target = project_dir / relative
            if not target.exists():
                continue
            if target.is_dir():
                shutil.rmtree(target, ignore_errors=True)
            else:
                try:
                    target.unlink()
                except PermissionError:
                    warnings.append(f"Locked file preserved during cleanup: {target.name}")

    def _normalize_asset_entry(
        self,
        raw_value: Any,
        destination: Path,
        placeholder: Path,
        copied_assets: dict[str, str],
        logical_key: str,
        warnings: list[str],
        project_game_dir: Path,
    ) -> str:
        placeholder_rel = placeholder.relative_to(project_game_dir)
        placeholder_rel_text = placeholder_rel.as_posix()
        if not raw_value or not isinstance(raw_value, (str, Path)):
            warnings.append(f"Missing asset for {logical_key}; using placeholder.")
            copied_assets[logical_key] = placeholder_rel_text
            return placeholder_rel_text

        source = Path(raw_value)
        if source.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
            rel = destination.relative_to(project_game_dir)
            rel_text = rel.as_posix()
            copied_assets[logical_key] = rel_text
            return rel_text

        warnings.append(f"Asset not found for {logical_key}: {raw_value}; using placeholder.")
        copied_assets[logical_key] = placeholder_rel_text
        return placeholder_rel_text

    @staticmethod
    def _iter_existing_location_assets(asset_map: Mapping[str, Any]) -> list[str]:
        """Return existing asset paths from a location asset map."""
        candidates: list[str] = []
        for value in asset_map.values():
            if isinstance(value, str) and value.strip():
                candidates.append(value)
        return candidates

    def _fallback_ui_background(self, story: Mapping[str, Any]) -> Optional[str]:
        """Choose a sensible fallback background when UI-specific art is missing."""
        config = self._story_config(story)
        location_assets = config.get("location_assets", {})
        if not isinstance(location_assets, dict):
            return None

        for _, asset_map in sorted(location_assets.items()):
            if not isinstance(asset_map, dict):
                continue
            for candidate in self._iter_existing_location_assets(asset_map):
                return candidate
        return None

    def _export_ui_assets(
        self,
        project_dir: Path,
        story: Mapping[str, Any],
        normalized_story: dict[str, Any],
        copied_assets: dict[str, str],
        placeholder: Path,
        warnings: list[str],
    ) -> None:
        """Normalize story-themed UI backgrounds into the project."""
        project_game_dir = project_dir / "game"
        config = normalized_story.setdefault("config", {})
        source_config = self._story_config(story)

        title_source = source_config.get("title_background") or self._fallback_ui_background(story)
        menu_source = source_config.get("menu_background") or title_source or self._fallback_ui_background(story)
        ui_jobs = [
            ("ui:title_background", title_source, project_dir / "game" / "assets" / "ui" / "title_background.png", "title_background", (5, 10, 16, 138)),
            ("ui:menu_background", menu_source, project_dir / "game" / "assets" / "ui" / "menu_background.png", "menu_background", (7, 16, 24, 168)),
        ]

        placeholder_rel = placeholder.relative_to(project_game_dir).as_posix()
        for logical_key, raw_value, destination, config_key, overlay in ui_jobs:
            if isinstance(raw_value, (str, Path)) and Path(raw_value).exists():
                try:
                    processed = normalize_cover_image(
                        raw_value,
                        destination,
                        target_size=(1280, 720),
                        overlay_rgba=overlay,
                    )
                    rel = processed.output_path.relative_to(project_game_dir).as_posix()
                    copied_assets[logical_key] = rel
                    config[config_key] = rel
                    continue
                except Exception as exc:
                    warnings.append(
                        f"Failed to normalize {config_key} from {raw_value}: {exc}; using placeholder."
                    )

            warnings.append(f"Missing themed UI background for {config_key}; using placeholder.")
            copied_assets[logical_key] = placeholder_rel
            config[config_key] = placeholder_rel

    def _export_character_assets(
        self,
        project_dir: Path,
        story: Mapping[str, Any],
        normalized_story: dict[str, Any],
        copied_assets: dict[str, str],
        placeholder: Path,
        warnings: list[str],
    ) -> None:
        project_game_dir = project_dir / "game"
        config = normalized_story.setdefault("config", {})
        raw_assets = self._story_config(story).get("character_assets", {})
        if not isinstance(raw_assets, dict):
            raw_assets = {}

        normalized_assets: dict[str, dict[str, str]] = {}
        for character_id, asset_map in raw_assets.items():
            if not isinstance(asset_map, dict):
                continue

            safe_character = self.character_var(character_id)
            normalized_assets[character_id] = {}
            for expression, raw_value in asset_map.items():
                if not isinstance(raw_value, (str, Path)) and raw_value is not None:
                    continue
                if isinstance(raw_value, str) and not raw_value.strip():
                    continue
                safe_expression = self.sanitize_identifier(str(expression), prefix="expression")
                destination = (
                    project_dir
                    / "game"
                    / "assets"
                    / "characters"
                    / safe_character
                    / f"{safe_expression}.png"
                )
                logical_key = f"character:{character_id}:{expression}"
                rel: str
                if raw_value and Path(raw_value).exists():
                    try:
                        processed = postprocess_character_sprite(raw_value, output_path=destination)
                        rel = processed.output_path.relative_to(project_game_dir).as_posix()
                        copied_assets[logical_key] = rel
                    except Exception as exc:
                        warnings.append(
                            f"Failed to post-process sprite for {logical_key}: {exc}; copying raw asset."
                        )
                        rel = self._normalize_asset_entry(
                            raw_value=raw_value,
                            destination=destination,
                            placeholder=placeholder,
                            copied_assets=copied_assets,
                            logical_key=logical_key,
                            warnings=warnings,
                            project_game_dir=project_game_dir,
                        )
                else:
                    rel = self._normalize_asset_entry(
                        raw_value=raw_value,
                        destination=destination,
                        placeholder=placeholder,
                        copied_assets=copied_assets,
                        logical_key=logical_key,
                        warnings=warnings,
                        project_game_dir=project_game_dir,
                    )
                normalized_assets[character_id][expression] = rel

        config["character_assets"] = normalized_assets

    def _export_location_assets(
        self,
        project_dir: Path,
        story: Mapping[str, Any],
        normalized_story: dict[str, Any],
        copied_assets: dict[str, str],
        placeholder: Path,
        warnings: list[str],
    ) -> None:
        project_game_dir = project_dir / "game"
        config = normalized_story.setdefault("config", {})
        raw_assets = self._story_config(story).get("location_assets", {})
        if not isinstance(raw_assets, dict):
            raw_assets = {}

        normalized_assets: dict[str, dict[str, str]] = {}
        for location_id, asset_map in raw_assets.items():
            if not isinstance(asset_map, dict):
                continue

            safe_location = self.sanitize_identifier(location_id, prefix="location")
            normalized_assets[location_id] = {}
            for variant, raw_value in asset_map.items():
                if not isinstance(raw_value, (str, Path)) and raw_value is not None:
                    continue
                if isinstance(raw_value, str) and not raw_value.strip():
                    continue
                safe_variant = self.sanitize_identifier(str(variant), prefix="variant")
                destination = (
                    project_dir
                    / "game"
                    / "assets"
                    / "backgrounds"
                    / safe_location
                    / f"{safe_variant}.png"
                )
                logical_key = f"location:{location_id}:{variant}"
                rel: str
                if raw_value and Path(raw_value).exists():
                    try:
                        processed = normalize_cover_image(
                            raw_value,
                            destination,
                            target_size=(1280, 720),
                        )
                        rel = processed.output_path.relative_to(project_game_dir).as_posix()
                        copied_assets[logical_key] = rel
                    except Exception as exc:
                        warnings.append(
                            f"Failed to normalize background for {logical_key}: {exc}; copying raw asset."
                        )
                        rel = self._normalize_asset_entry(
                            raw_value=raw_value,
                            destination=destination,
                            placeholder=placeholder,
                            copied_assets=copied_assets,
                            logical_key=logical_key,
                            warnings=warnings,
                            project_game_dir=project_game_dir,
                        )
                else:
                    rel = self._normalize_asset_entry(
                        raw_value=raw_value,
                        destination=destination,
                        placeholder=placeholder,
                        copied_assets=copied_assets,
                        logical_key=logical_key,
                        warnings=warnings,
                        project_game_dir=project_game_dir,
                    )
                normalized_assets[location_id][variant] = rel

        config["location_assets"] = normalized_assets

    def _export_scene_images(
        self,
        project_dir: Path,
        story: Mapping[str, Any],
        normalized_story: dict[str, Any],
        copied_assets: dict[str, str],
        placeholder: Path,
        warnings: list[str],
    ) -> None:
        project_game_dir = project_dir / "game"
        scenes = self._scene_items(story)
        for scene_id, scene in scenes.items():
            cg_image = scene.get("cg_image")
            if not cg_image:
                continue

            destination = (
                project_dir
                / "game"
                / "assets"
                / "cg"
                / f"{self.sanitize_identifier(scene_id, prefix='scene')}.png"
            )
            logical_key = f"scene:{scene_id}:cg_image"
            if Path(str(cg_image)).exists():
                try:
                    processed = normalize_cover_image(
                        cg_image,
                        destination,
                        target_size=(1280, 720),
                    )
                    rel = processed.output_path.relative_to(project_game_dir).as_posix()
                    copied_assets[logical_key] = rel
                except Exception as exc:
                    warnings.append(
                        f"Failed to normalize CG for {logical_key}: {exc}; copying raw asset."
                    )
                    rel = self._normalize_asset_entry(
                        raw_value=cg_image,
                        destination=destination,
                        placeholder=placeholder,
                        copied_assets=copied_assets,
                        logical_key=logical_key,
                        warnings=warnings,
                        project_game_dir=project_game_dir,
                    )
            else:
                rel = self._normalize_asset_entry(
                    raw_value=cg_image,
                    destination=destination,
                    placeholder=placeholder,
                    copied_assets=copied_assets,
                    logical_key=logical_key,
                    warnings=warnings,
                    project_game_dir=project_game_dir,
                )
            normalized_story[scene_id]["cg_image"] = rel

    def _export_asset_manifest(
        self,
        project_dir: Path,
        normalized_story: dict[str, Any],
        source_story_path: Path | None,
        warnings: list[str],
    ) -> Optional[Path]:
        config = normalized_story.setdefault("config", {})
        manifest_value = config.get("asset_manifest_path")
        if not isinstance(manifest_value, str) or not manifest_value.strip():
            return None

        manifest_source = Path(manifest_value)
        if not manifest_source.is_absolute():
            candidates: list[Path] = []
            if source_story_path is not None:
                candidates.append(source_story_path.parent / manifest_source)
                candidates.append(source_story_path.parent / manifest_source.name)
            candidates.append(manifest_source)
            manifest_source = next((candidate for candidate in candidates if candidate.exists()), candidates[0])

        if not manifest_source.exists():
            warnings.append(f"Asset manifest not found for Ren'Py export: {manifest_source}")
            return None

        manifest_destination = (
            project_dir
            / "game"
            / "assets"
            / "manifests"
            / manifest_source.name
        )
        manifest_destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(manifest_source, manifest_destination)
        config["asset_manifest_path"] = manifest_destination.relative_to(project_dir / "game").as_posix()
        return manifest_destination

    def _choose_character_image(
        self,
        story: Mapping[str, Any],
        character_id: str,
        expression: str,
    ) -> Optional[str]:
        config = self._story_config(story)
        char_assets = config.get("character_assets", {})
        if not isinstance(char_assets, dict):
            return None
        asset_map = char_assets.get(character_id, {})
        if not isinstance(asset_map, dict):
            return None
        return asset_map.get(expression) or asset_map.get("neutral") or next(
            iter(asset_map.values()),
            None,
        )

    def _resolve_scene_background(
        self,
        story: Mapping[str, Any],
        scene: Mapping[str, Any],
    ) -> tuple[Optional[str], str]:
        location_id = scene.get("location_id")
        if not location_id:
            return None, "default"

        config = self._story_config(story)
        location_assets = config.get("location_assets", {})
        if not isinstance(location_assets, dict):
            return None, "default"
        asset_map = location_assets.get(location_id, {})
        if not isinstance(asset_map, dict):
            return None, "default"

        requested_variant = self._scene_background_variant(scene)
        fallback_order = [requested_variant, "default", "day"]
        seen_variants: set[str] = set()
        for variant in fallback_order:
            if variant in seen_variants:
                continue
            seen_variants.add(variant)
            asset_path = asset_map.get(variant)
            if asset_path:
                return asset_path, variant

        for variant, asset_path in asset_map.items():
            if asset_path:
                return asset_path, str(variant)

        return None, requested_variant

    def _scene_background(self, story: Mapping[str, Any], scene: Mapping[str, Any]) -> Optional[str]:
        return self._resolve_scene_background(story, scene)[0]

    @staticmethod
    def _scene_background_variant(scene: Mapping[str, Any]) -> str:
        assets = scene.get("assets", {}) or {}
        if isinstance(assets, dict):
            variant = assets.get("background_variant")
            if isinstance(variant, str) and variant:
                return variant
        return "default"

    @staticmethod
    def _is_terminal_scene(scene_id: str, scene: Mapping[str, Any]) -> bool:
        if scene_id in {"end", "game_over"}:
            return True
        if scene.get("is_terminal"):
            return True
        choices = scene.get("choices", [])
        return isinstance(choices, list) and not choices

    def _background_image_name(self, location_id: str, variant: str) -> str:
        safe_location = self.sanitize_identifier(location_id, prefix="location")
        safe_variant = self.sanitize_identifier(variant, prefix="variant")
        if safe_variant == "default":
            return f"bg {safe_location}"
        return f"bg {safe_location}_{safe_variant}"

    def _collect_speakers(self, story: Mapping[str, Any]) -> dict[str, str]:
        speakers: dict[str, str] = {}
        config = self._story_config(story)
        for character_id in config.get("character_assets", {}).keys():
            if isinstance(character_id, str):
                speakers[character_id] = character_id.replace("_", " ").title()

        for scene in self._scene_items(story).values():
            for key in ["speaker", *scene.get("characters_visible", [])]:
                if not isinstance(key, str) or not key:
                    continue
                speakers.setdefault(key, key.replace("_", " ").title())
        return speakers

    @staticmethod
    def _is_long_text_block(text: str) -> bool:
        """Decide when to route a passage through the scrollable reading screen."""
        plain_text = re.sub(r"\s+", " ", text or "").strip()
        return len(plain_text) > 320 or "\n\n" in (text or "")

    @staticmethod
    def _escape_script_string(value: str) -> str:
        """Escape a string for safe inclusion in generated Ren'Py script calls."""
        return (
            value.replace("\\", "\\\\")
            .replace("\r\n", "\n")
            .replace("\r", "\n")
            .replace("\n", "\\n")
            .replace('"', '\\"')
        )

    def _render_gui(self, story: Mapping[str, Any]) -> str:
        """Generate a story-themed gui.rpy file."""
        config = self._story_config(story)
        theme = self._build_theme(story)
        main_menu_background = str(config.get("title_background", "assets/placeholders/placeholder.png"))
        game_menu_background = str(config.get("menu_background", main_menu_background))

        lines = [
            "################################################################################",
            "## Generated GUI Theme",
            "################################################################################",
            "",
            "init offset = -2",
            "",
            "init python:",
            "    gui.init(1280, 720)",
            "",
            f"define gui.accent_color = '{theme['accent']}'",
            f"define gui.idle_color = '{theme['muted']}'",
            f"define gui.idle_small_color = '{self._mix_hex_colors(theme['muted'], '#ffffff', 0.12)}'",
            f"define gui.hover_color = '{theme['secondary']}'",
            "define gui.selected_color = '#ffffff'",
            f"define gui.insensitive_color = '{self._hex_with_alpha(theme['muted'], 120)}'",
            f"define gui.muted_color = '{self._mix_hex_colors(theme['panel_fill'][:7], '#000000', 0.2)}'",
            f"define gui.hover_muted_color = '{self._mix_hex_colors(theme['accent'], '#000000', 0.15)}'",
            f"define gui.text_color = '{theme['text']}'",
            f"define gui.interface_text_color = '{theme['text']}'",
            "",
            'define gui.text_font = "DejaVuSans.ttf"',
            'define gui.name_text_font = "DejaVuSans.ttf"',
            'define gui.interface_text_font = "DejaVuSans.ttf"',
            'define gui.title_text_font = "DejaVuSerif.ttf"',
            "define gui.text_size = 28",
            "define gui.name_text_size = 31",
            "define gui.interface_text_size = 23",
            "define gui.label_text_size = 30",
            "define gui.notify_text_size = 18",
            "define gui.title_text_size = 56",
            "",
            f'define gui.main_menu_background = "{main_menu_background}"',
            f'define gui.game_menu_background = "{game_menu_background}"',
            f"define gui.main_menu_text_color = '{theme['text']}'",
            "",
            "define gui.textbox_height = 226",
            "define gui.textbox_yalign = 1.0",
            "define gui.name_xpos = 98",
            "define gui.name_ypos = 18",
            "define gui.name_xalign = 0.0",
            "define gui.namebox_width = None",
            "define gui.namebox_height = None",
            "define gui.namebox_borders = Borders(18, 14, 18, 14)",
            "define gui.namebox_tile = False",
            "define gui.dialogue_xpos = 84",
            "define gui.dialogue_ypos = 74",
            "define gui.dialogue_width = 1112",
            "define gui.dialogue_text_xalign = 0.0",
            "",
            "define gui.button_width = None",
            "define gui.button_height = 54",
            "define gui.button_borders = Borders(18, 14, 18, 14)",
            "define gui.button_tile = False",
            "define gui.button_text_font = gui.interface_text_font",
            "define gui.button_text_size = gui.interface_text_size",
            f"define gui.button_text_idle_color = '{theme['text']}'",
            "define gui.button_text_hover_color = '#ffffff'",
            "define gui.button_text_selected_color = '#ffffff'",
            f"define gui.button_text_insensitive_color = '{self._hex_with_alpha(theme['muted'], 120)}'",
            "define gui.button_text_xalign = 0.5",
            "define gui.page_button_borders = Borders(16, 12, 16, 12)",
            "define gui.quick_button_borders = Borders(12, 8, 12, 8)",
            "define gui.quick_button_text_size = 16",
            f"define gui.quick_button_text_idle_color = '{theme['muted']}'",
            f"define gui.quick_button_text_selected_color = '{theme['accent']}'",
            "",
            "define gui.choice_button_width = 860",
            "define gui.choice_button_height = None",
            "define gui.choice_button_tile = False",
            "define gui.choice_button_borders = Borders(28, 18, 28, 18)",
            "define gui.choice_button_text_font = gui.text_font",
            "define gui.choice_button_text_size = 26",
            "define gui.choice_button_text_xalign = 0.5",
            f"define gui.choice_button_text_idle_color = '{theme['text']}'",
            "define gui.choice_button_text_hover_color = '#ffffff'",
            "",
            "define gui.slot_button_width = 276",
            "define gui.slot_button_height = 206",
            "define gui.slot_button_borders = Borders(18, 18, 18, 18)",
            "define gui.slot_button_text_size = 14",
            "define gui.slot_button_text_xalign = 0.5",
            f"define gui.slot_button_text_idle_color = '{theme['muted']}'",
            "define config.thumbnail_width = 256",
            "define config.thumbnail_height = 144",
            "define gui.file_slot_cols = 3",
            "define gui.file_slot_rows = 2",
            "",
            "define gui.navigation_xpos = 54",
            "define gui.skip_ypos = 12",
            "define gui.notify_ypos = 42",
            "define gui.choice_spacing = 18",
            "define gui.navigation_spacing = 10",
            "define gui.pref_spacing = 12",
            "define gui.pref_button_spacing = 8",
            "define gui.page_spacing = 8",
            "define gui.slot_spacing = 14",
            "define gui.main_menu_text_xalign = 0.0",
            "",
            "define gui.frame_borders = Borders(18, 18, 18, 18)",
            "define gui.confirm_frame_borders = Borders(28, 28, 28, 28)",
            "define gui.skip_frame_borders = Borders(14, 10, 22, 10)",
            "define gui.notify_frame_borders = Borders(14, 10, 18, 10)",
            "define gui.frame_tile = False",
            "",
            "define gui.bar_size = 18",
            "define gui.scrollbar_size = 14",
            "define gui.slider_size = 20",
            "define gui.bar_tile = False",
            "define gui.scrollbar_tile = False",
            "define gui.slider_tile = False",
            "define gui.bar_borders = Borders(8, 8, 8, 8)",
            "define gui.scrollbar_borders = Borders(6, 6, 6, 6)",
            "define gui.slider_borders = Borders(8, 8, 8, 8)",
            "define gui.vbar_borders = Borders(8, 8, 8, 8)",
            "define gui.vscrollbar_borders = Borders(6, 6, 6, 6)",
            "define gui.vslider_borders = Borders(8, 8, 8, 8)",
            'define gui.unscrollable = "hide"',
            "",
            "define config.history_length = 400",
            "define gui.history_height = None",
            "define gui.history_name_xpos = 64",
            "define gui.history_name_ypos = 0",
            "define gui.history_name_width = 180",
            "define gui.history_name_xalign = 0.0",
            "define gui.history_text_xpos = 250",
            "define gui.history_text_ypos = 4",
            "define gui.history_text_width = 770",
            "define gui.history_text_xalign = 0.0",
            "",
            "define gui.nvl_borders = Borders(18, 18, 18, 24)",
            "define gui.nvl_height = 160",
            "define gui.nvl_spacing = 12",
            "define gui.nvl_name_xpos = 150",
            "define gui.nvl_name_ypos = 0",
            "define gui.nvl_name_width = 170",
            "define gui.nvl_name_xalign = 1.0",
            "define gui.nvl_text_xpos = 340",
            "define gui.nvl_text_ypos = 8",
            "define gui.nvl_text_width = 820",
            "define gui.nvl_text_xalign = 0.0",
            "define gui.nvl_thought_xpos = 140",
            "define gui.nvl_thought_ypos = 8",
            "define gui.nvl_thought_width = 940",
            "define gui.nvl_thought_xalign = 0.0",
            "define gui.nvl_button_xpos = 340",
            "define gui.nvl_button_xalign = 0.0",
            "",
            'define gui.language = "unicode"',
            "",
            f"define gui.panel_fill_color = '{theme['panel_fill']}'",
            f"define gui.panel_soft_color = '{theme['panel_soft']}'",
            f"define gui.panel_strong_color = '{theme['panel_strong']}'",
            f"define gui.namebox_fill_color = '{theme['namebox_fill']}'",
            f"define gui.dialogue_panel_color = '{theme['panel_fill']}'",
            f"define gui.choice_idle_background = '{theme['choice_idle']}'",
            f"define gui.choice_hover_background = '{theme['choice_hover']}'",
            f"define gui.stroke_color = '{theme['stroke']}'",
            f"define gui.text_shadow_color = '{theme['text_shadow']}'",
            f"define gui.menu_overlay_color = '{theme['menu_overlay']}'",
            f"define gui.game_overlay_color = '{theme['game_overlay']}'",
            f"define gui.scroll_track_color = '{theme['scroll_track']}'",
            f"define gui.scroll_thumb_color = '{theme['scroll_thumb']}'",
            "",
            "init python:",
            "    @gui.variant",
            "    def small():",
            "        gui.text_size = 31",
            "        gui.name_text_size = 34",
            "        gui.interface_text_size = 28",
            "        gui.button_text_size = 28",
            "        gui.choice_button_width = 1180",
            "        gui.textbox_height = 250",
            "        gui.dialogue_xpos = 58",
            "        gui.dialogue_width = 1160",
            "        gui.file_slot_cols = 2",
            "        gui.file_slot_rows = 2",
            "        gui.navigation_xpos = 28",
            "",
        ]
        return "\n".join(lines)

    def _render_screen_overrides(self, story: Mapping[str, Any]) -> str:
        """Generate theme/style overrides that layer on top of the Ren'Py scaffold."""
        theme = self._build_theme(story)
        lines = [
            "",
            "################################################################################",
            "## Json2RPGDesu Theme Overrides",
            "################################################################################",
            "",
            "style default:",
            "    color gui.text_color",
            f"    outlines [(1, '{theme['text_shadow']}', 0, 0)]",
            "",
            "style gui_text:",
            "    color gui.interface_text_color",
            f"    outlines [(1, '{theme['text_shadow']}', 0, 0)]",
            "",
            "style button:",
            "    background Frame(Solid(gui.panel_soft_color), 18, 18)",
            "    hover_background Frame(Solid(gui.choice_hover_background), 18, 18)",
            "    selected_background Frame(Solid(gui.choice_hover_background), 18, 18)",
            "    insensitive_background Frame(Solid(gui.panel_soft_color), 18, 18)",
            "    xpadding 20",
            "    ypadding 12",
            "",
            "style button_text:",
            "    color gui.text_color",
            "    hover_color '#ffffff'",
            f"    outlines [(1, '{theme['text_shadow']}', 0, 0)]",
            "",
            "style frame:",
            "    background Frame(Solid(gui.panel_fill_color), 18, 18)",
            "    padding (20, 16, 20, 16)",
            "",
            "style window:",
            "    xalign 0.5",
            "    xfill True",
            "    yalign gui.textbox_yalign",
            "    ysize gui.textbox_height",
            "    left_padding 44",
            "    right_padding 44",
            "    top_padding 28",
            "    bottom_padding 24",
            "    background Frame(Solid(gui.dialogue_panel_color), 26, 26)",
            "",
            "style namebox:",
            "    xpos gui.name_xpos",
            "    xanchor gui.name_xalign",
            "    ypos gui.name_ypos",
            "    background Frame(Solid(gui.namebox_fill_color), 18, 18)",
            "    padding (20, 10, 20, 10)",
            "",
            "style say_label:",
            "    color gui.accent_color",
            "    size gui.name_text_size",
            f"    outlines [(1, '{theme['text_shadow']}', 0, 0)]",
            "",
            "style say_dialogue:",
            "    color gui.text_color",
            "    xpos gui.dialogue_xpos",
            "    xsize gui.dialogue_width",
            "    ypos gui.dialogue_ypos",
            "    adjust_spacing False",
            f"    outlines [(1, '{theme['text_shadow']}', 0, 0)]",
            "",
            "style choice_vbox:",
            "    xalign 0.5",
            "    ypos 0.53",
            "    yanchor 0.5",
            "    spacing gui.choice_spacing",
            "",
            "style choice_button:",
            "    xminimum gui.choice_button_width",
            "    yminimum 76",
            "    xpadding 24",
            "    ypadding 18",
            "    background Frame(Solid(gui.choice_idle_background), 18, 18)",
            "    hover_background Frame(Solid(gui.choice_hover_background), 18, 18)",
            "",
            "style choice_button_text:",
            "    color gui.choice_button_text_idle_color",
            "    hover_color gui.choice_button_text_hover_color",
            "    xalign 0.5",
            "    textalign 0.5",
            "    size gui.choice_button_text_size",
            "",
            "style quick_button:",
            "    background None",
            "    hover_background None",
            "    xpadding 10",
            "    ypadding 6",
            "",
            "style quick_button_text:",
            "    color gui.quick_button_text_idle_color",
            "    hover_color gui.accent_color",
            "    selected_color gui.accent_color",
            f"    outlines [(1, '{theme['text_shadow']}', 0, 0)]",
            "",
            "style navigation_button:",
            "    background Frame(Solid(gui.panel_soft_color), 18, 18)",
            "    hover_background Frame(Solid(gui.choice_hover_background), 18, 18)",
            "    selected_background Frame(Solid(gui.choice_hover_background), 18, 18)",
            "    xpadding 24",
            "    ypadding 14",
            "",
            "style navigation_button_text:",
            "    color gui.text_color",
            "    hover_color '#ffffff'",
            "    selected_color '#ffffff'",
            "",
            "style main_menu_frame:",
            "    xsize 420",
            "    yfill True",
            "    background Frame(Solid(gui.panel_strong_color), 0, 0)",
            "",
            "style main_menu_text:",
            "    color gui.main_menu_text_color",
            f"    outlines [(1, '{theme['text_shadow']}', 0, 0)]",
            "",
            "style main_menu_title:",
            "    font gui.title_text_font",
            "    color gui.accent_color",
            "    size gui.title_text_size",
            "",
            "style game_menu_outer_frame:",
            "    top_padding 110",
            "    bottom_padding 36",
            "    background Solid(gui.game_overlay_color)",
            "",
            "style game_menu_navigation_frame:",
            "    xsize 360",
            "    yfill True",
            "",
            "style game_menu_content_frame:",
            "    left_margin 24",
            "    right_margin 28",
            "    top_margin 12",
            "    bottom_margin 14",
            "    padding (28, 24, 28, 28)",
            "    background Frame(Solid(gui.panel_fill_color), 24, 24)",
            "",
            "style game_menu_label_text:",
            "    color gui.accent_color",
            "    size gui.title_text_size",
            "",
            "style return_button:",
            "    background Frame(Solid(gui.panel_soft_color), 18, 18)",
            "    hover_background Frame(Solid(gui.choice_hover_background), 18, 18)",
            "",
            "style history_window:",
            "    xfill True",
            "    ypadding 16",
            "    xpadding 18",
            "    background Frame(Solid(gui.panel_soft_color), 18, 18)",
            "",
            "style history_name_text:",
            "    color gui.accent_color",
            "",
            "style history_text:",
            "    color gui.text_color",
            f"    outlines [(1, '{theme['text_shadow']}', 0, 0)]",
            "",
            "style vscrollbar:",
            "    xsize gui.scrollbar_size",
            "    base_bar Frame(Solid(gui.scroll_track_color), 6, 6)",
            "    thumb Frame(Solid(gui.scroll_thumb_color), 6, 6)",
            "",
            "style scrollbar:",
            "    ysize gui.scrollbar_size",
            "    base_bar Frame(Solid(gui.scroll_track_color), 6, 6)",
            "    thumb Frame(Solid(gui.scroll_thumb_color), 6, 6)",
            "",
            "style slot_button:",
            "    background Frame(Solid(gui.panel_soft_color), 18, 18)",
            "    hover_background Frame(Solid(gui.choice_hover_background), 18, 18)",
            "",
            "style page_button:",
            "    background Frame(Solid(gui.panel_soft_color), 18, 18)",
            "    hover_background Frame(Solid(gui.choice_hover_background), 18, 18)",
            "",
            "style radio_button:",
            "    background Frame(Solid(gui.panel_soft_color), 18, 18)",
            "    hover_background Frame(Solid(gui.choice_hover_background), 18, 18)",
            "    foreground None",
            "",
            "style check_button:",
            "    background Frame(Solid(gui.panel_soft_color), 18, 18)",
            "    hover_background Frame(Solid(gui.choice_hover_background), 18, 18)",
            "    foreground None",
            "",
            "style help_button:",
            "    background Frame(Solid(gui.panel_soft_color), 18, 18)",
            "    hover_background Frame(Solid(gui.choice_hover_background), 18, 18)",
            "",
            "style confirm_frame:",
            "    background Frame(Solid(gui.panel_fill_color), 20, 20)",
            "",
            "style notify_frame:",
            "    background Frame(Solid(gui.panel_soft_color), 16, 16)",
            "",
            "style skip_frame:",
            "    background Frame(Solid(gui.panel_soft_color), 16, 16)",
            "",
            "style nvl_window:",
            "    background Frame(Solid(gui.panel_fill_color), 24, 24)",
            "",
            "screen scrollable_passage(speaker, body):",
            "    modal True",
            "    zorder 150",
            "",
            "    add Solid(gui.game_overlay_color)",
            "",
            "    frame:",
            "        xalign 0.5",
            "        yalign 0.5",
            "        xsize 1120",
            "        ysize 600",
            "        background Frame(Solid(gui.panel_fill_color), 24, 24)",
            "        padding (28, 22, 28, 22)",
            "",
            "        vbox:",
            "            spacing 18",
            "",
            "            if speaker:",
            "                text speaker:",
            "                    color gui.accent_color",
            "                    size gui.name_text_size",
            "",
            "            viewport:",
            "                mousewheel True",
            "                draggable True",
            "                pagekeys True",
            "                scrollbars 'vertical'",
            "                xfill True",
            "                yfill True",
            "                side_yfill True",
            "",
            "                text body:",
            "                    color gui.text_color",
            "                    size gui.text_size",
            "                    xfill True",
            "                    layout 'subtitle'",
            "",
            "            textbutton _('Continue'):",
            "                xalign 1.0",
            "                action Return()",
            "",
            "    key 'dismiss' action Return()",
            "    key 'game_menu' action Return()",
            "",
        ]
        return "\n".join(lines)

    def _render_screens(self, story: Mapping[str, Any], base_content: str) -> str:
        """Append themed overrides to the copied scaffold screens file."""
        base = base_content.rstrip()
        override_block = self._render_screen_overrides(story)
        if "screen scrollable_passage(speaker, body):" in base:
            return base
        if not base:
            return override_block.lstrip()
        return f"{base}\n\n{override_block.lstrip()}"

    def _validate_required_visual_assets(
        self,
        story: Mapping[str, Any],
        project_dir: Path,
        placeholder: Path,
    ) -> None:
        """Fail fast when a used scene resolves to broken visuals."""
        placeholder_rel = placeholder.relative_to(project_dir / "game").as_posix()
        issues: list[str] = []

        for scene_id, scene in self._scene_items(story).items():
            if self._is_terminal_scene(scene_id, scene):
                continue

            background = self._scene_background(story, scene)
            if background == placeholder_rel:
                issues.append(f"{scene_id}: background fell back to placeholder")
            elif background:
                background_path = project_dir / "game" / background
                if not background_path.exists():
                    issues.append(f"{scene_id}: missing background file {background}")

            for character_id in scene.get("characters_visible", []) or []:
                if not isinstance(character_id, str):
                    continue
                expression = str(
                    (scene.get("character_expressions", {}) or {}).get(
                        character_id,
                        scene.get("speaker_expression", "neutral"),
                    )
                )
                rel = self._choose_character_image(story, character_id, expression)
                if not rel:
                    issues.append(f"{scene_id}: missing sprite for {character_id}:{expression}")
                    continue
                if rel == placeholder_rel:
                    issues.append(f"{scene_id}: sprite for {character_id}:{expression} fell back to placeholder")
                    continue
                sprite_path = project_dir / "game" / rel
                if not sprite_path.exists():
                    issues.append(f"{scene_id}: missing sprite file {rel}")
                    continue
                try:
                    if not image_has_transparency(sprite_path):
                        issues.append(f"{scene_id}: sprite for {character_id}:{expression} is not transparent")
                except Exception as exc:
                    issues.append(f"{scene_id}: could not inspect sprite {rel} ({exc})")

        if issues:
            raise ValueError("Required visual asset validation failed: " + "; ".join(issues))

    def _scene_choice_target(self, choice: Mapping[str, Any]) -> str:
        if choice.get("next_scene"):
            return str(choice["next_scene"])
        if choice.get("success"):
            return str(choice["success"])
        if choice.get("failure"):
            return str(choice["failure"])
        requires_vote = choice.get("requires_vote")
        if isinstance(requires_vote, dict) and requires_vote.get("success_scene"):
            return str(requires_vote["success_scene"])
        voting_system = choice.get("voting_system")
        if isinstance(voting_system, dict):
            options = voting_system.get("options", [])
            if options and isinstance(options, list):
                first = options[0]
                if isinstance(first, dict) and first.get("scene"):
                    return str(first["scene"])
        return "end"

    def _render_script(
        self,
        story: Mapping[str, Any],
        scene_labels: dict[str, str],
        black_fallback_scenes: Optional[list[str]] = None,
    ) -> str:
        config = self._story_config(story)
        scenes = self._scene_items(story)
        speakers = self._collect_speakers(story)
        black_fallback_scenes = black_fallback_scenes if black_fallback_scenes is not None else []

        lines: list[str] = []
        lines.append("# Generated by Json2RPGDesu Ren'Py exporter.")
        lines.append("")
        lines.append('define narrator = Character(None)')
        for speaker_id, display_name in sorted(speakers.items()):
            safe_name = self._escape_quoted_text(display_name)
            lines.append(f'define {self.character_var(speaker_id)} = Character(_("{safe_name}"))')
        lines.append("")

        # Image declarations.
        lines.extend([
            "transform vn_left:",
            "    xalign 0.18",
            "    yalign 1.0",
            "    yoffset -86",
            "    zoom 0.405",
            "transform vn_center:",
            "    xalign 0.50",
            "    yalign 1.0",
            "    yoffset -86",
            "    zoom 0.43",
            "transform vn_right:",
            "    xalign 0.82",
            "    yalign 1.0",
            "    yoffset -86",
            "    zoom 0.405",
            "",
        ])

        for location_id, asset_map in sorted(config.get("location_assets", {}).items()):
            if not isinstance(asset_map, dict):
                continue
            safe_location = self.sanitize_identifier(location_id, prefix="location")
            default_path = (
                asset_map.get("default")
                or asset_map.get("day")
                or next(iter(asset_map.values()), None)
            )
            if default_path:
                lines.append(f'image bg {safe_location} = "{default_path}"')
            for variant, bg_path in sorted(asset_map.items()):
                if not bg_path or str(variant) == "default":
                    continue
                lines.append(
                    f'image bg {safe_location}_{self.sanitize_identifier(str(variant), prefix="variant")} = "{bg_path}"'
                )

        for character_id, asset_map in sorted(config.get("character_assets", {}).items()):
            if not isinstance(asset_map, dict):
                continue
            safe_character = self.character_var(character_id)
            for expression, rel_path in sorted(asset_map.items()):
                if not rel_path:
                    continue
                safe_expression = self.sanitize_identifier(str(expression), prefix="expression")
                lines.append(f'image {safe_character} {safe_expression} = "{rel_path}"')

        for scene_id, scene in sorted(scenes.items()):
            cg_path = scene.get("cg_image")
            if cg_path:
                lines.append(
                    f'image cg {self.sanitize_identifier(scene_id, prefix="scene")} = "{cg_path}"'
                )

        lines.append("")
        lines.append("label start:")
        lines.append("    jump " + scene_labels.get("start", "scene_start"))
        lines.append("")

        for scene_id, scene in sorted(scenes.items()):
            label_name = scene_labels[scene_id]
            lines.append(f"label {label_name}:")

            background, resolved_background_variant = self._resolve_scene_background(story, scene)
            cg_path = scene.get("cg_image")
            if cg_path:
                lines.append(f'    scene cg {self.sanitize_identifier(scene_id, prefix="scene")}')
            elif background:
                location_id = str(scene.get("location_id", ""))
                lines.append(
                    f"    scene {self._background_image_name(location_id, resolved_background_variant)}"
                )
            else:
                lines.append("    scene black")
                if not self._is_terminal_scene(scene_id, scene):
                    black_fallback_scenes.append(scene_id)

            transition = scene.get("transition_type") or config.get("default_transition", "fade")
            if transition and transition != "none":
                lines.append(f"    with {transition}")

            bgm = scene.get("bgm")
            bgm_action = str(scene.get("bgm_action", "continue"))
            if bgm and bgm_action == "stop":
                lines.append("    stop music")
            elif bgm and bgm_action != "continue":
                lines.append(f'    play music "{bgm}"')
            elif bgm and not bgm_action:
                lines.append(f'    play music "{bgm}"')

            for char_id in scene.get("characters_visible", []) or []:
                if not isinstance(char_id, str):
                    continue
                asset_map = config.get("character_assets", {}).get(char_id, {})
                if not isinstance(asset_map, dict):
                    continue
                expression = scene.get("character_expressions", {}).get(
                    char_id,
                    scene.get("speaker_expression", "neutral"),
                )
                resolved_expression = str(expression)
                if resolved_expression not in asset_map:
                    resolved_expression = "neutral" if "neutral" in asset_map else next(iter(asset_map.keys()), "neutral")
                position = str((scene.get("character_positions", {}) or {}).get(char_id, "center"))
                position_transform = {
                    "left": "vn_left",
                    "center": "vn_center",
                    "right": "vn_right",
                }.get(position, "vn_center")
                lines.append(
                    f"    show {self.character_var(char_id)} {self.sanitize_identifier(str(resolved_expression), prefix='expression')} at {position_transform}"
                )

            description = scene.get("description", {})
            text = ""
            speaker = scene.get("speaker")
            if isinstance(description, dict):
                text = str(description.get("text", "")).strip()
            if text:
                if self._is_long_text_block(text):
                    speaker_display = speakers.get(str(speaker), str(speaker).replace("_", " ").title()) if speaker else ""
                    speaker_arg = f'"{self._escape_script_string(speaker_display)}"' if speaker else "None"
                    lines.append(
                        f'    call screen scrollable_passage({speaker_arg}, "{self._escape_script_string(text)}")'
                    )
                else:
                    paragraphs = [part.strip() for part in text.split("\n\n") if part.strip()]
                    for paragraph in paragraphs:
                        escaped = self._escape_quoted_text(paragraph)
                        if speaker and isinstance(speaker, str):
                            char_var = self.character_var(speaker)
                            lines.append(f'    {char_var} "{escaped}"')
                        else:
                            lines.append(f'    narrator "{escaped}"')

            choices = scene.get("choices", [])
            if isinstance(choices, list) and choices:
                lines.append("    menu:")
                for choice in choices:
                    if not isinstance(choice, dict):
                        continue
                    choice_text = self._escape_quoted_text(str(choice.get("text", "Continue")))
                    target = self._scene_choice_target(choice)
                    target_label = scene_labels.get(target, "game_end")
                    lines.append(f'        "{choice_text}":')
                    lines.append(f"            jump {target_label}")
            else:
                lines.append("    jump game_end")

            lines.append("")

        lines.append("label game_end:")
        lines.append('    scene black')
        lines.append("    with dissolve")
        lines.append('    narrator "The End."')
        lines.append("    return")
        lines.append("")

        return "\n".join(lines)

    def _render_options(self, story: Mapping[str, Any], project_name: str, save_directory: str) -> str:
        config = self._story_config(story)
        title = str(config.get("title", project_name))
        version = str(config.get("version", "1.0"))

        lines = [
            "## Generated by Json2RPGDesu Ren'Py exporter.",
            f'define config.name = _("{title}")',
            "define gui.show_name = True",
            f'define config.version = "{version}"',
            f'define build.name = "{self.sanitize_identifier(project_name, prefix="game")}"',
            f'define build.version = "{version}"',
            "define config.has_sound = True",
            "define config.has_music = True",
            "define config.has_voice = False",
            'define config.window = "auto"',
            "define config.after_load_transition = None",
            "define config.end_game_transition = None",
            'define config.enter_transition = dissolve',
            'define config.exit_transition = dissolve',
            f'define config.save_directory = "{save_directory}"',
            'define config.window_icon = "gui/window_icon.png"',
            "",
        ]
        return "\n".join(lines)

    def _render_project_json(self, project_name: str, story: Mapping[str, Any]) -> dict[str, Any]:
        config = self._story_config(story)
        return {
            "display_name": str(config.get("title", project_name)),
            "android_build": "Release",
            "add_from": True,
            "renamed_all": True,
            "renamed_steam": True,
            "force_recompile": True,
            "build_update": True,
            "packages": ["pc", "linux", "mac"],
            "type": "hidden",
        }

    def export_story(
        self,
        story: Mapping[str, Any],
        output_dir: str | Path,
        project_name: Optional[str] = None,
        seed_template: bool = True,
        clean: bool = False,
        source_story_path: Optional[str | Path] = None,
    ) -> RenPyExportResult:
        """
        Export a canonical story dictionary into a Ren'Py project.
        """
        if not isinstance(story, Mapping):
            raise TypeError("story must be a mapping")

        config = self._story_config(story)
        base_name = project_name or str(config.get("title") or Path(output_dir).name or "renpy_story")
        safe_project_name = self.sanitize_identifier(base_name, prefix="game")
        output_dir = Path(output_dir)
        project_dir = output_dir / safe_project_name
        game_dir = project_dir / "game"
        script_path = game_dir / "script.rpy"
        options_path = game_dir / "options.rpy"
        story_path = game_dir / "story.json"
        project_json_path = project_dir / "project.json"
        warnings: list[str] = []
        copied_assets: dict[str, str] = {}
        placeholder_assets: list[str] = []

        if clean and project_dir.exists():
            self._clean_project_dir(project_dir, warnings)

        game_dir.mkdir(parents=True, exist_ok=True)
        if seed_template:
            self._copy_template_scaffold(project_dir, warnings)

        placeholder = self._placeholder_asset_path(project_dir)
        placeholder_assets.append(placeholder.relative_to(game_dir).as_posix())
        black_fallback_scenes: list[str] = []
        source_story = Path(source_story_path).resolve() if source_story_path is not None else None

        normalized_story = json.loads(json.dumps(story, ensure_ascii=False))
        normalized_story.setdefault("config", {})
        self._export_character_assets(
            project_dir,
            story,
            normalized_story,
            copied_assets,
            placeholder,
            warnings,
        )
        self._export_location_assets(
            project_dir,
            story,
            normalized_story,
            copied_assets,
            placeholder,
            warnings,
        )
        self._export_scene_images(
            project_dir,
            story,
            normalized_story,
            copied_assets,
            placeholder,
            warnings,
        )
        self._export_ui_assets(
            project_dir,
            story,
            normalized_story,
            copied_assets,
            placeholder,
            warnings,
        )
        exported_manifest_path = self._export_asset_manifest(
            project_dir,
            normalized_story,
            source_story,
            warnings,
        )

        # Make sure the normalized story can serve as a debugging artifact.
        self._write_json(story_path, normalized_story)

        scene_labels: dict[str, str] = {}
        for scene_id in self._scene_items(normalized_story).keys():
            label = self.scene_label(scene_id)
            scene_labels[scene_id] = label
        if "start" not in scene_labels:
            if scene_labels:
                warnings.append("Story did not contain a 'start' scene; using the first scene as entry point.")
                scene_labels["start"] = next(iter(scene_labels.values()))
            else:
                warnings.append("Story did not contain any scenes; using game_end as entry point.")
                scene_labels["start"] = "game_end"

        base_screens = (game_dir / "screens.rpy").read_text(encoding="utf-8") if (game_dir / "screens.rpy").exists() else ""
        self._write_text(game_dir / "gui.rpy", self._render_gui(normalized_story))
        self._write_text(game_dir / "screens.rpy", self._render_screens(normalized_story, base_screens))

        # Ren'Py script + options + project metadata.
        script_text = self._render_script(normalized_story, scene_labels, black_fallback_scenes)
        if black_fallback_scenes:
            warnings.append(
                "Non-terminal scenes fell back to black backgrounds: "
                + ", ".join(sorted(black_fallback_scenes))
            )
            if (
                normalized_story.get("config", {}).get("location_assets")
                or normalized_story.get("config", {}).get("character_assets")
            ):
                raise ValueError(warnings[-1])
        self._write_text(script_path, script_text)
        self._validate_required_visual_assets(normalized_story, project_dir, placeholder)
        save_directory = self.sanitize_identifier(safe_project_name, prefix="save")
        self._write_text(options_path, self._render_options(normalized_story, safe_project_name, save_directory))
        self._write_json(project_json_path, self._render_project_json(safe_project_name, normalized_story))

        return RenPyExportResult(
            project_dir=project_dir,
            game_dir=game_dir,
            story_path=story_path,
            script_path=script_path,
            options_path=options_path,
            project_json_path=project_json_path,
            placeholder_image_path=placeholder,
            asset_manifest_path=exported_manifest_path,
            copied_assets=copied_assets,
            placeholder_assets=placeholder_assets,
            warnings=warnings,
            scene_labels=scene_labels,
            black_fallback_scenes=black_fallback_scenes,
        )

    def build_cli_command(
        self,
        project_dir: str | Path,
        action: str,
        extra_args: Sequence[str] | None = None,
    ) -> RenPyCLICommand:
        """
        Build a Ren'Py CLI invocation for lint/test/compile/distribute.
        """
        if not self.sdk_path:
            raise ValueError("Ren'Py SDK path is not configured")

        project_dir = Path(project_dir).resolve()
        python_exe = self.sdk_path / "lib" / "py3-windows-x86_64" / "python.exe"
        if not python_exe.exists():
            python_exe = self.sdk_path / "renpy.exe"
        renpy_script = self.sdk_path / "renpy.py"

        args = [str(python_exe)]
        if renpy_script.exists():
            args.append(str(renpy_script))

        if action == "distribute":
            args.extend(["launcher", "distribute", str(project_dir)])
        elif action in {"lint", "test", "compile"}:
            args.extend([str(project_dir), action])
        else:
            raise ValueError(f"Unsupported Ren'Py action: {action}")

        if extra_args:
            args.extend(list(extra_args))

        return RenPyCLICommand(args=args, cwd=self.sdk_path.resolve())

    @staticmethod
    def distribution_artifact_pattern(project_dir: str | Path) -> str:
        """Return the glob pattern used by Ren'Py distribution outputs for this project."""
        return f"{Path(project_dir).resolve().name}-*"

    def cleanup_distribution_artifacts(
        self,
        project_dir: str | Path,
        destination_dir: str | Path,
    ) -> list[Path]:
        """Remove stale Ren'Py distribution folders/zips before a fresh build."""
        destination = Path(destination_dir)
        if not destination.exists():
            return []

        removed: list[Path] = []
        for artifact in destination.glob(self.distribution_artifact_pattern(project_dir)):
            if artifact.is_dir():
                shutil.rmtree(artifact, ignore_errors=True)
            else:
                artifact.unlink(missing_ok=True)
            removed.append(artifact)
        return removed

    def find_distribution_artifacts(
        self,
        project_dir: str | Path,
        destination_dir: str | Path,
    ) -> list[Path]:
        """List Ren'Py distribution artifacts for this project, sorted by mtime descending."""
        destination = Path(destination_dir)
        if not destination.exists():
            return []
        artifacts = list(destination.glob(self.distribution_artifact_pattern(project_dir)))
        return sorted(
            artifacts,
            key=lambda item: item.stat().st_mtime if item.exists() else 0.0,
            reverse=True,
        )

    def find_fresh_distribution_artifacts(
        self,
        project_dir: str | Path,
        destination_dir: str | Path,
        created_after: datetime,
    ) -> list[Path]:
        """Return distribution artifacts created or updated after the provided timestamp."""
        threshold = created_after.timestamp()
        return [
            artifact
            for artifact in self.find_distribution_artifacts(project_dir, destination_dir)
            if artifact.exists() and artifact.stat().st_mtime >= threshold
        ]

    def run_cli(
        self,
        project_dir: str | Path,
        action: str,
        extra_args: Sequence[str] | None = None,
        check: bool = True,
        capture_output: bool = False,
        text: bool = True,
        env: Optional[Mapping[str, str]] = None,
    ) -> subprocess.CompletedProcess[str]:
        """
        Run a Ren'Py CLI action.
        """
        command = self.build_cli_command(project_dir, action, extra_args=extra_args)
        run_env = os.environ.copy()
        if env:
            run_env.update(env)
        return subprocess.run(
            command.args,
            cwd=str(command.cwd),
            env=run_env,
            check=check,
            capture_output=capture_output,
            text=text,
        )
