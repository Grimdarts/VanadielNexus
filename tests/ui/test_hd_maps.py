"""The HD pack setting and the normal World Map viewer entry points."""
from zipfile import ZipFile

from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog

from tests.conftest import dispose_qobject
from tests.ui.test_zone_map_viewer import _png
from vanadiel_nexus.core import hd_maps, zone_maps
from vanadiel_nexus.ui.context import AppContext
from vanadiel_nexus.ui.pages.settings import SettingsPage
from vanadiel_nexus.ui.pages.world_map import WorldMapPage


def test_browse_packs_and_open_a_zone_with_no_wiki_map(qtbot, tmp_path, monkeypatch):
    first = tmp_path / "first pack.zip"
    second = tmp_path / "second pack.zip"
    with ZipFile(first, "w") as pack:
        pack.writestr("lower_jeuno.png", _png())
    with ZipFile(second, "w") as pack:
        pack.writestr("abyssea_tahrongi.png", _png())
    monkeypatch.setattr(QFileDialog, "getOpenFileNames", lambda *_: ([str(first), str(second)], ""))

    ctx = AppContext("0.0.0-test")
    world = WorldMapPage(ctx)
    settings = SettingsPage(ctx)
    try:
        world.resize(1200, 800)
        world.show()
        world.on_shown()
        world.select_zone(45, center=True)
        assert not world.zone_map_btn.isEnabled()

        settings._choose_hd_map_packs()
        assert ctx.settings.get(hd_maps.PACK_SETTING) == f"{first} | {second}"
        world.on_shown()
        assert world.zone_map_btn.isEnabled()
        world.zone_map_btn.click()
        dialog = world._zone_map_dialog
        assert dialog.current_ref.file == "abyssea_tahrongi.png"
        assert dialog.tabs.tabText(0) == "HD Map"
        assert dialog.pixmap_item is not None
        assert dialog.credit_label.text() == "Map from Remapster"
        dialog.close()

        center = world.view.mapFromScene(world.node_items[45].mapToScene(QPointF(0, 0)))
        QTest.mouseDClick(world.view.viewport(), Qt.LeftButton, pos=center)
        assert world._zone_map_dialog is not dialog
        assert world._zone_map_dialog.current_ref.file == "abyssea_tahrongi.png"
        world._zone_map_dialog.close()

        settings.hd_map_packs.clear()
        settings.hd_map_packs.editingFinished.emit()
        world.on_shown()
        assert ctx.settings.get(hd_maps.PACK_SETTING) == ""
        assert not world.zone_map_btn.isEnabled()
    finally:
        dispose_qobject(settings)
        dispose_qobject(world)
        dispose_qobject(ctx)


def test_hd_floor_tabs_come_first_then_the_annotated_wiki_maps(qtbot, tmp_path):
    # S22 (Jason, 2026-12-12): HD tabs first; NMs and the old wiki maps after them.
    pack_path = tmp_path / "maps.zip"
    with ZipFile(pack_path, "w") as pack:
        for floor in range(1, 5):
            pack.writestr(f"inner_horutoto_ruins_{floor}.png", _png(w=80 + floor))
    ctx = AppContext("0.0.0-test")
    world = WorldMapPage(ctx)
    try:
        ctx.settings.set(hd_maps.PACK_SETTING, str(pack_path))
        world.zone_map_cache.fetcher = lambda _: _png()
        world.on_shown()
        world.open_zone_map(192)
        dialog = world._zone_map_dialog
        qtbot.waitUntil(lambda: dialog.pixmap_item is not None)
        assert dialog.current_ref.label == "HD Map 1"
        assert dialog.credit_label.text() == "Map from Remapster"
        for floor in range(1, 5):
            dialog.tabs.setCurrentIndex(floor - 1)
            assert dialog.current_ref.label == f"HD Map {floor}"
            assert dialog.pixmap_item.pixmap().width() == 80 + floor
        dialog.tabs.setCurrentIndex(4)
        assert dialog.current_ref.label == "NMs"
        qtbot.waitUntil(lambda: dialog.pixmap_item is not None)
        assert dialog.credit_label.text() == "Map from FFXIclopedia"

        # S20: Default map on the NMs tab: next open starts there, and the preview uses it.
        assert not dialog.default_box.isHidden() and not dialog.default_box.isChecked()
        dialog.default_box.setChecked(True)
        assert ctx.settings.get(zone_maps.DEFAULT_MAPS_SETTING) == {"192": zone_maps.tab_key(dialog.current_ref)}
        dialog.close()
        world.open_zone_map(192)
        again = world._zone_map_dialog
        assert again.current_ref.label == "NMs" and again.default_box.isChecked()
        again.tabs.setCurrentIndex(0)
        assert not again.default_box.isChecked()
        again.close()
    finally:
        dispose_qobject(world)
        dispose_qobject(ctx)


def test_zoomed_in_preview_shows_an_hd_only_zone(qtbot, tmp_path):
    # S20: with no Default map picked, the preview uses the zone's first tab, so an HD-only zone
    # (Abyssea - Tahrongi) gets a preview too.
    pack_path = tmp_path / "maps.zip"
    with ZipFile(pack_path, "w") as pack:
        pack.writestr("abyssea_tahrongi.png", _png(w=77))
    ctx = AppContext("0.0.0-test")
    world = WorldMapPage(ctx)
    try:
        world.on_shown()
        zone = world.graph.zones[45]
        assert world._preview_pixmap(zone) is None
        ctx.settings.set(hd_maps.PACK_SETTING, str(pack_path))
        world._default_map_changed()
        pix = world._preview_pixmap(zone)
        assert pix is not None and pix.width() == 77
    finally:
        dispose_qobject(world)
        dispose_qobject(ctx)
