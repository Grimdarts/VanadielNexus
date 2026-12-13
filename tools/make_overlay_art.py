"""Draw white overlay masks for Windower to tint at runtime."""
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parents[1] / "vanadiel_nexus/resources/nexus_overlay/art"


def draw_masks(name, radius):
    scale = 8
    corner = radius * scale
    base = Image.new("L", (corner * 2, corner * 2))
    ImageDraw.Draw(base).ellipse((0, 0, 2 * corner - 1, 2 * corner - 1), fill=255)
    if name == "edge":
        ImageDraw.Draw(base).ellipse((scale, scale, 2 * corner - scale - 1, 2 * corner - scale - 1), fill=0)
    base = base.resize((2 * radius, 2 * radius), Image.Resampling.LANCZOS)
    for side, x, y in (("tl", 0, 0), ("tr", radius, 0), ("bl", 0, radius), ("br", radius, radius)):
        mask = base.crop((x, y, x + radius, y + radius))
        picture = Image.new("RGBA", mask.size, "white")
        picture.putalpha(mask)
        picture.save(OUT / f"{name}_{side}.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    draw_masks("panel", 8)
    draw_masks("edge", 8)
    draw_masks("cap", 4)
    Image.new("RGBA", (1, 1), "white").save(OUT / "fill.png")
