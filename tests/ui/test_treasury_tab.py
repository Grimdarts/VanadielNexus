"""UI tests for the Addons -> Treasury tab, links, live statuses, safety guards, and unsaved state."""
import os
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QCheckBox, QFileDialog, QPushButton

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from vanadiel_nexus.core import addon_characters, item_res, treasury_rules
from vanadiel_nexus.core.settings import Settings
from vanadiel_nexus.ui import addon_settings_dialog, theme, treasury_editor
from vanadiel_nexus.ui.pages.addons import AddonsPage
from vanadiel_nexus.ui.widgets import DataTable

SAMPLE_ITEMS = {
    1: item_res.Item(1, "Rusty Sword"),
    2: item_res.Item(2, "Storage Slip 01", "moogle storage slip 01"),
    3: item_res.Item(3, "Iron Ore"),
    4096: item_res.Item(4096, "Fire Crystal"),
}

DEFAULT_XML = (
    '<?xml version="1.0" encoding="utf-8"?>\n'
    "<settings>\n"
    "    <global>\n"
    "        <AutoDrop>false</AutoDrop>\n"
    "        <Pass>Rusty Sword,Rusty Swrod</Pass>\n"
    "        <Lot>Iron Ore</Lot>\n"
    "        <Drop>Rusty Sword</Drop>\n"
    "    </global>\n"
    "    <dawn>\n"
    "        <AutoDrop>true</AutoDrop>\n"
    "        <Drop>Iron Ore</Drop>\n"
    "    </dawn>\n"
    "    <dusk>\n"
    "        <Pass>Fire Crystal</Pass>\n"
    "    </dusk>\n"
    "</settings>\n"
)


class _FakeBridge(QObject):
    connection_changed = Signal(bool)
    sessions_changed = Signal()
    addon_state_changed = Signal()
    parser_changed = Signal()

    def __init__(self):
        super().__init__()
        self.connected = False
        self.state = {}
        self._sessions = []
        self.sent = []

    def sessions(self):
        return [
            {
                "session_id": s["session_id"],
                "character": s["character"],
                "server": s["server"],
                "active": s.get("active", False),
            }
            for s in self._sessions
        ]

    def addon_session_info(self):
        return [dict(s, addon_state=dict(s.get("addon_state") or {})) for s in self._sessions]

    def send(self, msg):
        self.sent.append(msg)


def _setup_windower(root: Path, *, install_treasury: bool = True, write_xml: bool = True,
                    init_text: str = "lua load VanadielNexus\n", xml_text: str = DEFAULT_XML) -> Path:
    vn = root / "addons" / "VanadielNexus"
    vn.mkdir(parents=True, exist_ok=True)
    (vn / "VanadielNexus.lua").write_text("-- vn\n", encoding="utf-8")
    (root / "scripts").mkdir(exist_ok=True)
    (root / "scripts" / "init.txt").write_text(init_text, encoding="utf-8")
    (root / "settings.xml").write_text("<settings><autoload /></settings>\n", encoding="utf-8")
    xml_path = root / "addons" / "Treasury" / "data" / "settings.xml"
    if install_treasury:
        tr = root / "addons" / "Treasury"
        tr.mkdir(parents=True, exist_ok=True)
        (tr / "Treasury.lua").write_text("-- treasury\n", encoding="utf-8")
        if write_xml:
            xml_path.parent.mkdir(parents=True, exist_ok=True)
            xml_path.write_text(xml_text, encoding="utf-8")
    return xml_path


def _make_env(qtbot, tmp_path, monkeypatch, *, install_treasury=True, write_xml=True,
              init_text="lua load VanadielNexus\n", xml_text=DEFAULT_XML, items=SAMPLE_ITEMS):
    class _Events(QObject):
        windower_changed = Signal(str)

    events = _Events()
    settings = Settings(str(tmp_path / "data"))
    monkeypatch.setattr(DataTable, "store", settings)
    root = tmp_path / "Windower4"
    xml_path = _setup_windower(
        root,
        install_treasury=install_treasury,
        write_xml=write_xml,
        init_text=init_text,
        xml_text=xml_text,
    )

    item_calls = []
    monkeypatch.setattr(item_res, "all_items", lambda wd: item_calls.append(wd) or dict(items))

    bridge = _FakeBridge()
    ctx = SimpleNamespace(
        windower_dir=str(root),
        data_dir=str(tmp_path / "data"),
        settings=settings,
        bridge=bridge,
        windower_changed=events.windower_changed,
        addon_chars=addon_characters.Store(settings),
        inventory_snapshot={"Dawn": [], "Dusk": [], "Bramble": []},
        all_inventory=lambda: [],
        db=SimpleNamespace(data={"wishlist": []}),
        open_path=lambda _p: None,
    )
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page.resize(1200, 760)
    page.show()
    return SimpleNamespace(
        page=page, ctx=ctx, bridge=bridge, root=root, xml_path=xml_path,
        events=events, item_calls=item_calls,
    )


