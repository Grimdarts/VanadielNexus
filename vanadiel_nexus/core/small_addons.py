"""Settings and saved-inventory search for Nexus's in-game tools."""
import re
from collections import Counter

FLAGS = ("azure_by_job", "accept_invites", "find_in_chat", "info_line",
         "info_zone_time", "info_speed", "info_distance")


def invite_names(value):
    if not isinstance(value, str):
        return []
    return list(dict.fromkeys(word.lower() for word in re.split(r"[,\s]+", value)
                              if re.fullmatch(r"[A-Za-z]{1,16}", word)))[:40]


INFO_LOOKS = {"boxes": "Boxes with icons", "strip": "Thin strip"}
INFO_READINGS = ("info_zone_time", "info_speed", "info_distance")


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
    return "|".join((*flags, theme, names, info_look(settings.get("info_look"))))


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
