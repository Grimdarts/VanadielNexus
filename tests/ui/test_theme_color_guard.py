"""New desktop UI colors belong in theme.py. Existing game and overlay colors are pinned by count."""

from collections import Counter
from pathlib import Path
import re

from PySide6.QtGui import QColor

from vanadiel_nexus.ui import theme


_UI = Path(__file__).resolve().parents[2] / "vanadiel_nexus" / "ui"
_NAMED_CSS_COLORS = "|".join(name for name in QColor.colorNames() if name != "transparent")
_FIXED_COLOR = re.compile(
    r"(?<![\w-])\#[0-9a-fA-F]{3,8}(?![\w-])"  # Qt/CSS hex colors
    r"|(?<=[\"'])[0-9A-F]{6}(?=[\"'])"  # unprefixed RGB tokens in preview data
    r"|\brgba?\(\s*\d[^)]*\)"
    r"|\bQColor(?:\.fromRgbF?)?\(\s*\d[^)]*\)"
    r"|\bQColor\(\s*[\"'][a-zA-Z]+[\"']\s*\)"
    r"|\bQt\.(?:GlobalColor\.)?(?:black|white|(?:dark)?(?:Gray|Red|Green|Blue|Cyan|Magenta|Yellow)"
    r"|gray|red|green|blue|cyan|magenta|yellow)\b"
    rf"|(?i:\b(?:color|background(?:-color)?|border(?:-color)?)\s*:\s*(?:{_NAMED_CSS_COLORS})(?=[;\s}}]))"
)
# Exact literals and multiplicities so another use of an existing color also requires review.
_ALLOWED = {
    # In-game overlay previews, including the simulated field behind them.
    "addon_bar.py": {
        '#0369A1': 3, '#08121E': 1, '#09101C': 1, '#09131F': 1, '#0A1220': 1, '#0B1020': 1, '#0E82A8': 1,
        '#102032': 1, '#15803D': 2, '#1E2E4A': 1, '#1F763A': 1, '#22D3EE': 5, '#2DD4BF': 1, '#34D399': 4,
        '#38BDF8': 4, '#4338CA': 1, '#62D279': 3, '#68DE7C': 2, '#6A7486': 1, '#7248C8': 1, '#7A8CAC': 1,
        '#7E1920': 1, '#7E22CE': 1, '#818CF8': 1, '#86ACEE': 1, '#88909C': 1, '#8A5A00': 1, '#8AD63A': 2,
        '#8E9AB6': 1, '#94AEC4': 1, '#9A3412': 1, '#9A6309': 3, '#A42C30': 1, '#A78BFA': 2, '#A8720E': 1,
        '#AC9E88': 1, '#B2A4C6': 1, '#B45309': 1, '#B91C1C': 1, '#BA9AE4': 1, '#BE123C': 1, '#C084FC': 1,
        '#C2410C': 1, '#C7AF72': 2, '#C8C9BE': 2, '#DC7A92': 1, '#DEAA90': 1, '#DEAE6B': 2, '#E0B04A': 8,
        '#E8B64C': 1, '#EC4C54': 1, '#EEBC6C': 1, '#F25C62': 2, '#F472B6': 2, '#F59E0B': 2, '#F7F2E6': 1,
        '#F87171': 1, '#F96C70': 2, '#FB7185': 1, '#FB923C': 2, '#FBBF24': 1, '#FFABA7': 1, '080C18': 1,
        '0A0D14': 1, '1A1E26': 2, '1C233E': 2, '1F1913': 2, '282E3A': 1, '2A3456': 1, '30271C': 1,
        '32363E': 2, '3A4266': 2, '3E3226': 2, '50461E': 1, '7086B2': 2, 'A6AEBA': 2, 'C0C8D4': 2,
        'C4D0E6': 2, 'C69E5C': 2, 'DAC8A4': 2, 'F2F6FC': 2, 'F5F8FF': 2, 'FFF8E8': 2,
        'QColor(10,14,22,220)': 1, 'QColor(11,16,32,220)': 1, 'QColor(167,139,250,190)': 1,
        'QColor(232,206,174,225)': 1, 'QColor(245,158,11,140)': 2, 'QColor(34,211,238,170)': 1,
    },
    # In-game loot pop-up kinds, the same as in loot_popups.lua.
    "stats_bag_overlays.py": {'#4A9EFF': 1, '#52C978': 1, '#F0BE3C': 1},
    # Independent overlay color preview.
    "overlay_look.py": {
        '#1F763A': 1, '#52616E': 1, '#62D279': 1, '#7E1920': 1, '#FFABA7': 1,
    },
    # In-game Party Bars preview styles, schematic corner, and status bars.
    "party_preview.py": {
        '#0B1020': 1, '#0B1524': 1, '#0D1621': 1, '#100C10': 1, '#111D2E': 1, '#142134': 1, '#16100C': 1,
        '#1D7743': 1, '#1E324C': 1, '#1F334D': 1, '#22344D': 1, '#22D3EE': 2, '#2661A0': 1, '#2A3B52': 2,
        '#2C224E': 1, '#34D399': 3, '#3E5673': 2, '#4CE2B8': 1, '#52161A': 1, '#54CC84': 1, '#5CD67C': 1,
        '#5D6B82': 1, '#6CD6FF': 1, '#6EB8F8': 1, '#70E0A8': 1, '#73A6D5': 1, '#75E8FF': 1, '#78F78E': 1,
        '#7EB6E0': 1, '#7ECC6C': 1, '#82DAE8': 1, '#8B5909': 1, '#8EEE9B': 1, '#995C12': 1, '#9AA6BF': 2,
        '#A44410': 1, '#A62028': 1, '#BEA6FF': 1, '#DED072': 1, '#E0B04A': 1, '#EC8692': 1, '#F59E0B': 1,
        '#F6D0D0': 1, '#F6F8FF': 2, '#F96C70': 1, '#F9CA58': 1, '#FB9234': 2, '#FF5C62': 5, '#FFDA7A': 1,
        '#FFE886': 2, '06080C': 1, '181B22': 1, '242830': 1, '2C303A': 1, 'B0B8C6': 1, 'B6BECC': 1,
        'F6F8FF': 1, 'QColor(255,255,255,95)': 1,
    },
    # G13 key action categories and their legend.
    "pages/g13.py": {
        '#22D3EE': 2, '#34D399': 2, '#818CF8': 2, '#C084FC': 2, '#E0B04A': 2, '#FB7185': 2, '#FB923C': 2,
    },
    # Parser damage buckets, chart series, and multi-attack bars.
    "pages/parser.py": {
        '#22D3EE': 2, '#2DD4BF': 1, '#34D399': 2, '#38BDF8': 1, '#7D89A6': 1, '#94A3B8': 2, '#A78BFA': 3,
        '#E0B04A': 3, '#F472B6': 1, '#F87171': 1, '#FB923C': 1,
    },
    # FFXI element and skillchain outcome colors.
    "pages/skillchains.py": {
        '#38BDF8': 1, '#4ADE80': 2, '#60A5FA': 3, '#67E8F9': 2, '#A78BFA': 4, '#C084FC': 3, '#D4A373': 1,
        '#EAB308': 2, '#F87171': 2, '#FB923C': 1, '#FBBF24': 2, '#FDE047': 1, '#FDE68A': 2,
    },
    # World Map route, zone, and region drawing conventions.
    "pages/world_map.py": {
        '#12192D': 1, '#16223B': 2, '#1B192E': 2, '#1E2D4F': 2, '#3B4B72': 6,
    },
}


