import json

import pytest

from PySide6.QtCore import Qt

from tests.conftest import register_for_disposal
from tests.test_bridge_multibox import join, update
from vanadiel_nexus.ui.context import AppContext
from vanadiel_nexus.ui.pages.inventory import InventoryPage


@pytest.mark.parametrize("partial", [False, True])
def test_plan_moves_from_inventory_and_run_only_when_allowed(qtbot, tmp_path, monkeypatch, partial):
    monkeypatch.setenv("VN_DATA_DIR", str(tmp_path))
    ctx = register_for_disposal(AppContext("test"))
    bridge = ctx.bridge
    bridge.out = []
    bridge._send_port = lambda message, port: bridge.out.append((message, port))
    page = InventoryPage(ctx)
    qtbot.addWidget(page)
    anywhere, mog = (page.planned.lists[key] for key in ("anywhere", "mog_house"))
    assert not anywhere.run.isEnabled()
    assert not mog.run.isEnabled()
    assert mog.run.text() == "Go to your Mog House to run these"
    nonce = join(bridge, "game", "Alice", 50001, server=28)
    sequence = 2

    drops = {"name": "Echo Drops", "count": 3, "bag": "Mog Satchel", "character": "Alice",
             "item_id": 4151, "move_stack": 12, "move_copy": "-"}
    cape = {"name": "Nexus Cape", "count": 1, "bag": "Mog Safe 1", "character": "Alice",
            "item_id": 11538, "move_stack": 1, "move_copy": "ab" * 24, "move_gear": True}
    other_drops = drops | {"count": 12}
    duplicate_cape = cape.copy()
    capacity = {str(n): {"max": 80, "free": 40, "enabled": True} for n in (1, 5, 7, 11)}

    def state(*, complete=False, open=False, **fields):
        nonlocal sequence
        sequence += 1
        packet = update("game", sequence, "Alice", 50001, nonce, server=28, move_protocol=1, move_stack_selection=True,
                        move_zone=0, move_bags_loaded=True, mog_house_bags_open=open,
                        move_last_job_id=0, **fields)
        if complete:
            packet["state"].update(snapshot_complete=True, inventory=[drops, other_drops, cape, duplicate_cape], move_capacity=capacity)
        bridge._handle_payload(packet)

    state()
    assert not anywhere.run.isEnabled()
    state(complete=True)
    page.select_moves.setChecked(True)
    page.tabs.setCurrentIndex(0)
    copy_table = page.move_table
    model = copy_table.model_

    stacks = [i for i, entry in enumerate(model.rows) if entry["name"] == "Echo Drops"]
    assert len(stacks) == 2
    for row in stacks:
        assert model.setData(model.index(row, 0), Qt.Checked.value, Qt.CheckStateRole)
        other = next(i for i in stacks if i != row)
        assert model.data(model.index(other, 0), Qt.CheckStateRole) == Qt.Unchecked
        model.setData(model.index(row, 0), Qt.Unchecked.value, Qt.CheckStateRole)
    for row in stacks:
        model.setData(model.index(row, 0), Qt.Checked.value, Qt.CheckStateRole)
    assert page.move_amount.isHidden()
    page.destination.setCurrentIndex(page.destination.findData(7))
    assert sorted(move.count for move in page._chosen_moves()) == [3, 12]
    for row in stacks:
        model.setData(model.index(row, 0), Qt.Unchecked.value, Qt.CheckStateRole)
    capes = [i for i, entry in enumerate(model.rows) if entry["name"] == "Nexus Cape"]
    assert len(capes) == 2
    for row in capes:
        assert not model.flags(model.index(row, 0)) & Qt.ItemIsUserCheckable

    # A scan with distinct augments still lets the player select an exact cape.
    duplicate_cape["move_copy"] = "cd" * 24
    state(complete=True)

    def queue(name, bag):
        row = next(i for i, entry in enumerate(model.rows) if entry["name"] == name)
        assert model.setData(model.index(row, 0), Qt.Checked.value, Qt.CheckStateRole)
        page.destination.setCurrentIndex(page.destination.findData(bag))
        assert page.queue_moves.isEnabled()
        if name == "Echo Drops":
            assert not page.move_amount.isHidden()
            assert (page.move_amount.minimum(), page.move_amount.maximum(), page.move_amount.value()) == (1, 3, 3)
            if partial:
                page.move_amount.setValue(2)
                state(complete=True)
                assert page.move_amount.value() == 2
        else:
            assert page.move_amount.isHidden()
        page.queue_moves.click()
        assert page.tabs.currentWidget() is page.planned
        page.tabs.setCurrentIndex(0)

    said = []
    page.status = said.append
    row = next(i for i, entry in enumerate(model.rows) if entry["name"] == "Echo Drops")
    model.setData(model.index(row, 0), Qt.Checked.value, Qt.CheckStateRole)
    page.destination.setCurrentIndex(page.destination.findData(5))
    assert page.queue_moves.isEnabled()
    page.queue_moves.click()
    assert said[-1] == "That item is already in Satchel."
    assert page.tabs.currentIndex() == 0
    assert not ctx.planned_moves.store.rows(page.move_owner)
    assert not page.queue_moves.isEnabled()

    queue("Echo Drops", 7)
    queue("Nexus Cape", 11)
    page.tabs.setCurrentWidget(page.planned)
    assert anywhere.run.isEnabled()
    assert not mog.run.isEnabled()
    before = len(bridge.out)
    state(open=True)
    assert anywhere.run.isEnabled() and mog.run.isEnabled()
    assert mog.run.text() == "Run these moves"
    assert len(bridge.out) == before
    state()
    assert not mog.run.isEnabled()
    assert mog.run.text() == "Go to your Mog House to run these"
    assert len(bridge.out) == before

    anywhere.run.click()
    command, target = bridge.out[-1]
    scan, challenge, session, token = command.split("|")
    assert (scan, challenge, session, target) == ("SCAN", nonce, "game", 50001)
    state(complete=True, move_scan_token=token)
    assert bridge.out[-1] == (f"MOVE_START|game|{nonce}|1|Alice|28|4151|5|7|{2 if partial else 3}|-|3", 50001)
    bridge._handle_datagram(json.dumps({
        "type": "MOVE_RESULT", "session_id": "game", "challenge": nonce, "listen_port": 50001,
        "job_id": "1", "revision": 2, "character": "Alice", "server": 28,
        "status": "moved", "last_confirmed_bag": 7, "message": "Moved to Case.",
    }).encode())
    assert anywhere.report.text() == "1 moved, 0 skipped."
    assert anywhere.table.model_.rows[0]["status"] == "Done"
    anywhere.clear.click()
    assert not anywhere.table.model_.rows
    mog.table.selectRow(0)
    mog.remove.click()
    assert not mog.table.model_.rows


def test_inventory_freshness_names_characters_with_different_scan_ages(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("VN_DATA_DIR", str(tmp_path))
    now = 4_000_000
    monkeypatch.setattr("vanadiel_nexus.ui.pages.inventory.time.time", lambda: now)
    ctx = register_for_disposal(AppContext("test"))
    ctx.inventory_snapshot = {"Alice": [], "Betty": [], "Cora": []}
    ctx.settings.set("inventory_updated", {"ALICE": now, "Betty": now - 38 * 86400, "Cora": now - 38 * 86400})
    page = InventoryPage(ctx)
    qtbot.addWidget(page)
    assert page._updated_text("All characters") == " · Alice updated just now · Betty, Cora updated 38 days ago"
    assert page._updated_text("Betty") == " · updated from the game 38 days ago"
