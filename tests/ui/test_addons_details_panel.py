"""Tests for S60 Option C: Windower 3-column table, character chips, legend, details panel, Re-apply, and plugins."""
import os
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QPushButton, QSpinBox

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from vanadiel_nexus.core import addon_characters
from vanadiel_nexus.core.settings import Settings
from vanadiel_nexus.ui.pages.addons import AddonsPage
from vanadiel_nexus.ui.widgets import DataTable


class _FakeBridge(QObject):
    connection_changed = Signal(bool)
    sessions_changed = Signal()
    addon_state_changed = Signal()
    parser_changed = Signal()

    def __init__(self):
        super().__init__()
        self.connected = False
        self.state = {}
        self._session_rows = []
        self.sent_to = []
        self.addon_calls = []
        self.plugin_calls = []
        self.apply_calls = 0

    def sessions(self):
        return [
            {
                "session_id": s["session_id"],
                "character": s["character"],
                "server": s["server"],
                "main_job": s.get("main_job", ""),
                "sub_job": s.get("sub_job", ""),
                "active": s.get("active", False),
            }
            for s in self._session_rows
        ]

    def addon_session_info(self):
        return [dict(s, addon_state=dict(s.get("addon_state") or {})) for s in self._session_rows]

    def send_to(self, character, server, message):
        self.sent_to.append((character, server, message))
        return True

    def addon(self, action, name):
        self.addon_calls.append((action, name))

    def plugin(self, action, name):
        self.plugin_calls.append((action, name))

    def _apply_addon_characters(self):
        self.apply_calls += 1


@pytest.fixture
def env(qtbot, tmp_path, monkeypatch):
    class _Events(QObject):
        windower_changed = Signal(str)

    events = _Events()
    settings = Settings(str(tmp_path / "data"))
    monkeypatch.setattr(DataTable, "store", settings)
    root = tmp_path / "Windower4"

    # Installed addons
    for name, has_xml in (
        ("VanadielNexus", False),
        ("FastFollow", True),
        ("Treasury", True),
        ("Omen", False),
        ("DistancePlus", False),
    ):
        folder = root / "addons" / name
        folder.mkdir(parents=True)
        (folder / f"{name}.lua").write_text(f"-- {name}\n", encoding="utf-8")
        if has_xml:
            (folder / "data").mkdir()
            (folder / "data" / "settings.xml").write_text(
                '<?xml version="1.1" ?>\n'
                '<settings><global><delay>10</delay><enabled>true</enabled></global></settings>\n',
                encoding="utf-8",
            )

    # Installed plugins
    plugins_dir = root / "plugins"
    plugins_dir.mkdir(parents=True)
    for pname in ("Config", "Timers"):
        (plugins_dir / f"{pname}.dll").write_bytes(b"")

    (root / "scripts").mkdir()
    (root / "scripts" / "init.txt").write_text(
        "lua load VanadielNexus\nlua load FastFollow\nlua load Treasury\n",
        encoding="utf-8",
    )
    (root / "settings.xml").write_text(
        "<settings><autoload><plugin>Config</plugin></autoload></settings>\n",
        encoding="utf-8",
    )

    bridge = _FakeBridge()
    t0 = time.mktime((2026, 12, 19, 13, 40, 0, 0, 0, -1))
    t1 = time.mktime((2026, 12, 19, 14, 18, 0, 0, 0, -1))
    bridge.connected = True
    bridge.state = {"player_name": "Smalls", "server": 28}
    bridge._session_rows = [
        {
            "session_id": "s1", "character": "Smalls", "server": 28, "active": True,
            "connected_at": t0,
            "addon_state": {"treasury": (False, t1), "omen": (True, t1)},
        },
        {
            "session_id": "s2", "character": "Tiny", "server": 28, "active": False,
            "connected_at": t0,
            "addon_state": {"fastfollow": (True, t1)},
        },
    ]

    opened_paths = []
    ctx = SimpleNamespace(
        windower_dir=str(root),
        data_dir=str(tmp_path / "data"),
        settings=settings,
        bridge=bridge,
        windower_changed=events.windower_changed,
        addon_chars=addon_characters.Store(settings),
        inventory_snapshot={"Smalls": [], "Tiny": [], "Aelira": []},
        open_path=opened_paths.append,
    )
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    return SimpleNamespace(page=page, ctx=ctx, bridge=bridge, root=root, opened=opened_paths, t0=t0, t1=t1)


