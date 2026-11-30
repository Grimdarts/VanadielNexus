"""Review of rescan, Apply, source cache and Lua operands at b820f91."""

import os

import pytest

from tests.core.test_batch8_review import binds, job  # noqa: F401
from tests.core.test_batch10_review import lua_bytes  # noqa: F401
from tests.core.test_batch13_review import run_with_trace
from tests.core.test_batch14_review import _assignable_page, _stage, move_setup  # noqa: F401
from tests.core.test_batch15_review import _capture_nexus_save, _change, _scanned
from vanadiel_nexus.core import hotkey_profile as hp, hotkey_sources as hs, hotkeys


BIND = b'bind f1 input /echo Hello'


@pytest.mark.parametrize('relocate', [False, True], ids=['buried', 'relocated'])
def test_rescan_of_replaced_action_matches_keep_here(move_setup, tmp_path, relocate):
    page, lib, lines, rows, original = move_setup
    manual = _assignable_page(original)
    for candidate in (page, manual):
        _stage(candidate, rows[0])
        if relocate:
            _change(candidate, '^%e', '^%r')
        _stage(candidate, rows[1])
    manual.keep_here(rows[0])

    statuses = []
    page.status = statuses.append
    lib.write_bytes(lines[0].replace(b'IdleMode', b'CastingMode') + b''.join(lines[1:]))
    page._scan_done(binds(tmp_path))
    assert list(page._pending) == list(manual._pending) == [hs.entry_id(rows[1])]
    assert page._pending == manual._pending
    assert page._doc.same_bindings(manual._doc)
    assert 'moves were undone' in statuses[-1] and 'E' in statuses[-1]
    page.keep_here(rows[1])
    assert page._doc.shared == {'^%e': original}


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason='Rescan drops a shifted source row but leaves its staged Nexus key.')
def test_rescan_of_shifted_line_does_not_leave_an_untracked_nexus_key(move_setup, tmp_path):
    page, lib, lines, rows, original = move_setup
    _stage(page, rows[0])
    lib.write_bytes(b'-- inserted note\n' + b''.join(lines))
    fresh = binds(tmp_path)
    shifted, = [row for row in fresh if row['action'] == rows[0]['action']]
    assert shifted['line_num'] == rows[0]['line_num'] + 1
    page._scan_done(fresh)
    # Either keep a tracked Move on the shifted row or safely cancel the whole Move.
    if hs.entry_id(shifted) in page._pending:
        assert page._doc.shared['^%e'].same_as(hs.plan_move(shifted)[0].entry)
    else:
        assert page._doc.shared == {'^%e': original}


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason='Same-line binds on the same chord collide in rescan identity.')
def test_unchanged_rescan_keeps_move_for_first_of_two_same_line_binds(job, tmp_path):
    source = b"send_command('bind ^e input /ma Cure <t>'); send_command('bind ^e input /ma Dia <t>')\n"
    job.write_bytes(source)
    first, second = binds(tmp_path)
    assert first['line_num'] == second['line_num'] and first['bind_col'] != second['bind_col']
    page = _assignable_page(hp.HotkeyEntry('item', ('Echo Drops', '<me>')))
    _stage(page, first)
    page._scan_done(binds(tmp_path))
    assert [entry['action'] for entry, _, _ in page._pending.values()] == [first['action']]


def _script(tmp_path, action=b'Cure'):
    path = tmp_path / 'scripts' / 'init.txt'
    path.parent.mkdir(parents=True)
    path.write_bytes(b'bind ^e input /ma ' + action + b' <t>\n')
    return path


def _row(tmp_path, path):
    row, = [row for row in hotkeys.scan_all_hotkeys_and_conflicts(str(tmp_path))
            if row.get('source_file') == str(path)]
    return row


@pytest.mark.parametrize('job_first', [False, True], ids=['all-then-job', 'job-then-all'])
def test_apply_turns_off_both_moves_in_their_saved_scopes(job, tmp_path, monkeypatch, job_first):
    # The shared action remains the all-jobs default; the job has its own override.
    script = _script(tmp_path)
    job.write_bytes(b"send_command('bind ^e input /ma Dia <t>')\n")
    shared_row, job_row = _row(tmp_path, script), _row(tmp_path, job)
    assert job_row['job'] == 'RDM'
    page = _assignable_page(hp.HotkeyEntry('item', ('Echo Drops', '<me>')))
    for row in ((job_row, shared_row) if job_first else (shared_row, job_row)):
        _stage(page, row)
    shared_action = hs.plan_move(shared_row)[0].entry
    job_action = hs.plan_move(job_row, ('RDM',))[0].entry
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    page.apply()

    saved, = commits
    assert hp.resolve(saved, 'WAR')['^%e'].entry == shared_action
    assert hp.resolve(saved, 'RDM')['^%e'].entry == job_action
    assert not hotkeys.can_disable_bind(shared_row, fresh=True)
    assert not hotkeys.can_disable_bind(job_row, fresh=True)
    assert script.read_bytes().startswith(b'// [disabled by Vana')
    assert not binds(tmp_path)


