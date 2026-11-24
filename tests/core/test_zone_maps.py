"""Zone map pictures: where they come from, the cache on the player's PC, and plain error messages."""
from __future__ import annotations

import os
import urllib.error

import pytest

from vanadiel_nexus.core import world_map, zone_maps

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32
CLOUDFLARE = b"<!DOCTYPE html><html><head><title>Just a moment...</title></head></html>"


def test_refs_from_raw_skips_bad_rows_and_unknown_sources():
    refs = zone_maps.refs_from_raw([
        {"label": "Map 1", "file": "GarlaigeCitadel1.png", "source": "ffxiclopedia"},
        {"label": "Map 2", "file": "GarlaigeCitadel2.png", "source": "ffxiclopedia"},
        {"label": "Odd", "file": "x.png", "source": "somewhere-else"},
        {"label": "No file", "source": "bgwiki"},
        "not a dict",
    ])
    assert [(r.label, r.file, r.source) for r in refs] == [
        ("Map 1", "GarlaigeCitadel1.png", "ffxiclopedia"),
        ("Map 2", "GarlaigeCitadel2.png", "ffxiclopedia"),
    ]
    assert zone_maps.refs_from_raw(None) == []


def test_image_and_page_urls_per_source():
    # Both wikis block their plain file links for apps; their API answers with the picture's address
    ffx = zone_maps.ZoneMapRef("Map", "Jeuno-port.png", "ffxiclopedia")
    assert ffx.image_url == ("https://ffxiclopedia.fandom.com/api.php?action=query&titles=File%3AJeuno-port.png"
                             "&prop=imageinfo&iiprop=url&format=json&formatversion=2")
    assert ffx.page_url == "https://ffxiclopedia.fandom.com/wiki/File:Jeuno-port.png"
    assert ffx.source_name == "FFXIclopedia"
    bg = zone_maps.ZoneMapRef("Upper", "Sortie Top Map.jpg", "bgwiki")
    assert bg.image_url.startswith("https://www.bg-wiki.com/api.php?action=query&titles=File%3ASortie_Top_Map.jpg")
    assert bg.page_url == "https://www.bg-wiki.com/ffxi/File:Sortie_Top_Map.jpg"
    assert bg.source_name == "BG-Wiki"


def test_cache_follows_the_api_answer_to_the_picture(tmp_path):
    answer = (b'{"query":{"pages":[{"title":"File:Jeuno-port.png","imageinfo":'
              b'[{"url":"https://static.wikia.nocookie.net/ffxi/images/8/8f/Jeuno-port.png/revision/latest"}]}]}}')
    webp = b"RIFF" + bytes([16, 0, 0, 0]) + b"WEBPVP8 " + bytes(16)
    calls = []

    def fetch(url):
        calls.append(url)
        return answer if "api.php" in url else webp

    cache = zone_maps.MapCache(str(tmp_path), fetcher=fetch)
    ref = zone_maps.ZoneMapRef("Map", "Jeuno-port.png", "ffxiclopedia")
    path = cache.get(ref)
    assert open(path, "rb").read() == webp
    assert calls == [ref.image_url, "https://static.wikia.nocookie.net/ffxi/images/8/8f/Jeuno-port.png/revision/latest"]


def test_api_answer_pointing_off_the_wiki_is_refused(tmp_path):
    answer = b'{"query":{"pages":[{"imageinfo":[{"url":"https://evil.example.com/x.png"}]}]}}'
    cache = zone_maps.MapCache(str(tmp_path), fetcher=lambda url: answer if "api.php" in url else PNG)
    with pytest.raises(zone_maps.MapUnavailable):
        cache.get(zone_maps.ZoneMapRef("Map", "x.png", "ffxiclopedia"))


def test_api_answer_for_a_missing_file(tmp_path):
    answer = b'{"query":{"pages":[{"title":"File:Nope.png","missing":true}]}}'
    cache = zone_maps.MapCache(str(tmp_path), fetcher=lambda url: answer)
    with pytest.raises(zone_maps.MapUnavailable) as err:
        cache.get(zone_maps.ZoneMapRef("Map", "Nope.png", "ffxiclopedia"))
    assert "doesn't have this map any more" in str(err.value)


