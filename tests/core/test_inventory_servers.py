"""Server-tagged live inventory snapshots (plan A3 / D1 fix 2). Fictional characters only."""
import json

from vanadiel_nexus.core.inventory_servers import (
    REFRESH_IN_GAME, ServerSnapshots, require_tagged, server_id)


def test_server_id_accepts_only_positive_integers():
    assert server_id(28) == 28
    for bad in (0, -3, True, False, None, '28', 2.0, [28]):
        assert server_id(bad) is None


def test_same_name_on_two_servers_kept_apart(tmp_path):
    store = ServerSnapshots(str(tmp_path / 'servers.json'))
    store.record('Alice', 28, [dict(name='Ore', count=1)], 100.0)
    store.record('Alice', 5, [dict(name='Sword', count=1)], 200.0)
    assert store.get('alice', 28).items == [dict(name='Ore', count=1)]
    assert store.get('ALICE', 5).items == [dict(name='Sword', count=1)]
    assert store.get('Alice', 28).updated == 100.0
    assert store.get('Alice', 7) is None
    assert store.servers_for('Alice') == [5, 28]


def test_record_persists_and_reloads(tmp_path):
    path = str(tmp_path / 'servers.json')
    store = ServerSnapshots(path)
    store.record('Alice', 28, [dict(name='Ore', count=1)], 100.0)
    store.set_display('Alice', 28)
    again = ServerSnapshots(path)
    assert again.get('Alice', 28).items == [dict(name='Ore', count=1)]
    assert again.display_server('alice') == 28
    assert json.loads((tmp_path / 'servers.json').read_text(encoding='utf-8'))['version'] == 1


def test_returned_items_are_detached_copies(tmp_path):
    store = ServerSnapshots(str(tmp_path / 'servers.json'))
    rows = [dict(name='Ore', count=1)]
    store.record('Alice', 28, rows, 1.0)
    rows[0]['count'] = 99
    got = store.get('Alice', 28)
    got.items[0]['count'] = 50
    assert store.get('Alice', 28).items[0]['count'] == 1


def test_old_name_only_snapshot_is_server_unknown(tmp_path):
    store = ServerSnapshots(str(tmp_path / 'servers.json'))
    assert store.display_server('Alice') is None
    store.record('Alice', 28, [], 1.0)
    store.set_display('Alice', 28)
    store.set_display('Alice', None)   # a later update from an addon without the server field
    assert store.display_server('Alice') is None
    assert store.get('Alice', 28) is not None   # the tagged copy stays for its server


def test_corrupt_or_foreign_file_starts_empty(tmp_path):
    path = tmp_path / 'servers.json'
    path.write_text('{"version": 99, "snapshots": {"x": 1}}', encoding='utf-8')
    assert ServerSnapshots(str(path)).servers_for('Alice') == []
    path.write_text('{"version": 1, "snapshots": {"alice|28": {"character": "Alice", "server": "28", '
                    '"updated": 1, "items": []}}, "display": {}}', encoding='utf-8')
    assert ServerSnapshots(str(path)).get('Alice', 28) is None


def test_edits_require_matching_server_tagged_snapshot(tmp_path):
    store = ServerSnapshots(str(tmp_path / 'servers.json'))
    snap, reason = require_tagged(store, 'Alice', 28)
    assert snap is None and reason == REFRESH_IN_GAME
    snap, reason = require_tagged(store, 'Alice', None)
    assert snap is None and reason == REFRESH_IN_GAME
    store.record('Alice', 5, [], 1.0)
    assert require_tagged(store, 'Alice', 28)[0] is None
    store.record('Alice', 28, [dict(name='Ore', count=1)], 2.0)
    snap, reason = require_tagged(store, 'Alice', 28)
    assert snap.server == 28 and reason == ''
