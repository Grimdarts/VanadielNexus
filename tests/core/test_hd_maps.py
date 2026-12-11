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

    tabs, initial = zone_maps.viewer_tabs(42, existing, setting)
    assert tabs[0] == existing[0]
    assert [tab.label for tab in tabs[1:]] == ["HD Map 1", "HD Map 2"]
    assert [tab.png for tab in tabs[1:]] == [PNG, PNG]
    assert initial == 1

    tabs, initial = zone_maps.viewer_tabs(192, existing, setting)
    assert len(tabs) == 2
    assert initial == 0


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
