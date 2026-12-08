from tests.conftest import register_for_disposal
from tests.test_bridge_multibox import join, update
from vanadiel_nexus.core.settings import Settings
from vanadiel_nexus.ui.context import AppContext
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
