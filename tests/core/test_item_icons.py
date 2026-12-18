from pathlib import Path

import pytest

from vanadiel_nexus.core.item_icons import _find_icon, icon_path
from vanadiel_nexus.core.windower import find_windower_dir


@pytest.fixture
def equipviewer(tmp_path):
    windower = tmp_path / "Windower4"
    icons = windower / "addons" / "equipviewer" / "icons"
    icons.mkdir(parents=True)
    return windower, icons


@pytest.mark.parametrize(("requested", "chosen"), [(1, 16), (16, 16), (17, 32), (32, 32),
                                                  (33, 48), (48, 48), (49, 64), (64, 64)])
def test_selects_smallest_supported_size_at_or_above_request(equipviewer, requested, chosen):
    windower, icons = equipviewer
    for size in (16, 32, 48, 64):
        folder = icons / str(size)
        folder.mkdir()
        (folder / "42.png").touch()
    (icons / "42.png").touch()

    detected = find_windower_dir("", str(windower.parent / "Nexus"))

    assert detected == str(windower)
    assert icon_path(detected, 42, requested) == icons / str(chosen) / "42.png"


def test_falls_back_to_top_level_when_selected_file_is_absent_or_request_exceeds_64(equipviewer):
    windower, icons = equipviewer
    (icons / "64").mkdir()
    (icons / "64" / "42.png").touch()
    fallback = icons / "42.png"
    fallback.touch()

    assert icon_path(windower, 42, 32) == fallback
    assert icon_path(windower, 42, 65) == fallback
    assert icon_path(windower, 43, 32) is None
    assert icon_path(windower.parent / "missing", 42, 32) is None
    assert icon_path("", 42, 32) is None


@pytest.mark.parametrize("item_id", [None, True, 0, -1, 65536, 42.0, "42", "../42"])
def test_rejects_bad_ids(equipviewer, item_id):
    windower, icons = equipviewer
    (icons / "42.png").touch()
    assert icon_path(windower, item_id, 32) is None


@pytest.mark.parametrize("size", [None, True, -1, 0, 32.0, "32"])
def test_rejects_bad_sizes(equipviewer, size):
    windower, icons = equipviewer
    (icons / "42.png").touch()
    assert icon_path(windower, 42, size) is None


def test_cache_reuses_probes_and_evicts_least_recently_used(equipviewer, monkeypatch):
    windower, icons = equipviewer
    fallback = icons / "1.png"
    fallback.touch()
    probes = []
    is_file = Path.is_file

    def record_probe(path):
        if path.is_relative_to(icons):
            probes.append(path)
        return is_file(path)

    monkeypatch.setattr(Path, "is_file", record_probe)

    assert icon_path(windower, 1, 32) == fallback
    assert icon_path(windower, 1, 31) == fallback
    assert probes == [icons / "32" / "1.png", fallback]

    for item_id in range(2, 257):
        assert icon_path(windower, item_id, 32) is None
    assert icon_path(windower, 1, 32) == fallback  # Refresh item 1 before inserting item 257.
    assert icon_path(windower, 257, 32) is None

    probe_count = len(probes)
    assert icon_path(windower, 1, 32) == fallback
    assert len(probes) == probe_count
    assert icon_path(windower, 2, 32) is None
    assert probes[probe_count:] == [icons / "32" / "2.png", icons / "2.png", icons / "2.bmp"]


def test_uses_the_bmp_equipviewer_extracts_when_the_pack_has_no_png(equipviewer):
    """Owner 2026-12-18: newer gear (Malignance, Nyame, +3/+4) had no icon; EquipViewer saves those as <id>.bmp."""
    windower, icons = equipviewer
    _find_icon.cache_clear()
    (icons / "23733.bmp").touch()
    assert icon_path(str(windower), 23733, 32) == icons / "23733.bmp"
    (icons / "23733.png").touch()
    _find_icon.cache_clear()
    assert icon_path(str(windower), 23733, 32) == icons / "23733.png"   # the pack's PNG still wins
