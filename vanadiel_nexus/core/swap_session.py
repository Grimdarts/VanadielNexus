"""Staged gear swaps on top of one set, with pinned physical copies (plan A4, tasks T3/T6).

Pure and Qt-free. The baseline is a `Selection` (as `equipment_analysis.declared_selection` builds it).
`effective_slots()` returns the baseline with the staged swaps laid over it, in the same shape, ready for
`equipment_effects.evaluate`, which allocates copies through `equipment_matching.allocate_requirements`,
the only matcher. A pinned swap becomes an exact requirement (identical augments, rank, path) plus a bag
binding, so the matcher can only give that slot a copy identical to the one the player picked.

Rules (design): one physical copy can't fill two slots; a second swap into a slot replaces the first;
removing a swap restores the original; undo walks back in reverse order; planned (unowned) pieces are
allowed and marked planning-only; a new snapshot revalidates pins ("copy no longer found"); after an
apply, `rebase()` makes the applied swap the baseline, keeps the others staged and resets undo.
"""
from dataclasses import dataclass, replace

from .equipment_analysis import Selection
from .equipment_matching import (SLOTS, canonical_slot, identity, observed_rank_path, requirements_match,
                                 split_augments)

LOST = 'Copy no longer found'


class SwapRefused(ValueError):
    """A swap that can't be staged; the message is plain text for the player."""


@dataclass(frozen=True)
class CopyRef:
    """One physical copy, as seen in one server-tagged inventory snapshot."""
    character: str
    server: int
    snapshot_time: float
    item_id: int
    bag_id: object          # int from the verified bag mapping, or None when unmapped
    bag: str
    augments: tuple
    rank: object = None
    path: str = ''

    @classmethod
    def from_row(cls, row, character, server, snapshot_time):
        rank, path = observed_rank_path(row)   # the same reading requirements_match uses
        return cls(character, server, snapshot_time, row.get('item_id'), row.get('bag_id'),
                   str(row.get('bag') or ''), tuple(split_augments(row.get('augments') or ())),
                   rank, str(path or ''))

    def requirements(self) -> dict:
        req = {'augments': list(self.augments), 'exact': True, 'rank': self.rank, 'path': self.path}
        if self.bag_id is not None:
            req['bag_id'] = self.bag_id
        return req

    def key(self) -> tuple:
        bag = self.bag_id if self.bag_id is not None else ('bag', identity(self.bag))
        return (self.item_id, bag, tuple(sorted(identity(a) for a in self.augments)), self.rank,
                identity(self.path))

    def matches(self, row) -> bool:
        return (row.get('item_id') == self.item_id and requirements_match(self.requirements(), row)
                and (self.bag_id is not None or identity(row.get('bag')) == identity(self.bag)))


@dataclass(frozen=True)
class Swap:
    slot: str
    item_id: int
    name: str
    pin: object = None      # CopyRef, or None for a planned (unowned) piece
    lost: bool = False
    written: object = None  # (augments, bag_id) the copy text wrote (D39); None = augments of the pin, no bag

    def wrote(self) -> tuple:
        """What the copied Lua says for this swap: (sorted augment identities, bag_id or None)."""
        augments, bag_id = self.written if self.written is not None else (
            self.pin.augments if self.pin is not None else (), None)
        return tuple(sorted(identity(a) for a in augments)), bag_id

    @property
    def planning_only(self) -> bool:
        return self.pin is None


