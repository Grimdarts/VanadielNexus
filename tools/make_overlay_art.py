"""Draw white overlay masks for Windower to tint at runtime, plus original job icon tiles."""
from pathlib import Path
import math

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[1] / "vanadiel_nexus/resources/nexus_overlay/art"
JOBS_OUT = OUT / "jobs"

ALL_JOBS = (
    "WAR", "MNK", "WHM", "BLM", "RDM", "THF", "PLD", "DRK", "BST", "BRD", "RNG",
    "SAM", "NIN", "DRG", "SMN", "BLU", "COR", "PUP", "DNC", "SCH", "GEO", "RUN",
)

# Each job: (top_rgb, bottom_rgb, rim_rgb, accent_rgb) — distinct job-family hues with high glyph contrast.
JOB_PALETTES = {
    "WAR": ((196, 62, 50),  (124, 30, 26),  (242, 184, 152), (245, 200, 110)),
    "MNK": ((214, 114, 34), (138, 60, 14),  (252, 206, 142), (255, 224, 130)),
    "WHM": ((74, 156, 174), (36, 92, 112),  (228, 248, 255), (218, 56, 64)),
    "BLM": ((96, 60, 168),  (48, 26, 98),   (208, 182, 255), (245, 198, 76)),
    "RDM": ((188, 36, 66),  (112, 18, 38),  (250, 176, 190), (248, 212, 112)),
    "THF": ((36, 134, 86),  (18, 76, 48),   (162, 236, 196), (222, 234, 245)),
    "PLD": ((42, 108, 196), (22, 58, 122),  (178, 214, 255), (246, 206, 94)),
    "DRK": ((112, 34, 62),  (54, 14, 30),   (224, 142, 168), (235, 102, 118)),
    "BST": ((158, 104, 48), (94, 56, 22),   (238, 200, 150), (248, 218, 144)),
    "BRD": ((176, 78, 126), (104, 38, 72),  (248, 192, 218), (250, 210, 96)),
    "RNG": ((66, 134, 58),  (34, 78, 30),   (186, 236, 172), (246, 208, 104)),
    "SAM": ((186, 54, 40),  (110, 24, 20),  (248, 190, 148), (252, 206, 84)),
    "NIN": ((58, 74, 116),  (28, 36, 64),   (168, 196, 244), (110, 226, 248)),
    "DRG": ((46, 124, 188), (24, 68, 118),  (176, 224, 255), (146, 232, 255)),
    "SMN": ((32, 146, 124), (16, 84, 74),   (164, 242, 224), (242, 92, 108)),
    "BLU": ((28, 92, 178),  (14, 48, 106),  (154, 208, 255), (102, 234, 255)),
    "COR": ((132, 62, 52),  (74, 30, 26),   (236, 184, 162), (248, 204, 88)),
    "PUP": ((178, 94, 54),  (108, 48, 24),  (246, 196, 164), (104, 228, 248)),
    "DNC": ((198, 56, 124), (118, 26, 70),  (255, 182, 218), (252, 210, 102)),
    "SCH": ((72, 96, 152),  (38, 52, 92),   (188, 208, 248), (248, 204, 88)),
    "GEO": ((54, 148, 86),  (26, 86, 48),   (174, 244, 194), (112, 238, 242)),
    "RUN": ((52, 112, 148), (26, 60, 88),   (166, 226, 250), (120, 242, 255)),
}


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


def _rounded_mask(size: int, radius: int, inset: int = 0) -> Image.Image:
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (inset, inset, size - 1 - inset, size - 1 - inset), radius=radius, fill=255,
    )
    return mask


