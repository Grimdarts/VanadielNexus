"""Synthetic rescan, Apply and LuaJIT cross-checks for the batch 17 relay."""

import os
from types import SimpleNamespace

import pytest

from tests.core.test_batch8_review import binds, job  # noqa: F401
from tests.core.test_batch10_review import lua_bytes  # noqa: F401
from tests.core.test_batch13_review import run_with_trace
from tests.core.test_batch14_review import _assignable_page, _stage, move_setup  # noqa: F401
from tests.core.test_batch15_review import _capture_nexus_save, _change, _scanned
from vanadiel_nexus.core import hotkey_profile as hp, hotkey_sources as hs, hotkeys
from vanadiel_nexus.ui.pages.hotkeys import HotkeysPage


BIND = b'bind f1 input /echo Hello'
CURE = b"send_command('bind ^e input /ma Cure <t>')"


def _page():
    return _assignable_page(hp.HotkeyEntry('item', ('Echo Drops', '<me>')))


def test_identical_same_line_moves_follow_distinct_columns(job, tmp_path, monkeypatch):
    source = CURE + b'; ' + CURE + b'\n'
    job.write_bytes(source)
    rows = binds(tmp_path)
    assert len(rows) == 2
    assert len({hs.entry_id(row) for row in rows}) == 2
    page = _page()
    for row in rows:
        _stage(page, row)
    job.write_bytes(b'-- inserted\n' + source)
    fresh = binds(tmp_path)
    page._scan_done(fresh)
    assert list(page._pending) == [hs.entry_id(row) for row in fresh]
    assert [row['line_num'] for row in fresh] == [2, 2]
    assert [row['bind_col'] for row in fresh] == [row['bind_col'] for row in rows]
    assert page.active_entries() == []
    for row in fresh:
        notes, conflict = page._bind_notes(row, {})
        assert notes[0].startswith('Moves to Nexus hotkeys') and not conflict
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    page.apply()
    assert len(commits) == 1
    assert binds(tmp_path) == []


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason='Keeping the earlier of two identical Moves removes the Nexus key still needed by the later Move.')
def test_keep_earlier_identical_followed_move_preserves_later_move(job, tmp_path):
    source = CURE + b'; ' + CURE + b'\n'
    job.write_bytes(source)
    page = _page()
    for row in binds(tmp_path):
        _stage(page, row)
    job.write_bytes(b'-- inserted\n' + source)
    first, second = binds(tmp_path)
    page._scan_done([first, second])
    assert set(page._pending) == {hs.entry_id(first), hs.entry_id(second)}
    page.keep_here(first)
    assert list(page._pending) == [hs.entry_id(second)]
    assert page._doc.jobs.get('RDM', {}).get('^%e') == hs.plan_move(second, ('RDM',))[0].entry
    page.keep_here(second)
    assert page._doc.same_bindings(page._saved)


def test_both_identical_line_moves_survive_an_overlapping_shift(job, tmp_path, monkeypatch):
    first = CURE + b' -- before swap\n'
    second = CURE + b' -- after swap\n'
    job.write_bytes(first + second)
    page = _page()
    for row in binds(tmp_path):
        _stage(page, row)
    job.write_bytes(b'-- inserted\n' + first + second)
    fresh = binds(tmp_path)
    page._scan_done(fresh)
    assert set(page._pending) == {hs.entry_id(row) for row in fresh}
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    page.apply()
    assert len(commits) == 1
    assert binds(tmp_path) == []
    assert b'-- before swap' in job.read_bytes() and b'-- after swap' in job.read_bytes()


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason='An identical bind landing at the old line number can steal the Move from the selected occurrence.')
def test_one_identical_line_move_does_not_turn_off_the_unselected_occurrence(job, tmp_path, monkeypatch):
    first = CURE + b' -- before swap\n'
    second = CURE + b' -- after swap\n'
    job.write_bytes(first + second)
    page = _page()
    _, selected = binds(tmp_path)
    _stage(page, selected)
    job.write_bytes(b'-- inserted\n' + first + second)
    page._scan_done(binds(tmp_path))
    _capture_nexus_save(page, tmp_path, monkeypatch)
    page.apply()
    after = job.read_bytes()
    assert b'\n' + first in after
    if after == b'-- inserted\n' + first + second:
        assert page._doc.same_bindings(page._saved) and page._doc.shared['^%e'].args[0] == 'Echo Drops'
    else:
        assert len(binds(tmp_path)) == 1


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason='A unique shifted bind is rejected when its new ID is the stale ID of another Move.')
def test_unique_moves_follow_even_when_their_old_and_new_line_ids_overlap(move_setup, tmp_path):
    page, lib, lines, rows, _ = move_setup
    for row in rows[:2]:
        _stage(page, row)
    lib.write_bytes(b'-- inserted\n' + b''.join(lines))
    fresh = binds(tmp_path)
    page._scan_done(fresh)
    assert list(page._pending) == [hs.entry_id(row) for row in fresh[:2]]


