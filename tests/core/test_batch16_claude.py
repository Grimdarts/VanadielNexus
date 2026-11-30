"""Claude's regressions for the batch 15 fixes: the and/or/not and bracket-less call rules must not hide binds
LuaJIT really sends, a table field named send_command isn't a shadow, and Apply with two Moves on one key turns
off only the line whose action Nexus saved."""

from tests.core.test_batch8_review import binds, job  # noqa: F401
from tests.core.test_batch10_review import lua_bytes  # noqa: F401
from tests.core.test_batch13_review import run_with_trace
from tests.core.test_batch14_review import _stage, move_setup  # noqa: F401
from tests.core.test_batch15_review import _capture_nexus_save
from vanadiel_nexus.core import hotkey_sources as hs


def _scanned(tmp_path):
    return [(r['raw_key'], r['action']) for r in binds(tmp_path)]


def test_ternary_else_branch_still_counts(job, tmp_path, lua_bytes):
    source = b"local c = false\nsend_command(c and 'bind f1 input /ma Cure <t>' or 'bind f2 input /ma Haste <me>')"
    job.write_bytes(source)
    assert run_with_trace(lua_bytes, source)[0] == [b'bind f2 input /ma Haste <me>']
    assert ('f2', 'input /ma Haste <me>') in _scanned(tmp_path)


def test_comparison_before_or_still_counts(job, tmp_path, lua_bytes):
    source = b"local x = 'y'\nsend_command(x == 'z' or 'bind f2 input /ma Haste <me>')"
    job.write_bytes(source)
    assert run_with_trace(lua_bytes, source)[0] == [b'bind f2 input /ma Haste <me>']
    assert _scanned(tmp_path) == [('f2', 'input /ma Haste <me>')]


def test_table_field_named_send_command_is_not_a_shadow(job, tmp_path, lua_bytes):
    source = b"local t2 = {send_command = mark}\nsend_command('bind f1 input /ma Cure <t>')"
    job.write_bytes(source)
    assert run_with_trace(lua_bytes, source)[0] == [b'bind f1 input /ma Cure <t>']
    assert _scanned(tmp_path) == [('f1', 'input /ma Cure <t>')]


def test_apply_turns_off_only_the_saved_moves_line(move_setup, tmp_path, monkeypatch):
    page, lib, lines, rows, _ = move_setup
    second = hs.plan_move(rows[1])[0].entry
    _stage(page, rows[0])
    _stage(page, rows[1])
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    statuses = []
    page.status = statuses.append
    page.apply()
    assert commits and list(commits[-1].shared.values()) == [second]
    after = lib.read_bytes().splitlines(keepends=True)
    assert after[0] == lines[0]                       # its action has no Nexus key: it stays on
    assert after[1] != lines[1] and b'--' in after[1]  # moved into Nexus: turned off
    assert 'Left on in their files' in statuses[-1]