def test_lazy_loading_and_no_timers(qtbot, tmp_path, monkeypatch):
    rules_calls = []
    orig_rules = treasury_rules.RulesFile

    def _spy_rules(path):
        rules_calls.append(Path(path))
        return orig_rules(path)

    monkeypatch.setattr(treasury_rules, "RulesFile", _spy_rules)
    env = _make_env(qtbot, tmp_path, monkeypatch)

    # Opening Addons on Nexus Addons or Windower Addons must NOT load XML or item list
    assert env.item_calls == []
    assert rules_calls == []
    assert env.page.treasury_panel.findChildren(QTimer) == []

    env.page.tabs.setCurrentIndex(1)
    assert env.item_calls == []
    assert rules_calls == []

    # First open of Treasury tab loads both once
    env.page.tabs.setCurrentIndex(2)
    assert len(env.item_calls) == 1
    assert len(rules_calls) == 1

    # Re-opening with unchanged file does not re-read items or rules
    env.page.tabs.setCurrentIndex(0)
    env.page.tabs.setCurrentIndex(2)
    assert len(env.item_calls) == 1
    assert len(rules_calls) == 1


def test_loot_card_and_xml_settings_buttons_both_open_treasury_tab(qtbot, tmp_path, monkeypatch):
    env = _make_env(qtbot, tmp_path, monkeypatch)
    opened_dialogs = []
    monkeypatch.setattr(addon_settings_dialog, "open_treasury_editor", lambda *a: opened_dialogs.append(a))

    # 1. Button on Loot Pop-ups card opens Treasury tab
    env.page._nexus_bars["loot_popups"].set_expanded(True)
    qtbot.wait(10)
    env.page.nexus_view.ensureWidgetVisible(env.page.loot_treasury_btn)
    assert env.page.loot_treasury_btn.text() == "Edit Treasury lists"
    QTest.mouseClick(env.page.loot_treasury_btn, Qt.LeftButton)
    assert env.page.tabs.currentIndex() == 2

    # 2. Old button inside Treasury's Settings (XML) tab also switches to Treasury tab (no second dialog)
    env.page.tabs.setCurrentIndex(1)
    row = next(r for r in env.page.table.model_.rows if r["name"] == "Treasury")
    env.page.table.select_row(row)
    env.page.details_panel.open_settings_tab()
    assert env.page.details_panel.settings_editor is not None
    QTest.mouseClick(env.page.details_panel.settings_editor.treasury_btn, Qt.LeftButton)
    assert env.page.tabs.currentIndex() == 2
    assert opened_dialogs == []


