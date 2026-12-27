"""Shared theme data and the values accepted by the addon."""
import json
import re
from functools import lru_cache

from . import overlay_sizes
from .paths import resource_path

ENEMY_LOOKS = {
    "panel": "Original Nexus bar",   # F26: was "Current panel"
    "same": "Same as Player bar",
    "framed": "Framed",
    "ffxi": "Classic FFXI",
    "ffxiv": "Classic FFXIV",
    "ffxiv-legacy": "Classic FFXIV-Legacy",
}
ENEMY_CLASSIC_LOOKS = frozenset({"ffxi", "ffxiv", "ffxiv-legacy"})
BAR_MATERIALS = {
    "crystal": "Aether Crystal",
    "brass": "Forged Brass",
    "runestone": "Carved Runestone",
}
MATERIAL_THEMES = {
    "crystal": {
        "id": "crystal", "name": "Aether Crystal", "mark": 1,
        "panel": "172436", "header": "243D57", "edge": "88E9FF", "text": "EFFAFF",
        "muted": "B5E1ED", "outline": "09101C", "track": "354867", "alpha": 241, "light": False,
    },
    "brass": {
        "id": "brass", "name": "Forged Brass", "mark": 2,
        "panel": "292420", "header": "40362B", "edge": "D1A765", "text": "FFF1D7",
        "muted": "E2C393", "outline": "15100B", "track": "514235", "alpha": 247, "light": False,
    },
    "runestone": {
        "id": "runestone", "name": "Carved Runestone", "mark": 3,
        "panel": "14302D", "header": "29433F", "edge": "86C6A8", "text": "E8FFF2",
        "muted": "B8D9C9", "outline": "081B17", "track": "365751", "alpha": 247, "light": False,
    },
}

DEFAULTS = {
    "enemy_target_bar": False,
    "enemy_quiet_check": True,
    "overlay_theme": "nexus",
    "enemy_overlay_theme": "global",
    "overlay_text_size": 100,
    "overlay_see_through": 0,
    "overlay_clean_key": 0,
    "skillchain_box": False,
    "skillchain_overlay_theme": "global",
    "target_bar_everyone": True,
    "target_bar_hide_in_menus": False,
    "skillchain_box_size": 100,
    "enemy_overlay_look": "panel",
    "enemy_overlay_box": True,
    "enemy_hp_always_red": False,
    "enemy_hp_bar_length": 100,
}

BURST_LOOKS = {"veil": "Ember Veil (lightest)", "lattice": "Crystal Lattice",
               "astral": "Astral Halo (most detail)", "off": "Off"}
BURST_SIZES = {"small": "Small", "normal": "Normal", "large": "Large"}
BURST_DEFAULTS = {
    "burst_glow": "veil",
    "burst_motion": True,
    "burst_sound": False,
    "go_sound": False,
    "burst_glow_size": "normal",
}

# Overlays that can hide while a game menu is open, in the order the addon's "menus" line carries them.
# The game also counts a fight as an open menu. Loot pop-ups hide unless told otherwise: they take clicks.
MENU_DEFAULTS = {"stats_hide_in_menus": False, "bag_hide_in_menus": False, "loot_hide_in_menus": True}


def hides_in_menus(settings, key) -> bool:
    value = settings.get(key)
    return value if isinstance(value, bool) else MENU_DEFAULTS[key]


def menus_wire_line(settings) -> str:
    return ",".join(("menus", *(str(int(hides_in_menus(settings, key))) for key in MENU_DEFAULTS)))


# DirectInput codes used by Windower's keyboard event. Leave the key unset until picked.
KEYS = {"None": 0, **{f"F{i}": 0x3A + i for i in range(1, 11)},
        "F11": 0x57, "F12": 0x58, "Pause": 0xC5, "Scroll Lock": 0x46,
        "Insert": 0xD2, "Home": 0xC7, "End": 0xCF}


@lru_cache(maxsize=1)
def themes() -> dict:
    with open(resource_path("nexus_overlay", "themes.json"), encoding="utf-8") as file:
        return json.load(file)


def read(settings) -> dict:
    values = {key: settings.get(key) if key not in ("overlay_text_size", "skillchain_box_size") else None
              for key in DEFAULTS}
    for key, default in DEFAULTS.items():
        if type(values[key]) is not type(default):
            values[key] = default
    if values["overlay_theme"] not in themes():
        values["overlay_theme"] = "nexus"
    if values["enemy_overlay_theme"] not in themes() and values["enemy_overlay_theme"] not in BAR_MATERIALS:
        values["enemy_overlay_theme"] = "global"
    if values["skillchain_overlay_theme"] not in themes():
        values["skillchain_overlay_theme"] = "global"
    if values["enemy_overlay_look"] not in ENEMY_LOOKS:
        values["enemy_overlay_look"] = "panel"
    if values["overlay_clean_key"] not in KEYS.values():
        values["overlay_clean_key"] = 0
    # OVERLAY_LOOK always retains the old shared/product contract.
    shared = max(80, min(150, overlay_sizes.drawn(settings, "target")))
    chain = int(overlay_sizes.drawn(settings, "skillchain") * 100 / shared + .5)
    values["overlay_text_size"] = shared
    values["skillchain_box_size"] = max(50, min(150, chain))
    values["overlay_see_through"] = max(0, min(60, values["overlay_see_through"]))
    values["enemy_hp_bar_length"] = max(60, min(160, values["enemy_hp_bar_length"]))
    return values


def resolve_enemy_look(settings) -> str:
    """Concrete enemy bar look: resolves 'same' against the Player bar look."""
    look = read(settings)["enemy_overlay_look"]
    if look != "same":
        return look
    player_look = settings.get("player_bars_look")
    if player_look in ("framed", "ffxi", "ffxiv", "ffxiv-legacy"):
        return player_look
    return "framed"


def wire_values(settings) -> str:
    values = read(settings)
    return "|".join(str(int(value)) if isinstance(value, bool) else str(value)
                    for value in values.values())


# Each overlay's own font setting, in the order the addon's OVERLAY_FONTS message carries them (F22 + parser).
FONT_SETTINGS = (("target", "enemy_overlay_font"), ("skillchain", "skillchain_overlay_font"),
                 ("info", "info_font"), ("player", "player_bars_font"), ("party", "party_bars_font"),
                 ("parser", "parser_board_font"))


def _font_name(value) -> str | None:
    if (isinstance(value, str) and value != "global"
            and re.fullmatch(r"[A-Za-z][A-Za-z0-9 -]{0,31}", value)):
        return value
    return None


def font_wire_values(settings) -> str:
    """One font per overlay; "Follow app default" uses the Shared Defaults font."""
    default = _font_name(settings.get("overlay_font")) or "Segoe UI"
    return "|".join(_font_name(settings.get(key)) or default for _kind, key in FONT_SETTINGS)


def burst_options(settings) -> dict:
    legacy_sounds = settings.get("burst_sounds") is True
    values = {key: settings.get(key) for key in BURST_DEFAULTS}
    for key, default in BURST_DEFAULTS.items():
        if type(values[key]) is not type(default):
            values[key] = legacy_sounds if key in ("burst_sound", "go_sound") else default
    if values["burst_glow"] not in BURST_LOOKS:
        values["burst_glow"] = BURST_DEFAULTS["burst_glow"]
    if values["burst_glow_size"] not in BURST_SIZES:
        values["burst_glow_size"] = BURST_DEFAULTS["burst_glow_size"]
    return values


def burst_wire_values(settings) -> str:
    values = burst_options(settings)
    return "|".join(str(int(value)) if isinstance(value, bool) else value
                    for value in values.values())
