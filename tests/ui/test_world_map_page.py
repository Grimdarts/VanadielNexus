"""UI and AppContext integration tests for WorldMapPage."""
from __future__ import annotations

import os
import sys

import pytest
from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QComboBox, QDialog, QGraphicsItem, QLabel, QTextBrowser

from vanadiel_nexus.ui.context import AppContext
from vanadiel_nexus.ui.pages.world_map import WorldMapPage


@pytest.fixture(scope="session")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    return app


class _StubContext(QObject):
    zone_changed = Signal(str)

    def __init__(self, data_dir: str):
        super().__init__()
        self.data_dir = str(data_dir)
        self.zone_name = ""
        self.opened_urls: list[str] = []
        self.opened_paths: list[str] = []

    def open_url(self, url: str) -> None:
        self.opened_urls.append(url)

    def open_path(self, path: str) -> None:
        self.opened_paths.append(path)


@pytest.fixture()
def stub_ctx(tmp_path):
    return _StubContext(str(tmp_path))


def test_context_zone_signal(qapp, tmp_path, monkeypatch):
    from tests.conftest import dispose_qobject
    monkeypatch.setenv("VN_DATA_DIR", str(tmp_path))
    ctx = AppContext("0.0.0-test")
    try:
        emitted: list[str] = []
        ctx.zone_changed.connect(emitted.append)

        ctx._on_state({"character_name": "Karu", "main_job": "WAR", "zone_name": "Kamihr Drifts"})
        assert ctx.zone_name == "Kamihr Drifts"
        assert emitted == ["Kamihr Drifts"]

        # Identical zone packet does not emit duplicate signal
        ctx._on_state({"character_name": "Karu", "main_job": "WAR", "zone_name": "Kamihr Drifts"})
        assert emitted == ["Kamihr Drifts"]

        # "unknown" zone packet is ignored
        ctx._on_state({"character_name": "Karu", "main_job": "WAR", "zone_name": "unknown"})
        assert ctx.zone_name == "Kamihr Drifts"
        assert emitted == ["Kamihr Drifts"]
    finally:
        dispose_qobject(ctx)


def test_page_lazy_load_on_shown(qapp, stub_ctx):
    page = WorldMapPage(stub_ctx)
    assert page.graph is None
    assert len(page.node_items) == 0

    page.on_shown()
    assert page.graph is not None
    assert len(page.node_items) >= 220
    assert len(page.edge_items) >= 280
    assert len(page.halo_items) == 18


def test_node_selection_details(qapp, stub_ctx):
    page = WorldMapPage(stub_ctx)
    page.on_shown()

    # Select Outer Ra'Kaznar [U1/U2/U3] / Sortie (275)
    page.select_zone(275)
    assert page.selected_zone_id == 275
    assert "Sortie" in page.detail_title.text()
    assert page.neighbors_box.count() >= 1

    page._open_selected_wiki()
    assert stub_ctx.opened_urls == ["https://www.bg-wiki.com/ffxi/Category:Sortie"]


def test_neighbor_button_navigation(qapp, stub_ctx):
    page = WorldMapPage(stub_ctx)
    page.on_shown()
    page.select_zone(275)  # Sortie -> connected to Outer Ra'Kaznar (274) and Kamihr Drifts (267)

    assert page.neighbors_box.count() >= 1
    first_btn = page.neighbors_box.itemAt(0).widget()
    assert first_btn is not None
    first_btn.click()
    assert page.selected_zone_id in (274, 267)


def test_era_filter_dimming(qapp, stub_ctx):
    page = WorldMapPage(stub_ctx)
    page.on_shown()
    # Select an Adoulin zone so Port Jeuno isn't kept at 1.0 as selected/route
    page.origin_zone_id = 256  # Western Adoulin
    page.select_zone(256)

    page.set_era_filter("adoulin")
    assert page.node_items[256].opacity() == pytest.approx(1.0)
    assert page.node_items[100].opacity() < 0.5  # West Ronfaure dimmed

    # Endgame filter keeps endgame nodes + their parent entry hubs bright
    page.set_era_filter("endgame")
    assert page.node_items[275].opacity() == pytest.approx(1.0)  # Sortie (endgame)
    assert page.node_items[267].opacity() == pytest.approx(1.0)  # Kamihr Drifts (parent hub of Sortie)


def test_search_input_focus(qapp, stub_ctx):
    page = WorldMapPage(stub_ctx)
    page.on_shown()
    page.search_input.setText("Sortie")
    page._on_search_enter()
    assert page.selected_zone_id == 275