def _row(page, name):
    return next(r for r in page.table.model_.rows if r["name"] == name)


def test_windower_table_columns_chips_and_legend(env):
    page = env.page
    model = page.table.model_
    headers = [model.headerData(i, Qt.Horizontal) for i in range(model.columnCount())]
    assert headers == ["Name", "Loaded", "What it does"]

    # Chips: ● live/confirmed/Nexus, ○ starts with game, — off/not tracked
    assert page._row_chips(_row(page, "VanadielNexus")) == [("Smalls", "live"), ("Tiny", "live")]
    assert page._row_chips(_row(page, "FastFollow")) == [("Smalls", "startup"), ("Tiny", "live")]
    assert page._row_chips(_row(page, "Treasury")) == [("Tiny", "startup")]  # Smalls unloaded by Nexus
    assert page._row_chips(_row(page, "Omen")) == [("Smalls", "live")]
    assert page._row_chips(_row(page, "DistancePlus")) == []
    assert page._row_chips(_row(page, "Config")) == [("Smalls", "startup"), ("Tiny", "startup")]
    assert page._row_chips(_row(page, "Timers")) == []

    # Display text for Loaded column matches chips / em-dash
    assert page._loaded_text(_row(page, "FastFollow")) == "○ Smalls  ● Tiny"
    assert page._loaded_text(_row(page, "DistancePlus")) == "—"

    # One-line legend under table includes all three markers and the manual //lua caveat
    legend = page.legend_bar.legend_plain_text()
    assert "Confirmed / loaded by Nexus" in legend
    assert "Starts with game" in legend
    assert "Manual //lua changes aren't visible" in legend
    assert page.count.text() == "5 addons · 2 plugins"

    # Live ADDON_STATE signal updates chips and panel status badges immediately
    page.table.select_row(_row(page, "DistancePlus"))
    assert page.details_panel.char_status_labels["Tiny"].text() == "Not tracked"
    env.bridge._session_rows[1]["addon_state"]["distanceplus"] = (True, env.t1)
    env.bridge.addon_state_changed.emit()
    assert page._row_chips(_row(page, "DistancePlus")) == [("Tiny", "live")]
    assert "● By Nexus" in page.details_panel.char_status_labels["Tiny"].text()


def test_details_panel_overview_settings_and_esc_close(env):
    page = env.page
    panel = page.details_panel
    assert panel.isHidden()

    ff = _row(page, "FastFollow")
    page.table.select_row(ff)
    assert not panel.isHidden()
    assert panel.title_label.text() == "FastFollow"
    assert panel.tabs.tabText(0) == "Overview"
    assert panel.tabs.tabText(1) == "Settings (XML)"
    assert panel.tabs.currentIndex() == 0

    # Characters & status unified rows: online first, then offline
    assert list(panel.char_checkboxes.keys()) == ["Smalls", "Tiny", "Aelira"]
    assert panel.char_checkboxes["Smalls"].isChecked() is True
    assert panel.char_checkboxes["Tiny"].isChecked() is True
    assert panel.char_checkboxes["Aelira"].isChecked() is True  # starts with game default
    assert "○ At startup" in panel.char_status_labels["Smalls"].text()
    assert "● By Nexus" in panel.char_status_labels["Tiny"].text()
    assert panel.char_status_labels["Aelira"].text() == "Offline"

    # Details card fields: startup, settings, updates, folder
    assert panel.startup_value.text() == "scripts/init.txt"
    assert panel.startup_btn.text() == "Don't start"
    assert panel.settings_value.text() == "data/settings.xml"
    assert panel.settings_edit_btn.isEnabled()
    assert panel.folder_value.text().endswith(r"\addons\FastFollow")

    # Open folder calls ctx.open_path
    panel.folder_open_btn.click()
    assert env.opened == [ff["folder"]]

    # Update available populates details & badge
    page.updates["FastFollow"] = {"status": "update_available", "changed": ["FastFollow.lua", "README.md"]}
    page._refresh_update_count()
    assert not panel.update_pill.isHidden()
    assert panel.updates_value.text() == "2 files changed"
    assert not panel.updates_btn.isHidden()

    # Edit... switches to Settings (XML) tab and saves with backup
    panel.settings_edit_btn.click()
    assert panel.tabs.currentIndex() == 1
    assert panel.settings_editor is not None
    spins = panel.settings_editor.findChildren(QSpinBox)
    assert spins
    spins[0].setValue(25)
    # Disconnect temporarily so save writes synchronously instead of waiting 800ms reload timer
    env.bridge.connected = False
    save_btn = next(b for b in panel.settings_editor.findChildren(QPushButton) if b.text().startswith("Save"))
    save_btn.click()
    xml_path = Path(ff["settings_file"])
    assert "<delay>25</delay>" in xml_path.read_text(encoding="utf-8")
    assert list(xml_path.parent.glob("settings.xml.*.bak"))

    # Esc / close_btn closes panel and clears table selection
    panel.close_btn.click()
    assert panel.isHidden()
    assert page.table.selected_row() is None

    # Re-opening and triggering Esc shortcut closes panel too
    page.table.select_row(ff)
    assert not panel.isHidden()
    page._esc_shortcut.activated.emit()
    assert panel.isHidden()