def test_treasury_statuses_and_live_signal_updates(qtbot, tmp_path, monkeypatch):
    # 1. Not installed
    env = _make_env(qtbot, tmp_path, monkeypatch, install_treasury=False)
    env.page.tabs.setCurrentIndex(2)
    tp = env.page.treasury_panel
    assert "do nothing without it" in tp.intro_label.text()
    assert "Loot Pop-ups don't need Treasury" in tp.intro_label.text()
    assert tp.status_pill.text() == "Not installed"
    assert "off" in tp.status_label.text().lower()
    assert tp.body_stack.currentIndex() == 0

    # 2. Installed, never run (no settings file) -> switches via windower_changed
    root2 = tmp_path / "WindowerNoXml"
    _setup_windower(root2, install_treasury=True, write_xml=False, init_text="lua load VanadielNexus\n")
    env.ctx.windower_dir = str(root2)
    env.events.windower_changed.emit(str(root2))
    assert "not seen loaded" in tp.status_pill.text().lower()
    assert "nexus hasn't seen it load" in tp.status_label.text().lower()
    assert tp.empty_label.text() == "Load Treasury in game once so it can create its settings file."
    assert tp.body_stack.currentIndex() == 0

    # 3. Installed, has settings.xml, not loaded (with online character)
    root3 = tmp_path / "WindowerInstalled"
    _setup_windower(root3, install_treasury=True, write_xml=True, init_text="lua load VanadielNexus\n")
    env.ctx.windower_dir = str(root3)
    env.events.windower_changed.emit(str(root3))
    assert tp.body_stack.currentIndex() == 1
    assert "nexus hasn't seen it load" in tp.status_label.text().lower()
    assert "manual //lua load" in tp.status_label.text().lower()

    # Connect a session without Treasury loaded -> sessions_changed updates status
    t0 = time.mktime((2026, 12, 25, 18, 0, 0, 0, 0, -1))
    env.bridge.connected = True
    env.bridge._sessions = [
        {"session_id": "s1", "character": "Dawn", "server": 28, "active": True, "connected_at": t0, "addon_state": {}},
    ]
    env.bridge.connection_changed.emit(True)
    env.bridge.sessions_changed.emit()
    assert "Dawn: Nexus hasn't seen it load" in tp.status_label.text()

    # Load Treasury via Nexus on Dawn -> addon_state_changed updates status to Loaded
    env.bridge._sessions[0]["addon_state"]["treasury"] = (True, t0)
    env.bridge.addon_state_changed.emit()
    assert tp.status_pill.text() == "Loaded"
    assert "Dawn: loaded by Nexus" in tp.status_label.text()

    # Starts with the game (autoload_sources named) + mixed online characters
    root4 = tmp_path / "WindowerAutoload"
    _setup_windower(
        root4, install_treasury=True, write_xml=True,
        init_text="lua load VanadielNexus\nlua load Treasury\n",
    )
    env.bridge._sessions = [
        {"session_id": "s1", "character": "Dawn", "server": 28, "active": True, "connected_at": t0,
         "addon_state": {"treasury": (False, t0)}},
        {"session_id": "s2", "character": "Dusk", "server": 28, "active": False, "connected_at": t0,
         "addon_state": {}},
    ]
    env.ctx.windower_dir = str(root4)
    env.events.windower_changed.emit(str(root4))
    assert tp.status_pill.text() == "Starts with the game"
    assert "scripts/init.txt" in tp.status_label.text()
    assert "Dusk: starts with the game" in tp.status_label.text()
    assert "Dawn: unloaded by Nexus" in tp.status_label.text()


def test_no_way_to_load_unload_or_change_startup_from_treasury_tab(qtbot, tmp_path, monkeypatch):
    env = _make_env(qtbot, tmp_path, monkeypatch, init_text="lua load VanadielNexus\n")
    env.bridge.connected = True
    env.page.tabs.setCurrentIndex(2)
    tp = env.page.treasury_panel

    # No checkboxes (no AutoDrop toggle, no character load boxes)
    assert tp.findChildren(QCheckBox) == []

    # No Load, Unload, Re-apply, or Start with game buttons anywhere in the tab
    button_texts = [b.text().lower() for b in tp.findChildren(QPushButton)]
    for forbidden in ("load", "unload", "start with game", "don't start", "re-apply"):
        for txt in button_texts:
            if forbidden == "load" and txt == "reload treasury":
                continue
            assert forbidden not in txt, f"Unexpected button {txt!r}"

    # Even after saving a change while Treasury is NOT seen loaded, Reload Treasury stays disabled
    tp.rules_list.item(0).setSelected(True)
    QTest.mouseClick(tp.remove_btn, Qt.LeftButton)
    monkeypatch.setattr(tp, "_show_preview", lambda _t: True)
    QTest.mouseClick(tp.review_button, Qt.LeftButton)
    assert tp.reload_ready is True
    assert not tp.reload_button.isEnabled()
    QTest.mouseClick(tp.reload_button, Qt.LeftButton)
    assert env.bridge.sent == []