def test_route_finder_ui_highlight(qapp, stub_ctx):
    page = WorldMapPage(stub_ctx)
    page.on_shown()
    page.origin_zone_id = 246  # Port Jeuno
    page.select_zone(267)  # Kamihr Drifts: one Home Point warp

    assert page.active_route is not None
    assert len(page.active_route.steps) == 1
    assert len(page.warp_arc_items) == 1
    assert page.route_steps_box.count() == 1
    row = page.route_steps_box.itemAt(0).widget()
    assert row.wordWrap() and "Kamihr Drifts" in row.text()  # full text, wrapped rather than cut off

    # Uncheck both fast-travel toggles -> walking/portal route
    page.use_hp_chk.setChecked(False)
    page.use_sg_chk.setChecked(False)
    assert page.active_route is not None
    assert len(page.active_route.steps) > 1
    assert len(page.warp_arc_items) == 0


def test_live_player_zone_badge(qapp, stub_ctx):
    page = WorldMapPage(stub_ctx)
    page.on_shown()

    stub_ctx.zone_changed.emit("Kamihr Drifts")
    assert page.live_zone_id == 267
    assert page.origin_zone_id == 267
    assert page.node_items[267].is_live_zone is True
    assert "Kamihr Drifts" in page.live_status_label.text()

    # Unmapped / Mog House zone falls back cleanly to Port Jeuno (246)
    stub_ctx.zone_changed.emit("Residential Area")
    assert page.live_zone_id is None
    assert page.origin_zone_id == 246
    assert "Port Jeuno" in page.live_status_label.text()


def test_arrange_mode_drag_reset(qapp, stub_ctx):
    page = WorldMapPage(stub_ctx)
    page.on_shown()

    jeuno_item = page.node_items[246]
    orig_x, orig_y = jeuno_item.pos().x(), jeuno_item.pos().y()
    assert not bool(jeuno_item.flags() & QGraphicsItem.ItemIsMovable)

    page.toggle_arrange_mode()
    assert page.arrange_mode is True
    assert bool(jeuno_item.flags() & QGraphicsItem.ItemIsMovable)

    jeuno_item.setPos(orig_x + 120.0, orig_y - 80.0)
    page.persist_current_layout()
    assert os.path.isfile(page._override_path)

    page.reset_layout()
    assert not os.path.isfile(page._override_path)
    assert jeuno_item.pos().x() == pytest.approx(orig_x)
    assert jeuno_item.pos().y() == pytest.approx(orig_y)

    # Also test HTML browser export from UI button
    out_html = page.open_in_browser()
    assert os.path.isfile(out_html)
    assert stub_ctx.opened_paths == [out_html]


def test_whole_map_and_escape(qapp, stub_ctx):
    page = WorldMapPage(stub_ctx)
    page.resize(1200, 800)
    page.show()
    page.on_shown()
    qapp.processEvents()
    page.show_whole_map()
    rect = page.scene.itemsBoundingRect()
    visible = page.view.mapToScene(page.view.viewport().rect()).boundingRect()
    assert visible.contains(rect.adjusted(20, 20, -20, -20))

    page.origin_zone_id = 246
    page.select_zone(267)
    page._clear_search_or_selection()  # Esc with an empty search box
    assert page.selected_zone_id == 246
    page.hide()


def test_sortie_objectives_dialog_and_sector_anchor(qapp, stub_ctx):
    page = WorldMapPage(stub_ctx)
    page.ensure_loaded()
    assert page.endgame_guide_btn.isHidden()
    page.select_zone(275)
    assert not page.endgame_guide_btn.isHidden()
    # Qt reads a single & as a shortcut marker; the button must show the real ampersand
    assert page.endgame_guide_btn.text() == "Map && Objectives"
    observed = {}

    def inspect_dialog():
        dialog = page.findChild(QDialog)
        try:
            body = dialog.findChild(QTextBrowser)
            observed["text"] = body.toPlainText()
            body.anchorClicked.emit(QUrl("#sector-H"))
            observed["scroll"] = body.verticalScrollBar().value()
            dialog.findChild(QComboBox).setCurrentText("Casket")
            observed["caskets"] = body.toPlainText()
            body.anchorClicked.emit(QUrl("#map-A-D-4"))
            observed["rest_location"] = body.toPlainText()
            body.anchorClicked.emit(QUrl("#map-G"))
            observed["bitzer_location"] = body.toPlainText()
            body.anchorClicked.emit(QUrl("https://www.ffxiah.com/node/469"))
        finally:
            dialog.reject()

    QTimer.singleShot(0, inspect_dialog)
    page.endgame_guide_btn.click()

    assert "Floor 01" in observed["text"]
    assert "Use /heal" in observed["text"]
    assert "Empyrean armor" in observed["text"]
    assert observed["scroll"] > 0
    assert "Use /heal" in observed["caskets"]
    assert "Red coffer" not in observed["caskets"]
    assert "Floor 01 · Sector A · D-4" in observed["rest_location"]
    assert "◆" in observed["rest_location"]
    assert "Basement · Sector G" in observed["bitzer_location"]
    assert "◆" not in observed["bitzer_location"]
    assert stub_ctx.opened_urls == ["https://www.ffxiah.com/node/469"]

    page.select_zone(246)
    assert page.endgame_guide_btn.isHidden()


