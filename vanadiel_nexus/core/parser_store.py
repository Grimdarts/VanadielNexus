"""Latest combat snapshot and bounded DPS samples for the current parse."""
from collections import deque
from copy import deepcopy
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class DpsSample:
    active_seconds: float
    party_dps: float
    player_dps: tuple[tuple[int, float], ...]


class ParserStore:
    def __init__(self, max_samples=1800):
        self._latest = None
        self._samples = deque(maxlen=max_samples)
        self._sample_totals = {}

    @property
    def latest(self):
        return deepcopy(self._latest)

    @property
    def samples(self):
        return tuple(self._samples)

    def clear(self):
        self._latest = None
        self._samples.clear()
        self._sample_totals = {}

    def update(self, snapshot):
        if not isinstance(snapshot, dict) or type(snapshot.get("version")) is not int or snapshot["version"] != 1:
            return False
        elapsed = snapshot.get("active_seconds")
        run_id = snapshot.get("run_id")
        rows = snapshot.get("players")
        if (type(elapsed) not in (int, float) or not 0 <= elapsed < float("inf")
                or type(run_id) is not int or run_id < 0 or not isinstance(rows, list)
                or snapshot.get("mode") not in ("stopped", "running", "auto_paused", "paused")):
            return False
        totals = {}
        for row in rows:
            if not isinstance(row, dict):
                return False
            player_id, damage = row.get("id"), row.get("total_damage")
            if (type(player_id) is not int or player_id <= 0 or player_id in totals
                    or not isinstance(row.get("name"), str)
                    or type(damage) not in (int, float) or not 0 <= damage < float("inf")):
                return False
            totals[player_id] = damage
        previous = self._latest
        if previous is None or previous["run_id"] != run_id:
            self._samples.clear()
            self._sample_totals = {}
            previous = None
        delta = elapsed - (previous["active_seconds"] if previous else 0)
        if delta < 0 or self._latest == snapshot:
            return False
        if delta > 0:
            rates = tuple((player_id, (damage - self._sample_totals.get(player_id, 0)) / delta)
                          for player_id, damage in sorted(totals.items()))
            party_dps = sum(rate for _, rate in rates)
            if isfinite(party_dps) and all(isfinite(rate) for _, rate in rates):
                self._samples.append(DpsSample(elapsed, party_dps, rates))
            self._sample_totals = totals
        self._latest = deepcopy(snapshot)
        return True