def _draw_job_tile_base(job: str, size: int = 256) -> Image.Image:
    """Create a 4x-supersampled framed tile that reads on both dark night and bright snow."""
    top_rgb, bot_rgb, rim_rgb, _acc = JOB_PALETTES[job]
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    # Outer dark outline (guarantees strong edge on bright snow).
    outer_mask = _rounded_mask(size, radius=42, inset=4)
    img.paste(Image.new("RGBA", (size, size), (10, 14, 24, 255)), (0, 0), outer_mask)

    # Luminous inner rim (guarantees separation on dark night).
    rim_mask = _rounded_mask(size, radius=34, inset=14)
    img.paste(Image.new("RGBA", (size, size), (*rim_rgb, 245)), (0, 0), rim_mask)

    # Rich vertical gradient interior.
    grad = Image.new("RGBA", (size, size))
    gd = ImageDraw.Draw(grad)
    for y in range(size):
        t = y / max(1, size - 1)
        r = round(top_rgb[0] * (1 - t) + bot_rgb[0] * t)
        g = round(top_rgb[1] * (1 - t) + bot_rgb[1] * t)
        b = round(top_rgb[2] * (1 - t) + bot_rgb[2] * t)
        gd.line([(0, y), (size, y)], fill=(r, g, b, 255))
    inner_mask = _rounded_mask(size, radius=26, inset=24)
    img.paste(grad, (0, 0), inner_mask)

    # Subtle top sheen highlight inside the frame.
    sheen = Image.new("RGBA", (size, size), (255, 255, 255, 0))
    sd = ImageDraw.Draw(sheen)
    sd.rounded_rectangle((28, 28, size - 29, size // 2 - 4), radius=20, fill=(255, 255, 255, 26))
    img = Image.alpha_composite(img, sheen)
    return img


def _draw_job_symbol(draw: ImageDraw.ImageDraw, job: str, fg, acc, off=(0, 0)) -> None:
    """Draw bold, original, 16px-legible geometric headpiece/symbol on a 256x256 canvas."""
    ox, oy = off

    def P(x, y):
        return (round(x + ox), round(y + oy))

    def poly(pts, fill=fg):
        draw.polygon([P(x, y) for x, y in pts], fill=fill)

    def box(x0, y0, x1, y1, r=0, fill=fg, outline=None, width=1):
        coords = (round(x0 + ox), round(y0 + oy), round(x1 + ox), round(y1 + oy))
        if r:
            draw.rounded_rectangle(coords, radius=r, fill=fill, outline=outline, width=width)
        else:
            draw.rectangle(coords, fill=fill, outline=outline, width=width)

    def ell(x0, y0, x1, y1, fill=fg, outline=None, width=1):
        draw.ellipse((round(x0 + ox), round(y0 + oy), round(x1 + ox), round(y1 + oy)),
                     fill=fill, outline=outline, width=width)

    def seg(pts, fill=fg, width=18):
        draw.line([P(x, y) for x, y in pts], fill=fill, width=width, joint="curve")

    dark = (14, 18, 30, 235)

    if job == "WAR":
        # Horned war helm: curved twin horns + bold domed helm + T-visor.
        poly([(76, 128), (44, 88), (48, 54), (72, 76), (92, 102)], fill=acc)
        poly([(180, 128), (212, 88), (208, 54), (184, 76), (164, 102)], fill=acc)
        ell(72, 76, 184, 182, fill=fg)
        box(76, 128, 180, 198, r=14, fill=fg)
        # Visor T cutout
        box(94, 134, 162, 152, r=5, fill=dark)
        box(118, 144, 138, 198, r=4, fill=dark)

    elif job == "MNK":
        # Raised martial fist with wrist wrap.
        box(68, 74, 188, 156, r=24, fill=fg)
        # Knuckle dividers
        for x in (98, 128, 158):
            box(x - 4, 74, x + 4, 120, fill=dark)
        # Thumb tucked across front
        box(64, 122, 134, 156, r=14, fill=acc)
        # Wrist wrap
        box(86, 162, 170, 200, r=10, fill=acc)

    elif job == "WHM":
        # Classic white mage hooded cowl with crimson brow chevrons & draped shoulders.
        poly([(128, 46), (178, 96), (200, 188), (56, 188), (78, 96)], fill=fg)
        # Soft recessed face shadow (arched, not circular)
        poly([(100, 122), (128, 104), (156, 122), (150, 174), (106, 174)], fill=dark)
        # Crimson trim chevron at brow + corner hem triangles
        poly([(128, 56), (156, 94), (128, 84), (100, 94)], fill=acc)
        poly([(56, 188), (94, 188), (72, 162)], fill=acc)
        poly([(200, 188), (162, 188), (184, 162)], fill=acc)

    elif job == "BLM":
        # Tall bent pointed wizard hat + wide brim + gold band.
        poly([(50, 174), (206, 174), (188, 198), (68, 198)], fill=fg)
        ell(46, 162, 210, 196, fill=fg)
        poly([(80, 168), (118, 52), (186, 78), (154, 96), (176, 168)], fill=fg)
        # Gold hatband
        poly([(82, 152), (174, 152), (178, 170), (78, 170)], fill=acc)

    elif job == "RDM":
        # Wide-brimmed feathered chapeau with tall sweeping white plume.
        # Tall sweeping feather plume curving up-right
        poly([(136, 114), (168, 50), (212, 46), (198, 88), (166, 124)], fill=fg)
        # Slanted crimson-shadowed crown (warm ivory-tinted highlight)
        poly([(78, 154), (92, 92), (154, 92), (168, 154)], fill=acc)
        box(78, 138, 168, 154, r=4, fill=dark)
        # Sweeping wide brim
        poly([(38, 164), (126, 146), (216, 164), (196, 192), (58, 192)], fill=fg)

    elif job == "THF":
        # Crossed twin daggers.
        # Left-to-right dagger
        poly([(62, 62), (100, 74), (184, 158), (158, 184), (74, 100)], fill=fg)
        seg([(144, 186), (188, 142)], fill=acc, width=18)
        seg([(166, 166), (196, 196)], fill=acc, width=18)
        # Right-to-left dagger
        poly([(194, 62), (156, 74), (72, 158), (98, 184), (182, 100)], fill=fg)
        seg([(112, 186), (68, 142)], fill=acc, width=18)
        seg([(90, 166), (60, 196)], fill=acc, width=18)

    elif job == "PLD":
        # Kite heater shield with bold gold cross.
        poly([(64, 58), (192, 58), (192, 130), (128, 204), (64, 130)], fill=fg)
        # Inner gold cross
        box(116, 70, 140, 186, r=4, fill=acc)
        box(76, 106, 180, 130, r=4, fill=acc)

    elif job == "DRK":
        # Bold sweeping crescent war scythe.
        seg([(84, 200), (176, 66)], fill=fg, width=20)
        poly([
            (184, 62), (120, 48), (62, 78), (44, 134),
            (78, 114), (114, 92), (168, 102),
        ], fill=acc)

    elif job == "BST":
        # Bold beast paw print (1 large palm pad + 4 toe pads).
        ell(82, 126, 174, 198, fill=fg)
        ell(56, 86, 94, 130, fill=acc)
        ell(94, 58, 130, 104, fill=acc)
        ell(132, 58, 168, 104, fill=acc)
        ell(164, 86, 202, 130, fill=acc)

    elif job == "BRD":
        # Graceful open-frame golden harp with two crisp spaced strings.
        # Pillar (left) + tapered soundbox (right) + sweeping S-arch top
        seg([(74, 58), (74, 194)], fill=acc, width=20)
        seg([(64, 192), (164, 192)], fill=acc, width=20)
        poly([(146, 196), (178, 98), (198, 104), (170, 196)], fill=fg)
        seg([(72, 62), (124, 52), (156, 78), (188, 102)], fill=acc, width=18)
        # Two crisp spaced strings leaving open space so it reads at 16px
        seg([(106, 68), (106, 184)], fill=fg, width=9)
        seg([(134, 80), (134, 184)], fill=fg, width=9)

    elif job == "RNG":
        # Drawn recurve bow with arrow pointing upper-right.
        seg([(74, 72), (126, 78), (166, 118), (176, 176)], fill=fg, width=18)
        seg([(76, 74), (174, 174)], fill=acc, width=7)
        seg([(64, 192), (188, 68)], fill=acc, width=14)
        poly([(196, 60), (152, 68), (188, 104)], fill=fg)

    elif job == "SAM":
        # Kabuto helmet with sweeping golden crescent-moon kuwagata horns.
        poly([
            (128, 118), (70, 86), (50, 48), (76, 56),
            (104, 88), (128, 96), (152, 88), (180, 56),
            (206, 48), (186, 86),
        ], fill=acc)
        ell(76, 94, 180, 174, fill=fg)
        poly([(54, 152), (202, 152), (212, 194), (44, 194)], fill=fg)
        box(72, 152, 184, 168, fill=dark)

    elif job == "NIN":
        # Bold 4-point shuriken throwing star with center hole.
        poly([
            (128, 46), (150, 106), (210, 128), (150, 150),
            (128, 210), (106, 150), (46, 128), (106, 106),
        ], fill=fg)
        ell(108, 108, 148, 148, fill=acc)
        ell(118, 118, 138, 138, fill=dark)

    elif job == "DRG":
        # Winged dragoon helm (swept-back dragon wings + pointed visor).
        poly([(92, 118), (44, 62), (60, 124), (78, 142)], fill=acc)
        poly([(164, 118), (212, 62), (196, 124), (178, 142)], fill=acc)
        poly([(128, 56), (176, 126), (158, 198), (128, 174), (98, 198), (80, 126)], fill=fg)
        poly([(98, 124), (128, 136), (158, 124), (148, 146), (108, 146)], fill=dark)

    elif job == "SMN":
        # Graceful tapered summoner forehead horn rising from golden circlet + ruby jewel.
        poly([(114, 150), (122, 92), (156, 44), (164, 52), (144, 106), (144, 150)], fill=fg)
        box(58, 150, 198, 186, r=18, fill=fg)
        ell(106, 148, 150, 190, fill=acc)

    elif job == "BLU":
        # Pronounced curved scimitar + glowing azure 4-point star.
        poly([
            (72, 170), (108, 144), (146, 102), (174, 54),
            (204, 62), (188, 118), (144, 166), (92, 188),
        ], fill=fg)
        seg([(62, 152), (102, 194)], fill=acc, width=18)
        seg([(54, 196), (82, 170)], fill=acc, width=18)
        poly([(84, 54), (94, 76), (116, 86), (94, 96), (84, 118), (74, 96), (52, 86), (74, 76)], fill=acc)

    elif job == "COR":
        # Bold Corsair gaming die (iconic 5-pip ivory die with golden rim accents).
        box(58, 58, 198, 198, r=28, fill=fg)
        box(66, 66, 190, 190, r=22, fill=None, outline=acc, width=10)
        for px, py in ((94, 94), (162, 94), (128, 128), (94, 162), (162, 162)):
            ell(px - 14, py - 14, px + 14, py + 14, fill=dark)

    elif job == "PUP":
        # Automaton puppet head: dome + ear-bolts + bright cyan eyes + plume.
        box(48, 116, 72, 156, r=8, fill=acc)
        box(184, 116, 208, 156, r=8, fill=acc)
        seg([(128, 80), (128, 52)], fill=acc, width=14)
        ell(114, 44, 142, 72, fill=acc)
        box(68, 78, 188, 192, r=40, fill=fg)
        ell(88, 118, 118, 148, fill=dark)
        ell(138, 118, 168, 148, fill=dark)
        ell(95, 125, 111, 141, fill=acc)
        ell(145, 125, 161, 141, fill=acc)
        box(100, 164, 156, 176, r=5, fill=dark)

    elif job == "DNC":
        # Open folding dancer fan with golden ribs.
        poly([(128, 192), (48, 102), (82, 66), (128, 56), (174, 66), (208, 102)], fill=fg)
        for tx, ty in ((62, 104), (94, 74), (128, 66), (162, 74), (194, 104)):
            seg([(128, 188), (tx, ty)], fill=acc, width=10)
        ell(110, 174, 146, 204, fill=acc)

    elif job == "SCH":
        # Academic mortarboard cap + hanging gold tassel.
        poly([(128, 62), (212, 108), (128, 154), (44, 108)], fill=fg)
        poly([(80, 134), (128, 160), (176, 134), (176, 182), (128, 198), (80, 182)], fill=fg)
        seg([(128, 108), (186, 138), (186, 188)], fill=acc, width=14)
        ell(174, 176, 198, 202, fill=acc)

    elif job == "GEO":
        # Geomancer handbell with top ring & glowing clapper.
        ell(106, 48, 150, 88, fill=None, outline=acc, width=14)
        poly([(100, 84), (156, 84), (196, 174), (60, 174)], fill=fg)
        box(52, 164, 204, 184, r=9, fill=fg)
        ell(112, 176, 144, 206, fill=acc)

    elif job == "RUN":
        # Luminous diamond rune crystal with bold vertical rune stave.
        poly([(128, 46), (202, 128), (128, 210), (54, 128)], fill=None)
        draw.polygon([P(128, 48), P(200, 128), P(128, 208), P(56, 128)], fill=dark, outline=acc)
        seg([(128, 52), (196, 128), (128, 204), (60, 128), (128, 52)], fill=acc, width=14)
        # Bold Futhark-style stave inside
        seg([(128, 76), (128, 180)], fill=fg, width=16)
        seg([(128, 106), (160, 128), (128, 150)], fill=fg, width=14)
        seg([(98, 128), (128, 106)], fill=fg, width=14)


def draw_job_icon(job: str, size: int = 64) -> Image.Image:
    """Render one original 64x64 transparent job tile icon."""
    canvas_size = 256
    tile = _draw_job_tile_base(job, canvas_size)
    _top, _bot, _rim, acc = JOB_PALETTES[job]

    # Drop shadow pass behind the glyph for crisp legibility at 16px.
    shadow_layer = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    _draw_job_symbol(ImageDraw.Draw(shadow_layer), job, (10, 14, 22, 190), (10, 14, 22, 190), off=(0, 8))
    tile = Image.alpha_composite(tile, shadow_layer)

    # Crisp ivory-white primary + luminous job accent pass.
    glyph_layer = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    _draw_job_symbol(ImageDraw.Draw(glyph_layer), job, (248, 250, 255, 255), (*acc, 255), off=(0, 0))
    tile = Image.alpha_composite(tile, glyph_layer)

    return tile.resize((size, size), Image.Resampling.LANCZOS)


def draw_job_icons(out_dir: Path | None = None) -> list[Path]:
    """Generate all 22 job icons (64x64 transparent PNGs) under nexus_overlay/art/jobs/."""
    target = out_dir or JOBS_OUT
    target.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for job in ALL_JOBS:
        path = target / f"{job}.png"
        draw_job_icon(job, 64).save(path)
        written.append(path)
    return written


def render_job_icon_sheet(out_path: Path, icons_dir: Path | None = None) -> Path:
    """Save a comparison sheet showing all 22 job icons at 64px, 24px, and 16px on dark and bright snow."""
    src_dir = icons_dir or JOBS_OUT
    cols = 11
    rows = 2
    cell_w = 104
    margin = 24
    header_h = 44
    section_gap = 22

    # Each backdrop panel shows 2 rows x 11 cols, and each cell has: 64px + 24px + 16px + job code label.
    cell_h = 114
    panel_w = cols * cell_w + 32
    panel_h = rows * cell_h + 44
    total_w = panel_w + 2 * margin
    total_h = header_h + panel_h * 2 + section_gap + margin * 2

    sheet = Image.new("RGBA", (total_w, total_h), (14, 19, 32, 255))
    draw = ImageDraw.Draw(sheet)

    try:
        title_font = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 18)
        sub_font = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 13)
        lbl_font = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 11)
    except OSError:
        title_font = sub_font = lbl_font = ImageFont.load_default()

    draw.text((margin, 14), "Vana'diel Nexus — All 22 Job Icons (64px, 24px, 16px on Dark & Bright Snow)",
              fill=(235, 240, 250, 255), font=title_font)

    icons_64 = {job: Image.open(src_dir / f"{job}.png").convert("RGBA") for job in ALL_JOBS}

    panels = (
        ("Dark backdrop (night / dungeon)", (11, 16, 28, 255), (216, 224, 240, 255), (42, 56, 84, 255)),
        ("Bright snow backdrop (Xarcabard / Uleguerand)", (242, 247, 252, 255), (26, 36, 54, 255), (186, 198, 214, 255)),
    )
    for p_idx, (label, bg_col, txt_col, border_col) in enumerate(panels):
        py = header_h + margin // 2 + p_idx * (panel_h + section_gap)
        px = margin
        draw.rounded_rectangle((px, py, px + panel_w, py + panel_h), radius=10, fill=bg_col, outline=border_col, width=2)
        draw.text((px + 16, py + 10), label, fill=txt_col, font=sub_font)

        for idx, job in enumerate(ALL_JOBS):
            r = idx // cols
            c = idx % cols
            cx = px + 16 + c * cell_w
            cy = py + 36 + r * cell_h
            im64 = icons_64[job]
            im24 = im64.resize((24, 24), Image.Resampling.LANCZOS)
            im16 = im64.resize((16, 16), Image.Resampling.LANCZOS)

            sheet.alpha_composite(im64, (cx + 4, cy + 4))
            sheet.alpha_composite(im24, (cx + 72, cy + 12))
            sheet.alpha_composite(im16, (cx + 76, cy + 46))
            draw.text((cx + 22, cy + 74), job, fill=txt_col, font=lbl_font)
            draw.text((cx + 68, cy + 74), "24/16", fill=(txt_col[0], txt_col[1], txt_col[2], 165), font=lbl_font)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)
    return out_path


