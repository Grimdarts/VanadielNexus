"""Synthetic cross-checks for the batch 20 Hotkeys review."""

from itertools import permutations
from pathlib import Path

import pytest

from tests.core.test_batch8_review import binds, job  # noqa: F401
from tests.core.test_batch10_review import lua_bytes  # noqa: F401
from tests.core.test_batch13_review import run_with_trace
from tests.core.test_batch14_review import _assignable_page, _stage
from tests.core.test_batch15_review import _capture_nexus_save, _change
from tests.core.test_batch18_review import ORIGINAL, _script_rows, _write_script
from tests.core.test_batch19_review import CURE, DIA, _stage_all
from vanadiel_nexus.core import hotkey_profile as hp, hotkey_sources as hs, hotkeys, windower


HASTE = b"send_command('bind ^t input /ma Haste <t>')\n"
PLAYER = hp.HotkeyEntry('ma', ('Blink', '<me>'))


class SourceChangeOverwritten(AssertionError):
    """An outside edit was backed up but replaced by a stale rewrite."""


@pytest.mark.xfail(
    strict=True, raises=SourceChangeOverwritten,
    reason='Source edits made during the Nexus backup are overwritten',
)
@pytest.mark.parametrize('kind', ['lua', 'script'])
def test_apply_preserves_edit_during_source_backup(kind, job, tmp_path, monkeypatch, lua_bytes):
    if kind == 'lua':
        path, source, scan = job, CURE, binds
        path.write_bytes(source)
    else:
        source = b'bind ^e input /ma Cure <t>\r\n'
        path, scan = tmp_path / 'scripts' / 'init.txt', _script_rows
        _write_script(tmp_path, source)
    page = _assignable_page(ORIGINAL)
    _stage_all(page, scan(tmp_path))
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    real_backup = windower.backup_file
    backups = []
    statuses = []
    page.status = statuses.append

    def edit_during_backup(filename):
        path.write_bytes(source * 2)
        backup = Path(real_backup(filename))
        backups.append(backup.read_bytes())
        return str(backup)

    monkeypatch.setattr(windower, 'backup_file', edit_during_backup)
    page.apply()

    assert len(commits) == 1 and backups == [source * 2]
    edited = path.read_bytes()
    if edited != source * 2:
        if kind == 'lua':
            assert run_with_trace(lua_bytes, edited)[0] == []
        else:
            assert edited == b"// [disabled by Vana'diel Nexus] " + source
        raise SourceChangeOverwritten('Apply replaced two active binds with one disabled bind')
    if kind == 'lua':
        assert run_with_trace(lua_bytes, edited)[0] == [b'bind ^e input /ma Cure <t>'] * 2
    assert "Couldn't turn off Ctrl+E" in statuses[-1]


def test_third_move_checks_bytes_written_by_second(job, tmp_path, monkeypatch, lua_bytes):
    job.write_bytes(CURE + DIA + HASTE)
    page = _assignable_page(ORIGINAL)
    _stage_all(page, binds(tmp_path))
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    disable = hotkeys.disable_bind
    outside = []

    def edit_after_second_write(entry, **kwargs):
        changed = disable(entry, **kwargs)
        if changed and entry['raw_key'] == '^r':
            outside.append(job.read_bytes() + HASTE)
            job.write_bytes(outside[-1])
        return changed

    monkeypatch.setattr(hotkeys, 'disable_bind', edit_after_second_write)
    page.apply()

    assert len(commits) == len(outside) == 1
    assert job.read_bytes() == outside[0]
    assert run_with_trace(lua_bytes, job.read_bytes())[0] == [b'bind ^t input /ma Haste <t>'] * 2
    assert len(list(job.parent.glob(job.name + '.*.bak'))) == 2


