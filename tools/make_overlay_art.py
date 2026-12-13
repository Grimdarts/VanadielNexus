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


def draw_info_icons():
    scale = 8
    for name in ("clock", "speed", "dist"):
        mask = Image.new("L", (11 * scale, 11 * scale))
        draw = ImageDraw.Draw(mask)

        def line(*points):
            draw.line([(round(x * scale), round(y * scale)) for x, y in points],
                      fill=255, width=scale)

        if name == "clock":
            draw.ellipse((scale, scale, 10 * scale - 1, 10 * scale - 1), outline=255, width=scale)
            line((5.5, 2.5), (5.5, 5.5), (8, 7))
        elif name == "speed":
            for x in (2, 5):
                line((x, 2.5), (x + 3, 5.5), (x, 8.5))
        else:
            draw.ellipse((2 * scale, 2 * scale, 9 * scale - 1, 9 * scale - 1), outline=255, width=scale)
            line((5.5, 0), (5.5, 3.5))
            line((5.5, 7.5), (5.5, 11))
            line((0, 5.5), (3.5, 5.5))
            line((7.5, 5.5), (11, 5.5))
        icon = Image.new("RGBA", (11, 11), "white")
        icon.putalpha(mask.resize(icon.size, Image.Resampling.LANCZOS))
        icon.save(OUT / f"glyph_{name}.png")


def draw_bar_materials():
    for name in ("crystal", "rune"):
        image = Image.new("RGBA", (64, 64))
        draw = ImageDraw.Draw(image)
        if name == "crystal":
            draw.polygon(((32, 0), (62, 31), (32, 63), (2, 31)), fill=(255, 255, 255, 135))
            draw.line(((32, 0), (32, 63), (61, 31), (3, 31), (32, 0)), fill="white", width=5)
        else:
            draw.line(((12, 58), (12, 8), (49, 30), (12, 45)), fill="white", width=8)
            draw.line(((32, 42), (52, 59)), fill=(255, 255, 255, 140), width=7)
        image.resize((8, 8), Image.Resampling.LANCZOS).save(OUT / f"material_{name}.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    draw_masks("panel", 8)
    draw_masks("edge", 8)
    draw_masks("cap", 4)
    draw_info_icons()
    draw_bar_materials()
    Image.new("RGBA", (1, 1), "white").save(OUT / "fill.png")
