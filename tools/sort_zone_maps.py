#!/usr/bin/env python3
"""Sort each zone's FFXIclopedia map candidates into labelled tabs in world_map_data.json.

    py -3 tools/sort_zone_maps.py [--write] [--refresh]

Reads tools/world_map/zone_map_candidates.json (from fetch_zone_maps.py), asks the wiki API for each picture's
size (cached in the system temp folder), then for every zone:

- names each picture by what it shows: NMs, Map, Elementals, Treasure, Logging/Mining/Harvesting/Excavation,
  Gathering, Fishing, plus the map number and any extra words ("NMs, map 2", "Map (North)");
- drops pictures that aren't maps (covers, photos, tiny or very wide images) and, for past [S] zones, the
  present-day maps the wiki shows on the same page;
- keeps one picture per tab, the largest (clearest), when the wiki has several copies;
- orders the tabs annotated first (Jason, 2026-11-24: NM pops and zone notes matter more than the plain map).

Without --write it prints the result and writes tools/world_map/zone_map_review.json for checking.
Pictures are never downloaded or bundled; the app loads them when a player opens a zone.
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from fetch_zone_maps import API, USER_AGENT, DELAY_SECONDS, _tokens  # noqa: E402

CANDIDATES = os.path.join(ROOT, "tools", "world_map", "zone_map_candidates.json")
DATA_PATH = os.path.join(ROOT, "vanadiel_nexus", "resources", "world_map_data.json")
REVIEW_PATH = os.path.join(ROOT, "tools", "world_map", "zone_map_review.json")
INFO_CACHE = os.path.join(tempfile.gettempdir(), "vanadielnexus-ffxiclopedia-imageinfo.json")
SOURCE = "ffxiclopedia"

# (kind, label, pattern on the squashed file name). First match wins; order matters ("elementals" before "nm").
KINDS = [
    ("nm", "NMs", r"nms?(?![a-z])|notorious|ratatoskr"),
    ("elementals", "Elementals", r"elementals?"),
    ("treasure", "Treasure", r"treasure"),
    ("logging", "Logging", r"logging"),
    ("mining", "Mining", r"mining"),
    ("harvesting", "Harvesting", r"harvesting"),
    ("excavation", "Excavation", r"excavat(?:ion|ing)"),
    ("gathering", "Gathering", r"gathering"),
    ("fishing", "Fishing", r"fishing"),
]
TAB_ORDER = ["nm", "map", "elementals", "treasure", "logging", "mining", "harvesting", "excavation",
             "gathering", "fishing"]
# Words that say nothing about which map it is
FILLER = {"map", "maps", "base", "edited", "edit", "image", "points", "point", "png", "jpg", "gif", "a", "b"}
# Pictures on zone pages that are not maps
NOT_A_MAP = re.compile(r"(cover|front|gods|screenshot)", re.I)
# Pictures checked by eye. Use (kind, extra words[, map number]) to relabel or a reason to drop.
OVERRIDES: dict[str, tuple[str, str] | tuple[str, str, int] | str | None] = {
    # The post-revamp Dynamis maps are NM and time-extension maps; the older NM copy is out of date
    "New_dynamis_bastok.gif": ("nm", ""),
    "Dynamis-Bastok-NMs.gif": None,
    "New_dynamis_San_d'Oria.gif": ("nm", ""),
    "New_dynamis_jeuno.gif": ("nm", ""),
    "Dynamis-Qufim-Map.gif": ("nm", ""),
    "Dynamis-Buburimu.jpg": ("map", "Enemy areas"),
    "Dynamis_Buburimu.png": "zone scene (checked by eye)",
    "Dynamis_Tavnazia.png": "zone scene (checked by eye)",
    "Dynamis_Valkurm.png": "zone scene (checked by eye)",
    "Outer_Ra'Kaznar.png": "zone scene (checked by eye)",
    "Reisenjima.png": "zone scene (checked by eye)",
    "Western_Adoulin.png": "zone scene (checked by eye)",
    "Rala_Waterways.png": "zone scene (checked by eye)",
    "Foret_de_Hennetiel.jpg": "zone scene (checked by eye)",
    "Yorcia_Weald.png": "zone scene (checked by eye)",
    "Morimar_Basalt_Fields.png": "zone scene (checked by eye)",
    "Marjami_Ravine.png": "zone scene (checked by eye)",
    "Kamihr_Drifts.png": "zone scene (checked by eye)",
    "Woh_Gates.png": "zone scene (checked by eye)",
    "SihGatesMap.png": ("map", "", 1),
    "MohGatesMap.png": ("map", "", 1),
    "Map_of_Dho_Gates.png": ("map", "", 1),
    "Woh_Gates_2.png": ("map", "", 2),
    "Eldieme-necropolis_1_NM.png": ("nm", "", 3),
    "Eldieme-necropolis_3_NM.png": ("nm", "", 2),
    "PalboroughMinesNMs1.png": ("nm", "", 2),
    "PalboroughMinesNMs2.png": ("nm", "", 3),
    "GarlaigeCitadelElementals1.png": ("elementals", "", 2),
    "GarlaigeCitadelElementals2.png": ("elementals", "", 3),
    "GarlaigeCitadelElementals3.png": ("elementals", "", 4),
    "KorrolokaTunnelNMs1.png": ("nm", "", 3),
    "KorrolokaTunnelNMs2.png": ("nm", "", 4),
    "KorrolokaTunnelNMs3.png": ("nm", "", 5),
    "KorrolokaTunnelNMs4.png": ("nm", "", 1),
    "Ru'Aun_Gardens.png": "zone scene (checked by eye)",
    "Carpenter's_Landing.png": "zone scene (checked by eye)",
    "Pso'Xja.png": "zone scene (checked by eye)",
    "PsoXja1.png": ("map", "", 12),
    "PsoXja2.png": ("map", "", 13),
    "PsoXja3.png": ("map", "", 14),
    "PsoXja4.png": ("map", "", 15),
    "PsoXja5.png": ("map", "", 8),
    "PsoXja6.png": ("map", "", 9),
    "PsoXja7.png": ("map", "", 10),
    "PsoXja8.png": ("map", "", 16),
    "PsoXja9.png": ("map", "", 5),
    "PsoXja10.png": ("map", "", 6),
    "PsoXja11.png": ("map", "", 1),
    "PsoXja12.png": ("map", "", 3),
    "Tavnazian-Safehold-1.jpg": ("map", "", 2),
    "Tavnazian-Safehold-2.jpg": ("map", "", 1),
    "Temenos.jpg": "zone scene (checked by eye)",
    "Apollyon.jpg": "zone scene (checked by eye)",
    "AydeewaSubterraneNMs2.png": ("nm", "", 5),
    "Walk_of_Echoes.png": "zone scene (checked by eye)",
    "Sih_Gates.png": "zone scene (checked by eye)",
    "Moh_Gates.png": "zone scene (checked by eye)",
    "Dho_Gates.png": "zone scene (checked by eye)",
    "Woh_Gates_Map.jpg": ("map", "", 1),
}
KIND_LABELS = {"map": "Map", **{k: lbl for k, lbl, _p in KINDS}}
MIN_SIDE = 200         # smaller pictures are icons or thumbnails
MAX_ASPECT = 1.9        # wider than this is a screenshot or banner, not a zone map


def is_past_zone(zone_name: str) -> bool:
    return zone_name.rstrip().endswith("[S]")


def _has_past_marker(stem: str) -> bool:
    """File names for past-era maps mark it: -S-, _S, (S), -s.jpg, SFishing."""
    return bool(re.search(r"(?:^|[-_ (])s(?:$|[-_ )])|\(s\)|[a-z]S(?:Fishing|Logging|Mining)", stem)
                or re.search(r"[-_(]S(?:[-_).]|$)", stem))


def classify(zone_name: str, file: str) -> tuple[str, str, int | None, str] | None:
    """(kind, kind label, map number, extra words) for one picture, or None if it isn't a map."""
    name = file.split(":", 1)[1] if file.lower().startswith("image:") else file
    stem = os.path.splitext(name)[0]
    if NOT_A_MAP.search(stem):
        return None
    # Split CamelCase and digits so "CastleOztrojaNMs3" reads as castle oztroja nms 3
    spaced = re.sub(r"(?<=[a-z])(?=[A-Z])|(?<=[A-Za-z])(?=\d)|(?<=\d)(?=[A-Za-z])", " ", stem)
    words = [w for w in re.split(r"[^A-Za-z0-9]+", spaced) if w]
    lower = " ".join(w.lower() for w in words)
    kind, label = "map", "Map"
    for k, lbl, pattern in KINDS:
        if re.search(r"(?<![a-z])" + pattern, lower):
            kind, label = k, lbl
            break
    # Map number: "1-2" and "1a" are revisions of map 1, so take the first number
    numbers = [int(w) for w in words if w.isdigit() and len(w) < 3]
    number = numbers[0] if numbers else None
    zone_words = set(_tokens(zone_name.replace("[S]", "")))
    zone_squashed = re.sub(r"[^a-z0-9]", "", zone_name.lower().replace("[s]", ""))
    kind_words = {"nm", "nms", "notorious", "elemental", "elementals", "treasure", "logging", "mining",
                  "harvesting", "excavation", "excavating", "gathering", "fishing"}
    extra = []
    for w in words:
        lw = w.lower()
        # Zone names squashed into one word ("Zitah" for Zi'Tah) count as the zone; short words don't ("Sea")
        if (w.isdigit() or lw in FILLER or lw in kind_words or lw in zone_words or lw == "s"
                or (len(lw) >= 4 and lw in zone_squashed) or lw in ("the", "of")):
            continue
        extra.append(w.capitalize() if w.islower() else w)
    if kind == "nm" and re.search(r"ratatoskr", lower):
        extra = ["Ratatoskr"]
    return kind, label, number, " ".join(extra)


