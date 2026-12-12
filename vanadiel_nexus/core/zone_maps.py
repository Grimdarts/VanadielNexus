"""Zone map pictures for the World Map.

The pictures are Square Enix's game maps as hosted on fan wikis. The app never ships them: each one is
downloaded the first time a player opens it and kept in the player's own data folder. Which wiki a zone's
maps come from is listed per zone in world_map_data.json ("maps": [{"label", "file", "source"}]).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Callable

from .hd_maps import HDMap, maps_for_zone

USER_AGENT = "VanadielNexus (github.com/Grimdarts/VanadielNexus)"

# source key -> (name players see, wiki API, file-page base, hosts the picture itself may come from).
# The wikis refuse their plain file links to apps, so the app asks the API for the picture's address first.
SOURCES: dict[str, tuple[str, str, str, tuple[str, ...]]] = {
    "ffxiclopedia": ("FFXIclopedia",
                     "https://ffxiclopedia.fandom.com/api.php",
                     "https://ffxiclopedia.fandom.com/wiki/File:",
                     ("static.wikia.nocookie.net", "ffxiclopedia.fandom.com")),
    "bgwiki": ("BG-Wiki",
               "https://www.bg-wiki.com/api.php",
               "https://www.bg-wiki.com/ffxi/File:",
               ("www.bg-wiki.com", "bg-wiki.com")),
}

_IMAGE_MAGIC = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"GIF87a", b"GIF89a")


def _is_image(data: bytes) -> bool:
    return data.startswith(_IMAGE_MAGIC) or (data[:4] == b"RIFF" and data[8:12] == b"WEBP")


class MapUnavailable(Exception):
    """The picture couldn't be shown. The message is written for players."""


@dataclass(frozen=True)
class ZoneMapRef:
    label: str
    file: str
    source: str

    @property
    def source_name(self) -> str:
        return SOURCES[self.source][0]

    def _quoted(self) -> str:
        return urllib.parse.quote(self.file.replace(" ", "_"), safe="_-.()'")

    @property
    def image_url(self) -> str:
        """The wiki API question whose answer holds the picture's address."""
        query = urllib.parse.urlencode({
            "action": "query", "titles": "File:" + self.file.replace(" ", "_"),
            "prop": "imageinfo", "iiprop": "url", "format": "json", "formatversion": "2",
        })
        return f"{SOURCES[self.source][1]}?{query}"

    @property
    def page_url(self) -> str:
        return SOURCES[self.source][2] + self._quoted()


MapTab = ZoneMapRef | HDMap


DEFAULT_MAPS_SETTING = "zone_default_maps"   # {zone id: tab_key} picked with the map window's Default map box


def tab_key(tab: MapTab) -> str:
    """A tab's lasting name for the Default map choice: the HD file, or the wiki source and file."""
    if isinstance(tab, HDMap):
        return f"hd:{tab.file}"
    return f"{tab.source}:{tab.file}"


def default_map_key(settings, zone_id: int) -> str | None:
    saved = settings.get(DEFAULT_MAPS_SETTING) if settings is not None else None
    key = saved.get(str(zone_id)) if isinstance(saved, dict) else None
    return key if isinstance(key, str) else None


def set_default_map(settings, zone_id: int, key: str | None) -> None:
    saved = settings.get(DEFAULT_MAPS_SETTING) if settings is not None else None
    saved = dict(saved) if isinstance(saved, dict) else {}
    if key:
        saved[str(zone_id)] = key
    else:
        saved.pop(str(zone_id), None)
    settings.set(DEFAULT_MAPS_SETTING, saved)


def viewer_tabs(zone_id: int, existing: list[ZoneMapRef],
                pack_setting: str | None, default_key: str | None = None) -> tuple[list[MapTab], int]:
    """The map window's tabs and the one it opens on.

    S22 (Jason, 2026-12-12): HD tabs first, then NMs, Gathering, Mining, Fishing and the old wiki maps.
    S20: the zone's Default map tab opens first when it is still there; otherwise the first tab.
    """
    hd, _prefer_hd = maps_for_zone(zone_id, pack_setting)
    tabs = [*hd, *existing]
    keys = [tab_key(tab) for tab in tabs]
    return tabs, keys.index(default_key) if default_key in keys else 0


