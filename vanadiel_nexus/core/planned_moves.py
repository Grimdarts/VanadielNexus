"""Saved inventory moves and a one-at-a-time runner for the verified addon bridge."""
from collections import Counter
from dataclasses import asdict, dataclass, replace
import os
import re
import secrets
from uuid import uuid4

from PySide6.QtCore import QObject, QTimer, Signal

from ..bridge.udp import character_key
from .jsonfile import read_json, write_json

BAGS = {
    0: "Inventory", 1: "Safe", 2: "Storage", 4: "Locker",
    5: "Satchel", 6: "Sack", 7: "Case", 8: "Wardrobe 1", 9: "Safe 2",
    **{n + 8: f"Wardrobe {n}" for n in range(2, 9)},
}
MOG_BAGS = frozenset({1, 2, 4, 9})
WARDROBES = frozenset(BAGS) - MOG_BAGS - {0, 5, 6, 7}
BAG_IDS = {name: index for index, name in BAGS.items()}
BAG_IDS.update({"Mog Safe 1": 1, "Mog Safe 2": 9, "Mog Storage": 2, "Mog Locker": 4,
                "Mog Satchel": 5, "Mog Sack": 6, "Mog Case": 7})
LISTS = ("anywhere", "mog_house")
FINISHED = ("done", "skipped")
COPY = re.compile(r"-|[0-9a-f]{48}")
BAGS_LOADING = "Wait for your bags to finish loading."
RESCAN = "Refresh from game and check where the last move ended before running more moves."
# Skip reasons for a move the game never confirmed (the addon's unconfirmed lines, or the app timing out).
UNCONFIRMED = ("did not confirm the transfer", "still loading after the zone", "didn't confirm where")


def owner_key(name, server):
    if name and type(server) is int and server > 0:
        return f"{server}:{name.strip().casefold()}"
    return None


@dataclass(frozen=True)
class Move:
    id: str
    item_id: int
    name: str
    count: int
    from_bag: int
    to_bag: int
    copy: str
    status: str = "waiting"
    reason: str = ""
    stack_count: int | None = None
    stack_index: int = 0

    @property
    def list(self):
        return "mog_house" if MOG_BAGS.intersection((self.from_bag, self.to_bag)) else "anywhere"

    @property
    def source(self):
        return self.item_id, self.from_bag, self.copy

    @property
    def selection(self):
        return (*self.source, self.stack_count, self.stack_index)

    @property
    def valid(self):
        return (isinstance(self.id, str) and bool(self.id)
                and type(self.item_id) is int and 1 <= self.item_id <= 65535
                and isinstance(self.name, str) and bool(self.name)
                and type(self.count) is int and 1 <= self.count <= 99
                and type(self.from_bag) is int and self.from_bag in BAGS
                and type(self.to_bag) is int and self.to_bag in BAGS and self.from_bag != self.to_bag
                and isinstance(self.copy, str) and COPY.fullmatch(self.copy)
                and self.status in ("waiting", "ready", "moving", *FINISHED)
                and isinstance(self.reason, str)
                and (self.stack_count is None or
                     (self.copy == "-" and type(self.stack_count) is int
                      and self.count <= self.stack_count <= 99))
                and type(self.stack_index) is int and self.stack_index >= 0)

    @classmethod
    def from_inventory(cls, item, to_bag, *, stack_index=0, count=None):
        row = cls(uuid4().hex, item.get("item_id"), item.get("name"), item.get("count"),
                  BAG_IDS.get(item.get("bag")), to_bag, item.get("move_copy"))
        stack = item.get("move_stack")
        if not row.valid or type(stack) is not int or not row.count <= stack <= 99:
            return None
        if count is not None and (stack == 1 or row.copy != "-"
                                  or type(count) is not int or not 1 <= count <= row.count):
            return None
        if stack > 1 and row.copy == "-":
            return replace(row, count=row.count if count is None else count,
                           stack_count=row.count, stack_index=stack_index)
        return row


