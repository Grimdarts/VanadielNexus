"""Synthetic checks for staged Hotkeys moves across external edits and rescans."""

from itertools import permutations

import pytest

from tests.core.test_batch8_review import binds, job  # noqa: F401
from tests.core.test_batch10_review import lua_bytes  # noqa: F401
from tests.core.test_batch13_review import run_with_trace
from tests.core.test_batch14_review import _assignable_page, _stage
from tests.core.test_batch15_review import _capture_nexus_save, _change
from vanadiel_nexus.core import hotkey_profile as hp, hotkey_sources as hs, hotkeys


LUA_CURE = b"send_command('bind ^e input /ma Cure <t>')"
SCRIPT_CURE = b'bind ^e input /ma Cure <t>'
ORIGINAL = hp.HotkeyEntry('item', ('Echo Drops', '<me>'))


def _write_script(root, text):
    path = root / 'scripts' / 'init.txt'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text)
    return path


def _scan(root):
    return hotkeys.scan_all_hotkeys_and_conflicts(str(root))


def _script_rows(root):
    return [row for row in _scan(root) if row.get('source_file') == str(root / 'scripts' / 'init.txt')]


def _stage_row(page, rows, position):
    page.entries = rows
    _stage(page, rows[position])


@pytest.mark.parametrize('kind', ['init', 'lua'])
@pytest.mark.parametrize('rescan', [
    pytest.param(False, id='direct-apply', marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason='Apply edits the pasted copy occupying the old line.')),
    pytest.param(True, id='rescan-then-apply'),
])
def test_copy_pasted_before_selected_bind_keeps_both_sources(
    kind, rescan, job, tmp_path, monkeypatch, lua_bytes
):
    line = (LUA_CURE if kind == 'lua' else SCRIPT_CURE) + b'\n'
    path = job if kind == 'lua' else _write_script(tmp_path, line)
    rows = binds if kind == 'lua' else _script_rows
    path.write_bytes(line)
    page = _assignable_page(ORIGINAL)
    _stage_row(page, rows(tmp_path), 0)

    changed = line * 2
    path.write_bytes(changed)
    if kind == 'lua':
        assert run_with_trace(lua_bytes, changed)[0] == [SCRIPT_CURE, SCRIPT_CURE]
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    if rescan:
        page._scan_done(rows(tmp_path))
    page.apply()

    assert (path.read_bytes(), commits) == (changed, [])
    assert page._doc.same_bindings(page._saved)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason='Replacing the last scan loses the unstaged twin.')
def test_old_twin_still_matters_if_last_rows_are_from_another_folder(job, tmp_path, monkeypatch):
    original = LUA_CURE + b'\n'
    job.write_bytes(original * 2)
    page = _assignable_page(ORIGINAL)
    _stage_row(page, binds(tmp_path), 1)
    other = tmp_path / 'OtherWindower'
    _write_script(other, SCRIPT_CURE + b'\n')
    page.entries = _scan(other)
    job.write_bytes(original)
    page._scan_done(binds(tmp_path))
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    page.apply()

    assert (job.read_bytes(), commits) == (original, [])


@pytest.mark.xfail(strict=True, raises=AssertionError, reason='Trailing whitespace changes the full-line match.')
@pytest.mark.parametrize('kind', ['init', 'lua'])
def test_rescan_keeps_unique_bind_after_trailing_spaces(kind, job, tmp_path):
    old = (LUA_CURE if kind == 'lua' else SCRIPT_CURE) + b'\n'
    path = job if kind == 'lua' else _write_script(tmp_path, old)
    rows = binds if kind == 'lua' else _script_rows
    path.write_bytes(old)
    page = _assignable_page(ORIGINAL)
    _stage_row(page, rows(tmp_path), 0)

    path.write_bytes(old.rstrip(b'\n') + b'  \n')
    fresh = rows(tmp_path)
    page._scan_done(fresh)

    assert list(page._pending) == [hs.entry_id(fresh[0])]


@pytest.mark.parametrize('kind', [
    'init',
    pytest.param('lua', marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason='A Lua newline-only conversion triggers the twin veto.')),
])
def test_line_endings_with_twins(kind, job, tmp_path):
    line = LUA_CURE if kind == 'lua' else SCRIPT_CURE
    path = job if kind == 'lua' else _write_script(tmp_path, b'')
    rows = binds if kind == 'lua' else _script_rows
    path.write_bytes((line + b'\r\n') * 2)
    page = _assignable_page(ORIGINAL)
    before = rows(tmp_path)
    _stage_row(page, before, 1)

    path.write_bytes((line + b'\n') * 2)
    fresh = rows(tmp_path)
    assert hs.same_bind_here(before[1], fresh[1])
    assert (before[1]['source_digest'] == fresh[1]['source_digest']) == (kind == 'init')
    page._scan_done(fresh)
    assert list(page._pending) == [hs.entry_id(fresh[1])]


