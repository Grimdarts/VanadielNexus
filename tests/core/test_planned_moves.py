import pytest

from PySide6.QtCore import QObject, Signal

from vanadiel_nexus.core.planned_moves import Move, MoveStore, PlannedMoves


OWNER = "28:alice"


def item(item_id=10, bag="Mog Satchel", **fields):
    return {"item_id": item_id, "name": "Echo Drops", "count": 3, "bag": bag,
            "move_copy": "-", "move_stack": 12} | fields


class FakeBridge(QObject):
    state_received = Signal(dict)
    connection_changed = Signal(bool)
    sessions_changed = Signal()
    move_message = Signal(dict)

    def __init__(self):
        super().__init__()
        self.connected = True
        self.active_move_session = "game"
        self.state = {"player_name": "Alice", "server": 28, "move_bags_loaded": True,
                      "move_zone": 0, "mog_house_bags_open": False, "snapshot_complete": True,
                      "move_last_job_id": 5, "inventory": [item(), item(11), item(12)],
                      "move_capacity": {str(n): {"max": 80, "free": 10, "enabled": True}
                                        for n in (0, 1, 5, 6, 7, 11)}}
        self.scans = []
        self.requests = []

    def request_move_scan(self, session, token):
        self.scans.append((session, token))

    def scan(self):
        self.publish(move_scan_token=self.scans[-1][1])

    def publish(self, **fields):
        self.state |= fields
        self.state_received.emit(self.state)

    def send_inventory_move(self, *parts):
        self.requests.append(parts)

    def result(self, status="moved", **fields):
        job = next(args[2] for args in reversed(self.requests) if args[1] == "MOVE_START")
        self.move_message.emit({"type": "MOVE_RESULT", "session_id": "game", "job_id": str(job),
                                "status": status, "last_confirmed_bag": 7} | fields)


def make_runner(tmp_path):
    runner = PlannedMoves(FakeBridge(), tmp_path)
    runner.store.add(OWNER, [Move.from_inventory(item(i), 7) for i in range(10, 13)])
    return runner, runner.bridge


def test_move_lists_and_save_load_round_trip(tmp_path):
    store = MoveStore(tmp_path)
    field = Move.from_inventory(item(), 7)
    mog = Move.from_inventory(item(55, "Mog Safe 1", move_copy="ab" * 24, move_stack=1,
                                   count=1), 11)
    assert store.add(OWNER, [field, mog, field]) == 2
    store.add("29:alice", [field])
    loaded = MoveStore(tmp_path)
    assert loaded.rows(OWNER, "anywhere") == (field,)
    assert loaded.rows(OWNER, "mog_house") == (mog,)
    assert loaded.rows("29:alice") == (field,)
    assert mog.copy == "ab" * 24


@pytest.mark.parametrize("amount", [0, 4, 1.5, True])
def test_rejects_counts_outside_the_selected_stack(amount):
    assert Move.from_inventory(item(), 7, count=amount) is None


def test_runner_waits_for_verified_results_and_fresh_scans(qtbot, tmp_path):
    runner, bridge = make_runner(tmp_path)
    assert runner.start("anywhere", OWNER)
    assert not bridge.requests
    bridge.publish()  # Unsolicited snapshot cannot satisfy this request.
    assert not bridge.requests
    bridge.scan()
    assert bridge.requests == [("game", "MOVE_START", 6, 10, 5, 7, 3, "-")]
    bridge.result(session_id="other")
    bridge.result(job_id="7")
    assert len(bridge.requests) == 1
    for expected in (11, 12):
        scans = len(bridge.scans)
        bridge.result()
        assert len(bridge.scans) == scans + 1
        assert len(bridge.requests) == expected - 10
        bridge.scan()
        assert bridge.requests[-1][3] == expected
    bridge.result()
    assert runner.group is None
    assert runner.reports[OWNER, "anywhere"] == "3 moved, 0 skipped."
    assert [m.status for m in runner.store.rows(OWNER)] == ["done"] * 3


def test_stop_before_dispatch_and_during_move(qtbot, tmp_path):
    runner, bridge = make_runner(tmp_path)
    runner.start("anywhere", OWNER)
    runner.stop()
    bridge.scan()
    assert not bridge.requests
    runner.start("anywhere", OWNER)
    bridge.scan()
    runner.stop()
    assert bridge.requests[-1] == ("game", "MOVE_CANCEL", 6)
    bridge.result()
    assert runner.reports[OWNER, "anywhere"] == "1 moved, 0 skipped. Stopped."
    assert [m.status for m in runner.store.rows(OWNER)] == ["done", "waiting", "waiting"]


def test_full_target_and_worn_item_skip_then_next_move_runs(qtbot, tmp_path):
    runner, bridge = make_runner(tmp_path)
    runner.start("anywhere", OWNER)
    bridge.state["move_capacity"]["7"]["free"] = 0
    bridge.scan()
    bridge.state["move_capacity"]["7"]["free"] = 1
    bridge.state["inventory"][1]["move_equipped"] = True
    bridge.scan()
    bridge.scan()
    assert [request[3] for request in bridge.requests] == [12]
    bridge.result()
    assert runner.reports[OWNER, "anywhere"] == (
        "1 moved, 2 skipped: Case is full. Can't move Echo Drops: you're wearing it."
    )