@pytest.mark.parametrize('change_again', [False, True], ids=['apply', 'stale-before-apply'])
def test_apply_after_follow_uses_fresh_row_and_checks_bytes(move_setup, tmp_path, monkeypatch, change_again):
    page, lib, lines, rows, original = move_setup
    _stage(page, rows[0])
    shifted = b'-- inserted\n' + b''.join(lines)
    lib.write_bytes(shifted)
    fresh = binds(tmp_path)
    page._scan_done(fresh)
    assert list(page._pending) == [hs.entry_id(fresh[0])]
    assert hotkeys.can_disable_bind(fresh[0])
    moved = hs.plan_move(fresh[0])[0].entry
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    if change_again:
        stamp = lib.stat()
        shifted = shifted.replace(b'IdleMode', b'CastMode')
        lib.write_bytes(shifted)
        os.utime(lib, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        assert hotkeys.can_disable_bind(fresh[0])  # Stale stat-based answer before fresh Apply.
    page.apply()
    assert not page._pending
    if change_again:
        assert not commits
        assert page._doc.shared == {'^%e': original}
        assert page.shown[-1][0] == 'Hotkeys not saved'
        assert lib.read_bytes() == shifted
    else:
        saved, = commits
        assert saved.shared == {'^%e': moved}
        assert lib.read_bytes() == (b'-- inserted\n' + b"-- [disabled by Vana'diel Nexus] "
                                    + lines[0] + b''.join(lines[1:]))


@pytest.mark.parametrize('relocate', [False, True], ids=['buried', 'relocated'])
def test_keep_here_after_follow_inherits_prior_key(move_setup, tmp_path, relocate):
    page, lib, lines, rows, original = move_setup
    _stage(page, rows[0])
    if relocate:
        _change(page, '^%e', '^%r')
    _stage(page, rows[1])
    # Shift both beyond the earlier IDs to exercise inheritance after a successful re-key.
    lib.write_bytes(b'-- inserted\n' * 3 + b''.join(lines))
    shifted, later, _ = binds(tmp_path)
    page._scan_done([shifted, later])
    assert list(page._pending) == [hs.entry_id(shifted), hs.entry_id(later)]
    assert page._moves_at() == ({hs.entry_id(shifted): '^%r'} if relocate else {})
    page.keep_here(shifted)
    assert page._doc.shared == {'^%e': hs.plan_move(later)[0].entry}
    assert page._pending[hs.entry_id(later)][2] == original
    page.keep_here(later)
    assert page._doc.shared == {'^%e': original}
    assert not page._pending and not page._moves_at()


def test_mixed_rescan_matches_manual_undo_newest_first(move_setup, tmp_path, monkeypatch):
    page, lib, lines, rows, original = move_setup
    manual = _assignable_page(original)
    for candidate in (page, manual):
        for row in rows:
            _stage(candidate, row)
    manual.keep_here(rows[2])
    manual.keep_here(rows[1])
    undone = []
    unstage = page._unstage_move

    def record(row):
        undone.append(hs.entry_id(row))
        unstage(row)

    monkeypatch.setattr(page, '_unstage_move', record)
    statuses = []
    page.status = statuses.append
    lib.write_bytes(lines[1].replace(b'OffenseMode', b'CastingMode') + b'-- gap\n-- gap\n' + lines[0])
    fresh = binds(tmp_path)
    page._scan_done(fresh)
    survivor, = page._pending.values()
    assert hs.entry_id(survivor[0]) == hs.entry_id(fresh[1])
    assert undone == [hs.entry_id(rows[2]), hs.entry_id(rows[1])]
    assert page._doc.same_bindings(manual._doc)
    assert 'moves were undone' in statuses[-1]


def test_init_rows_keep_distinct_ids_and_pending_conflicts(job, tmp_path):
    job.write_bytes(CURE + b'\n')
    script = tmp_path / 'scripts' / 'init.txt'
    script.parent.mkdir()
    script.write_bytes(b'bind ^e input /ma Cure <t>\nbind ^e input /ma Dia <t>\n')

    def scan():
        return hotkeys.scan_all_hotkeys_and_conflicts(str(tmp_path))

    all_rows = scan()
    first, second = [row for row in all_rows if row.get('source_file') == str(script)]
    job_row, = [row for row in all_rows if row.get('source_file') == str(job)]
    assert hs.entry_id(first) == (str(script), 1, '^e', 0)
    assert hs.entry_id(second) == (str(script), 2, '^e', 0)
    page = _page()
    page.job_combo = SimpleNamespace(currentData=lambda: 'RDM')
    page.nexus_rivals = HotkeysPage.nexus_rivals.__get__(page)
    page._scan_done(all_rows)
    assert '^%e' in page.conflicts()
    assert page._bind_notes(job_row, {})[1]
    _stage(page, first)
    _change(page, '^%e', '^%r')
    fresh = scan()
    page._scan_done(fresh)
    assert page._moves_at() == {hs.entry_id(first): '^%r'}
    assert '^%r' not in page.conflicts()
    assert hs.entry_id(first) not in {hs.entry_id(row) for row in page.active_entries()}
    assert hs.entry_id(second) in {hs.entry_id(row) for row in page.active_entries()}
    assert page._bind_notes(first, {})[0][0].startswith('Moves to Nexus hotkeys')
    notes, conflict = page._bind_notes(job_row, {})
    assert conflict and len(notes) == 1 and 'Dia' in notes[0]
    page.keep_here(first)
    assert page._doc.same_bindings(page._saved)


@pytest.mark.parametrize(('setup', 'operand', 'sent_bind'), [
    ('', '0x10', False),
    ('', '1e3', False),
    ('', '.5', False),
    ('', '-1', False),
    ('local t = {};', '#t', False),
    ('local a = {};', 'a.b0', True),
    ("local x = 'a';", 'x..0', False),
    ('', "('a'):upper()", False),
    ('', "('a'):match('z')", True),
    ('', "('a')[1]", True),
    ('local t = {[true] = false};', 't[true]', True),
    ("local t = {['true'] = false};", "t['true']", True),
    ('', '[=[long string]=]', False),
    ('', '(([=[long string]=]))', False),
    ("local t = {a = false};", "t['a']", True),
    ("local function f() return false end;", "(f)('a')", True),
    ("local function f() return function() return false end end;", "f'a'('b')", True),
    ('local c = false;', "c and ('a')", True),
])
def test_luajit_bind_from_or_operand_stays_listed(job, tmp_path, lua_bytes, setup, operand, sent_bind):
    source = f"{setup} send_command({operand} or '{BIND.decode()}')".encode()
    job.write_bytes(source)
    sent, _ = run_with_trace(lua_bytes, source)
    listed = _scanned(binds(tmp_path))
    assert (BIND in sent) == sent_bind
    if sent_bind:
        assert listed == [BIND]
    else:
        print(f'{operand}: dead fallback is {"listed" if listed else "hidden"}')


def test_shared_parse_keeps_identical_text_files_independent(job, tmp_path):
    other_root = tmp_path / 'another-windower'
    other = other_root / job.relative_to(tmp_path)
    other.parent.mkdir(parents=True)
    source = CURE + b'\n'
    job.write_bytes(source)
    other.write_bytes(source)
    rows = {row['source_file']: row for row in binds(tmp_path) + binds(other_root)}
    left, right = rows[str(job)], rows[str(other)]
    assert hs.entry_id(left) != hs.entry_id(right)
    assert all(hotkeys.can_disable_bind(row, fresh=True) for row in rows.values())
    assert hotkeys.disable_bind(left)
    assert binds(tmp_path) == []
    assert [row['source_file'] for row in binds(other_root)] == [str(other)]
    assert other.read_bytes() == source and hotkeys.can_disable_bind(right, fresh=True)


def test_file_edit_after_apply_precheck_is_refused_at_write(move_setup, tmp_path, monkeypatch):
    page, lib, lines, rows, _ = move_setup
    _stage(page, rows[0])
    replacement = lines[0].replace(b'IdleMode', b'CastMode') + b''.join(lines[1:])
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    commit = hp.commit_hotkeys_save

    def commit_and_edit(*args, **kwargs):
        commit(*args, **kwargs)
        lib.write_bytes(replacement)

    monkeypatch.setattr(hp, 'commit_hotkeys_save', commit_and_edit)
    statuses = []
    page.status = statuses.append
    page.apply()
    assert len(commits) == 1 and lib.read_bytes() == replacement
    assert 'the line changed just now' in statuses[-1]
