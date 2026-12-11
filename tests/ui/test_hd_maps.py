"""The HD pack setting and the normal World Map viewer entry points."""
from zipfile import ZipFile

from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog

from tests.conftest import dispose_qobject
from tests.ui.test_zone_map_viewer import _png
from vanadiel_nexus.core import hd_maps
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


def test_hd_floor_tabs_keep_the_annotated_wiki_default(qtbot, tmp_path):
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
        assert dialog.current_ref.label == "NMs"
        assert dialog.credit_label.text() == "Map from FFXIclopedia"

        for floor in range(1, 5):
            dialog.tabs.setCurrentIndex(5 + floor)
            assert dialog.current_ref.label == f"HD Map {floor}"
            assert dialog.pixmap_item.pixmap().width() == 80 + floor
        assert dialog.credit_label.text() == "Map from Remapster"

        dialog.tabs.setCurrentIndex(0)
        assert dialog.pixmap_item.pixmap().width() == 80
        assert dialog.credit_label.text() == "Map from FFXIclopedia"
    finally:
        dispose_qobject(world)
        dispose_qobject(ctx)
