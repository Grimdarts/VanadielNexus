from base64 import b64decode
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from vanadiel_nexus.core import hd_maps, zone_maps
from vanadiel_nexus.core.paths import resource_path


PNG = b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aX1sAAAAASUVORK5CYII=")


@pytest.fixture
def sample_catalog(monkeypatch):
    monkeypatch.setattr(hd_maps, "_catalog", lambda: {
        "42": {"default": "hd", "floors": {"Map 1": "first.png", "Map 2": "second.png"}},
        "192": {"default": "existing", "floors": {"Map 1": "first.png"}},
    })


def test_combines_packs_in_floor_order(tmp_path, sample_catalog):
    pack_one = tmp_path / "pack 1.zip"
    pack_two = tmp_path / "pack 2.zip"
    with ZipFile(pack_one, "w") as pack:
        pack.writestr("second.png", PNG)
    with ZipFile(pack_two, "w") as pack:
        pack.writestr("first.png", PNG)
    existing = [zone_maps.ZoneMapRef("Map", "wiki.png", "bgwiki")]
    setting = f"{pack_one} | {pack_two}"

    # S22 (owner, 2026-12-12): HD tabs first, whatever the zone's old default was.
    tabs, initial = zone_maps.viewer_tabs(42, existing, setting)
    assert tabs[-1] == existing[0]
    assert [tab.label for tab in tabs[:-1]] == ["HD Map 1", "HD Map 2"]
    assert [tab.png for tab in tabs[:-1]] == [PNG, PNG]
    assert initial == 0

    tabs, initial = zone_maps.viewer_tabs(192, existing, setting)
    assert [tab.label for tab in tabs] == ["HD Map 1", "Map"]
    assert initial == 0


def test_default_map_key_opens_that_tab_and_a_gone_tab_falls_back(tmp_path, sample_catalog):
    # S20: the Default map box saves a lasting key per zone; the window opens on it.
    pack = tmp_path / "pack.zip"
    with ZipFile(pack, "w") as zf:
        zf.writestr("first.png", PNG)
        zf.writestr("second.png", PNG)
    existing = [zone_maps.ZoneMapRef("Map", "wiki.png", "bgwiki")]
    tabs, _ = zone_maps.viewer_tabs(42, existing, str(pack))
    assert [zone_maps.tab_key(t) for t in tabs] == ["hd:first.png", "hd:second.png", "bgwiki:wiki.png"]
    assert zone_maps.viewer_tabs(42, existing, str(pack), "bgwiki:wiki.png")[1] == 2
    assert zone_maps.viewer_tabs(42, existing, str(pack), "hd:second.png")[1] == 1
    assert zone_maps.viewer_tabs(42, existing, "", "hd:second.png") == (existing, 0)   # pack gone

    class Settings(dict):
        def set(self, key, value):
            self[key] = value
    settings = Settings()
    zone_maps.set_default_map(settings, 42, "hd:second.png")
    assert zone_maps.default_map_key(settings, 42) == "hd:second.png"
    assert zone_maps.default_map_key(settings, 7) is None
    zone_maps.set_default_map(settings, 42, None)
    assert zone_maps.default_map_key(settings, 42) is None


def test_floor_names_only_where_the_pictures_show_the_floor(tmp_path):
    # S21: floor words from each picture's stacked-layer mark (checked by eye 2026-12-12).
    catalog = hd_maps._catalog()
    assert catalog["42"]["floor_names"] == {"Map 1": "Upper Floor", "Map 2": "Main Floor", "Map 3": "Basement"}
    for zone_id, entry in catalog.items():
        assert set(entry.get("floor_names", {})) <= set(entry["floors"]), zone_id
    pack = tmp_path / "pack.zip"
    with ZipFile(pack, "w") as zf:
        for i in (1, 2, 3):
            zf.writestr(f"dynamis_tavnazia_{i}.png", PNG)
    labels = [tab.label for tab in hd_maps.maps_for_zone(42, str(pack))[0]]
    assert labels == ["HD Map 1 - Upper Floor", "HD Map 2 - Main Floor", "HD Map 3 - Basement"]


@pytest.mark.parametrize("case", ["empty", "missing member", "moved", "unreadable"])
def test_pack_unavailable_keeps_existing_tabs(tmp_path, case, sample_catalog):
    path = tmp_path / "maps.zip"
    if case == "missing member":
        with ZipFile(path, "w") as pack:
            pack.writestr("unrelated.png", PNG)
    if case == "unreadable":
        path.write_bytes(b"not a zip")
    setting = "" if case == "empty" else str(path)
    existing = [zone_maps.ZoneMapRef("Map", "wiki.png", "bgwiki")]

    assert zone_maps.viewer_tabs(42, existing, setting) == (existing, 0)
    assert zone_maps.viewer_tabs(42, [], setting) == ([], 0)


def test_hd_catalog_zones_defaults_and_pack_members():
    fixture = Path(__file__).resolve().parents[1] / "fixtures" / "remapster_members.txt"
    members = set(fixture.read_text(encoding="utf-8").splitlines())
    with open(resource_path("world_map_data.json"), encoding="utf-8") as source:
        zones = {str(zone["id"]): zone for zone in json.load(source)["zones"]}

    used = {}
    for zone_id, entry in hd_maps._catalog().items():
        assert zone_id in zones
        default = entry["default"]
        assert default in {"hd", "existing"}, zone_id
        if default == "existing":
            assert zones[zone_id]["maps"], zone_id
        for filename in entry["floors"].values():
            assert filename in members, (zone_id, filename)
            assert filename not in used, (filename, used.get(filename), zone_id)
            used[filename] = zone_id
