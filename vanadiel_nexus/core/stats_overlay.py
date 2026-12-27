"""Settings and wire format for the in-game stat readout."""
import re
from typing import NamedTuple

from . import overlay_look, overlay_sizes
from .small_addons import choice, overlay_number

GROUPS = {
    "offense": "Offense", "tempo": "Haste and TP", "defense": "Defense",
    "magic": "Magic", "upkeep": "Recovery", "pet": "Pet",
}


class Stat(NamedTuple):
    id: str
    group: str
    short: str
    full: str
    unit: str
    cap: int | float | None
    source: str


def _stats(group, rows):
    return {id: Stat(id, group, short, full, unit, cap, source or "gear")
            for id, short, full, unit, cap, source in rows}


STATS = {
    **_stats("offense", (
        ("acc_main", "Acc", "Accuracy", "", None, "game"),
        ("acc_sub", "Sub Acc", "Off-Hand Acc", "", None, "game"),
        ("acc_ranged", "R.Acc", "Ranged Acc", "", None, "game"),
        ("att_main", "Atk", "Attack", "", None, "game"),
        ("att_sub", "Sub Atk", "Off-Hand Atk", "", None, "game"),
        ("att_ranged", "R.Atk", "Ranged Atk", "", None, "game"),
        ("double_attack", "DA", "Double Attack", "%", 100, None),
        ("triple_attack", "TA", "Triple Attack", "%", 100, None),
        ("quad_attack", "QA", "Quad Attack", "%", 100, None),
        ("crit_rate", "Crit", "Crit Rate", "%", 100, None),
        ("crit_damage", "Crit+", "Crit Damage", "%", 100, None),
        ("ws_damage", "WSD", "WS Damage", "%", None, None),
        ("subtle_blow", "SB", "Subtle Blow", "", 50, None),
    )),
    **_stats("tempo", (
        ("haste_total", "Haste", "Total Haste", "%", 80, "est"),
        ("haste_gear", "G.Haste", "Gear Haste", "%", 25, None),
        ("haste_magic", "M.Haste", "Magic Haste", "%", 43.75, "est"),
        ("haste_ja", "J.Haste", "JA Haste", "%", 25, "est"),
        ("dual_wield", "DW", "Dual Wield", "%", None, None),
        ("dw_needed", "DW Need", "DW Needed", "%", None, "est"),
        ("martial_arts", "MA", "Martial Arts", "", None, None),
        ("store_tp", "STP", "Store TP", "", None, None),
        ("tp_per_hit", "TP/Hit", "TP per Hit", "", None, "est"),
        ("hits_to_ws", "Hits", "Hits to WS", "", None, "est"),
        ("snapshot", "Snap", "Snapshot", "%", 70, None),
        ("rapid_shot", "Rapid", "Rapid Shot", "%", None, None),
    )),
    **_stats("defense", (
        ("defense", "Def", "Defense", "", None, "game"),
        ("evasion", "Eva", "Evasion", "", None, "game"),
        ("magic_evasion", "MEva", "Magic Eva", "", None, None),
        ("dt", "DT", "Damage Taken", "%", 50, None),
        ("pdt", "PDT", "Phys DT", "%", 50, None),
        ("mdt", "MDT", "Magic DT", "%", 50, None),
        ("bdt", "BDT", "Breath DT", "%", 50, None),
        ("enmity", "Enm", "Enmity", "", None, None),
    )),
    **_stats("magic", (
        ("magic_accuracy", "MAcc", "Magic Acc", "", None, None),
        ("magic_attack", "MAB", "Magic Atk", "", None, None),
        ("magic_damage", "MDmg", "Magic Dmg", "", None, None),
        ("magic_burst", "MB", "Magic Burst", "%", 40, None),
        ("fast_cast", "FC", "Fast Cast", "%", 80, None),
        ("quick_cast", "QC", "Quick Cast", "%", 10, None),
        ("cure_potency", "Cure", "Cure Potency", "%", 50, None),
        ("spell_interruption", "SIRD", "Spell Interr.", "%", 102, None),
    )),
    **_stats("upkeep", (
        ("regen", "Regen", "Regen", "", None, None),
        ("refresh", "Refresh", "Refresh", "", None, None),
    )),
    **_stats("pet", (
        ("pet_acc", "P.Acc", "Pet Acc", "", None, None),
        ("pet_att", "P.Atk", "Pet Atk", "", None, None),
        ("pet_haste", "P.Haste", "Pet Haste", "%", None, None),
        ("pet_dt", "P.DT", "Pet DT", "%", None, None),
        ("pet_regen", "P.Regen", "Pet Regen", "", None, None),
    )),
}