def draw_party_art():
    """Original party masks and precolored target sprites."""
    hexagon = [(6, 2), (17, 2), (22, 12), (17, 21), (6, 21), (1, 12)]
    diamond = [(12, 1), (22, 12), (12, 22), (1, 12)]
    chevron = [(1, 3), (13, 3), (22, 12), (13, 21), (1, 21), (7, 12)]
    rune = [(12, 1), (20, 6), (20, 20), (17, 23), (6, 23), (3, 20), (3, 6)]
    gear = []
    for tooth in range(6):
        for angle, radius in ((-30, 8), (-16, 8), (-12, 11), (12, 11), (16, 8)):
            angle = math.radians(angle + tooth * 60)
            gear.append((12 + radius * math.cos(angle), 12 + radius * math.sin(angle)))
    shapes = {"hex": hexagon, "diamond": diamond, "gear": gear, "chevron": chevron, "rune": rune}

    scale = 4

    def points(polygon):
        return [(round(x * scale), round(y * scale)) for x, y in polygon]

    def mask():
        return Image.new("L", (24 * scale, 24 * scale))

    def save(name, alpha):
        picture = Image.new("RGBA", (24, 24), "white")
        picture.putalpha(alpha.resize((24, 24), Image.Resampling.LANCZOS))
        picture.save(OUT / f"{name}.png", optimize=True)

    for shape, polygon in shapes.items():
        for state in ("empty", "part", "full"):
            alpha = mask()
            draw = ImageDraw.Draw(alpha)
            draw.polygon(points(polygon), fill=255)
            if state != "full":
                inner = [(12 + (x - 12) * .59, 12 + (y - 12) * .59) for x, y in polygon]
                if state == "part":
                    if shape == "rune":
                        inner = [(x, min(y, 13)) for x, y in inner]
                    else:
                        inner = [(max(x, 12), y) for x, y in inner]
                draw.polygon(points(inner), fill=0)
            if shape == "gear" and state == "full":
                draw.ellipse((*points([(9, 9)])[0], *points([(15, 15)])[0]), fill=0)
            if shape == "rune" and state == "full":
                draw.line(points([(12, 19), (12, 6)]), fill=0, width=2 * scale)
                draw.line(points([(7, 8), (12, 12), (17, 8)]), fill=0, width=2 * scale)
            save(f"tp_{shape}_{state}", alpha)

    # Facets are drawn as polygons so the distinct silhouettes also read at 14 UI px.
    arrows = {
        "glass": [
            ("#27CCE2", [(1, 7), (4, 7), (8, 12), (4, 17), (1, 17), (5, 12)]),
            ("#50D6F0", [(6, 3), (23, 12), (6, 21), (10, 12)]),
            ("#D8FDFF", [(6, 3), (23, 12), (10, 12)]),
        ],
        "match": [
            ("#A9B7D1", [(2, 6), (10, 8), (10, 4), (23, 12), (10, 20), (10, 16), (2, 18), (6, 12)]),
            ("#F8F5E5", [(2, 6), (10, 8), (10, 4), (23, 12), (6, 12)]),
            ("#FFE28B", [(4, 12), (17, 10), (22, 12), (17, 14)]),
        ],
        "crystal": [
            ("#3290C1", [(1, 12), (8, 4), (23, 12), (8, 20)]),
            ("#B8F4FF", [(1, 12), (8, 4), (23, 12), (9, 11)]),
            ("#62D9FF", [(9, 11), (23, 12), (8, 20)]),
            ("#F2FFFF", [(1, 12), (8, 4), (9, 11)]),
        ],
        "brass": [
            ("#AF7632", [(2, 7), (7, 8), (9, 4), (23, 12), (9, 20), (7, 16), (2, 17), (5, 12)]),
            ("#FFE0A0", [(9, 4), (23, 12), (10, 12)]),
            ("#DEAE5D", [(9, 20), (23, 12), (10, 12)]),
            ("#FCE1AA", [(4, 12), (7, 9), (10, 12), (7, 15)]),
            ("#754B20", [(6, 12), (7, 11), (8, 12), (7, 13)]),
        ],
        "rune": [
            ("#4E987B", [(2, 6), (8, 5), (14, 7), (23, 12), (14, 18), (8, 19), (2, 18), (6, 12)]),
            ("#96CFB5", [(2, 6), (8, 5), (14, 7), (23, 12), (6, 12)]),
            ("#DEFCE9", [(8, 11), (12, 11), (10, 8), (13, 11), (20, 12), (13, 13), (10, 16), (12, 13), (8, 13)]),
        ],
        "tactician": [
            ("#BB812F", [(1, 10), (6, 9), (9, 3), (13, 8), (23, 12), (13, 16), (9, 21), (6, 15), (1, 14)]),
            ("#FFE0A0", [(1, 10), (6, 9), (9, 3), (13, 8), (23, 12), (6, 12)]),
            ("#C8464E", [(5, 12), (9, 8), (13, 12), (9, 16)]),
            ("#FF9C9D", [(5, 12), (9, 8), (10, 12)]),
        ],
        "nobox": [
            ("#101B32", [(1, 3), (24, 12), (1, 21), (7, 12)]),
            ("#84E8FF", [(4, 6), (21, 12), (4, 18), (9, 12)]),
            ("#FFFFFF", [(4, 6), (21, 12), (9, 12)]),
        ],
        "sub": [
            ("#A58DE7", [(1, 5), (4, 5), (13, 12), (4, 19), (1, 19), (9, 12)]),
            ("#E5D8FF", [(10, 4), (14, 4), (23, 12), (14, 20), (10, 20), (19, 12)]),
        ],
    }
    for style, facets in arrows.items():
        picture = Image.new("RGBA", (24 * scale, 24 * scale))
        draw = ImageDraw.Draw(picture)
        for color, polygon in facets:
            draw.polygon(points(polygon), fill=color)
        picture.resize((24, 24), Image.Resampling.LANCZOS).save(OUT / f"ptr_{style}.png", optimize=True)

    for name, width, height, radius in (("tp", 64, 20, 5), ("cast", 128, 28, 8)):
        alpha = Image.new("L", (width * scale, height * scale))
        ImageDraw.Draw(alpha).rounded_rectangle(
            (0, 0, width * scale - 1, height * scale - 1), radius * scale, fill=255)
        picture = Image.new("RGBA", (width, height), "white")
        picture.putalpha(alpha.resize((width, height), Image.Resampling.LANCZOS))
        picture.save(OUT / f"party_{name}_face.png", optimize=True)

    alpha = mask()
    ImageDraw.Draw(alpha).polygon(points([(12, 1), (23, 22), (1, 22)]), fill=255)
    save("party_leader", alpha)

    for mode, length in (("target", 22), ("sub", 6)):
        alpha = mask()
        draw = ImageDraw.Draw(alpha)
        for x, y, dx, dy in ((1, 1, 1, 1), (22, 1, -1, 1), (1, 22, 1, -1), (22, 22, -1, -1)):
            draw.line(points([(x + dx * length, y), (x, y), (x, y + dy * length)]),
                      fill=255, width=2 * scale)
        save(f"party_{mode}_frame", alpha)
    alpha = mask()
    ImageDraw.Draw(alpha).ellipse((scale, scale, 22 * scale, 22 * scale), outline=255, width=3 * scale)
    save("party_away", alpha)
    alpha = mask()
    draw = ImageDraw.Draw(alpha)
    draw.line(points([(6, 7), (9, 4), (15, 4), (18, 7), (18, 10), (12, 14), (12, 16)]),
              fill=255, width=2 * scale)
    draw.ellipse((10 * scale, 19 * scale, 14 * scale, 22 * scale), fill=255)
    save("party_unknown", alpha)
    for style, shape in (("crystal", diamond), ("brass", gear), ("rune", rune), ("tactician", chevron)):
        alpha = mask()
        ImageDraw.Draw(alpha).polygon(points(shape), fill=255)
        save(f"party_mark_{style}", alpha)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    draw_masks("panel", 8)
    draw_masks("edge", 8)
    draw_masks("cap", 4)
    draw_info_icons()
    draw_bar_materials()
    draw_icon_tile_masks()
    draw_classic_slices()
    draw_job_icons()
    draw_party_art()
    Image.new("RGBA", (1, 1), "white").save(OUT / "fill.png")