class SwapSession:
    def __init__(self, baseline: Selection, character: str, server: int, snapshot_time: float, inventory):
        self.baseline = baseline
        self.character = character
        self.server = server
        self.snapshot_time = snapshot_time
        self.inventory = list(inventory)
        self.swaps = {}
        self._history = []      # (slot, swap before the change or None)
        self.dual_wield = False  # "I can dual wield" for this set's tally (D37)

    # --- copy accounting ----------------------------------------------------
    def _units(self, pin: CopyRef) -> int:
        return sum(r.get('count', 1) for r in self.inventory
                   if identity(r.get('character_key')) == identity(self.character) and pin.matches(r))

    def _pins_using(self, pin: CopyRef, skip_slot=None) -> int:
        return sum(1 for s in self.swaps.values()
                   if s.slot != skip_slot and s.pin is not None and not s.lost and s.pin.key() == pin.key())

    def _same_snapshot(self, character, server, snapshot_time) -> bool:
        return (identity(character) == identity(self.character) and server == self.server
                and snapshot_time == self.snapshot_time)

    # --- staging --------------------------------------------------------------
    def stage(self, slot: str, item_id: int, name: str, pin=None) -> Swap:
        try:
            slot = canonical_slot(slot)
        except ValueError as e:
            raise SwapRefused(str(e)) from None
        if pin is not None:
            if not self._same_snapshot(pin.character, pin.server, pin.snapshot_time):
                raise SwapRefused('That copy is from a different inventory snapshot. Pick it again.')
            if pin.item_id != item_id:
                raise SwapRefused('That copy is a different item.')
            available = self._units(pin)
            if available == 0:
                raise SwapRefused('That copy is not in the current inventory snapshot.')
            if self._pins_using(pin, skip_slot=slot) >= available:
                raise SwapRefused('That copy is already swapped into another slot.')
        swap = Swap(slot, item_id, name, pin)
        self._history.append((slot, self.swaps.get(slot)))
        self.swaps[slot] = swap
        return swap

    def unstage(self, slot: str) -> None:
        slot = canonical_slot(slot)
        if slot in self.swaps:
            self._history.append((slot, self.swaps.pop(slot)))

    def can_undo(self) -> bool:
        return bool(self._history)

    def undo(self) -> None:
        if not self._history:
            return
        slot, previous = self._history.pop()
        if previous is None:
            self.swaps.pop(slot, None)
        else:
            self.swaps[slot] = self._refreshed(previous)

    def has_planned(self) -> bool:
        return any(s.planning_only for s in self.swaps.values())

    # --- evaluation input -------------------------------------------------------
    def effective_slots(self, baseline: Selection = None) -> Selection:
        """The baseline with the staged swaps laid over it. `baseline` overrides the session's own (the
        tally passes the set as just read, so a session created before its first read still overlays right)."""
        baseline = self.baseline if baseline is None else baseline
        records = {r['slot']: r for r in baseline.slots}
        for slot, swap in self.swaps.items():
            if swap.lost:
                records[slot] = {'slot': slot, 'state': 'unknown', 'diagnostic': LOST}
            else:
                records[slot] = {'slot': slot, 'state': 'selected', 'item_id': swap.item_id,
                                 'requirements': swap.pin.requirements() if swap.pin else {}}
        bindings = [b for b in baseline.bindings if b['slot'] not in self.swaps]
        bindings += [{'slot': s.slot, 'bag_id': s.pin.bag_id} for s in self.swaps.values()
                     if s.pin is not None and not s.lost and s.pin.bag_id is not None]
        ordered = [records[s] for s in SLOTS if s in records]
        return Selection(tuple(ordered), tuple(bindings), baseline.diagnostics)

    # --- snapshot changes -------------------------------------------------------
    def _refreshed(self, swap: Swap) -> Swap:
        """A swap brought back by undo is checked against the snapshot the session holds now."""
        if swap.pin is None or swap.pin.snapshot_time == self.snapshot_time:
            return swap
        pin = replace(swap.pin, snapshot_time=self.snapshot_time)
        ok = (identity(swap.pin.character) == identity(self.character)
              and swap.pin.server == self.server and self._pins_using(pin, swap.slot) < self._units(pin))
        return replace(swap, pin=pin, lost=not ok)

    def revalidate(self, character: str, server: int, snapshot_time: float, inventory) -> None:
        """A new inventory snapshot arrived: re-find every pinned copy; unmatched pins become lost."""
        same_owner = identity(character) == identity(self.character) and server == self.server
        if not same_owner:
            self.swaps = {k: (replace(s, lost=True) if s.pin is not None else s) for k, s in self.swaps.items()}
            return
        self.snapshot_time = snapshot_time
        self.inventory = list(inventory)
        old, self.swaps = self.swaps, {}
        for slot, swap in old.items():
            if swap.pin is None:
                self.swaps[slot] = swap
                continue
            pin = replace(swap.pin, snapshot_time=snapshot_time)
            lost = self._pins_using(pin) >= self._units(pin)   # a copy that came back is found again
            self.swaps[slot] = replace(swap, pin=pin, lost=lost)

    def record_copy(self, slot: str, augments, bag_id=None) -> None:
        """Remember what the copy text wrote for this swap (augments, and the bag when `bag=` was added)."""
        slot = canonical_slot(slot)
        if slot in self.swaps:
            self.swaps[slot] = replace(self.swaps[slot], written=(tuple(split_augments(augments)), bag_id))

    def _satisfied(self, swap: Swap, records: dict, bindings: dict) -> bool:
        record = records.get(swap.slot)
        if not record or record.get('state') != 'selected' or record.get('item_id') != swap.item_id:
            return False
        if swap.planning_only:
            return True                     # a planned swap clears on the item alone (D39)
        augments, bag_id = swap.wrote()     # rank and path can't be written in Lua, so never compared
        lua_augments = tuple(sorted(identity(a) for a in (record.get('requirements') or {}).get('augments', ())))
        return lua_augments == augments and bindings.get(swap.slot) == bag_id

    def rebaseline(self, new_baseline: Selection, snapshot_time: float, inventory) -> list:
        """Every re-read of this set (D38): new baseline, pins re-found, swaps now in the Lua dropped for good.

        The remaining swaps keep their undo history; a dropped swap's history goes with it, so Undo never
        re-stages it. Returns the dropped slots ("now in your Lua").
        """
        records = {r['slot']: r for r in new_baseline.slots}
        bindings = {b['slot']: b['bag_id'] for b in new_baseline.bindings}
        dropped = [slot for slot, swap in self.swaps.items() if self._satisfied(swap, records, bindings)]
        for slot in dropped:
            del self.swaps[slot]
        self._history = [entry for entry in self._history if entry[0] not in dropped]
        self.baseline = new_baseline
        self.revalidate(self.character, self.server, snapshot_time, inventory)
        return dropped

    def rebase(self, applied_slot: str, new_baseline: Selection, snapshot_time: float, inventory) -> None:
        """After a successful apply: the applied swap is now in the file (the re-read baseline)."""
        slot = canonical_slot(applied_slot)
        if slot not in self.swaps:
            raise SwapRefused(f'No staged swap in {slot} to apply.')
        del self.swaps[slot]
        self.baseline = new_baseline
        self.revalidate(self.character, self.server, snapshot_time, inventory)
        self._history = []