def refs_from_raw(raw) -> list[ZoneMapRef]:
    """Map rows from the data file; rows with no file or an unknown source are skipped."""
    refs = []
    for row in raw or []:
        if not isinstance(row, dict):
            continue
        file, source = str(row.get("file") or "").strip(), str(row.get("source") or "")
        if file and source in SOURCES:
            refs.append(ZoneMapRef(str(row.get("label") or "Map"), file, source))
    return refs


def default_cache_dir(data_dir: str) -> str:
    return os.path.join(data_dir, "cache", "zone_maps")


def _download(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read(20 * 1024 * 1024)


class MapCache:
    def __init__(self, cache_dir: str, fetcher: Callable[[str], bytes] | None = None):
        self.cache_dir = cache_dir
        self.fetcher = fetcher or _download

    def _path(self, ref: ZoneMapRef) -> str:
        stem, ext = os.path.splitext(os.path.basename(ref.file.replace("\\", "/")))
        ext = ext.lower() if ext.lower() in (".png", ".jpg", ".jpeg", ".gif", ".webp") else ".img"
        safe = re.sub(r"[^\w-]+", "_", stem).strip("_")[:60] or "map"
        digest = hashlib.sha1(f"{ref.source}|{ref.file}".encode("utf-8")).hexdigest()[:10]
        return os.path.join(self.cache_dir, f"{ref.source}-{safe}-{digest}{ext}")

    def cached_path(self, ref: ZoneMapRef) -> str | None:
        path = self._path(ref)
        return path if os.path.isfile(path) else None

    def get(self, ref: ZoneMapRef) -> str:
        """Path to the picture on disk, downloading it first if needed. Raises MapUnavailable."""
        path = self.cached_path(ref)
        if path:
            return path
        blocked = (f"{ref.source_name} didn't let the app download this map. "
                   f"Open it on {ref.source_name} instead.")
        try:
            data = self.fetcher(ref.image_url)
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403, 429, 503):
                raise MapUnavailable(blocked) from exc
            if exc.code == 404:
                raise MapUnavailable(f"{ref.source_name} doesn't have this map any more.") from exc
            raise MapUnavailable(self._offline(ref)) from exc
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            raise MapUnavailable(self._offline(ref)) from exc
        if data and data.lstrip()[:1] == b"{":
            data = self._follow_api_answer(ref, data, blocked)
        if not data or not _is_image(data):
            # A wiki's bot check answers with an HTML page instead of the picture
            raise MapUnavailable(blocked)
        path = self._path(ref)
        os.makedirs(self.cache_dir, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.cache_dir, suffix=".part")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            os.replace(tmp, path)
        except OSError:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise
        return path

    def _follow_api_answer(self, ref: ZoneMapRef, answer: bytes, blocked: str) -> bytes:
        try:
            pages = json.loads(answer.decode("utf-8"))["query"]["pages"]
            page = pages[0] if isinstance(pages, list) else next(iter(pages.values()))
        except (ValueError, KeyError, IndexError, StopIteration, AttributeError, TypeError) as exc:
            raise MapUnavailable(blocked) from exc
        info = page.get("imageinfo") or []
        url = info[0].get("url") if info and isinstance(info[0], dict) else ""
        if page.get("missing") is not None or not url:
            raise MapUnavailable(f"{ref.source_name} doesn't have this map any more.")
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme != "https" or (parsed.hostname or "").lower() not in SOURCES[ref.source][3]:
            raise MapUnavailable(blocked)
        try:
            return self.fetcher(url)
        except urllib.error.HTTPError as exc:
            raise MapUnavailable(blocked if exc.code in (401, 403, 429, 503) else self._offline(ref)) from exc
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            raise MapUnavailable(self._offline(ref)) from exc

    @staticmethod
    def _offline(ref: ZoneMapRef) -> str:
        return f"Couldn't load the map. Check your connection, or open it on {ref.source_name}."
