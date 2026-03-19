"""Local image post-processing helpers for VN assets."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any, Optional

from PIL import Image

try:
    from rembg import remove as rembg_remove
except ImportError:  # pragma: no cover - exercised through fallback tests.
    rembg_remove = None


@dataclass
class ImagePostProcessResult:
    """Normalized output from local image post-processing."""

    output_path: Path
    metadata: dict[str, Any]


def _sample_background_colors(image: Image.Image) -> list[tuple[int, int, int]]:
    """Sample likely matte colors from the image corners and edges."""
    width, height = image.size
    inset_x = min(max(width // 32, 1), 24)
    inset_y = min(max(height // 32, 1), 24)
    sample_points = {
        (inset_x, inset_y),
        (width - 1 - inset_x, inset_y),
        (inset_x, height - 1 - inset_y),
        (width - 1 - inset_x, height - 1 - inset_y),
        (width // 2, inset_y),
        (width // 2, height - 1 - inset_y),
        (inset_x, height // 2),
        (width - 1 - inset_x, height // 2),
    }
    pixels = image.load()
    sampled: list[tuple[int, int, int]] = []
    for x, y in sorted(sample_points):
        r, g, b, _ = pixels[x, y]
        color = (int(r), int(g), int(b))
        if color not in sampled:
            sampled.append(color)
    return sampled or [(192, 192, 192)]


def _color_distance(a: tuple[int, int, int], b: tuple[int, int, int]) -> int:
    """Cheap Manhattan distance for matte-color comparisons."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2])


def _remove_background_by_corner_sampling(image: Image.Image) -> Image.Image:
    """
    Remove flat or checker-style matte backgrounds using edge color sampling.

    This is tuned for current model output where sprites often arrive on flat
    gray or faux-checker transparency backgrounds.
    """
    rgba = image.convert("RGBA")
    matte_colors = _sample_background_colors(rgba)
    pixels = rgba.load()
    width, height = rgba.size

    transparent_cutoff = 42
    soft_cutoff = 105

    for y in range(height):
        for x in range(width):
            r, g, b, a = pixels[x, y]
            if a == 0:
                continue

            rgb = (int(r), int(g), int(b))
            min_distance = min(_color_distance(rgb, matte) for matte in matte_colors)

            if min_distance <= transparent_cutoff:
                pixels[x, y] = (r, g, b, 0)
                continue

            if min_distance >= soft_cutoff:
                continue

            scale = (min_distance - transparent_cutoff) / float(soft_cutoff - transparent_cutoff)
            pixels[x, y] = (r, g, b, max(0, min(255, int(a * scale))))

    return rgba


def _alpha_metrics(image: Image.Image) -> dict[str, float]:
    """Measure how plausible a cutout looks."""
    alpha = image.getchannel("A")
    width, height = image.size
    total = max(1, width * height)
    opaque_threshold = 24

    visible_pixels = 0
    edge_pixels = 0
    opaque_edge_pixels = 0
    for y in range(height):
        for x in range(width):
            value = alpha.getpixel((x, y))
            if value > opaque_threshold:
                visible_pixels += 1
            if x in (0, width - 1) or y in (0, height - 1):
                edge_pixels += 1
                if value > opaque_threshold:
                    opaque_edge_pixels += 1

    bbox = alpha.getbbox()
    if bbox:
        bbox_area = max(1, (bbox[2] - bbox[0]) * (bbox[3] - bbox[1]))
    else:
        bbox_area = 0

    visible_ratio = visible_pixels / total
    edge_opacity_ratio = opaque_edge_pixels / max(1, edge_pixels)
    bbox_ratio = bbox_area / total if bbox_area else 0.0
    transparency_ratio = 1.0 - visible_ratio

    return {
        "visible_ratio": round(visible_ratio, 4),
        "edge_opacity_ratio": round(edge_opacity_ratio, 4),
        "bbox_ratio": round(bbox_ratio, 4),
        "transparency_ratio": round(transparency_ratio, 4),
    }


def _quality_is_acceptable(metrics: dict[str, float]) -> bool:
    """Decide whether the quick matte cleanup produced a usable cutout."""
    return (
        0.08 <= metrics.get("visible_ratio", 0.0) <= 0.86
        and metrics.get("edge_opacity_ratio", 1.0) <= 0.18
        and metrics.get("bbox_ratio", 0.0) <= 0.9
        and metrics.get("transparency_ratio", 0.0) >= 0.12
    )


def _remove_background_with_rembg(image: Image.Image) -> Optional[Image.Image]:
    """Run local AI cutout when rembg is available."""
    if rembg_remove is None:
        return None

    raw_buffer = BytesIO()
    image.convert("RGBA").save(raw_buffer, format="PNG")
    removed = rembg_remove(raw_buffer.getvalue())
    result = Image.open(BytesIO(removed)).convert("RGBA")
    result.load()
    return result