def test_unknown_names_typed_search_refusal_and_autodrop_inherited_on_and_off(qtbot, tmp_path, monkeypatch):
    # Global AutoDrop ON, Dawn AutoDrop OFF, Dusk inherits ON from global
    xml = (
        "<settings>"
        "<global><AutoDrop>true</AutoDrop><Pass>Rusty Sword,Rusty Swrod</Pass><Drop>Rusty Sword</Drop></global>"
        "<dawn><AutoDrop>false</AutoDrop><Drop>Iron Ore</Drop></dawn>"
        "<dusk><Drop>Iron Ore</Drop></dusk>"
        "</settings>"
    )
    env = _make_env(qtbot, tmp_path, monkeypatch, xml_text=xml)
    env.page.tabs.setCurrentIndex(2)
    tp = env.page.treasury_panel

    # Unknown name marked with words and WARNING color, removable via Delete key
    assert tp.rules_list.item(1).text() == "Rusty Swrod — no item has this name"
    assert tp.rules_list.item(1).foreground().color().name().lower() == theme.WARNING.lower()
    tp.rules_list.setCurrentRow(1)
    tp.rules_list.item(1).setSelected(True)
    tp.rules_list.setFocus()
    QTest.keyClick(tp.rules_list, Qt.Key_Delete)
    assert tp.rules.values("global", "Pass") == ("Rusty Sword",)

    # Typed made-up name cannot be added
    tp.search.setFocus()
    QTest.keyClicks(tp.search, "TotallyFakeItem")
    QTest.keyClick(tp.search, Qt.Key_Return)
    assert tp.results.count() == 0
    assert not tp.add_btn.isEnabled()
    QTest.mouseClick(tp.add_btn, Qt.LeftButton)
    assert tp.rules.values("global", "Pass") == ("Rusty Sword",)

    # Valid item from game list can be searched and added by click
    tp.search.clear()
    QTest.keyClicks(tp.search, "storage slip")
    assert tp.results.count() == 1
    assert tp.results.item(0).text() == "Storage Slip 01"
    tp.results.item(0).setSelected(True)
    assert tp.add_btn.isEnabled()
    QTest.mouseClick(tp.add_btn, Qt.LeftButton)
    assert tp.rules.values("global", "Pass") == ("Rusty Sword", "Storage Slip 01")

    # Drop list AutoDrop: Everyone ON, Dawn OFF, Dusk inherited ON
    tp.tabs.setCurrentIndex(2)
    assert tp.autodrop_label.text() == "AutoDrop is on for Everyone: Treasury throws these away"
    assert "passes on every Drop item" in tp.drop_pool_note.text()
    assert tp.autodrop_inherited_label.isHidden()

    tp.scope.setCurrentIndex(tp.scope.findData("dawn"))
    assert tp.autodrop_label.text() == "AutoDrop is off for Dawn"
    assert tp.autodrop_inherited_label.isHidden()

    tp.scope.setCurrentIndex(tp.scope.findData("dusk"))
    assert tp.autodrop_label.text() == "AutoDrop is on for Dusk: Treasury throws these away"
    assert not tp.autodrop_inherited_label.isHidden()


def test_unsaved_changes_kept_across_switches_and_disk_change_handling(qtbot, tmp_path, monkeypatch):
    env = _make_env(qtbot, tmp_path, monkeypatch)
    env.page.tabs.setCurrentIndex(2)
    tp = env.page.treasury_panel

    # Disk change while clean -> reloads automatically when tab is shown
    updated_xml = DEFAULT_XML.replace("<Lot>Iron Ore</Lot>", "<Lot>Iron Ore,Fire Crystal</Lot>")
    env.page.tabs.setCurrentIndex(0)
    env.xml_path.write_text(updated_xml, encoding="utf-8")
    env.page.tabs.setCurrentIndex(2)
    assert tp.rules.values("global", "Lot") == ("Iron Ore", "Fire Crystal")
    assert tp.disk_notice.isHidden()

    # Make an unsaved edit on Everyone, switch character, switch tabs, and call page.on_shown()
    tp.search.setText("storage slip")
    tp.results.item(0).setSelected(True)
    QTest.mouseClick(tp.add_btn, Qt.LeftButton)
    assert env.page.tabs.tabText(2) == "Treasury (unsaved)"
    assert tp.has_unsaved_changes()
    assert not tp.unsaved_pill.isHidden()

    # Switch character -> unsaved changes stay
    tp.scope.setCurrentIndex(tp.scope.findData("dawn"))
    assert tp.has_unsaved_changes()
    tp.scope.setCurrentIndex(tp.scope.findData("global"))
    assert "Storage Slip 01" in tp.rules.values("global", "Pass")

    # Switch tab away and back + simulate page re-show -> unsaved changes stay
    env.page.tabs.setCurrentIndex(0)
    env.page.on_shown()
    env.page.tabs.setCurrentIndex(2)
    assert tp.has_unsaved_changes()
    assert "Storage Slip 01" in tp.rules.values("global", "Pass")
    assert env.page.tabs.tabText(2) == "Treasury (unsaved)"

    # Disk change while unsaved -> keeps unsaved edits AND warns that the file changed
    env.page.tabs.setCurrentIndex(0)
    env.xml_path.write_text(
        updated_xml.replace("<Pass>Fire Crystal</Pass>", "<Pass>Iron Ore</Pass>"),
        encoding="utf-8",
    )
    env.page.tabs.setCurrentIndex(2)
    assert tp.has_unsaved_changes()
    assert "Storage Slip 01" in tp.rules.values("global", "Pass")
    assert not tp.disk_notice.isHidden()
    assert "changed on disk" in tp.disk_notice_label.text().lower()