def test_update_badges_refresh_name_cells_without_changing_layout(env, qtbot):
    page = env.page
    model = page.table.model_
    page.updates["FastFollow"] = {"status": "update_available", "changed": ["FastFollow.lua"]}

    with qtbot.waitSignal(model.dataChanged, timeout=0) as changed:
        with qtbot.assertNotEmitted(model.layoutChanged):
            assert page._refresh_update_count() == ["FastFollow"]

    first, last, _roles = changed.args
    assert first == model.index(0, 0)
    assert last == model.index(model.rowCount() - 1, 0)


def test_reapply_boxes_sends_only_on_click(env):
    page = env.page
    panel = page.details_panel
    ff = _row(page, "FastFollow")

    # Selecting, viewing, refreshing never sends ADDON|load or ADDON|unload
    page.table.select_row(ff)
    page.refresh()
    page.table.select_row(ff)
    assert env.bridge.sent_to == []
    assert env.bridge.addon_calls == []

    # Untick Smalls, keep Tiny ticked; Aelira is offline
    panel.char_checkboxes["Smalls"].setChecked(False)
    assert env.ctx.addon_chars.enabled("windower.fastfollow", "Smalls") is False
    assert env.ctx.addon_chars.enabled("windower.fastfollow", "Tiny") is True
    # Still no direct ADDON|load/unload sent before clicking Re-apply boxes
    assert env.bridge.sent_to == []

    # Click Re-apply boxes -> sends exact per-character commands to online sessions only
    panel.reapply_btn.click()
    assert env.bridge.sent_to == [
        ("Smalls", 28, "ADDON|unload|FastFollow"),
        ("Tiny", 28, "ADDON|load|FastFollow"),
    ]

    # Disconnected -> Re-apply boxes disabled and sends nothing
    env.bridge.sent_to.clear()
    env.bridge.connected = False
    env.bridge.connection_changed.emit(False)
    assert not panel.reapply_btn.isEnabled()
    panel.reapply_btn.click()
    assert env.bridge.sent_to == []

    # VanadielNexus itself -> boxes locked and Re-apply disabled even when connected
    env.bridge.connected = True
    env.bridge.connection_changed.emit(True)
    page.table.select_row(_row(page, "VanadielNexus"))
    assert not panel.reapply_btn.isEnabled()
    assert not panel.char_checkboxes["Smalls"].isEnabled()
    assert "● Confirmed" in panel.char_status_labels["Smalls"].text()


def test_plugins_keep_load_and_unload_in_panel_block(env):
    page = env.page
    panel = page.details_panel
    cfg = _row(page, "Config")

    page.table.select_row(cfg)
    assert not panel.isHidden()
    assert panel.kind_pill.text() == "Plugin"
    assert panel.chars_card.isHidden()
    assert not panel.plugin_card.isHidden()
    assert not panel.tabs.isTabEnabled(1)
    assert panel.settings_row.isHidden()
    assert panel.updates_row.isHidden()
    assert panel.startup_value.text() == "settings.xml"
    assert not panel.startup_btn.isEnabled()

    # Load and Unload send plugin commands when connected
    assert panel.plugin_load_btn.isEnabled()
    assert panel.plugin_unload_btn.isEnabled()
    panel.plugin_load_btn.click()
    panel.plugin_unload_btn.click()
    assert env.bridge.plugin_calls == [("load", "Config"), ("unload", "Config")]

    # Disconnected disables Load / Unload
    env.bridge.connected = False
    env.bridge.connection_changed.emit(False)
    assert not panel.plugin_load_btn.isEnabled()
    assert not panel.plugin_unload_btn.isEnabled()
