"""Read player-supplied Remapster wiki packs without unpacking them."""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from zipfile import BadZipFile, ZipFile
from zlib import error as ZipReadError

from .paths import resource_path

PACK_SETTING = "hd_map_packs"
PACK_PATH_SEPARATOR = " | "
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


@dataclass(frozen=True)
class HDMap:
    label: str
    file: str
    png: bytes

    source_name = "Remapster"
    page_url = "https://remapster.com/downloads/"


@lru_cache(maxsize=1)
def _pilot() -> dict:
    with open(resource_path("hd_map_pilot.json"), encoding="utf-8") as index:
        return json.load(index)


def maps_for_zone(zone_id: int, pack_setting: str | None) -> tuple[list[HDMap], bool]:
    """Return available HD tabs in floor order and whether HD should open first."""
    if not pack_setting:
        return [], False
    pilot = _pilot().get(str(zone_id))
    if pilot is None or not pilot["floors"]:
        return [], False
    names = list(pilot["floors"].values())
    images = _read_pngs(names, pack_setting)
    return [
        HDMap(f"HD {label}", filename, images[filename])
        for label, filename in pilot["floors"].items()
        if filename in images
    ], pilot["default"] == "hd"


def _read_pngs(names: list[str], pack_setting: str) -> dict[str, bytes]:
    images: dict[str, bytes] = {}
    for path in pack_setting.split("|"):
        path = path.strip()
        if not path:
            continue
        try:
            with ZipFile(path, "r") as pack:
                for name in names:
                    if name in images:
                        continue
                    try:
                        data = pack.read(name)
                    except (KeyError, BadZipFile, RuntimeError, ZipReadError):
                        continue
                    if data.startswith(_PNG_SIGNATURE):
                        images[name] = data
        except (OSError, BadZipFile):
            continue
        if len(images) == len(names):
            break
    return images