class MoveStore:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "planned_moves.json")
        data = read_json(self.path, validator=lambda value: isinstance(value, dict)) or {}
        self.characters = {}
        for owner, lists in data.items():
            if not isinstance(lists, dict):
                continue
            rows = []
            for group in LISTS:
                saved = lists.get(group)
                if not isinstance(saved, list):
                    continue
                for fields in saved:
                    try:
                        row = Move(**fields)
                    except TypeError:
                        continue
                    if row.valid:
                        if row.status == "moving":
                            row = replace(row, status="skipped", reason="The app closed during this move. " + RESCAN)
                        rows.append(row)
            self.characters[owner] = rows

    def rows(self, owner, group=None):
        return tuple(row for row in self.characters.get(owner, ()) if group is None or row.list == group)

    def save(self, owner, rows):
        updated = self.characters | {owner: list(rows)}
        data = {key: {group: [asdict(row) for row in moves if row.list == group] for group in LISTS}
                for key, moves in updated.items()}
        write_json(self.path, data)
        self.characters = updated

    def add(self, owner, moves):
        rows = list(self.rows(owner))
        pending = {row.selection for row in rows if row.status not in FINISHED}
        added = 0
        for row in moves:
            if row and row.valid and row.selection not in pending:
                rows.append(row)
                pending.add(row.selection)
                added += 1
        if added:
            self.save(owner, rows)
        return added


def source_items(move, state):
    return [item for item in state["inventory"]
            if (item.get("item_id"), BAG_IDS.get(item.get("bag")), item.get("move_copy")) == move.source]


def check_move(move, state):
    """Explain a reason to skip using a complete scan. The addon rechecks at execution."""
    capacity = state.get("move_capacity", {})

    def check_bag(bag):
        info = capacity.get(str(bag), {})
        label = BAGS[bag]
        if not info:
            return f"Couldn't check {label}."
        if info["max"] == 0 and bag not in MOG_BAGS:
            return f"You don't have {label} yet."
        if not info["enabled"]:
            if bag in MOG_BAGS:
                return f"{label} only opens in your Mog House."
            return f"{label} isn't available."
        if info["max"] == 0:
            return f"{label} isn't available."
        return ""

    reason = check_bag(move.from_bag) or check_bag(move.to_bag)
    if reason:
        return reason
    matches = source_items(move, state)
    if not matches:
        return f"{move.name} is no longer in your {BAGS[move.from_bag]}."
    if move.stack_count is not None:
        if len(matches) > 1 and state.get("move_stack_selection") is not True:
            return "Update the Nexus addon to choose between stacks in the same bag."
        matches = [item for item in matches if item["count"] == move.stack_count]
        if not matches:
            return f"The selected stack of {move.name} changed."
        # Equal-sized stacks are interchangeable. Prefer one that can be moved.
        item = next((item for item in matches if not any(item.get(flag) for flag in
                     ("move_bazaar", "move_equipped", "move_busy"))), matches[0])
    elif len(matches) != 1:
        return f"More than one matching copy of {move.name} is in your {BAGS[move.from_bag]}."
    else:
        item = matches[0]
    if item["count"] < move.count:
        return f"There aren't enough of {move.name} in your {BAGS[move.from_bag]}."
    if item.get("move_bazaar"):
        return f"Can't move {move.name} while it's in your bazaar."
    if item.get("move_equipped"):
        return f"Can't move {move.name}: you're wearing it."
    if item.get("move_busy"):
        return f"Can't move {move.name} while it's in use."
    if move.to_bag in WARDROBES and not item.get("move_gear"):
        return "Wardrobes only hold gear."
    if capacity[str(move.to_bag)]["free"] == 0:
        return f"{BAGS[move.to_bag]} is full."
    if (state.get("move_via_inventory") is True and move.from_bag and move.to_bag
            and capacity.get("0", {}).get("free") == 0):
        return "Inventory is full: free one slot so items can pass through."
    return ""


