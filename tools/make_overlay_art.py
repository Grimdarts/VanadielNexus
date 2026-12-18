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


def draw_icon_tile_masks():
    size, radius, scale = 24, 4, 8
    box = (0, 0, size * scale - 1, size * scale - 1)
    well = Image.new("L", (size * scale, size * scale), 0)
    ImageDraw.Draw(well).rounded_rectangle(box, radius=radius * scale, fill=255)
    well_small = well.resize((size, size), Image.Resampling.LANCZOS)
    well_rgba = Image.new("RGBA", (size, size), "white")
    well_rgba.putalpha(well_small)
    well_rgba.save(OUT / "icon_well.png")

    rim = Image.new("L", (size * scale, size * scale), 0)
    d = ImageDraw.Draw(rim)
    d.rounded_rectangle(box, radius=radius * scale, fill=255)
    inner = (scale, scale, (size - 1) * scale - 1, (size - 1) * scale - 1)
    d.rounded_rectangle(inner, radius=(radius - 1) * scale, fill=0)
    rim_small = rim.resize((size, size), Image.Resampling.LANCZOS)
    rim_rgba = Image.new("RGBA", (size, size), "white")
    rim_rgba.putalpha(rim_small)
    rim_rgba.save(OUT / "icon_rim.png")


def draw_classic_slices():
    classic_root = OUT / "classic"
    specs = {
        "ffxi": (11, 16, 147, 152, False),
        "ffxiv": (11, 16, 147, 152, False),
        "ffxiv-legacy": (147, 153, 147, 153, True),
    }
    for look, (lx0, lx1, rx0, rx1, mirror_left) in specs.items():
        folder = classic_root / look
        bg_path = folder / "bar_bg.png"
        fg_path = folder / "hp_fg.png"
        if not bg_path.is_file() or not fg_path.is_file():
            continue
        bg = Image.open(bg_path).convert("RGBA")
        cap_r = bg.crop((rx0, 0, rx1, 12))
        cap_l = cap_r.transpose(Image.FLIP_LEFT_RIGHT) if mirror_left else bg.crop((lx0, 0, lx1, 12))
        mid = bg.crop((75, 0, 76, 12))
        if mirror_left:
            mid.putpixel((0, 11), (0, 0, 0, 0))
        cap_l.save(folder / "cap_l.png")
        mid.save(folder / "track_mid.png")
        cap_r.save(folder / "cap_r.png")

        fg = Image.open(fg_path).convert("RGBA")
        vals = [max(fg.getpixel((70, y))[:3]) for y in range(fg.height)]
        peak = max(vals) or 1
        strip = Image.new("RGBA", (1, fg.height))
        for y, v in enumerate(vals):
            g = max(40, min(255, round(v * 255 / peak)))
            strip.putpixel((0, y), (g, g, g, fg.getpixel((70, y))[3]))
        strip.save(folder / "bar_fill.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    draw_masks("panel", 8)
    draw_masks("edge", 8)
    draw_masks("cap", 4)
    draw_info_icons()
    draw_bar_materials()
    draw_icon_tile_masks()
    draw_classic_slices()
    Image.new("RGBA", (1, 1), "white").save(OUT / "fill.png")
