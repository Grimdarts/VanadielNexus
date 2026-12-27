"""Settings and wire format for the in-game bag readout."""
from . import overlay_look
from .small_addons import choice, overlay_number
from .stats_overlay import appearance

BAGS = {
    "inventory": "Inventory", "safe": "Mog Safe", "storage": "Storage",
    "temporary": "Temporary", "locker": "Mog Locker", "satchel": "Mog Satchel",
    "sack": "Mog Sack", "case": "Mog Case", "wardrobe": "Mog Wardrobe",
    "safe2": "Mog Safe 2", **{f"wardrobe{n}": f"Mog Wardrobe {n}" for n in range(2, 9)},
    "recycle": "Recycle",
}


def read(settings, *, themes=None):
    hidden = settings.get("bag_hidden")
    hidden = {id for id in hidden if isinstance(id, str)} if isinstance(hidden, (list, tuple)) else set()
    orange = overlay_number(settings, "bag_orange", 0, 80, 10)
    return {
        "enabled": settings.get("bag_overlay") is True,
        "layout": choice(settings, "bag_layout", ("row", "column"), "row"),
        "show": choice(settings, "bag_show", ("both", "used", "free"), "both"),
        "hidden": [id for id in BAGS if id in hidden],
        "gil": settings.get("bag_gil") is not False,
        "orange": orange, "red": overlay_number(settings, "bag_red", 0, orange, 0),
        **appearance(settings, "bag", overlay_look.themes() if themes is None else themes, kind="bags"),
    }


def wire_line(settings, themes):
    cfg = read(settings, themes=themes)
    return ",".join(map(str, (
        "bags", int(cfg["enabled"]), cfg["layout"], cfg["show"], cfg["orange"], cfg["red"], int(cfg["gil"]),
        cfg["theme"], cfg["font"], cfg["scale"], cfg["see_through"], int(cfg["box"]),
        ":".join(cfg["hidden"]) or "-",
    )))
