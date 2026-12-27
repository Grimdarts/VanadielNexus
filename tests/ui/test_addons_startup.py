"""Addons startup controls use temporary installs and never a real game connection."""
import os
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture
def page(qtbot, tmp_path, monkeypatch):
    from PySide6.QtCore import QObject, Signal
    from vanadiel_nexus.core.settings import Settings
    from vanadiel_nexus.ui.pages.addons import AddonsPage
    from vanadiel_nexus.ui.widgets import DataTable

    class Events(QObject):
        windower_changed = Signal(str)
        connection_changed = Signal(bool)
        connected = False

    events = Events()
    settings = Settings(str(tmp_path / "data"))
    settings.set("my_addons_dir", str(tmp_path / "my-addons"))
    monkeypatch.setattr(DataTable, "store", settings)
    root = tmp_path / "Windower"
    for name in ("GearSwap", "Included", "XIPivot"):
        folder = root / "addons" / name
        folder.mkdir(parents=True)
        (folder / (name + ".lua")).touch()
    (root / "scripts").mkdir()
    (root / "scripts" / "init.txt").write_text("lua load XIPivot; exec extra.txt\n")
    (root / "scripts" / "extra.txt").write_text("lua load Included\n")
    (root / "settings.xml").write_text(
        '<settings><autoload><addon>GearSwap</addon></autoload></settings>')
    ctx = SimpleNamespace(windower_dir=str(root), settings=settings, bridge=events,
                          windower_changed=events.windower_changed)
    widget = AddonsPage(ctx)
    qtbot.addWidget(widget)
    return widget


@pytest.mark.parametrize("name, source", [("GearSwap", "settings.xml"), ("Included", "scripts/extra.txt")])
def test_managed_startup_toggle_disabled_with_origin(page, name, source):
    from PySide6.QtCore import QPoint, Qt, QTimer
    from PySide6.QtWidgets import QMenu

    row = next(r for r in page.table.model_.rows if r["name"] == name)
    page.table.select_row(row)
    assert not page.autoload_btn.isEnabled()
    assert source in page.autoload_btn.toolTip()
    # S60: 3-column table; startup source moved into the right-side details panel.
    columns = page.table.model_.columnCount()
    headers = [page.table.model_.headerData(i, Qt.Orientation.Horizontal) for i in range(columns)]
    assert headers == ["Name", "Loaded", "What it does"]
    assert source in page.details_panel.startup_value.text()
    assert "Manual //lua changes aren't visible" in page.legend_bar.legend_plain_text()
    captured = []

    def close_menu():
        for menu in page.findChildren(QMenu):
            captured.append(menu.actions()[0].isEnabled())
            menu.close()

    QTimer.singleShot(0, close_menu)
    page._context_menu(QPoint())
    assert captured == [False]


def test_init_managed_startup_can_be_toggled_without_live_connection(page):
    row = next(r for r in page.table.model_.rows if r["name"] == "XIPivot")
    page.table.select_row(row)
    assert page.autoload_btn.isEnabled()
    assert not page.load_btn.isEnabled()
    page._toggle_autoload()
    row = next(r for r in page.table.model_.rows if r["name"] == "XIPivot")
    assert row["autoload"] is False
    page.table.select_row(row)
    page._toggle_autoload()
    row = next(r for r in page.table.model_.rows if r["name"] == "XIPivot")
    assert row["autoload"] is True
    assert row["autoload_sources"] == ["scripts/init.txt"]


def test_toggle_handles_new_external_source_without_claiming_success(page, monkeypatch):
    from pathlib import Path

    row = next(r for r in page.table.model_.rows if r["name"] == "XIPivot")
    page.table.select_row(row)
    xml = Path(page.ctx.windower_dir) / "settings.xml"
    xml.write_text('<settings><autoload><addon>XIPivot</addon></autoload></settings>')
    statuses = []
    monkeypatch.setattr(page, "status", statuses.append)
    page._toggle_autoload()
    assert len(statuses) == 1 and "settings.xml" in statuses[0]
    assert "will not" not in statuses[0]
    row = next(r for r in page.table.model_.rows if r["name"] == "XIPivot")
    page.table.select_row(row)
    assert row["autoload"] is True
    assert not page.autoload_btn.isEnabled()


def test_addons_have_no_load_unload_buttons_and_reload_follows_the_boxes(page):
    """F15: the character boxes are the one load/unload control; Reload goes to ticked online characters."""
    from vanadiel_nexus.core.addon_characters import Store

    row = next(r for r in page.table.model_.rows if r["name"] == "XIPivot")
    page.table.select_row(row)
    assert page.load_btn.isHidden() and page.unload_btn.isHidden()

    page.ctx.addon_chars = Store(page.ctx.settings)
    page.ctx.addon_chars.set_enabled("windower.xipivot", "Smalls", False)
    sent, statuses = [], []
    page.ctx.bridge.sessions = lambda: [dict(character="Smalls", server=1), dict(character="Tiny", server=1)]
    page.ctx.bridge.send_to = lambda c, s, m: sent.append((c, m)) or True
    page.ctx.bridge.addon = lambda *a: sent.append(("active", a))
    page.status = statuses.append
    page._reload_selected()
    assert sent == [("Tiny", "ADDON|reload|XIPivot")]
    assert statuses == ["Reloading XIPivot on Tiny."]


def test_boxes_for_an_addon_off_at_startup_start_unticked(page, qtbot):
    from vanadiel_nexus.core.addon_characters import Store
    from vanadiel_nexus.ui import addon_bar

    page.ctx.addon_chars = Store(page.ctx.settings)
    original = addon_bar.known_characters
    addon_bar.known_characters = lambda ctx, key: ["Smalls", "Tiny"]
    try:
        page.ctx.addon_chars.set_enabled("windower.homepoints", "Tiny", True)
        row = addon_bar.PerCharacterRow(page.ctx, "windower.homepoints", default_on=False)
        qtbot.addWidget(row)
        assert {n: b.isChecked() for n, b in row.checkboxes.items()} == {"Smalls": False, "Tiny": True}
        row = addon_bar.PerCharacterRow(page.ctx, "windower.xipivot", default_on=True)
        qtbot.addWidget(row)
        assert all(b.isChecked() for b in row.checkboxes.values())
    finally:
        addon_bar.known_characters = original