@pytest.mark.parametrize('kind', ['script', 'lua-bom'])
def test_digest_of_each_write_matches_next_disk_read(kind, job, tmp_path, monkeypatch, lua_bytes):
    if kind == 'script':
        path = tmp_path / 'scripts' / 'init.txt'
        source = b'bind ^e input /ma Cure <t>\xff\r\n; old note\rbind ^r input /ma Dia <t>\n'
        _write_script(tmp_path, source)
        rows = _script_rows(tmp_path)
    else:
        path = job
        source = b'\xef\xbb\xbf' + CURE.rstrip(b'\n') + b'\r\n' + DIA
        path.write_bytes(source)
        assert run_with_trace(lua_bytes, source)[0] == [
            b'bind ^e input /ma Cure <t>', b'bind ^r input /ma Dia <t>',
        ]
        rows = binds(tmp_path)

    assert len(rows) == 2
    page = _assignable_page(ORIGINAL)
    _stage_all(page, rows)
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    disable = hotkeys.disable_bind
    outputs = []

    def check_disk(entry, **kwargs):
        assert disable(entry, **kwargs)
        edited = path.read_bytes()
        assert kwargs['written'][str(path)] == hotkeys.source_digest_now(str(path))
        assert hotkeys._text_digest(str(path), edited.decode('utf-8', 'surrogateescape')) == (
            hotkeys.source_digest_now(str(path))
        )
        outputs.append(edited)
        return True

    monkeypatch.setattr(hotkeys, 'disable_bind', check_disk)
    page.apply()

    assert len(commits) == 1 and len(outputs) == 2
    if kind == 'script':
        prefix = b"// [disabled by Vana'diel Nexus] "
        assert outputs[-1] == prefix + source.replace(b'\rbind', b'\r' + prefix + b'bind')
    else:
        assert outputs[-1].startswith(b'\xef\xbb\xbf')
        assert run_with_trace(lua_bytes, outputs[-1])[0] == []


@pytest.mark.parametrize('change', ['none', 'other-file', 'shift-selected'])
def test_move_confirmation_with_scan_delivery(change, job, tmp_path):
    job.write_bytes(CURE)
    page = _assignable_page(ORIGINAL)
    selected, = binds(tmp_path)
    page.entries = [selected]
    _write_script(tmp_path, b'bind ^r input /ma Dia <t>\n')

    def confirm(*_args):
        if change == 'other-file':
            (tmp_path / 'scripts' / 'init.txt').write_bytes(b'bind ^r input /ma Haste <t>\n')
        if change == 'shift-selected':
            job.write_bytes(b'-- shift\n' + CURE)
        page._scan_done(hotkeys.scan_all_hotkeys_and_conflicts(str(tmp_path)))
        return True

    page.confirm = confirm
    page.move_to_nexus(selected)

    if change == 'shift-selected':
        assert not page._pending and page._doc.same_bindings(page._saved)
        assert page.shown[-1][0] == "Can't move this key"
        assert job.read_bytes() == b'-- shift\n' + CURE
    else:
        assert list(page._pending) == [hs.entry_id(selected)]


@pytest.mark.parametrize('problem', ['unreadable', 'deleted'])
def test_injected_move_with_missing_source_refuses(problem, job, tmp_path, monkeypatch):
    job.write_bytes(CURE)
    selected, = binds(tmp_path)
    page = _assignable_page(ORIGINAL)
    page.entries = []
    if problem == 'unreadable':
        real_open = open

        def read_guard(file, *args, **kwargs):
            if Path(file) == job:
                raise PermissionError(str(file))
            return real_open(file, *args, **kwargs)

        monkeypatch.setattr('builtins.open', read_guard)
    else:
        job.rename(job.with_suffix('.moved'))

    assert hotkeys.peer_rows(selected) == []
    page.move_to_nexus(selected)

    assert not page._pending and page._doc.same_bindings(page._saved)
    assert page.shown[-1][0] == "Can't move this key"


@pytest.mark.parametrize('kind', ['lua', 'script'])
def test_injected_move_treats_trailing_space_duplicate_as_twin(kind, job, tmp_path):
    if kind == 'lua':
        path, source, scan = job, CURE, binds
        path.write_bytes(source)
    else:
        path = tmp_path / 'scripts' / 'init.txt'
        source, scan = b'bind ^e input /ma Cure <t>\n', _script_rows
        _write_script(tmp_path, source)
    path.write_bytes(source + source.rstrip() + b'   \n')
    _, row = scan(tmp_path)
    page = _assignable_page(ORIGINAL)
    page.entries = []
    _stage(page, row)
    assert page._pending[hs.entry_id(row)][0]['twin']

    path.write_bytes(source)
    page._scan_done(scan(tmp_path))
    assert not page._pending and page._doc.same_bindings(page._saved)


