"""Shared theme data and the values accepted by the addon."""
import json
from functools import lru_cache

from .paths import resource_path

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

# DirectInput codes used by Windower's keyboard event. Leave the key unset until picked.
KEYS = {"None": 0, **{f"F{i}": 0x3A + i for i in range(1, 11)},
        "F11": 0x57, "F12": 0x58, "Pause": 0xC5, "Scroll Lock": 0x46,
        "Insert": 0xD2, "Home": 0xC7, "End": 0xCF}


@lru_cache(maxsize=1)
def themes() -> dict:
    with open(resource_path("nexus_overlay", "themes.json"), encoding="utf-8") as file:
        return json.load(file)


def read(settings) -> dict:
    values = {key: settings.get(key) for key in DEFAULTS}
    for key, default in DEFAULTS.items():
        if type(values[key]) is not type(default):
            values[key] = default
    if values["overlay_theme"] not in themes():
        values["overlay_theme"] = "nexus"
    for key in ("enemy_overlay_theme", "skillchain_overlay_theme"):
        if values[key] not in themes():
            values[key] = "global"
    if values["overlay_clean_key"] not in KEYS.values():
        values["overlay_clean_key"] = 0
    values["overlay_text_size"] = max(80, min(150, values["overlay_text_size"]))
    values["skillchain_box_size"] = max(50, min(150, values["skillchain_box_size"]))
    values["overlay_see_through"] = max(0, min(60, values["overlay_see_through"]))
    return values


def wire_values(settings) -> str:
    values = read(settings)
    return "|".join(str(int(value)) if isinstance(value, bool) else str(value)
                    for value in values.values())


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
