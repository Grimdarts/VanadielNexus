from pathlib import Path

import pytest

from tests.conftest import register_for_disposal
from tests.test_bridge_multibox import join, update
from vanadiel_nexus.core.settings import Settings
from vanadiel_nexus.ui.context import AppContext
from vanadiel_nexus.ui.main_window import MainWindow
from vanadiel_nexus.ui.pages.settings import SettingsPage


def test_field_items_defaults_and_settings_sync(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("VN_DATA_DIR", str(tmp_path))
    ctx = register_for_disposal(AppContext("test"))
    bridge = ctx.bridge
    bridge.out = []
    bridge._send_port = lambda message, port: bridge.out.append((message, port))
    page = SettingsPage(ctx)
    qtbot.addWidget(page)
    assert page.field_items.text() == "Use items from Satchel, Sack and Case"
    assert page.field_put_back.text() == "Put leftovers back"
    assert page.field_items.isChecked() and page.field_put_back.isChecked()

    nonce = join(bridge, "game", "Alice", 50001)
    assert all(not message.startswith("FIELD_ITEMS|") for message, _ in bridge.out)
    bridge._handle_payload(update("game", 3, "Alice", 50001, "b" * 32, field_items_protocol=1))
    assert all(not message.startswith("FIELD_ITEMS|") for message, _ in bridge.out)
    bridge._handle_payload(update("game", 3, "Alice", 50001, nonce, field_items_protocol=1))
    assert bridge.out[-1] == (f"FIELD_ITEMS|game|{nonce}|1|1", 50001)

    page.field_put_back.click()
    assert bridge.out[-1] == (f"FIELD_ITEMS|game|{nonce}|1|0", 50001)
    page.field_items.click()
    assert bridge.out[-1] == (f"FIELD_ITEMS|game|{nonce}|0|0", 50001)
    assert not page.field_put_back.isEnabled()
    stored = Settings(str(tmp_path))
    assert stored.get("field_items_enabled") is False
    assert stored.get("field_items_put_back") is False

    new_nonce = join(bridge, "reloaded", "Alice", 50002)
    bridge._handle_payload(update("reloaded", 3, "Alice", 50002, new_nonce, field_items_protocol=1))
    assert bridge.out[-1] == (f"FIELD_ITEMS|reloaded|{new_nonce}|0|0", 50002)
    before = len(bridge.out)
    bridge._handle_payload(update("reloaded", 4, "Alice", 50002, new_nonce, field_items_protocol=1))
    assert len(bridge.out) == before


def test_itemizer_notice_and_button_disable_saved_autoitems(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("VN_DATA_DIR", str(tmp_path / "app"))
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    windower = tmp_path / "Windower"
    itemizer_xml = windower / "addons/itemizer/data/settings.xml"
    itemizer_xml.parent.mkdir(parents=True)
    original = b"""<?xml version="1.1" ?>
<settings>
    <global><AutoItems>true</AutoItems><AutoStack>true</AutoStack></global>
    <Alice><AutoItems>true</AutoItems><Delay>1</Delay></Alice>
</settings>
"""
    itemizer_xml.write_bytes(original)

    ctx = register_for_disposal(AppContext("test"))
    ctx.set_windower_dir(str(windower))
    bridge = ctx.bridge
    bridge.out = []
    bridge._send_port = lambda message, port: bridge.out.append((message, port))
    join(bridge, "game", "Alice", 50001)
    page = SettingsPage(ctx)
    qtbot.addWidget(page)
    assert not page.itemizer_notice.isHidden()
    page.field_items.click()
    assert page.itemizer_notice.isHidden()
    page.field_items.click()
    assert not page.itemizer_notice.isHidden()

    page.itemizer_turn_off.click()
    assert page.itemizer_notice.isHidden()
    result = itemizer_xml.read_bytes()
    assert result.count(b"<AutoItems>false</AutoItems>") == 2
    assert b"<AutoStack>true</AutoStack>" in result and b"<Delay>1</Delay>" in result
    backup_dir = itemizer_xml.parent
    assert not (tmp_path / "Games").exists()
    (backup,) = backup_dir.glob("settings.xml.*.bak")
    assert backup.read_bytes() == original
    assert not any(message.startswith("ADDON|") for message, _port in bridge.out)

    # The click handler checks the saved setting again, even with a stale notice.
    itemizer_xml.write_bytes(original)
    page.on_shown()
    assert not page.itemizer_notice.isHidden()
    itemizer_xml.write_bytes(result)
    before = bridge.out[:]
    page.itemizer_turn_off.click()
    assert page.itemizer_notice.isHidden()
    assert bridge.out == before
    assert list(backup_dir.glob("*.bak")) == [backup]
    assert itemizer_xml.read_bytes() == result

def test_turning_off_autoitems_does_not_reload_an_unloaded_itemizer(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("VN_DATA_DIR", str(tmp_path / "app"))
    windower = tmp_path / "Windower"
    itemizer_xml = windower / "addons/itemizer/data/settings.xml"
    itemizer_xml.parent.mkdir(parents=True)
    itemizer_xml.write_text("<settings><global><AutoItems>true</AutoItems></global></settings>", encoding="utf-8")

    ctx = register_for_disposal(AppContext("test"))
    ctx.set_windower_dir(str(windower))
    bridge = ctx.bridge
    sent = bridge.out = []
    bridge._send_port = lambda message, port: sent.append((message, port))
    join(bridge, "game", "Adventurer", 50001)
    ctx.settings.set("setup_dismissed", True)
    win = MainWindow(ctx)
    qtbot.addWidget(win)
    win.show_page("settings")
    page = win.stack.currentWidget()
    assert bridge.connected and not page.itemizer_turn_off.isHidden()

    page.itemizer_turn_off.click()

    assert "<AutoItems>false</AutoItems>" in itemizer_xml.read_text(encoding="utf-8")
    assert page.itemizer_notice.isHidden()
    assert ("ADDON|reload|itemizer", 50001) not in sent
    assert not page.itemizer_next_step.isHidden()
    assert "//lua reload itemizer" in page.itemizer_next_step.text()

    # Use the real window timer at a shorter interval.
    win._status_timer.setInterval(20)
    page.action_status("Reload the addon in game.")
    win.show_status("Temporary window status.")
    qtbot.waitUntil(lambda: not win.status_line.text())
    assert not page.itemizer_next_step.isHidden()
    assert not page._action_notice.isHidden()
    page.on_shown()
    assert not page.itemizer_next_step.isHidden()

    page.field_put_back.click()
    assert page.itemizer_next_step.isHidden()
    page.status("Saved.")
    assert page._action_notice.isHidden()
