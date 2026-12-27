"""Settings and saved-inventory search for Nexus's in-game tools."""
import re
from collections import Counter

from . import overlay_look, overlay_sizes

FLAGS = ("azure_by_job", "accept_invites", "find_in_chat", "info_line",
         "info_zone_time", "info_speed", "info_distance")


def parser_collector(value):
    """Saved parser preference. Character names are compared case-insensitively."""
    if isinstance(value, str) and re.fullmatch(r"[A-Za-z]{1,16}", value.strip()):
        return value.strip().lower()
    return "auto"


INVITE_NAMES_MOST = 40


def invite_name_list(value):
    """Trusted names as they were typed, first spelling kept, in saved order."""
    if not isinstance(value, str):
        return []
    names = {}
    for word in re.split(r"[,\s]+", value):
        if re.fullmatch(r"[A-Za-z]{1,16}", word):
            names.setdefault(word.lower(), word)
    return list(names.values())[:INVITE_NAMES_MOST]


def invite_names(value):
    return [name.lower() for name in invite_name_list(value)]


def invite_name_problem(names, name):
    """Why a new trusted name can't be added, or "" when it can. Only its form can be checked."""
    if not re.fullmatch(r"[A-Za-z]+", name):
        return "Use letters only, one name at a time."
    if len(name) > 16:
        return "Names can be 16 letters at most."
    if name.lower() in {known.lower() for known in names}:
        return f"{name} is already on the list."
    if len(names) >= INVITE_NAMES_MOST:
        return f"The list is full at {INVITE_NAMES_MOST} names. Remove one first."
    return ""


INFO_LOOKS = {"boxes": "Boxes with icons", "strip": "Thin strip"}
INFO_READINGS = ("info_zone_time", "info_speed", "info_distance")
INFO_SEPARATE_FLAGS = ("info_separate_zone_time", "info_separate_speed", "info_separate_distance")
CLASSIC_LOOKS = {"ffxiv": "Classic FFXIV", "ffxi": "Classic FFXI", "ffxiv-legacy": "Classic Legacy"}
PLAYER_LOOKS = {"saved": "Use previous look", "framed": "Framed strip",
                "open": "Open bars", "wide": "Wide HP bar", **CLASSIC_LOOKS}
PET_LOOKS = {"saved": "Use previous look", "same": "Same as player", **CLASSIC_LOOKS}
BAR_SIZES = {"saved": "Use previous size", "full": "Full", "compact": "Compact"}
PET_SIZES = {"same": "Same as player", **BAR_SIZES}
G13_LOOKS = {"keycaps": "Keycaps", "flat": "Flat and compact"}
DOCK_EDGES = {"left": "Left", "right": "Right", "top": "Top", "bottom": "Bottom"}
DOCK_TABS = {"arrow": "Arrow only", "label": "Short label", "live": "Live readout"}
DOCK_SLIDES = {"smooth": "Smooth (0.25 s)", "instant": "Instant"}
DOCK_DEFAULT_EDGE = {"parser": "right", "g13": "bottom"}
PARTY_LOOKS = {"game": "On the game party list", "deck": "Compact panel", "stacked": "Wide panel"}
PARTY_BARS_LAYOUTS = ("stacked", "wide", "numbers")
PARTY_BARS_STYLES = ("glass", "match", "crystal", "brass", "rune", "tactician", "nobox")
PARTY_BARS_TP_SYMBOLS = ("auto", "hex", "diamond", "gear", "chevron", "rune", "bar")
_PARTY_TP_BY_STYLE = dict(zip(PARTY_BARS_STYLES, ("hex", "bar", "diamond", "gear", "rune", "chevron", "bar")))
_PARTY_LEGACY_LAYOUTS = {"game": "numbers", "stacked": "wide", "deck": "stacked"}
BAR_MATERIALS = {"crystal": "Aether Crystal", "brass": "Forged Brass", "runestone": "Carved Runestone"}


def choice(settings, key, choices, default="saved"):
    value = settings.get(key)
    return value if isinstance(value, str) and value in choices else default


