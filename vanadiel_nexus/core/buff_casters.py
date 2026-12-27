"""Saved caster settings and uncapped strength previews for the stats overlay."""

import re

_LIMITS = {"geomancy": 10, "song": 8, "roll": 8}
_HASTE = {"geo": 306, "victory": 163, "advancing": 108, "honor": 126}
_PRESETS = {
    "geomancy": (("None", 0), ("Eminent Bell", 3), ("Dunna", 5), ("Nepote Bell", 5),
                 ("Bagua Charm", 5), ("Bagua Charm +1", 6), ("Bagua Charm +2", 7), ("Idris", 10)),
    "song": (("None", 0), ("Fili Manchettes", 1), ("Langeleik", 3),
             ("Moonbow Whistle +1", 3), ("Gjallarhorn (final)", 4)),
    "roll": (("None", 0), ("Merirosvo Ring", 3), ("Barataria Ring", 5),
             ("Regal Necklace", 7), ("Lanun Knife (Path C, max)", 7), ("Rostam (Path C, max)", 8)),
}
_ROLLS = {
    "samurai": ((8, 32, 10, 12, 14, 4, 16, 20, 22, 24, 40), 4),
    "blitzer": ((2, 3, 4, 11, 5, 6, 7, 8, 1, 10, 12), 1),
}


def gear_choices(field):
    """Return (label, bonus) choices for geomancy, song or roll."""
    return _PRESETS[field]


def clean_entry(entry):
    """Keep valid fields, including explicit zero. Ignore unknown fields."""
    if not isinstance(entry, dict):
        return {}
    clean = {key: entry[key] for key, limit in _LIMITS.items()
             if type(entry.get(key)) is int and 0 <= entry[key] <= limit}
    haste = entry.get("haste")
    if isinstance(haste, dict):
        exact = {key: haste[key] for key in _HASTE
                 if type(haste.get(key)) in (float, int) and 0 <= haste[key] <= 100}
        if exact:
            clean["haste"] = exact
    return clean


def read(settings):
    """Return the saved mapping under normalized character names."""
    raw = settings.get("buff_casters")
    if not isinstance(raw, dict):
        return {}
    casters = {}
    for name, entry in raw.items():
        if not isinstance(name, str):
            continue
        name = name.strip()
        if re.fullmatch(r"[A-Za-z]{1,16}", name) and (entry := clean_entry(entry)):
            casters[name.lower()] = entry
    return casters


def strengths(entry, *, roll_total=None):
    """Preview configured stats. Haste and Slow are percent, Samurai is Store TP.

    Without a dice total, return only the gear contribution for each roll.
    With a total (1–11), return the roll's base plus gear. See the overlay spec
    for sources, skill assumptions and effects excluded from these estimates.
    """
    entry = clean_entry(entry)
    result = dict(entry.get("haste", {}))
    if (geo := entry.get("geomancy")) is not None:
        result.setdefault("geo", (306 + (111 * geo + 5) // 10) * 100 / 1024)
        result["slow"] = (153 + (512 * geo + 50) // 100) * 100 / 1024
    if (song := entry.get("song")) is not None:
        for key in ("victory", "advancing", "honor"):
            bonus = min(song, 4) if key == "honor" else song
            result.setdefault(key, (_HASTE[key] * (10 + bonus) // 10) * 100 / 1024)
    if (roll := entry.get("roll")) is not None:
        for key, (values, per_point) in _ROLLS.items():
            base = values[roll_total - 1] if type(roll_total) is int and 1 <= roll_total <= 11 else 0
            result[key] = base + roll * per_point
    return result


def wire_rows(settings):
    """Serialize normalized entries using the ASCII-only caster protocol."""
    rows = []
    for name, entry in sorted(read(settings).items()):
        haste = entry.get("haste", {})
        rows.append(",".join(map(str, (name, *(entry.get(key, "-") for key in _LIMITS),
                                       *(haste.get(key, "-") for key in _HASTE)))))
    return tuple(rows)


def wire_parts(rows, budget):
    """Pack whole rows into fragments within the supplied ASCII byte budget."""
    fragments, part = [], ""
    for row in rows:
        if part and len(part) + len(row) + 1 > budget:
            fragments.append(part)
            part = ""
        part = f"{part};{row}" if part else row
    if part:
        fragments.append(part)
    return tuple(fragments)
