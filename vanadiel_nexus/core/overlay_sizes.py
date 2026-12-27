"""One size setting per overlay, all on one scale: 100% puts its main text at the game's chat text size.

The overlays were first drawn at different sizes, so each one has a factor. Only the app knows about it: the addon
and the framework keep getting the percentage they draw at (`drawn`), so an older one still understands it.

Sizes saved before this scale stay in their old settings, untouched. `convert` works out the new ones from them,
once, into settings of their own. An older app keeps reading its own settings, and nothing can be converted twice.
"""

LOWEST, HIGHEST, DEFAULT = 60, 350, 100
UNITS_KEY, UNITS = "overlay_size_units", 2

# New 100% = this share of the size the overlay was first drawn at.
FACTORS = {"target": .70, "skillchain": .65, "info": .70, "player": .70, "party": 1.0,
           "parser": .90, "stats": .85, "bags": .85, "loot": .85, "panel": .90, "g13": .90}
KEYS = {kind: f"overlay_size_{kind}" for kind in FACTORS}

_OLD_KEYS = {"info": "info_line_size", "player": "player_bars_scale", "parser": "parser_board_scale",
             "panel": "status_panel_size", "g13": "g13_overlay_size"}


def _old(settings, key, lowest, highest, default):
    value = settings.get(key)
    return max(lowest, min(highest, value)) if type(value) is int else default


def _nearest(value):
    return int(value + .5)


def _clamp(value):
    return max(LOWEST, min(HIGHEST, value))


def _old_drawn(settings):
    """The percentage each overlay was really drawn at, by the rules the old settings had."""
    shared = _old(settings, "overlay_text_size", 80, 150, 100)
    drawn = {kind: _old(settings, key, 70, 150, shared) for kind, key in _OLD_KEYS.items()}
    drawn["target"] = shared
    drawn["skillchain"] = shared * _old(settings, "skillchain_box_size", 50, 150, 100) / 100
    drawn["stats"] = _old(settings, "stats_size", 70, 150, 100)
    drawn["bags"] = _old(settings, "bag_size", 70, 150, 100)
    # The old party panels are gone and their size says nothing about the new bars, which start at 100%.
    # The numbers on the game's own list are still the same, and never grew past 100%.
    layout = settings.get("party_bars_layout")
    numbers = layout == "numbers" or (layout not in ("stacked", "wide")
                                      and settings.get("party_bars_look") == "game")
    drawn["party"] = min(100, _old(settings, "party_bars_size", 70, 150, shared)) if numbers else 100
    return drawn


def convert(stored):
    """New settings to add to ones saved before this scale, or {} when that is already done."""
    if stored.get(UNITS_KEY) == UNITS:
        return {}
    new = {KEYS[kind]: _clamp(_nearest(drawn / FACTORS[kind])) for kind, drawn in _old_drawn(stored).items()
           if type(stored.get(KEYS[kind])) is not int}
    new[UNITS_KEY] = UNITS
    return new


def size(settings, kind):
    """The size on the slider."""
    value = settings.get(KEYS[kind])
    return _clamp(value) if type(value) is int else DEFAULT


def drawn(settings, kind):
    """The percentage the addon or framework draws at, for messages and previews."""
    return _nearest(size(settings, kind) * FACTORS[kind])
