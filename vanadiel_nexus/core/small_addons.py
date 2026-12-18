"""Settings and saved-inventory search for Nexus's in-game tools."""
import re
from collections import Counter

from . import overlay_look

FLAGS = ("azure_by_job", "accept_invites", "find_in_chat", "info_line",
         "info_zone_time", "info_speed", "info_distance")


def invite_names(value):
    if not isinstance(value, str):
        return []
    return list(dict.fromkeys(word.lower() for word in re.split(r"[,\s]+", value)
                              if re.fullmatch(r"[A-Za-z]{1,16}", word)))[:40]


INFO_LOOKS = {"boxes": "Boxes with icons", "strip": "Thin strip"}
INFO_READINGS = ("info_zone_time", "info_speed", "info_distance")
CLASSIC_LOOKS = {"ffxiv": "Classic FFXIV", "ffxi": "Classic FFXI", "ffxiv-legacy": "Classic Legacy"}
PLAYER_LOOKS = {"saved": "Use previous look", "framed": "Framed strip",
                "open": "Open bars", "wide": "Wide HP bar", **CLASSIC_LOOKS}
PET_LOOKS = {"saved": "Use previous look", "same": "Same as player", **CLASSIC_LOOKS}
BAR_SIZES = {"saved": "Use previous size", "full": "Full", "compact": "Compact"}
PET_SIZES = {"same": "Same as player", **BAR_SIZES}
G13_LOOKS = {"keycaps": "Keycaps", "flat": "Flat and compact"}
PARTY_LOOKS = {"game": "On the game party list", "deck": "Compact panel", "stacked": "Wide panel"}
BAR_MATERIALS = {"crystal": "Aether Crystal", "brass": "Forged Brass", "runestone": "Carved Runestone"}


def choice(settings, key, choices, default="saved"):
    value = settings.get(key)
    return value if isinstance(value, str) and value in choices else default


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


def info_size(look, enabled):
    strip = look == "strip"
    widths = (102, 88, 98) if strip else (126, 110, 126)
    visible = [width for width, shown in zip(widths, enabled) if shown]
    return (20 if strip else 8) + sum(visible) + (14 if strip else 4) * max(0, len(visible) - 1), 28 if strip else 34


def wire_values(settings, themes):
    selected = settings.get("info_theme")
    theme = selected if isinstance(selected, str) and selected in themes else "global"
    names = ",".join(invite_names(settings.get("invite_names"))) or "-"
    flags = [str(int(settings.get(key) is True)) for key in FLAGS]
    party = ",".join(("party", str(int(settings.get("party_bars") is True)),
                      choice(settings, "party_bars_look", PARTY_LOOKS, "game"),
                      choice(settings, "party_bars_theme", themes, "global")))
    values = overlay_look.read(settings)
    size = settings.get("g13_overlay_size")
    see = settings.get("g13_overlay_see_through")
    size = max(70, min(150, size)) if type(size) is int else values["overlay_text_size"]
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
                     player_values(settings, themes), party, f"g13font,{font}", g13))


def search(snapshot, updated, query, now, *, limit=8):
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
