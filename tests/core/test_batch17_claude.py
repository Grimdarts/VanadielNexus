"""Claude's regressions for the batch 16 review fixes: staged moves follow a shifted line or are undone visibly,
and a few more always-true left sides of `or`."""

import pytest

from tests.core.test_batch8_review import binds, job  # noqa: F401
from tests.core.test_batch10_review import lua_bytes  # noqa: F401
from tests.core.test_batch13_review import run_with_trace
from tests.core.test_batch14_review import _assignable_page, _stage, move_setup  # noqa: F401
from tests.core.test_batch15_review import _change, _scanned
from vanadiel_nexus.core import hotkey_sources as hs


BIND = b'bind f1 input /echo Hello'


def test_shifted_line_keeps_the_move_on_its_new_line(move_setup, tmp_path):
    page, lib, lines, rows, original = move_setup
    _stage(page, rows[2])
    lib.write_bytes(b'-- note\n' + b''.join(lines))
    page._scan_done(binds(tmp_path))
    (entry, plan, prev), = page._pending.values()
    assert entry['line_num'] == 4 and entry['action'] == rows[2]['action']
    assert prev == original
    page.keep_here(entry)
    assert page._doc.shared == {'^%e': original}


def test_removed_line_undoes_the_move_and_says_so(move_setup, tmp_path):
    page, lib, lines, rows, original = move_setup
    statuses = []
    page.status = statuses.append
    _stage(page, rows[2])
    lib.write_bytes(lines[0] + lines[1])
    page._scan_done(binds(tmp_path))
    assert not page._pending
    assert page._doc.shared == {'^%e': original}
    assert 'moves were undone' in statuses[-1]


def test_two_lines_that_could_be_the_move_undo_it(move_setup, tmp_path):
    page, lib, lines, rows, original = move_setup
    _stage(page, rows[2])
    lib.write_bytes(b'-- note\n' + lines[2] + b''.join(lines))      # the staged bind now appears twice
    page._scan_done(binds(tmp_path))
    assert not page._pending
    assert page._doc.shared == {'^%e': original}


def test_relocated_move_follows_a_shifted_line(move_setup, tmp_path):
    page, lib, lines, rows, original = move_setup
    _stage(page, rows[0])
    _change(page, '^%e', '^%r')
    lib.write_bytes(b'-- note\n' + b''.join(lines))
    page._scan_done(binds(tmp_path))
    nid, = page._pending
    assert nid[1] == 2 and page._moves_at() == {nid: '^%r'}
    page.keep_here(page._pending[nid][0])
    assert page._doc.shared == {'^%e': original}


def test_same_line_binds_have_their_own_identity(job, tmp_path):
    job.write_bytes(b"send_command('bind ^e input /ma Cure <t>'); send_command('bind ^e input /ma Dia <t>')\n")
    first, second = binds(tmp_path)
    assert hs.entry_id(first) != hs.entry_id(second)


@pytest.mark.parametrize(('source', 'sent'), [
    pytest.param(b"send_command(true or 'BIND')", [True], id='true-left'),
    pytest.param(b"send_command(((1.5)) or 'BIND')", [1.5], id='nested-number'),
    pytest.param(b"local function f() return false end; send_command(f('a') or 'BIND')", [BIND], id='call-left'),
    pytest.param(b"local x = false; send_command(not 0 or 'BIND')", [BIND], id='not-number'),
    pytest.param(b"local x = 1; send_command(x - 0 or 'BIND')", [1], id='arith-left-kept'),
])
def test_more_or_left_sides_against_luajit(job, tmp_path, lua_bytes, source, sent):
    source = source.replace(b'BIND', BIND)
    job.write_bytes(source)
    actual, _ = run_with_trace(lua_bytes, source)
    assert actual == sent
    listed = _scanned(binds(tmp_path))
    if BIND in actual:
        assert listed == [BIND]
    else:
        # A dead branch may still be listed when Scan can't prove it (x - 0): never hidden when it's sent.
        assert listed in ([], [BIND])