def test_mainwindow_asks_before_quitting_or_changing_windower_with_unsaved_treasury(qtbot, tmp_path, monkeypatch):
    from vanadiel_nexus.ui.main_window import MainWindow
    from tests.ui.test_layout import ctx as _unused  # noqa: F401

    monkeypatch.setenv("VN_DATA_DIR", str(tmp_path / "vn-data"))
    root1 = tmp_path / "WindowerA"
    root2 = tmp_path / "WindowerB"
    _setup_windower(root1, install_treasury=True, write_xml=True)
    _setup_windower(root2, install_treasury=True, write_xml=True)
    monkeypatch.setattr(item_res, "all_items", lambda _wd: dict(SAMPLE_ITEMS))

    from vanadiel_nexus.ui.context import AppContext
    ctx = AppContext("test")
    ctx.set_windower_dir(str(root1))
    ctx.settings.set("setup_dismissed", True)
    win = MainWindow(ctx)
    qtbot.addWidget(win)
    win.show()

    try:
        win.show_page("addons")
        addons_page = next(p for p in win.pages if p.key == "addons")
        addons_page.open_treasury_tab()
        tp = addons_page.treasury_panel

        # Stage one change
        tp.search.setText("storage slip")
        tp.results.item(0).setSelected(True)
        QTest.mouseClick(tp.add_btn, Qt.LeftButton)
        assert addons_page.has_unsaved_changes()

        # Switching to another page and back keeps unsaved changes
        win.show_page("settings")
        assert addons_page.has_unsaved_changes()

        # Changing Windower folder -> Keep editing cancels the change
        asked = []
        monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a, **kw: str(root2))
        monkeypatch.setattr(addons_page, "confirm_discard", lambda discard=True: asked.append(("windower", discard)) or False)
        win.choose_windower()
        assert asked == [("windower", True)]
        assert Path(ctx.windower_dir) == root1
        assert addons_page.has_unsaved_changes()

        # Closing window -> Keep editing cancels close and shows Treasury tab
        asked.clear()
        win.show_page("settings")
        monkeypatch.setattr(addons_page, "confirm_discard", lambda discard=True: asked.append(("close", discard)) or False)
        assert win.close() is False
        assert asked == [("close", False)]
        assert win.stack.currentWidget() is addons_page
        assert addons_page.tabs.currentIndex() == 2

        # Changing Windower folder -> Discard proceeds and switches to root2
        monkeypatch.setattr(addons_page, "confirm_discard", lambda discard=True: (tp.discard_changes() if discard else None) or True)
        win.choose_windower()
        assert Path(ctx.windower_dir) == root2
        assert not addons_page.has_unsaved_changes()

        # Close succeeds once clean
        assert win.close() is True
    finally:
        ctx.bridge._sock.close()


def test_reload_reaches_every_character_running_treasury_and_nobody_else(qtbot, tmp_path):
    path = _setup_windower(tmp_path / "Windower4")
    bridge = _FakeBridge()
    bridge.connected = True
    sent = []
    bridge.send_to = lambda character, server, message: sent.append((character, server, message)) or True
    bridge._sessions = [
        {"session_id": "1", "character": "Dawn", "server": 1, "active": True, "addon_state": {"treasury": (True, 1.0)}},
        {"session_id": "2", "character": "Dusk", "server": 1, "addon_state": {"treasury": (True, 1.0)}},
        {"session_id": "3", "character": "Night", "server": 1, "addon_state": {"treasury": (False, 1.0)}},
    ]
    ctx = SimpleNamespace(windower_dir=None, bridge=bridge, inventory_snapshot={})
    panel = treasury_editor.TreasuryPanel(ctx, path=path, show_status_card=False, confirm_fn=lambda *_: True)
    qtbot.addWidget(panel)
    panel.reload_ready = True
    panel._reload()
    command = f"CMD|{treasury_rules.RELOAD_COMMAND}"
    assert sent == [("Dawn", 1, command), ("Dusk", 1, command)]
    assert bridge.sent == []
    assert "Dawn, Dusk" in panel.feedback.text()