def fetch_sizes(files: list[str], refresh: bool = False) -> dict[str, tuple[int, int]]:
    """{file: (width, height)} from the wiki API, 50 files per request, cached between runs."""
    cache: dict[str, list[int] | None] = {}
    if not refresh and os.path.exists(INFO_CACHE):
        with open(INFO_CACHE, encoding="utf-8") as f:
            cache = json.load(f)
    todo = [f for f in dict.fromkeys(files) if f not in cache]
    for i in range(0, len(todo), 50):
        batch = todo[i:i + 50]
        titles = "|".join("File:" + (b.split(":", 1)[1] if b.lower().startswith("image:") else b) for b in batch)
        query = urllib.parse.urlencode({"action": "query", "titles": titles, "prop": "imageinfo",
                                        "iiprop": "size", "format": "json", "formatversion": "2"})
        req = urllib.request.Request(f"{API}?{query}", headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = json.load(resp)
        norm = {n["to"]: n["from"] for n in payload["query"].get("normalized", [])}
        found = {}
        for page in payload["query"]["pages"]:
            info = (page.get("imageinfo") or [None])[0]
            title = norm.get(page["title"], page["title"])
            found[title] = [info["width"], info["height"]] if info else None
        for b in batch:
            plain = b.split(":", 1)[1] if b.lower().startswith("image:") else b
            key = "File:" + plain
            cache[b] = found.get(key, found.get(key.replace("_", " ")))
        time.sleep(DELAY_SECONDS)
    with open(INFO_CACHE, "w", encoding="utf-8") as f:
        json.dump(cache, f)
    return {f: tuple(v) for f, v in cache.items() if v}


def _number_label(label: str, number: int | None, extra: str, numbered: bool) -> str:
    text = label
    if numbered and number is not None:
        text = f"{label}, map {number}" if label != "Map" else f"Map {number}"
    if extra:
        text += f" ({extra})"
    return text


def sort_zone(zone_name: str, files: list[str], sizes: dict[str, tuple[int, int]],
              present_zones: set[str] | frozenset = frozenset()) -> tuple[list[dict], list[dict]]:
    """(tabs for the app, dropped pictures with the reason) for one zone.

    present_zones: names of all zones. A past [S] zone only drops unmarked maps when a present-day zone of the
    same name exists (Beadeaux [S] vs Beadeaux); past-only zones such as Vunkerl Inlet keep theirs.
    """
    dropped, kept = [], []
    force_number: set[str] = set()
    past = is_past_zone(zone_name) and zone_name.replace("[S]", "").strip() in present_zones
    for file in dict.fromkeys(files):
        plain = file.split(":", 1)[1] if file.lower().startswith("image:") else file
        if plain != file and plain in files:
            continue  # "Image:X.gif" duplicates X.gif
        override = OVERRIDES.get(plain)
        if isinstance(override, str) or (plain in OVERRIDES and override is None):
            dropped.append({"file": plain, "why": override or "out of date (checked by eye)"})
            continue
        got = classify(zone_name, plain)
        if got is not None and override is not None:
            kind, extra, *number = override
            if number:
                force_number.add(plain)
            got = (kind, KIND_LABELS[kind], number[0] if number else got[2], extra)
        if got is None:
            dropped.append({"file": plain, "why": "not a map (cover or photo)"})
            continue
        size = sizes.get(file) or sizes.get(plain)
        if size is None:
            dropped.append({"file": plain, "why": "the wiki has no such picture"})
            continue
        w, h = size
        if min(w, h) < MIN_SIDE or max(w, h) / max(1, min(w, h)) > MAX_ASPECT:
            dropped.append({"file": plain, "why": f"not a map shape ({w}x{h})"})
            continue
        if past and not _has_past_marker(os.path.splitext(plain)[0]):
            dropped.append({"file": plain, "why": "present-day map on a past [S] zone page"})
            continue
        kept.append((got, plain, w * h))
    # One picture per tab: the largest wins
    best: dict[tuple, tuple] = {}
    for (kind, label, number, extra), plain, area in kept:
        key = (kind, number, extra.lower())
        if key not in best or area > best[key][2]:
            if key in best:
                dropped.append({"file": best[key][1], "why": f"smaller copy of {plain}"})
            best[key] = ((kind, label, number, extra), plain, area)
        else:
            dropped.append({"file": plain, "why": f"smaller copy of {best[key][1]}"})
    numbered_kinds = {k for (k, n, _e) in best if n is not None}
    many = {k for k in numbered_kinds if sum(1 for (kk, _n, _e) in best if kk == k) > 1}
    rows = []
    for (kind, label, number, extra), plain, _area in best.values():
        rows.append((TAB_ORDER.index(kind), number or 0, extra.lower(),
                     {"label": _number_label(label, number, extra, kind in many or plain in force_number), "file": plain, "source": SOURCE}))
    rows.sort(key=lambda r: r[:3])
    return [r[3] for r in rows], dropped


def main() -> int:
    write, refresh = "--write" in sys.argv, "--refresh" in sys.argv
    with open(CANDIDATES, encoding="utf-8") as f:
        cands = json.load(f)["zones"]
    sizes = fetch_sizes([m for z in cands.values() for m in z["maps"]], refresh)
    review, result = {}, {}
    names = {z["name"] for z in cands.values()}
    for zid, z in cands.items():
        tabs, dropped = sort_zone(z["name"], z["maps"], sizes, names)
        result[zid] = tabs
        review[zid] = {"name": z["name"], "page": z.get("page"), "tabs": tabs, "dropped": dropped}
    with open(REVIEW_PATH, "w", encoding="utf-8") as f:
        json.dump(review, f, ensure_ascii=False, indent=1)
    with_maps = sum(1 for t in result.values() if t)
    annotated = sum(1 for t in result.values() if any(not r["label"].startswith("Map") for r in t))
    print(f"{with_maps} zones with maps, {annotated} with at least one annotated map. Review: {REVIEW_PATH}")
    if write:
        with open(DATA_PATH, encoding="utf-8") as f:
            data = json.load(f)
        for zone in data["zones"]:
            zone["maps"] = result.get(str(zone["id"]), [])
        # The data file is CRLF with two-space indent; keep it that way so the diff is only the maps
        with open(DATA_PATH, "w", encoding="utf-8", newline="\r\n") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print(f"Wrote maps into {DATA_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
