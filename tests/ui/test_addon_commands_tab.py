"""UI tests for the Addon Details panel Commands tab (S68)."""
from __future__ import annotations

import os
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from vanadiel_nexus.core import addon_characters, addon_commands
from vanadiel_nexus.core.settings import Settings
from vanadiel_nexus.ui.pages.addons import AddonsPage
from vanadiel_nexus.ui.widgets import DataTable


class _StubBridge(QObject):
    connection_changed = Signal(bool)
    sessions_changed = Signal()
    addon_state_changed = Signal()
    parser_changed = Signal()

    def __init__(self):
        super().__init__()
        self.connected = False
        self.state = {}

    def sessions(self):
        return []

    def addon_session_info(self):
        return []


@pytest.fixture
def addons_env(qtbot, tmp_path, monkeypatch):
    class _Events(QObject):
        windower_changed = Signal(str)

    events = _Events()
    settings = Settings(str(tmp_path / "data"))
    monkeypatch.setattr(DataTable, "store", settings)
    root = tmp_path / "Windower4"

    # 1. GearSwap (6 verified commands -> filter hidden)
    gs = root / "addons" / "GearSwap"
    gs.mkdir(parents=True)
    (gs / "GearSwap.lua").write_text("-- GearSwap\n", encoding="utf-8")

    # 2. VanadielNexus (15 verified commands -> filter shown!)
    vn = root / "addons" / "VanadielNexus"
    vn.mkdir(parents=True)
    (vn / "VanadielNexus.lua").write_text("-- VanadielNexus\n", encoding="utf-8")

    # 3. SilentAddon (no commands -> friendly empty line)
    silent = root / "addons" / "SilentAddon"
    silent.mkdir(parents=True)
    (silent / "SilentAddon.lua").write_text("-- no commands declared\n", encoding="utf-8")

    # 4. HtmlTrap (untrusted HTML/link text from local file -> MUST render as plain text!)
    trap = root / "addons" / "HtmlTrap"
    trap.mkdir(parents=True)
    (trap / "HtmlTrap.lua").write_text("_addon.commands = {'trap'}\n", encoding="utf-8")

    # 5. Plugin
    plugins_dir = root / "plugins"
    plugins_dir.mkdir(parents=True)
    (plugins_dir / "Config.dll").write_bytes(b"")

    (root / "scripts").mkdir()
    (root / "scripts" / "init.txt").write_text("lua load VanadielNexus\n", encoding="utf-8")
    (root / "settings.xml").write_text("<settings><autoload/></settings>\n", encoding="utf-8")

    ctx = SimpleNamespace(
        windower_dir=str(root),
        data_dir=str(tmp_path / "data"),
        settings=settings,
        bridge=_StubBridge(),
        windower_changed=events.windower_changed,
        addon_chars=addon_characters.Store(settings),
        inventory_snapshot={},
        open_path=lambda _p: None,
    )
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page.resize(1200, 760)
    page.show()
    return SimpleNamespace(page=page, ctx=ctx, root=root)


def _row(page, name):
    return next(r for r in page.table.model_.rows if r["name"] == name)


def test_commands_tab_loads_lazily_only_when_opened(addons_env, monkeypatch):
    page = addons_env.page
    panel = page.details_panel
    calls = []
    orig = addon_commands.commands_for

    def _spy(addon):
        calls.append(addon["name"])
        return orig(addon)

    monkeypatch.setattr(addon_commands, "commands_for", _spy)

    # Selecting addon on Overview tab does NOT call commands_for
    page.table.select_row(_row(page, "GearSwap"))
    assert panel.tabs.tabText(2) == "Commands"
    assert panel.tabs.currentIndex() == 0
    assert calls == []

    # Switching to Settings (XML) tab still does NOT call commands_for
    panel.tabs.setCurrentIndex(1)
    assert calls == []

    # Opening Commands tab loads once
    panel.tabs.setCurrentIndex(2)
    assert calls == ["GearSwap"]

    # Switching away and back to same addon reuses loaded state without re-calling
    panel.tabs.setCurrentIndex(0)
    panel.tabs.setCurrentIndex(2)
    assert calls == ["GearSwap"]