def test_sheol_a_uses_floor_targets_and_filter(qapp, stub_ctx):
    page = WorldMapPage(stub_ctx)
    page.ensure_loaded()
    page.select_zone(298)
    assert not page.endgame_guide_btn.isHidden()
    observed = {}

    def inspect_dialog():
        dialog = page.findChild(QDialog)
        try:
            body = dialog.findChild(QTextBrowser)
            filters = dialog.findChild(QComboBox)
            filters.setCurrentText("Casket")
            observed["empty"] = body.toPlainText()
            filters.setCurrentText("Access")
            body.anchorClicked.emit(QUrl("#map-7"))
            observed["floor_seven"] = body.toPlainText()
        finally:
            dialog.reject()

    QTimer.singleShot(0, inspect_dialog)
    page.endgame_guide_btn.click()
    assert "No objectives in this category." in observed["empty"]
    assert "Sheol A · Floor 7" in observed["floor_seven"]
    assert "Otherworldly Vortex" in observed["floor_seven"]
    assert "Izzat treasure" not in observed["floor_seven"]


def test_legend_shows_and_folds_away(qapp, stub_ctx):
    from vanadiel_nexus.core import world_map

    page = WorldMapPage(stub_ctx)
    page.resize(1400, 900)
    page.show()
    page.ensure_loaded()
    legend = page.legend
    assert legend.isVisible()
    assert legend.body.isVisible()
    texts = " ".join(lbl.text() for lbl in legend.findChildren(QLabel))
    for _, label in world_map.LEGEND_ZONES + world_map.LEGEND_LINES:
        assert label in texts
    assert world_map.LEGEND_NOTE in texts
    # Sits in the canvas's top-left corner
    assert legend.parent() is page.view
    assert legend.x() < 40 and legend.y() < 40
    # Panning the map leaves the legend where it is
    page.view.centerOn(page.node_items[275])
    qapp.processEvents()
    assert legend.x() < 40 and legend.y() < 40

    legend.toggle_btn.click()
    assert not legend.body.isVisible()
    assert legend.toggle_btn.text() == "Show"
    legend.toggle_btn.click()
    assert legend.body.isVisible()
    assert legend.toggle_btn.text() == "Hide"
    page.close()


def test_guide_badge_on_sortie_box_opens_objectives(qapp, stub_ctx):
    page = WorldMapPage(stub_ctx)
    page.resize(1400, 900)
    page.show()
    page.ensure_loaded()
    sortie = page.node_items[275]
    assert sortie.has_guide is True
    assert page.node_items[298].has_guide is True
    assert page.node_items[246].has_guide is False
    # Badge stays inside the item's paint area
    assert sortie.boundingRect().contains(sortie.badge_rect())

    page.view.centerOn(sortie)
    qapp.processEvents()
    scene_pt = sortie.mapToScene(sortie.badge_rect().center())
    view_pt = page.view.mapFromScene(scene_pt)
    opened = {}

    def inspect_dialog():
        dialog = page.findChild(QDialog)
        opened["title"] = dialog.windowTitle() if dialog else None
        if dialog:
            dialog.reject()

    QTimer.singleShot(0, inspect_dialog)
    QTest.mouseClick(page.view.viewport(), Qt.LeftButton, Qt.NoModifier, view_pt)
    assert page.selected_zone_id == 275
    assert opened["title"] == "Endgame Map & Objectives"
    page.close()