class PlannedMoves(QObject):
    changed = Signal()
    RETRY_MS = 1000

    def __init__(self, bridge, data_dir, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.store = MoveStore(data_dir)
        self.owner = None
        self.session = None
        self.group = None
        self.current = None
        self.job_id = 0
        self.serial = 0
        self.scan_token = None
        self.rescan_session = None
        self.rescan_token = None
        self.uncertain_owner = None
        self.stopping = ""
        self.waited = 0
        self.acknowledged = False
        self.reports = {}
        self.timer = QTimer(self, interval=self.RETRY_MS)
        self.timer.timeout.connect(self._retry)
        bridge.state_received.connect(self._on_state)
        bridge.connection_changed.connect(self._on_connection)
        bridge.sessions_changed.connect(self._on_connection)
        bridge.move_message.connect(self._on_result)

    @property
    def active_owner(self):
        key = character_key(self.bridge.state)
        return owner_key(*key) if self.bridge.active_move_session and key else None

    def unavailable(self, group, owner):
        state = self.bridge.state
        if group == "mog_house" and state.get("mog_house_bags_open") is not True:
            return "Go to your Mog House to run these"
        if not self.bridge.connected or not self.bridge.active_move_session or owner != self.active_owner:
            return "Connect this character to run these"
        if state.get("move_bags_loaded") is not True or "inventory" not in state:
            return "Wait for your bags to load"
        if owner == self.uncertain_owner:
            return "Refresh from game to run more moves"
        return ""

    def start(self, group, owner):
        if self.group or group not in LISTS or not owner or self.unavailable(group, owner):
            return False
        self.queue = [row for row in self.store.rows(owner, group) if row.status not in FINISHED]
        if not self.queue:
            return False
        self.owner, self.group = owner, group
        self.session = self.bridge.active_move_session
        self.zone = self.bridge.state.get("move_zone")
        self.zone_name = self.bridge.state.get("zone_name")
        self.stopping = ""
        self.moved = 0
        self.skips = Counter()
        self.notes = []
        self.reports.pop((owner, group), None)
        self._scan_next()
        return True

    def stop(self, reason="Stopped."):
        if not self.group or self.stopping:
            return
        self.stopping = reason
        if self.current is None:
            self._finish()
        else:
            self.bridge.send_inventory_move(self.session, "MOVE_CANCEL", self.job_id)
            self.changed.emit()

    def refresh_bags(self):
        if self.uncertain_owner and self.uncertain_owner == self.active_owner:
            self.rescan_session = self.bridge.active_move_session
            self.rescan_token = secrets.token_hex(8)
            self.bridge.request_move_scan(self.rescan_session, self.rescan_token)
        else:
            self.bridge.request_scan()

    def _scan_next(self):
        if not self.queue or self.stopping:
            self._finish()
            return
        self.scan_token = secrets.token_hex(8)
        self.waited = 0
        self.timer.start()
        self.bridge.request_move_scan(self.session, self.scan_token)
        self.changed.emit()

    def _on_connection(self, *_args):
        if self.group and self.session != self.bridge.active_move_session:
            self.stop("The game connection changed. The run stopped.")
        self.changed.emit()

    def _on_state(self, state):
        if (self.rescan_token and state.get("move_scan_token") == self.rescan_token
                and state.get("snapshot_complete") is True
                and self.bridge.active_move_session == self.rescan_session):
            self.uncertain_owner = self.rescan_token = self.rescan_session = None
        if not self.group:
            self._recover_loading_skips(state)
            self.changed.emit()
            return
        if self.bridge.active_move_session != self.session:
            self.stop("The game connection changed. The run stopped.")
        elif (state.get("move_zone") != self.zone or state.get("move_bags_loaded") is not True
              or (self.zone_name not in (None, "Unknown")
                  and state.get("zone_name") not in (None, "Unknown", self.zone_name))):
            self.stop("Zone changed. The run stopped.")
        elif self.group == "mog_house" and state.get("mog_house_bags_open") is not True:
            self.stop("The Mog House bags closed. The run stopped.")
        elif (self.scan_token and state.get("move_scan_token") == self.scan_token
              and state.get("snapshot_complete") is True):
            self._checked_scan(state)
        self.changed.emit()

    def _recover_loading_skips(self, state):
        owner = self.active_owner
        if (not owner or state.get("move_bags_loaded") is not True
                or state.get("snapshot_complete") is not True or "inventory" not in state):
            return
        capacity = state.get("move_capacity", {})
        rows = list(self.store.rows(owner))
        changed = False
        for index, row in enumerate(rows):
            if (row.status == "skipped" and row.copy != "-"
                    and any(text in row.reason for text in UNCONFIRMED)):
                # I25: one exact copy that a fresh scan shows only in the destination did move.
                arrived = [i for i in state["inventory"]
                           if (i.get("item_id"), BAG_IDS.get(i.get("bag")), i.get("move_copy"))
                           == (row.item_id, row.to_bag, row.copy)]
                if len(arrived) == 1 and not source_items(row, state):
                    rows[index] = replace(row, status="done", reason=f"Found in {BAGS[row.to_bag]} on the next scan.")
                    changed = True
                continue
            bag = capacity.get(str(row.from_bag), {})
            if row.status != "skipped" or row.reason != BAGS_LOADING or bag.get("enabled") is not True:
                continue
            matches = source_items(row, state)
            if row.stack_count is not None:
                present = any(item["count"] == row.stack_count for item in matches)
            else:
                present = len(matches) == 1 and matches[0]["count"] >= row.count
            if present:
                rows[index] = replace(row, status="ready", reason="Still in its bag. Run to try again.")
            else:
                rows[index] = replace(row, reason="The selected item or stack is no longer in its original bag.")
            changed = True
        if changed:
            self.store.save(owner, rows)

    def _checked_scan(self, state):
        self.scan_token = None
        row = self.queue.pop(0)
        reason = check_move(row, state)
        if reason:
            self._save_status(row, "skipped", reason)
            self.skips[reason] += 1
            self._scan_next()
            return
        self.serial = max(self.serial, state["move_last_job_id"]) + 1
        self._save_status(row, "moving")
        self.current = row
        self.stack_selection = row.stack_count is not None and state.get("move_stack_selection") is True
        self.job_id = self.serial
        self.waited = 0
        self.acknowledged = False
        self._send_start()

    def _send_start(self):
        row = self.current
        stack = (row.stack_count,) if self.stack_selection else ()
        self.bridge.send_inventory_move(self.session, "MOVE_START", self.job_id,
                                        row.item_id, row.from_bag, row.to_bag, row.count, row.copy, *stack)

    def _save_status(self, move, status, reason=""):
        self.store.save(self.owner, [replace(row, status=status, reason=reason) if row.id == move.id else row
                                     for row in self.store.rows(self.owner)])

    def _on_result(self, result):
        row = self.current
        if (row is None or result.get("session_id") != self.session
                or result.get("job_id") != str(self.job_id)):
            return
        self.acknowledged = True
        if result.get("type") != "MOVE_RESULT":
            return
        status = result.get("status")
        reason = result.get("message") or "The game didn't finish this move."
        if status in ("unconfirmed", "uncertain_session") or status not in (
                "moved", "merge_unconfirmed", "skipped", "stopped"):
            self._pause(reason)
            return
        if status in ("moved", "merge_unconfirmed"):
            self._save_status(row, "done", reason if status == "merge_unconfirmed" else "")
            self.moved += 1
            if status == "merge_unconfirmed":
                self.notes.append(reason)
        elif status == "stopped" and result.get("last_confirmed_bag") == row.from_bag:
            self._save_status(row, "waiting")
        else:
            self._save_status(row, "skipped", reason)
            self.skips[reason] += 1
        loading_skip = status == "skipped" and reason == BAGS_LOADING
        if status == "stopped" or "Zone changed" in reason or loading_skip:
            self.stopping = self.stopping or reason
        owner, session = self.owner, self.session
        self.current = None
        self._scan_next()
        if (loading_skip and self.active_owner == owner and self.bridge.active_move_session == session
                and self.bridge.state.get("move_bags_loaded") is True):
            # If the loaded snapshot beat the result, ask for another one.
            self.bridge.request_move_scan(session, secrets.token_hex(8))

    def _pause(self, reason):
        self._save_status(self.current, "skipped", reason)
        self.skips[reason] += 1
        self.uncertain_owner = self.owner
        self.stopping = RESCAN
        self._finish()

    def _retry(self):
        self.waited += 1
        if self.current is None:
            if self.waited >= 8:
                self.stopping = "Couldn't refresh your bags. Try again when they have loaded."
                self._finish()
            else:
                self.bridge.request_move_scan(self.session, self.scan_token)
        elif self.waited >= 25:
            self._pause("The game didn't confirm where this item ended up.")
        elif self.stopping:
            self.bridge.send_inventory_move(self.session, "MOVE_CANCEL", self.job_id)
        elif self.acknowledged:
            self.bridge.send_inventory_move(self.session, "MOVE_STATUS", self.job_id)
        else:
            self._send_start()  # same ID, which the addon treats as a status replay

    def _finish(self):
        self.timer.stop()
        summary = f"{self.moved} moved, {sum(self.skips.values())} skipped"
        if self.skips:
            summary += ": " + " ".join(r if r.endswith(".") else r + "." for r in self.skips)
        else:
            summary += "."
        self.reports[(self.owner, self.group)] = " ".join(filter(None, [summary, *self.notes, self.stopping]))
        self.owner = self.session = self.group = self.current = self.scan_token = None
        self.changed.emit()