def test_unrelated_edit_with_identical_lines_undoes_visibly(job, tmp_path):
    source = (LUA_CURE + b'\n') * 2
    job.write_bytes(source)
    page = _assignable_page(ORIGINAL)
    _stage_row(page, binds(tmp_path), 1)
    status = []
    page.status = status.append

    job.write_bytes(source + b'-- added at the end\n')
    page._scan_done(binds(tmp_path))

    assert not page._pending and page._doc.same_bindings(page._saved)
    assert 'moves were undone' in status[-1]


def test_init_surrounding_space_distinguishes_lines(tmp_path, monkeypatch):
    lines = [SCRIPT_CURE + b'\n', b'  ' + SCRIPT_CURE + b'  \n']
    path = _write_script(tmp_path, b''.join(lines))
    page = _assignable_page(ORIGINAL)
    _stage_row(page, _script_rows(tmp_path), 1)
    path.write_bytes(b'// note\n' + b''.join(lines))
    page._scan_done(_script_rows(tmp_path))
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    page.apply()
    assert len(commits) == 1
    assert path.read_bytes().splitlines()[1] == lines[0].rstrip(b'\n')
    (remaining,) = _script_rows(tmp_path)
    assert remaining['line_num'] == 2


def test_twins_in_other_files_and_columns_do_not_block_two_rescans(job, tmp_path, lua_bytes):
    line = b'; '.join([LUA_CURE] * 3) + b'\n'
    job.write_bytes(line)
    other = job.with_name('Adventurer_WHM.lua')
    other.write_bytes(line)
    assert run_with_trace(lua_bytes, line)[0] == [SCRIPT_CURE] * 3
    page = _assignable_page(ORIGINAL)
    rows = binds(tmp_path)
    selected = [row for row in rows if row['source_file'] == str(job)][1]
    _stage_row(page, rows, rows.index(selected))
    action = page._doc.jobs['RDM']['^%e']
    _change(page, '^%e', '^%r', job='RDM')
    for offset in (1, 2):
        job.write_bytes(b'-- shifted\n' * offset + line)
        page._scan_done(binds(tmp_path))
        (eid,) = page._pending
        assert page._pending[eid][0]['source_file'] == str(job)
        assert page._pending[eid][0]['bind_col'] == selected['bind_col']
        assert page._pending[eid][0]['line_num'] == 1 + offset
        assert page._moves_at() == {eid: '^%r'}
        assert page._doc.jobs['RDM'] == {'^%r': action}
    page.keep_here(page._pending[eid][0])
    assert not page._pending and not page._moves_at()
    assert page._doc.same_bindings(page._saved)


def _keep_here_orders():
    for middle in ('identical', 'relocated', 'different'):
        for order in permutations(range(3)):
            case = f'{middle}-{"".join(str(i + 1) for i in order)}'
            reason = None
            if middle == 'relocated' and order != (0, 1, 2):
                reason = 'Removing a relocated middle Move loses a remaining action or the original key.'
            elif middle == 'different' and order[0] == 0:
                reason = 'Removing the oldest Cure restores the original over a later Cure.'
            mark = pytest.mark.xfail(strict=True, raises=AssertionError, reason=reason) if reason else ()
            yield pytest.param(order, middle, id=case, marks=mark)


@pytest.mark.parametrize(('order', 'middle'), list(_keep_here_orders()))
def test_keep_here_leaves_remaining_moves_in_charge(tmp_path, order, middle):
    lines = [SCRIPT_CURE + b' ' * i + b'\n' for i in range(3)]
    if middle == 'different':
        lines[1] = SCRIPT_CURE.replace(b'Cure', b'Dia') + b'\n'
    _write_script(tmp_path, b''.join(lines))
    page = _assignable_page(ORIGINAL)
    rows = _script_rows(tmp_path)
    page.entries = rows
    plans = [hs.plan_move(row)[0] for row in rows]
    destinations = ['^%e'] * 3
    for i, row in enumerate(rows):
        _stage(page, row)
        if i == 1 and middle == 'relocated':
            destinations[i] = '^%r'
            _change(page, '^%e', '^%r')
    remaining = list(range(3))
    observed, expected = [], []
    for i in order:
        page.keep_here(rows[i])
        remaining.remove(i)
        want = {'^%e': ORIGINAL}
        for j in remaining:
            want[destinations[j]] = plans[j].entry
        observed.append(dict(page._doc.shared))
        expected.append(want)
    assert not page._pending and not page._moves_at()
    assert observed == expected


def test_non_file_rows_still_refuse_move_without_fingerprint(tmp_path):
    settings = tmp_path / 'settings.xml'
    settings.write_text('<settings>\n<consolekey>F12</consolekey>\n</settings>', encoding='utf-8')
    rows = _scan(tmp_path)
    assert {'FFXI Base Game', 'Windower Core (settings.xml)'} <= {row['system'] for row in rows}
    for row in rows:
        assert 'source_digest' not in row and 'line_text' not in row
        assert hs.plan_move(row)[0] is None