JOBS = tuple("WAR MNK WHM BLM RDM THF PLD DRK BST BRD RNG SAM NIN DRG SMN BLU COR PUP DNC SCH GEO RUN".split())
STYLES = ("plain", "pills", "cards", "bars", "strip")
GROUP_COLORS = dict(zip(GROUPS, ("#f4b860", "#38d9f0", "#7ca8ff", "#c49bff", "#4ade80", "#fb9274")))
GROUP_COLORS_LIGHT = dict(zip(GROUPS, ("#9a5a08", "#0a6f8c", "#2352a8", "#6d36b8", "#187a40", "#b24426")))
CAP_COLOR, CAP_COLOR_LIGHT = "#f2c94c", "#9c6606"

_MELEE = ("acc_main", "att_main", "haste_total", "store_tp", "tp_per_hit", "hits_to_ws")
_TANK = ("defense", "evasion", "dt", "pdt", "mdt", "enmity")
_MAGE = ("magic_accuracy", "magic_attack", "fast_cast", "cure_potency", "refresh", "magic_burst")
_RANGED = ("acc_ranged", "att_ranged", "snapshot", "rapid_shot", "store_tp", "ws_damage")
_PET = ("pet_acc", "pet_att", "pet_haste", "pet_dt", "pet_regen", "dt")
_JOB_STATS = {
    **dict.fromkeys(("PLD", "RUN"), _TANK),
    **dict.fromkeys(("WHM", "BLM", "RDM", "BRD", "SCH", "GEO"), _MAGE),
    **dict.fromkeys(("RNG", "COR"), _RANGED),
    **dict.fromkeys(("BST", "PUP", "SMN", "DRG"), _PET),
    **dict.fromkeys(("NIN", "DNC", "THF"), ("acc_main", "acc_sub", "haste_total", "dw_needed", "store_tp", "hits_to_ws")),
}


def default_layout(job):
    """Return a fresh list of [id, column, row] triples for a 2-by-3 grid."""
    return [[id, i % 2 + 1, i // 2 + 1] for i, id in enumerate(_JOB_STATS.get(str(job).upper(), _MELEE))]


def _color(value):
    """The player's own color, or None for the default that suits the overlay's theme."""
    return value.lower() if isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value) else None


def appearance(settings, prefix, themes, *, kind):
    return {
        "theme": choice(settings, f"{prefix}_theme", themes.keys() | overlay_look.BAR_MATERIALS.keys(), "global"),
        "font": (overlay_look._font_name(settings.get(f"{prefix}_font"))
                 or overlay_look._font_name(settings.get("overlay_font")) or "Segoe UI"),
        "scale": overlay_sizes.drawn(settings, kind),
        "see_through": overlay_number(settings, f"{prefix}_see_through", 0, 60, 0),
        "box": settings.get(f"{prefix}_box") is True,
    }


def read(settings, job, *, themes=None):
    columns = overlay_number(settings, "stats_columns", 1, 8, 2)
    rows = overlay_number(settings, "stats_rows", 1, 20, 3)
    layouts = settings.get("stats_layouts")
    job = str(job).upper()
    layout = layouts.get("*", layouts.get(job)) if isinstance(layouts, dict) else None
    if not isinstance(layout, (list, tuple)):
        layout = default_layout(job)
    cells, used_ids, occupied = [], set(), set()
    for cell in layout:
        if not isinstance(cell, (list, tuple)) or len(cell) != 3:
            continue
        id, col, row = cell
        if (not isinstance(id, str) or id not in STATS or id in used_ids
                or type(col) is not int or type(row) is not int
                or not (1 <= col <= columns and 1 <= row <= rows) or (col, row) in occupied):
            continue
        cells.append({"id": id, "col": col, "row": row})
        occupied.add((col, row))
        used_ids.add(id)
    colors = settings.get("stats_group_colors")
    colors = colors if isinstance(colors, dict) else {}
    return {
        "enabled": settings.get("stats_overlay") is True,
        "style": choice(settings, "stats_style", STYLES, "plain"),
        "labels": choice(settings, "stats_labels", ("short", "full"), "short"),
        "columns": columns, "rows": rows, "cells": cells,
        "colors": {id: _color(colors.get(id)) for id in GROUPS},
        "cap_color": _color(settings.get("stats_cap_color")),
        **appearance(settings, "stats", overlay_look.themes() if themes is None else themes, kind="stats"),
    }


def wire_lines(settings, themes):
    """Return one comma-delimited stats line per job, plus a fallback under '*'."""
    lines = {}
    for job in (*JOBS, "*"):
        cfg = read(settings, job, themes=themes)
        colors = ":".join((cfg["colors"][id] or "#-")[1:] for id in GROUPS)
        cells = ";".join(f'{c["id"]}:{c["col"]}:{c["row"]}' for c in cfg["cells"]) or "-"
        lines[job] = ",".join(map(str, (
            "stats", job, int(cfg["enabled"]), cfg["style"], cfg["labels"], cfg["columns"], cfg["rows"],
            cfg["theme"], cfg["font"], cfg["scale"], cfg["see_through"], int(cfg["box"]), colors,
            (cfg["cap_color"] or "#-")[1:], cells,
        )))
    return lines