@pytest.mark.parametrize('relocate', [False, True], ids=['already-owned', 'change-key'])
def test_apply_turns_off_source_when_action_has_a_nexus_key(tmp_path, monkeypatch, relocate):
    script = _script(tmp_path)
    row = _row(tmp_path, script)
    action = hs.plan_move(row)[0].entry
    original = hp.HotkeyEntry('item', ('Echo Drops', '<me>')) if relocate else action
    page = _assignable_page(original)
    _stage(page, row)
    if relocate:
        _change(page, '^%e', '^%r')
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    statuses = []
    page.status = statuses.append
    page.apply()

    assert not page._pending
    assert len(commits) == int(relocate)
    assert page._saved.shared == ({'^%r': action} if relocate else {'^%e': action})
    assert script.read_bytes().startswith(b'// [disabled by Vana')
    assert 'Turned off 1 key' in statuses[-1]


def test_scan_and_apply_see_rename_replacement_with_same_size_and_mtime(job, tmp_path, monkeypatch):
    old_bytes = b"send_command('bind ^e input /ma Cure <t>')\n"
    new_bytes = old_bytes.replace(b'Cure', b'Doom')
    job.write_bytes(old_bytes)
    row, = binds(tmp_path)
    original = hp.HotkeyEntry('item', ('Echo Drops', '<me>'))
    page = _assignable_page(original)
    _stage(page, row)  # Warm the dry run.
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)

    before = job.stat()
    replacement = job.with_suffix('.new')
    replacement.write_bytes(new_bytes)
    os.utime(replacement, ns=(before.st_atime_ns, before.st_mtime_ns))
    job.rename(job.with_suffix('.old'))
    replacement.rename(job)
    after = job.stat()
    assert (after.st_size, after.st_mtime_ns) == (before.st_size, before.st_mtime_ns)
    assert not hotkeys.can_disable_bind(row)  # New inode invalidates the warm answer.
    page.apply()                             # No rescan before Apply.
    assert not commits and not page._pending and page._doc.shared == {'^%e': original}
    assert page.shown[-1][0] == 'Hotkeys not saved'
    assert job.read_bytes() == new_bytes
    rescanned, = binds(tmp_path)
    assert rescanned['action'] == 'input /ma Doom <t>'


def test_move_availability_follows_each_pages_own_folder(tmp_path):
    left, right = tmp_path / 'left', tmp_path / 'right'
    paths = [_script(root) for root in (left, right)]
    pages = [_assignable_page(hp.HotkeyEntry('item', ('Echo Drops', '<me>'))) for _ in paths]
    for page, root, path in zip(pages, (left, right), paths):
        page._scan_done([_row(root, path)])
        assert hs.plan_move(page.entries[0])[0] is not None
    paths[0].rename(paths[0].with_suffix('.old'))  # Same missing-path behavior as deleting the file.
    assert hs.plan_move(pages[0].entries[0])[0] is None
    assert hs.plan_move(pages[1].entries[0])[0] is not None


@pytest.mark.parametrize(('source', 'sent'), [
    pytest.param(b"local t = {}; send_command(t['a'] or 'BIND')", [BIND], id='missing-table-key'),
    pytest.param(b"local t = {a = false}; send_command(t['a'] or 'BIND')", [BIND], id='false-table-value'),
    pytest.param(b"local function f() return 'a' or 'BIND' end; send_command(f())", [b'a'], id='return'),
    pytest.param(b"local function f() end\nsend_command 'BIND'", [BIND], id='call-statement-after-end'),
    pytest.param(b"local function f(s) send_command(s); return true end\nrepeat until f'BIND' and true",
                 [BIND], id='until-parenless-call'),
    pytest.param(b"repeat until 'a' or 'BIND'", [],
                 marks=pytest.mark.xfail(strict=True, raises=AssertionError,
                                         reason='A truthy string after until fails to suppress the dead or branch.'),
                 id='until-literal-or'),
    pytest.param(b"send_command(('a') or 'BIND')", [b'a'],
                 marks=pytest.mark.xfail(strict=True, raises=AssertionError,
                                         reason='A parenthesized truthy string leaves a dead or branch listed.'),
                 id='parenthesized-left'),
    pytest.param(b"send_command(0 or 'BIND')", [0],
                 marks=pytest.mark.xfail(strict=True, raises=AssertionError,
                                         reason='Lua treats zero as truthy, so the literal after or is never used.'),
                 id='zero-left'),
])
def test_lua_operand_cases_against_luajit(job, tmp_path, lua_bytes, source, sent):
    source = source.replace(b'BIND', BIND)
    job.write_bytes(source)
    actual, _ = run_with_trace(lua_bytes, source)
    assert actual == sent
    assert _scanned(binds(tmp_path)) == [value for value in actual if value == BIND]