def test_no_new_fixed_ui_colors():
    differences = {}
    for path in sorted(_UI.rglob("*.py")):
        if path == _UI / "theme.py":
            continue
        name = path.relative_to(_UI).as_posix()
        actual = Counter(re.sub(r"\s+", "", match) for match in _FIXED_COLOR.findall(path.read_text(encoding="utf-8")))
        allowed = Counter(_ALLOWED.get(name, {}))
        if actual != allowed:
            differences[name] = {"added": dict(actual - allowed), "removed": dict(allowed - actual)}
    assert not differences, differences


def test_color_templates_reference_existing_roles():
    for path in _UI.rglob("*.py"):
        for name, opacity in theme._COLOR_REF.findall(path.read_text(encoding="utf-8")):
            for entry in theme.THEMES.values():
                color = entry["colors"].get(name)
                assert color, (path.name, name)
                if opacity:
                    assert QColor(color).isValid(), (path.name, name)


def test_styles_and_text_do_not_copy_the_current_color():
    # f"color: {theme.GOLD}" keeps the old color after a live switch; "@GOLD@" with set_style follows it.
    copied = re.compile(rf"\{{[^{{}}]*\btheme\.(?:{'|'.join(theme.THEMES['nexus']['colors'])})\b[^{{}}]*\}}")
    found = [f"{path.relative_to(_UI).as_posix()}:{number}"
             for path in sorted(_UI.rglob("*.py"))
             for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
             if path.name != "theme.py" and re.search(r"\bf[\"']", line) and copied.search(line)]
    assert not found, found
