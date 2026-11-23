"""Live inventory snapshots tagged with the server they came from (plan A3, D1 fix 2).

The name-keyed `inventory_snapshot` stays the display source. This store keeps a separate copy of each
complete live scan per (character, server), so the same character name on two worlds never shares
evidence. Edits to GearSwap files require a snapshot from here; a name-only snapshot (older addon) is
display only and shows as "server unknown".
"""
from copy import deepcopy
from dataclasses import dataclass

from .jsonfile import read_json, write_json

VERSION = 1
REFRESH_IN_GAME = 'Refresh inventory in game (the saved inventory has no server)'


def server_id(value):
    """A positive integer server ID, or None."""
    return value if type(value) is int and value > 0 else None


def _key(character: str, server: int) -> str:
    return f'{character.casefold()}|{server}'


@dataclass(frozen=True)
class ServerSnapshot:
    character: str
    server: int
    updated: float
    items: list


def _valid_entry(entry) -> bool:
    return (isinstance(entry, dict) and isinstance(entry.get('character'), str) and entry['character'].strip()
            and server_id(entry.get('server')) is not None
            and isinstance(entry.get('updated'), (int, float)) and not isinstance(entry.get('updated'), bool)
            and isinstance(entry.get('items'), list))


class ServerSnapshots:
    def __init__(self, path: str):
        self.path = path
        self._snapshots = {}
        self._display = {}
        data = read_json(path)
        if isinstance(data, dict) and data.get('version') == VERSION:
            snaps = data.get('snapshots')
            if isinstance(snaps, dict):
                for entry in snaps.values():
                    if _valid_entry(entry):
                        self._snapshots[_key(entry['character'], entry['server'])] = entry
            display = data.get('display')
            if isinstance(display, dict):
                self._display = {str(k).casefold(): v for k, v in display.items() if server_id(v) is not None}

    def _save(self) -> None:
        write_json(self.path, {'version': VERSION, 'snapshots': self._snapshots, 'display': self._display})

    def record(self, character: str, server: int, items: list, updated: float) -> None:
        if server_id(server) is None or not character.strip():
            raise ValueError('A server-tagged snapshot needs a character name and a positive server ID')
        self._snapshots[_key(character, server)] = {
            'character': character, 'server': server, 'updated': float(updated), 'items': deepcopy(items)}
        self._save()

    def get(self, character: str, server: int):
        entry = self._snapshots.get(_key(character, server)) if server_id(server) is not None else None
        if entry is None:
            return None
        return ServerSnapshot(entry['character'], entry['server'], entry['updated'], deepcopy(entry['items']))

    def scans(self) -> list:
        """(character, server, updated) for every stored scan, without the items."""
        return [(e['character'], e['server'], e['updated']) for e in self._snapshots.values()]

    def servers_for(self, character: str) -> list:
        name = character.casefold()
        return sorted(e['server'] for e in self._snapshots.values() if e['character'].casefold() == name)

    def set_display(self, character: str, server) -> None:
        """Which server the name-keyed display snapshot came from (None = unknown)."""
        name = character.casefold()
        server = server_id(server)
        if self._display.get(name) == server:
            return
        if server is None:
            self._display.pop(name, None)
        else:
            self._display[name] = server
        self._save()

    def display_server(self, character: str):
        return self._display.get(character.casefold())


def require_tagged(store: ServerSnapshots, character: str, server):
    """(snapshot, '') when an edit may use this character/server's inventory, else (None, reason)."""
    snap = store.get(character, server) if server_id(server) is not None else None
    if snap is None:
        return None, REFRESH_IN_GAME
    return snap, ''