def test_commands_tab_rows_copy_filter_provenance_and_empty_state(addons_env, qtbot):
    page = addons_env.page
    panel = page.details_panel

    # GearSwap: 6 commands (<= 8 -> filter hidden), Copy works, provenance shown
    page.table.select_row(_row(page, "GearSwap"))
    panel.open_commands_tab()
    qtbot.wait(5)

    assert len(panel._command_row_widgets) == 6
    assert panel.commands_filter.isHidden()
    assert panel.commands_empty_label.isHidden()
    assert not panel.commands_source_label.isHidden()
    assert "Verified list (GearSwap.lua)" in panel.commands_source_label.text()

    first_card, first_cmd, _first_desc = panel._command_row_widgets[0]
    copy_btn = first_card.findChild(QPushButton, "CommandCopyBtn")
    assert copy_btn is not None
    assert copy_btn.text() == "Copy"
    copy_btn.click()
    assert QApplication.clipboard().text() == first_cmd
    assert copy_btn.text() == "Copied"

    # VanadielNexus: 15 commands (> 8 -> filter shown and filters rows)
    page.table.select_row(_row(page, "VanadielNexus"))
    panel.open_commands_tab()
    qtbot.wait(5)
    assert len(panel._command_row_widgets) == 17
    assert not panel.commands_filter.isHidden()
    panel.commands_filter.setText("parse")
    visible = [cmd for card, cmd, _ in panel._command_row_widgets if not card.isHidden()]
    assert visible and all("parse" in cmd.lower() for cmd in visible)
    assert panel.commands_no_match_label.isHidden()

    panel.commands_filter.setText("zzz_no_such_command")
    assert all(card.isHidden() for card, _, _ in panel._command_row_widgets)
    assert not panel.commands_no_match_label.isHidden()

    # SilentAddon: nothing known -> friendly line, no filter, no source line, no ghost cards left behind
    page.table.select_row(_row(page, "SilentAddon"))
    panel.open_commands_tab()
    qtbot.wait(5)
    assert not panel._command_row_widgets
    assert not panel.commands_scroll.widget().findChildren(QPushButton, "CommandCopyBtn")
    assert panel.commands_filter.isHidden()
    assert panel.commands_source_label.isHidden()
    assert not panel.commands_empty_label.isHidden()
    assert "SilentAddon" in panel.commands_empty_label.text()

    # Plugin: Commands tab disabled and switches back to Overview
    page.table.select_row(_row(page, "Config"))
    assert not panel.tabs.isTabEnabled(2)
    assert panel.tabs.currentIndex() == 0


def test_commands_tab_renders_addon_text_as_plain_text_never_html_or_link(addons_env, monkeypatch):
    page = addons_env.page
    panel = page.details_panel
    html_cmd = "//trap <a href='https://evil.example'><b>click</b></a>"
    html_desc = "Runs <img src=x onerror=alert(1)> and <a href='https://evil.example'>link</a>"
    html_src = "<a href='https://evil.example'>README.md</a>"
    monkeypatch.setattr(
        addon_commands,
        "commands_for",
        lambda _row: ([(html_cmd, html_desc)], html_src),
    )

    page.table.select_row(_row(page, "HtmlTrap"))
    panel.open_commands_tab()

    assert len(panel._command_row_widgets) == 1
    card = panel._command_row_widgets[0][0]
    cmd_lbl = card.findChild(QLabel, "CommandText")
    desc_lbl = card.findChild(QLabel, "CommandDesc")
    assert cmd_lbl is not None and desc_lbl is not None
    for lbl, expected in (
        (cmd_lbl, html_cmd),
        (desc_lbl, html_desc),
        (panel.commands_source_label, f"From {html_src}"),
    ):
        assert lbl.textFormat() == Qt.PlainText
        assert not lbl.openExternalLinks()
        assert not (lbl.textInteractionFlags() & Qt.LinksAccessibleByMouse)
        assert lbl.text() == expected