def test_peer_rows_matches_scan_identity(job, tmp_path, lua_bytes):
    lua = (
        b"--[=[send_command('bind f1 hidden')]=]\r\n"
        b"local example = [[send_command('bind f2 hidden')]]\r"
        b"send_command([=[bind ^r input /echo first  \nsecond]=])\n"
        b"mark('same line'); " + CURE
    )
    library = job.parent.parent / 'libs' / 'TestLib.lua'
    library.parent.mkdir()
    inactive = job.parent / 'Unused' / job.name
    inactive.parent.mkdir()
    for path in (job, library, inactive):
        path.write_bytes(lua)
    assert run_with_trace(lua_bytes, lua) == (
        [b'bind ^r input /echo first  \nsecond', b'bind ^e input /ma Cure <t>'], [b'same line'],
    )
    script = tmp_path / 'scripts' / 'init.txt'
    _write_script(
        tmp_path,
        b' // bind f1 hidden\r\n ; bind f2 hidden\r\tbind ^t input /ma Haste <t>  \xff\r\n',
    )
    entries = hotkeys.scan_all_hotkeys_and_conflicts(str(tmp_path))
    fields = ('source_file', 'system', 'raw_key', 'action', 'line_num', 'line_text', 'bind_col')
    for path, expected in ((job, 2), (library, 2), (inactive, 2), (script, 1)):
        scanned = [row for row in entries if row.get('source_file') == str(path)]
        assert len(scanned) == expected
        assert all(row.get('inactive', False) == (path == inactive) for row in scanned)
        physical_order = sorted(scanned, key=lambda row: row['line_num'])
        scanned_identity = [tuple(row.get(f) for f in fields) for row in physical_order]
        peers = hotkeys.peer_rows(scanned[0])
        assert [tuple(row.get(f) for f in fields) for row in peers] == scanned_identity


def _stack(tmp_path):
    _write_script(tmp_path, b''.join(
        b'bind ^e input /ma ' + spell + b' <t>\n'
        for spell in (b'Cure', b'Dia', b'Haste', b'Protect')
    ))
    page = _assignable_page(ORIGINAL)
    rows = _script_rows(tmp_path)
    page.entries = rows
    return page, rows


def _relocate_two(page, rows):
    for index, row in enumerate(rows):
        _stage(page, row)
        if index in (1, 3):
            _change(page, '^%e', {1: '^%r', 3: '^%t'}[index])
            assert page._doc.shared['^%e'] == hs.plan_move(rows[index - 1])[0].entry


@pytest.mark.parametrize('order', list(permutations(range(4))))
def test_four_moves_restore_each_chord_at_every_keep_step(tmp_path, order):
    page, rows = _stack(tmp_path)
    _relocate_two(page, rows)
    keys = ['^%e', '^%r', '^%e', '^%t']
    still_staged = set(range(4))
    for index in order:
        page.keep_here(rows[index])
        still_staged.remove(index)
        expected = {'^%e': ORIGINAL}
        for holder in sorted(still_staged):
            expected[keys[holder]] = hs.plan_move(rows[holder])[0].entry
        assert page._doc.shared == expected
    assert not page._pending and not page._moves_at()


def test_four_moves_keep_player_edit_after_relocation(tmp_path):
    page, rows = _stack(tmp_path)
    _relocate_two(page, rows)
    assert page.assign(hp.describe(PLAYER), '^%e', job='')
    for index in (2, 3, 1, 0):
        page.keep_here(rows[index])
        assert page._doc.shared['^%e'] == PLAYER
    assert not page._pending and page._doc.shared == {'^%e': PLAYER}


def test_relocating_nonholder_preserves_player_edit(tmp_path):
    page, rows = _stack(tmp_path)
    _stage_all(page, rows[:2])
    _change(page, '^%e', '^%r')
    assert page.assign(hp.describe(PLAYER), '^%e', job='')
    _change(page, '^%r', '^%t')
    assert page._doc.shared['^%e'] == PLAYER
    page.keep_here(rows[0])
    page.keep_here(rows[1])
    assert page._doc.shared == {'^%e': PLAYER}
