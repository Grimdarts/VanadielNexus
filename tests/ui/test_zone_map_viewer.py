"""Zone map window: floors as tabs, background loading, cache reuse and plain error messages."""
from __future__ import annotations

from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QColor, QImage

from vanadiel_nexus.core import zone_maps
from vanadiel_nexus.ui.zone_map_viewer import ZoneMapDialog


def _png(w=80, h=60) -> bytes:
    img = QImage(w, h, QImage.Format_RGB32)
    img.fill(QColor("#336699"))
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return bytes(data)


REFS = [zone_maps.ZoneMapRef("Map 1", "GarlaigeCitadel1.png", "ffxiclopedia"),
        zone_maps.ZoneMapRef("Map 2", "GarlaigeCitadel2.png", "ffxiclopedia")]


def test_first_open_loads_in_background_then_shows(qtbot, tmp_path):
    calls = []
    cache = zone_maps.MapCache(str(tmp_path), fetcher=lambda url: calls.append(url) or _png())
    dlg = ZoneMapDialog("Garlaige Citadel", REFS, cache, open_url=lambda u: None)
    qtbot.addWidget(dlg)
    assert dlg.windowTitle() == "Garlaige Citadel map"
    assert dlg.tabs.isVisibleTo(dlg) and dlg.tabs.count() == 2
    qtbot.waitUntil(lambda: dlg.pixmap_item is not None, timeout=3000)
    assert dlg.message_label.isHidden()
    assert dlg.credit_label.text() == "Map from FFXIclopedia"
    assert dlg.source_btn.text() == "Open on FFXIclopedia ↗"

    dlg.tabs.setCurrentIndex(1)
    assert dlg.current_ref == REFS[1]
    qtbot.waitUntil(lambda: dlg.pixmap_item is not None, timeout=3000)
    assert calls == [REFS[0].image_url, REFS[1].image_url]

    # Back to floor 1: from the cache, at once, no new download
    dlg.tabs.setCurrentIndex(0)
    assert dlg.pixmap_item is not None
    assert len(calls) == 2


def test_single_map_hides_tabs(qtbot, tmp_path):
    cache = zone_maps.MapCache(str(tmp_path), fetcher=lambda url: _png())
    dlg = ZoneMapDialog("Port Jeuno", REFS[:1], cache, open_url=lambda u: None)
    qtbot.addWidget(dlg)
    assert not dlg.tabs.isVisibleTo(dlg)


def test_blocked_download_shows_plain_message_and_wiki_button(qtbot, tmp_path):
    opened = []
    cache = zone_maps.MapCache(str(tmp_path), fetcher=lambda url: b"<html>Just a moment...</html>")
    ref = zone_maps.ZoneMapRef("Upper", "Sortie Top Map.jpg", "bgwiki")
    dlg = ZoneMapDialog("Sortie", [ref], cache, open_url=opened.append)
    qtbot.addWidget(dlg)
    qtbot.waitUntil(lambda: "didn't let the app" in dlg.message_label.text(), timeout=3000)
    assert dlg.pixmap_item is None
    dlg.source_btn.click()
    assert opened == [ref.page_url]


def test_switching_floor_while_loading_ignores_the_old_result(qtbot, tmp_path):
    cache = zone_maps.MapCache(str(tmp_path), fetcher=lambda url: _png())
    dlg = ZoneMapDialog("Garlaige Citadel", REFS, cache, open_url=lambda u: None)
    qtbot.addWidget(dlg)
    # A late answer for floor 2 arrives while floor 1 is showing: nothing changes
    dlg._on_loaded(REFS[1], "", "Couldn't load the map.")
    assert "Couldn't load" not in dlg.message_label.text()


def test_wheel_zoom_and_fit(qtbot, tmp_path):
    cache = zone_maps.MapCache(str(tmp_path), fetcher=lambda url: _png(400, 300))
    dlg = ZoneMapDialog("Port Jeuno", REFS[:1], cache, open_url=lambda u: None)
    qtbot.addWidget(dlg)
    dlg.show()
    qtbot.waitUntil(lambda: dlg.pixmap_item is not None, timeout=3000)
    before = dlg.view.zoom()
    dlg.view.scale(2.0, 2.0)
    assert dlg.view.zoom() > before
    dlg.fit_btn.click()
    assert abs(dlg.view.zoom() - before) < 0.01
