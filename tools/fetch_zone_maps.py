#!/usr/bin/env python3
"""Find each World Map zone's map pictures on FFXIclopedia into tools/world_map/zone_map_candidates.json.

    py -3 tools/fetch_zone_maps.py [--refresh]

Only file names are collected, never the pictures. A person checks the candidates before they go into
vanadiel_nexus/resources/world_map_data.json ("maps" per zone). Raw API answers are cached in the system temp
folder; --refresh ignores the cache. Requests are spaced out so the wiki isn't hammered.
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
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://ffxiclopedia.fandom.com/api.php"
USER_AGENT = "VanadielNexus-map-seed/1.0 (github.com/Grimdarts/VanadielNexus)"
CACHE_DIR = os.path.join(tempfile.gettempdir(), "vanadielnexus-ffxiclopedia-cache")
DATA_PATH = os.path.join(ROOT, "vanadiel_nexus", "resources", "world_map_data.json")
OUT_PATH = os.path.join(ROOT, "tools", "world_map", "zone_map_candidates.json")
DELAY_SECONDS = 0.6

# Pictures on zone pages that are never the zone's map
NOT_A_MAP = re.compile(r"(pic|icon|chest|coffer|blip|screenshot|logo|banner|warning|information|keyitem)", re.I)
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp")


def wiki_title(name: str) -> str:
    # The game writes past-era zones as "Batallia Downs [S]"; the wikis use "Batallia Downs (S)".
    return re.sub(r"\s*\[S\]$", " (S)", name)


def _tokens(text: str) -> list[str]:
    return [t for t in re.split(r"[^a-z0-9]+", text.lower()) if t and t not in ("the", "of", "s")]


def map_candidates(zone_name: str, images: list[str]) -> list[str]:
    """Pictures whose names contain every word of the zone name (any order), minus icons and photos.

    "Jeuno-port.png" matches Port Jeuno; "GarlaigeCitadel1.png" matches Garlaige Citadel; the city maps that
    a navigation box puts on every page don't match.
    """
    words = _tokens(zone_name)
    found = []
    for image in images:
        stem, ext = os.path.splitext(image)
        if ext.lower() not in IMAGE_EXT or NOT_A_MAP.search(stem):
            continue
        squashed = re.sub(r"[^a-z0-9]", "", stem.lower())
        if words and all(w in squashed for w in words):
            found.append(image)
    return sorted(found, key=lambda f: [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", f)])


def fetch_images(title: str, refresh: bool) -> tuple[str, list[str]] | None:
    """(resolved title, picture names on the page), or None if the page doesn't exist."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    cache = os.path.join(CACHE_DIR, re.sub(r"[^\w.-]+", "_", title) + ".json")
    if not refresh and os.path.exists(cache):
        with open(cache, encoding="utf-8") as f:
            cached = json.load(f)
        return (cached["title"], cached["images"]) if cached.get("images") is not None else None
    query = urllib.parse.urlencode({"action": "parse", "page": title, "prop": "images",
                                    "redirects": "1", "format": "json", "formatversion": "2"})
    req = urllib.request.Request(f"{API}?{query}", headers={"User-Agent": USER_AGENT})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                payload = json.load(resp)
            break
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2 ** (attempt + 1))
    time.sleep(DELAY_SECONDS)
    parse = payload.get("parse")
    result = {"title": parse["title"], "images": parse.get("images", [])} if parse else {"title": title, "images": None}
    with open(cache, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    return (result["title"], result["images"]) if parse else None


def main() -> int:
    refresh = "--refresh" in sys.argv
    with open(DATA_PATH, encoding="utf-8") as f:
        zones = json.load(f)["zones"]
    out, found, missing_pages = {}, 0, []
    for z in zones:
        title = wiki_title(z["name"])
        got = fetch_images(title, refresh)
        if got is None:
            missing_pages.append(z["name"])
            out[str(z["id"])] = {"name": z["name"], "page": None, "maps": []}
            continue
        resolved, images = got
        maps = map_candidates(z["name"], images)
        found += bool(maps)
        out[str(z["id"])] = {"name": z["name"], "page": resolved, "maps": maps}
        print(f"{z['id']:>4} {z['name']}: {len(maps)} map(s)")
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump({"source": "ffxiclopedia", "fetched": date.today().isoformat(), "zones": out},
                  f, ensure_ascii=False, indent=1)
    print(f"\n{found} of {len(zones)} zones have at least one map; {len(missing_pages)} have no page.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