def test_mog_house_refuses_to_run_outside_and_never_starts_itself(qtbot, tmp_path):
    runner, bridge = make_runner(tmp_path)
    safe = item(bag="Mog Safe 1")
    runner.store.add(OWNER, [Move.from_inventory(safe, 6)])
    assert not runner.start("mog_house", OWNER)
    bridge.publish(mog_house_bags_open=True, inventory=[safe])
    assert not bridge.scans
    assert runner.start("mog_house", OWNER)
    bridge.scan()
    assert bridge.requests[-1][3:] == (10, 1, 6, 3, "-")
    bridge.result()


def test_uncertain_result_requires_an_explicit_fresh_scan(qtbot, tmp_path):
    runner, bridge = make_runner(tmp_path)
    runner.start("anywhere", OWNER)
    bridge.scan()
    bridge.result("uncertain_session", message="Zone changed before the move was confirmed.")
    assert runner.group is None
    assert "Refresh from game" in runner.reports[OWNER, "anywhere"]
    bridge.scan()  # Stale or automatic snapshot is insufficient.
    assert not runner.start("anywhere", OWNER)
    runner.refresh_bags()
    bridge.scan()
    assert runner.start("anywhere", OWNER)
    bridge.scan()
    assert bridge.requests[-1][3] == 11
    bridge.result()


def test_zone_change_after_dispatch_stops_queue_but_counts_arrival(qtbot, tmp_path):
    runner, bridge = make_runner(tmp_path)
    runner.start("anywhere", OWNER)
    bridge.scan()
    bridge.publish(move_zone=1, move_bags_loaded=False)
    assert bridge.requests[-1][1] == "MOVE_CANCEL"
    bridge.publish(move_bags_loaded=True)
    bridge.result(message="Moved to Case. Zone changed. The move stopped.")
    assert runner.reports[OWNER, "anywhere"] == "1 moved, 0 skipped. Zone changed. The run stopped."
    assert len(bridge.scans) == 1


@pytest.mark.parametrize("location", ["Mog Satchel", "Mog Case", None])
def test_loading_skip_is_retriable_only_if_the_stack_is_still_in_its_bag(qtbot, tmp_path, location):
    runner, bridge = make_runner(tmp_path)
    runner.start("anywhere", OWNER)
    bridge.scan()
    bridge.publish(move_zone=1, move_bags_loaded=False)
    bridge.result("skipped", last_confirmed_bag=5, message="Wait for your bags to finish loading.")
    assert runner.group is None
    assert runner.store.rows(OWNER)[0].status == "skipped"

    bridge.publish(move_bags_loaded=True, snapshot_complete=False)
    assert runner.store.rows(OWNER)[0].status == "skipped"
    inventory = [item(bag=location)] if location else []
    bridge.publish(snapshot_complete=True, inventory=inventory)
    row = runner.store.rows(OWNER)[0]
    assert len(bridge.requests) == 2  # MOVE_START and MOVE_CANCEL only.
    if location == "Mog Satchel":
        assert row.status == "ready" and "Run to try again" in row.reason
        runner.start("anywhere", OWNER)
        bridge.scan()
        assert bridge.requests[-1][3] == row.item_id
        bridge.result()
        runner.stop()
    else:
        assert row.status == "skipped"
        assert "no longer" in row.reason
        bridge.publish(inventory=[item()])
        assert runner.store.rows(OWNER)[0] == row


def test_retry_reuses_id_and_recovers_lost_terminal_result(qtbot, tmp_path):
    runner, bridge = make_runner(tmp_path)
    runner.start("anywhere", OWNER)
    bridge.scan()
    runner._retry()
    assert bridge.requests[0] == bridge.requests[1]
    bridge.result(type="MOVE_PROGRESS")
    runner._retry()
    assert bridge.requests[-1] == ("game", "MOVE_STATUS", 6)
    bridge.result()
    runner.stop()


CAPE = "01010088db96062000000000000000000000000000000000"


@pytest.mark.parametrize("found, expected", [
    ([("Inventory",)], "done"),                       # arrived, and the old slot is gone
    ([("Inventory",), ("Mog Satchel",)], "skipped"),  # both places: still unclear
    ([("Mog Satchel",)], "skipped"),                  # never moved
])
def test_unconfirmed_copy_found_in_destination_is_marked_done(qtbot, tmp_path, found, expected):
    runner = PlannedMoves(FakeBridge(), tmp_path)
    bridge = runner.bridge
    cape = item(11538, move_copy=CAPE, count=1, move_stack=1)
    runner.store.add(OWNER, [Move.from_inventory(cape, 0)])
    bridge.publish(inventory=[cape])
    runner.start("anywhere", OWNER)
    bridge.scan()
    bridge.publish(move_zone=1, move_bags_loaded=False)
    bridge.result("unconfirmed", message="The game did not confirm the transfer. Check your bags before trying again.")
    assert runner.store.rows(OWNER)[0].status == "skipped"
    bridge.publish(move_bags_loaded=True, inventory=[cape | {"bag": bag} for (bag,) in found])
    row = runner.store.rows(OWNER)[0]
    assert row.status == expected
    if expected == "done":
        assert row.reason == "Found in Inventory on the next scan."
