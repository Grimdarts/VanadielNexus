"""Settings and wire format for the in-game loot pop-ups."""
from . import overlay_look
from .small_addons import overlay_number
from .stats_overlay import appearance

# How long an item in the treasure pool stays up. 0 keeps it until you lot or pass, or the game drops it.
SECONDS = {8: "8 seconds", 15: "15 seconds", 30: "30 seconds", 60: "1 minute", 0: "Until I lot or pass"}
SHOWN = {"loot_pool": "Items in the treasure pool", "loot_got": "Items you get", "loot_gil": "Gil",
         "loot_crystals": "Crystals and clusters"}


def read(settings, *, themes=None):
    seconds = overlay_number(settings, "loot_seconds", 0, 300, 15)
    look = appearance(settings, "loot", overlay_look.themes() if themes is None else themes, kind="loot")
    look.pop("box")
    return {
        "enabled": settings.get("loot_popups") is True,
        **{key[5:]: settings.get(key) is not False for key in SHOWN},
        "seconds": seconds if seconds in SECONDS else 15,
        **look,
    }


def wire_line(settings, themes):
    cfg = read(settings, themes=themes)
    return ",".join(map(str, (
        "loot", *(int(cfg[key]) for key in ("enabled", "pool", "got", "gil", "crystals")),
        cfg["seconds"], cfg["theme"], cfg["font"], cfg["scale"], cfg["see_through"],
    )))
