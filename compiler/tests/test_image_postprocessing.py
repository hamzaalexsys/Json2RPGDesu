"""Tests for local image post-processing helpers."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from compiler.utils import image_postprocessing as ipp


def _write_test_sprite(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGBA", (400, 600), (190, 190, 190, 255))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((100, 70, 300, 560), radius=48, fill=(120, 180, 240, 255))
    draw.ellipse((145, 120, 255, 230), fill=(255, 230, 216, 255))
    image.save(path, format="PNG")


def test_postprocess_character_sprite_removes_gray_background_and_normalizes_canvas(tmp_path):
    source = tmp_path / "raw_sprite.png"
    _write_test_sprite(source)

    result = ipp.postprocess_character_sprite(source)
    processed = Image.open(result.output_path).convert("RGBA")

    assert result.output_path.exists()
    assert processed.size == (1024, 1536)
    assert processed.getpixel((0, 0))[3] == 0
    assert result.metadata["background_removed"] is True
    assert result.metadata["display_profile"] == "bust_up_v1"
    assert result.metadata["source_size"] == [400, 600]
    assert result.metadata["output_size"] == [1024, 1536]


def test_postprocess_character_sprite_uses_rembg_fallback_when_quick_matte_is_rejected(tmp_path, monkeypatch):
    source = tmp_path / "fallback_sprite.png"
    _write_test_sprite(source)

    def fake_quality(_: dict[str, float]) -> bool:
        return False

    def fake_rembg(image: Image.Image) -> Image.Image:
        result = Image.new("RGBA", image.size, (0, 0, 0, 0))
        result.alpha_composite(image.crop((90, 50, 310, 580)), (90, 50))
        return result

    monkeypatch.setattr(ipp, "_quality_is_acceptable", fake_quality)
    monkeypatch.setattr(ipp, "_remove_background_with_rembg", fake_rembg)

    result = ipp.postprocess_character_sprite(source)

    assert result.metadata["removal_method"] == "hybrid_local_rembg"
    assert result.metadata["background_removed"] is True