def test_clicking_box_outside_badge_does_not_open_guide(qapp, stub_ctx):
    page = WorldMapPage(stub_ctx)
    page.resize(1400, 900)
    page.show()
    page.ensure_loaded()
    sortie = page.node_items[275]
    page.view.centerOn(sortie)
    qapp.processEvents()
    view_pt = page.view.mapFromScene(sortie.mapToScene(0, 0))
    QTest.mouseClick(page.view.viewport(), Qt.LeftButton, Qt.NoModifier, view_pt)
    qapp.processEvents()
    assert page.selected_zone_id == 275
    assert page.findChild(QDialog) is None
    page.close()


def _png_bytes(w=120, h=90) -> bytes:
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    from PySide6.QtGui import QColor, QImage

    img = QImage(w, h, QImage.Format_RGB32)
    img.fill(QColor("#335577"))
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return bytes(data)


def _page_with_garlaige_map(stub_ctx, tmp_path, calls):
    from vanadiel_nexus.core import zone_maps

    page = WorldMapPage(stub_ctx)
    page.resize(1400, 900)
    page.show()
    page.ensure_loaded()
    garlaige = next(z for z in page.graph.zones.values() if z.name == "Garlaige Citadel")
    garlaige.maps = [zone_maps.ZoneMapRef("Map 1", "GarlaigeCitadel1.png", "ffxiclopedia")]
    page.zone_map_cache = zone_maps.MapCache(str(tmp_path / "maps"),
                                             fetcher=lambda url: calls.append(url) or _png_bytes())
    return page, garlaige


def test_zone_map_button_only_for_zones_with_maps(qapp, stub_ctx, tmp_path):
    page, garlaige = _page_with_garlaige_map(stub_ctx, tmp_path, [])
    page.graph.zones[246].maps = []  # the shipped data has maps for most zones now
    page.select_zone(246)
    assert not page.zone_map_btn.isEnabled()
    assert "No map for this zone yet" in page.zone_map_btn.toolTip()
    page.select_zone(garlaige.id)
    assert page.zone_map_btn.isEnabled()
    page.close()


def test_zone_map_button_opens_map_window(qapp, qtbot, stub_ctx, tmp_path):
    from vanadiel_nexus.ui.zone_map_viewer import ZoneMapDialog

    calls = []
    page, garlaige = _page_with_garlaige_map(stub_ctx, tmp_path, calls)
    page.select_zone(garlaige.id)
    page.zone_map_btn.click()
    dlg = page.findChild(ZoneMapDialog)
    assert dlg is not None and dlg.isVisible()
    assert dlg.windowTitle() == "Garlaige Citadel map"
    qtbot.waitUntil(lambda: dlg.pixmap_item is not None, timeout=3000)
    dlg.close()
    # Opening it again reuses the window's cache: no second download
    page.zone_map_btn.click()
    assert len(calls) == 1
    page.close()


def test_double_click_box_opens_map(qapp, stub_ctx, tmp_path):
    from vanadiel_nexus.ui.zone_map_viewer import ZoneMapDialog

    page, garlaige = _page_with_garlaige_map(stub_ctx, tmp_path, [])
    node = page.node_items[garlaige.id]
    page.view.centerOn(node)
    qapp.processEvents()
    pt = page.view.mapFromScene(node.mapToScene(0, 0))
    QTest.mouseDClick(page.view.viewport(), Qt.LeftButton, Qt.NoModifier, pt)
    qapp.processEvents()
    assert page.selected_zone_id == garlaige.id
    assert page.findChild(ZoneMapDialog) is not None
    page.close()


def test_preview_shows_when_zoomed_in_on_a_cached_map(qapp, qtbot, stub_ctx, tmp_path):
    calls = []
    page, garlaige = _page_with_garlaige_map(stub_ctx, tmp_path, calls)
    page.select_zone(garlaige.id, center=True)
    page.view.set_zoom(2.0)
    # Not downloaded yet: zooming never starts a download
    assert not page.map_preview.isVisible()
    assert calls == []

    page.zone_map_cache.get(garlaige.maps[0])
    page.view.set_zoom(1.0)
    assert not page.map_preview.isVisible()
    page.view.set_zoom(2.0)
    assert page.map_preview.isVisible()
    node = page.node_items[garlaige.id]
    assert page.map_preview.sceneBoundingRect().top() > node.sceneBoundingRect().top()

    # Another zone without a map hides it; arrange mode hides it too
    page.select_zone(246)
    assert not page.map_preview.isVisible()
    page.select_zone(garlaige.id)
    assert page.map_preview.isVisible()
    page.toggle_arrange_mode()
    assert not page.map_preview.isVisible()
    page.toggle_arrange_mode()
    page.close()