def _crop_to_visible_bounds(image: Image.Image) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """Crop transparent edges while preserving the visible subject."""
    alpha = image.getchannel("A")
    bbox = alpha.getbbox()
    if not bbox:
        return image.copy(), (0, 0, image.size[0], image.size[1])
    return image.crop(bbox), bbox


def _normalize_bust_up(
    image: Image.Image,
    canvas_size: tuple[int, int] = (1024, 1536),
    subject_height_ratio: float = 0.74,
    subject_width_ratio: float = 0.78,
) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """Fit a cropped sprite into a consistent bust-up VN canvas."""
    cropped, crop_box = _crop_to_visible_bounds(image)
    canvas_width, canvas_height = canvas_size
    width, height = cropped.size

    if width <= 0 or height <= 0:
        empty = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
        return empty, crop_box

    target_width = int(canvas_width * subject_width_ratio)
    target_height = int(canvas_height * subject_height_ratio)
    scale = min(target_width / width, target_height / height)
    resized = cropped.resize(
        (max(1, int(width * scale)), max(1, int(height * scale))),
        Image.Resampling.LANCZOS,
    )

    canvas = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
    top_margin = int(canvas_height * 0.08)
    bottom_anchor = int(canvas_height * 0.92)
    x_pos = (canvas_width - resized.size[0]) // 2
    y_pos = max(top_margin, bottom_anchor - resized.size[1])
    canvas.alpha_composite(resized, (x_pos, y_pos))
    return canvas, crop_box


def postprocess_character_sprite(
    source_path: str | Path,
    output_path: str | Path | None = None,
    display_profile: str = "bust_up_v1",
) -> ImagePostProcessResult:
    """Clean, crop, and normalize a generated character sprite."""
    source = Path(source_path)
    original = Image.open(source).convert("RGBA")
    original.load()

    quick_cut = _remove_background_by_corner_sampling(original)
    quick_metrics = _alpha_metrics(quick_cut)
    final_image = quick_cut
    removal_method = "gray_chroma"
    quality_metrics = quick_metrics

    if not _quality_is_acceptable(quick_metrics):
        rembg_image = _remove_background_with_rembg(original)
        if rembg_image is not None:
            rembg_metrics = _alpha_metrics(rembg_image)
            final_image = rembg_image
            quality_metrics = rembg_metrics
            removal_method = "hybrid_local_rembg"

    normalized, crop_box = _normalize_bust_up(final_image)
    final_metrics = _alpha_metrics(normalized)

    destination = (
        Path(output_path)
        if output_path is not None
        else source.with_name(f"{source.stem}_processed.png")
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    normalized.save(destination, format="PNG")

    return ImagePostProcessResult(
        output_path=destination,
        metadata={
            "background_removed": final_metrics.get("transparency_ratio", 0.0) > 0.12,
            "removal_method": removal_method,
            "source_size": list(original.size),
            "output_size": list(normalized.size),
            "crop_box": list(crop_box),
            "display_profile": display_profile,
            "alpha_metrics": final_metrics,
            "raw_alpha_metrics": quick_metrics,
            "source_path": str(source),
        },
    )


def normalize_cover_image(
    source_path: str | Path,
    output_path: str | Path,
    target_size: tuple[int, int] = (1280, 720),
    overlay_rgba: tuple[int, int, int, int] | None = None,
) -> ImagePostProcessResult:
    """Resize an image to a fixed cover-fit canvas."""
    source = Path(source_path)
    image = Image.open(source).convert("RGBA")
    image.load()

    target_width, target_height = target_size
    scale = max(target_width / image.size[0], target_height / image.size[1])
    resized = image.resize(
        (max(1, int(image.size[0] * scale)), max(1, int(image.size[1] * scale))),
        Image.Resampling.LANCZOS,
    )

    left = max(0, (resized.size[0] - target_width) // 2)
    top = max(0, (resized.size[1] - target_height) // 2)
    cropped = resized.crop((left, top, left + target_width, top + target_height))

    if overlay_rgba is not None:
        overlay = Image.new("RGBA", target_size, overlay_rgba)
        cropped = Image.alpha_composite(cropped, overlay)

    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    cropped.save(destination, format="PNG")

    return ImagePostProcessResult(
        output_path=destination,
        metadata={
            "source_size": list(image.size),
            "output_size": [target_width, target_height],
            "crop_box": [left, top, left + target_width, top + target_height],
            "display_profile": "cover_1280x720",
            "source_path": str(source),
        },
    )


def image_has_transparency(source_path: str | Path, alpha_threshold: int = 0) -> bool:
    """Return True when an image contains transparent pixels."""
    image = Image.open(source_path).convert("RGBA")
    image.load()
    alpha = image.getchannel("A")
    minimum, maximum = alpha.getextrema()
    return minimum <= alpha_threshold < maximum