def party_bars_settings(settings):
    """Effective party settings for the preview and addon, without changing saved values."""
    layout = choice(settings, "party_bars_layout", PARTY_BARS_LAYOUTS, None)
    legacy = choice(settings, "party_bars_look", PARTY_LOOKS, None) if layout is None else None
    if layout is None:
        layout = _PARTY_LEGACY_LAYOUTS.get(legacy, "stacked")
    style = choice(settings, "party_bars_style", PARTY_BARS_STYLES, "glass")
    symbol = choice(settings, "party_bars_tp_symbol", PARTY_BARS_TP_SYMBOLS, "auto")
    saved_snap = settings.get("party_bars_snap")
    snap = layout != "numbers" and style != "nobox" and (
        saved_snap if type(saved_snap) is bool else legacy is None)
    return {"layout": layout, "style": style, "snap": snap,
            "casting": layout != "numbers" and settings.get("party_bars_casting") is True,
            "chat2": settings.get("party_bars_chat2") is not False,
            "tp_symbol": _PARTY_TP_BY_STYLE[style] if symbol == "auto" else symbol}


def player_values(settings, themes):
    look = choice(settings, "player_bars_look", PLAYER_LOOKS)
    return ",".join(("player", str(int(settings.get("player_bars") is True)), look,
                     choice(settings, "player_bars_size", BAR_SIZES),
                     choice(settings, "pet_bars_look", PET_LOOKS),
                     choice(settings, "pet_bars_size", PET_SIZES),
                     choice(settings, "player_bars_theme", themes.keys() | BAR_MATERIALS.keys(), "global"),
                     str(int(settings.get("pet_bars_down") is True)),
                     choice(settings, "pet_bars_details", {"saved", "show", "hide"})))


def info_look(value):
    return value if isinstance(value, str) and value in INFO_LOOKS else "boxes"


def info_separate(settings) -> tuple[bool, ...]:
    """Separate flags in zone time, speed, distance order."""
    return tuple(settings.get(flag) is True for flag in INFO_SEPARATE_FLAGS)


def info_pills_values(settings) -> str:
    return "|".join("1" if flag else "0" for flag in info_separate(settings))


def info_size(look, enabled):
    strip = look == "strip"
    widths = (102, 88, 98) if strip else (126, 110, 126)
    visible = [width for width, shown in zip(widths, enabled) if shown]
    return (20 if strip else 8) + sum(visible) + (14 if strip else 4) * max(0, len(visible) - 1), 28 if strip else 34


def overlay_number(settings, key, minimum, maximum, default):
    value = settings.get(key)
    return max(minimum, min(maximum, value)) if type(value) is int else default


def legacy_overlay_scale(value):
    return str(max(70, min(150, int(value))))


def overlay_sizes_values(settings, *, protocol=1):
    kinds = ("info", "player", "party")
    if protocol == 2:
        sizes = (str(overlay_sizes.drawn(settings, kind)) for kind in (*kinds, "target", "skillchain"))
    else:
        sizes = (legacy_overlay_scale(overlay_sizes.drawn(settings, kind)) for kind in kinds)
    return "overlaysizes," + ",".join(sizes)


def parser_board_values(settings, themes, *, with_scale=False):
    font = settings.get("parser_board_font")
    if font in (None, "", "global"):
        font = settings.get("overlay_font")
    if not isinstance(font, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9 -]{0,31}", font):
        font = "Segoe UI"
    rows = settings.get("parser_board_max_rows")
    look = choice(settings, "parser_board_look", overlay_look.ENEMY_LOOKS, "framed")
    theme_key = "player_bars_theme" if look == "same" else "parser_board_theme"
    fields = (
        "parserboard",
        str(int(settings.get("parser_board_enabled") is True)),
        choice(settings, "parser_board_size", ("small", "medium", "detailed"), "medium"),
        look,
        choice(settings, theme_key, themes.keys() | BAR_MATERIALS.keys(), "global"),
        str(int(settings.get("parser_board_box") is not False)),
        str(rows if type(rows) is int and rows in (5, 8, 12, 18) else 8),
        font,
    )
    if with_scale:
        fields += (str(overlay_sizes.drawn(settings, "parser")),)
    return ",".join(fields)


def dock_values(settings, overlay):
    key = f"{overlay}_dock"
    if settings.get(key) is not True:
        return None
    parts = [f"{overlay}dock", "1",
             choice(settings, f"{key}_edge", DOCK_EDGES, DOCK_DEFAULT_EDGE[overlay]),
             choice(settings, f"{key}_tab", DOCK_TABS, "live"),
             choice(settings, f"{key}_slide", DOCK_SLIDES, "smooth")]
    if overlay == "parser":
        parts.append(str(int(settings.get("parser_dock_auto") is True)))
    return ",".join(parts)


