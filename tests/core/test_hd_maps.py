from base64 import b64decode
from zipfile import ZipFile

import pytest

from vanadiel_nexus.core import hd_maps, zone_maps


PNG = b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aX1sAAAAASUVORK5CYII=")


@pytest.fixture(autouse=True)
def pilot(monkeypatch):
    monkeypatch.setattr(hd_maps, "_pilot", lambda: {
        "42": {"default": "hd", "floors": {"Map 1": "first.png", "Map 2": "second.png"}},
        "192": {"default": "existing", "floors": {"Map 1": "first.png"}},
    })


def test_combines_packs_in_floor_order(tmp_path):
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
def test_pack_unavailable_keeps_existing_tabs(tmp_path, case):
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