def test_zone_node_reads_maps_from_data():
    graph = world_map.load_world_map()
    # Every zone has a maps list (empty until the map list is filled in)
    assert all(isinstance(z.maps, list) for z in graph.zones.values())


def test_cache_downloads_once_then_reuses(tmp_path):
    calls = []

    def fetch(url):
        calls.append(url)
        return PNG

    cache = zone_maps.MapCache(str(tmp_path), fetcher=fetch)
    ref = zone_maps.ZoneMapRef("Map 1", "GarlaigeCitadel1.png", "ffxiclopedia")
    assert cache.cached_path(ref) is None
    path = cache.get(ref)
    assert os.path.isfile(path)
    assert open(path, "rb").read() == PNG
    assert cache.cached_path(ref) == path
    assert cache.get(ref) == path
    assert calls == [ref.image_url]


def test_cache_accepts_jpeg_and_gif(tmp_path):
    for i, data in enumerate((JPEG, b"GIF89a" + b"\x00" * 16)):
        cache = zone_maps.MapCache(str(tmp_path), fetcher=lambda url, d=data: d)
        assert cache.get(zone_maps.ZoneMapRef("M", f"m{i}.png", "bgwiki"))


def test_blocked_page_is_not_cached_and_says_so(tmp_path):
    cache = zone_maps.MapCache(str(tmp_path), fetcher=lambda url: CLOUDFLARE)
    ref = zone_maps.ZoneMapRef("Upper", "Sortie Top Map.jpg", "bgwiki")
    with pytest.raises(zone_maps.MapUnavailable) as err:
        cache.get(ref)
    assert "BG-Wiki didn't let the app download this map" in str(err.value)
    assert "Open it on BG-Wiki" in str(err.value)
    assert cache.cached_path(ref) is None
    assert os.listdir(str(tmp_path)) == [] or all(not f.endswith((".png", ".jpg")) for f in os.listdir(str(tmp_path)))


def test_offline_message_is_plain(tmp_path):
    def fetch(url):
        raise urllib.error.URLError("no network")

    cache = zone_maps.MapCache(str(tmp_path), fetcher=fetch)
    with pytest.raises(zone_maps.MapUnavailable) as err:
        cache.get(zone_maps.ZoneMapRef("Map", "Jeuno-port.png", "ffxiclopedia"))
    assert str(err.value) == "Couldn't load the map. Check your connection, or open it on FFXIclopedia."


def test_http_403_counts_as_blocked(tmp_path):
    def fetch(url):
        raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)

    cache = zone_maps.MapCache(str(tmp_path), fetcher=fetch)
    with pytest.raises(zone_maps.MapUnavailable) as err:
        cache.get(zone_maps.ZoneMapRef("Map", "x.png", "bgwiki"))
    assert "didn't let the app download" in str(err.value)


def test_cache_file_names_stay_inside_the_cache(tmp_path):
    cache = zone_maps.MapCache(str(tmp_path / "maps"), fetcher=lambda url: PNG)
    path = cache.get(zone_maps.ZoneMapRef("Map", "../../evil:name?.png", "ffxiclopedia"))
    assert os.path.dirname(os.path.abspath(path)) == os.path.abspath(str(tmp_path / "maps"))
    assert ".." not in os.path.basename(path)


def test_same_file_name_from_two_sources_doesnt_clash(tmp_path):
    cache = zone_maps.MapCache(str(tmp_path), fetcher=lambda url: PNG)
    a = cache.get(zone_maps.ZoneMapRef("M", "map.png", "bgwiki"))
    b = cache.get(zone_maps.ZoneMapRef("M", "map.png", "ffxiclopedia"))
    assert a != b


def test_default_cache_dir_is_under_the_data_folder(tmp_path):
    assert zone_maps.default_cache_dir(str(tmp_path)) == os.path.join(str(tmp_path), "cache", "zone_maps")