def wire_values(settings, themes):
    selected = settings.get("info_theme")
    theme = selected if isinstance(selected, str) and selected in themes else "global"
    names = ",".join(invite_names(settings.get("invite_names"))) or "-"
    flags = [str(int(settings.get(key) is True)) for key in FLAGS]
    design = party_bars_settings(settings)
    legacy = "game" if design["snap"] or design["layout"] == "numbers" else (
        "stacked" if design["layout"] == "wide" else "deck")
    party = ",".join(("party", str(int(settings.get("party_bars") is True)), legacy,
                      choice(settings, "party_bars_theme", themes, "global")))
    values = overlay_look.read(settings)
    size = overlay_sizes.drawn(settings, "g13")
    see = settings.get("g13_overlay_see_through")
    see = max(0, min(60, see)) if type(see) is int else values["overlay_see_through"]
    font = settings.get("g13_overlay_font")
    if font in (None, "", "global"):
        font = settings.get("overlay_font")
    if not isinstance(font, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9 -]{0,31}", font):
        font = "Segoe UI"
    g13 = ",".join(("g13", str(int(settings.get("g13_overlay") is True)),
                    choice(settings, "g13_overlay_look", G13_LOOKS, "keycaps"),
                    choice(settings, "g13_overlay_theme", themes, values["overlay_theme"]),
                    str(int(settings.get("g13_overlay_stripes") is not False)),
                    str(size), str(see)))
    return "|".join((*flags, theme, names, info_look(settings.get("info_look")),
                     player_values(settings, themes), party,
                     f"debufftimers,{int(settings.get('enemy_bar_debuff_timers') is not False)}",
                     *panel_values(settings, themes),
                     f"g13box,{int(settings.get('g13_overlay_box') is not False)}",
                     f"g13marker,{'left' if settings.get('g13_overlay_marker') == 'left' else 'top'}",
                     f"g13recasts,{int(settings.get('g13_overlay_recasts') is not False)}",
                     f"g13font,{font}", g13))


def panel_values(settings: dict, themes: dict) -> tuple[str, str]:
    shared = overlay_look.read(settings)
    size = overlay_sizes.drawn(settings, "panel")
    see = settings.get("status_panel_see_through")
    see = max(0, min(60, see)) if type(see) is int else shared["overlay_see_through"]
    font = settings.get("status_panel_font")
    if font in (None, "", "global"):
        font = settings.get("overlay_font")
    if not isinstance(font, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9 -]{0,31}", font):
        font = "Segoe UI"
    theme = choice(settings, "status_panel_theme", themes, shared["overlay_theme"])
    box = int(settings.get("status_panel_box") is not False)
    lines = int(settings.get("status_panel_job_lines") is not False)
    return (f"panel,{int(settings.get('status_panel') is True)},{theme},{size},{see},{box},{lines}",
            f"panelfont,{font}")


FIND_RESULTS_DEFAULT, FIND_RESULTS_MOST = 8, 20


def find_result_count(value, addon_lines: int = 21) -> int:
    """S51: how many //vn find matches to list; the "N more" line needs one more chat line than that."""
    count = value if type(value) is int and 1 <= value <= FIND_RESULTS_MOST else FIND_RESULTS_DEFAULT
    return min(count, addon_lines - 1)


def search(snapshot, updated, query, now, *, limit=FIND_RESULTS_DEFAULT):
    scans = {name: rows for name, rows in snapshot.items()
             if not name.startswith("Imported: ") and isinstance(rows, list)}
    if not scans:
        return ["No inventory scans yet. Open the game and type //vn scan."]
    matches = Counter()
    for character, rows in scans.items():
        for row in rows:
            name = row.get("name", "")
            if query.casefold() in name.casefold():
                matches[character, row.get("bag") or "Inventory", name] += int(row.get("count") or 1)
    if not matches:
        return [f'No matches for "{query}" in the last inventory scans.']
    lines = []
    for character, bag, name in sorted(matches, key=lambda match: tuple(part.casefold() for part in match))[:limit]:
        stamp = updated.get(character)
        if isinstance(stamp, (int, float)):
            minutes = max(0, int((now - stamp) / 60))
            age = (f"{minutes // 1440}d ago" if minutes >= 1440 else f"{minutes // 60}h ago"
                   if minutes >= 60 else f"{minutes}m ago" if minutes else "just now")
        else:
            age = "scan age unknown"
        lines.append(f"{name} ×{matches[character, bag, name]} · {character}, {bag} · {age}")
    if len(matches) > limit:
        lines.append(f"{len(matches) - limit} more. Try a more specific name.")
    return lines
