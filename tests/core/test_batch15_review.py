"""Batch 15 cross-check of Hotkeys scanning, Turn off and staged moves."""

from types import SimpleNamespace

import pytest

from tests.core.test_batch8_review import binds, job  # noqa: F401
from tests.core.test_batch10_review import lua_bytes  # noqa: F401
from tests.core.test_batch13_review import run_with_trace
from tests.core.test_batch14_review import _assignable_page, _stage, move_setup  # noqa: F401
from vanadiel_nexus.core import hotkey_profile as hp, hotkey_sources as hs, hotkeys


BIND = b'bind f1 input /echo Hello'


def _scanned(rows):
    return [f"bind {row['raw_key']} {row['action']}".encode() for row in rows]


def _gap(reason):
    return pytest.mark.xfail(strict=True, raises=AssertionError, reason=reason)


@pytest.mark.parametrize(('source', 'expected'), [
    (b"send_command('bind ' .. 'f1 ' .. 'input ' .. '/echo Hello')", BIND),
    (b"send_command([=[bind f1 ]=] .. [[input /echo ]] .. 'Hello')", BIND),
    (b"send_command(('bind ' .. 'f1 ' .. 'input /echo Hello'):upper())", BIND.upper()),
    (b"send_command(('bind f1 input /echo Hello'):upper():lower())", BIND.lower()),
    (b"local obj = t; obj:send_command('bind f1 ' .. 'input /echo Hello')", BIND),
    (b"windower.send_command('bind f1 ' .. 'input /echo Hello')", BIND),
    pytest.param(
        b"send_command(('BIND'):upper())".replace(b"'BIND'", b"'bind f1 input /echo caf\xc3\xa9'"),
        b'BIND F1 INPUT /ECHO caf\xc3\xa9'.replace(b'caf', b'CAF'),
        marks=_gap('Unicode uppercasing changes UTF-8 bytes LuaJIT leaves alone.'),
        id='utf8-case',
    ),
])
def test_computed_scan_matches_luajit_and_refuses_turn_off(job, tmp_path, lua_bytes, source, expected):
    job.write_bytes(source)
    assert run_with_trace(lua_bytes, source)[0] == [expected]
    rows = binds(tmp_path)
    literal, = hotkeys._lua_binds(source.decode())
    assert literal['computed'] is True
    for row in rows:
        assert not hotkeys.can_disable_bind(row, fresh=True)
        assert not hotkeys.disable_bind(row)
    assert job.read_bytes() == source
    assert _scanned(rows) == [b'bind' + expected[4:]]


@pytest.mark.parametrize(('expression', 'suffix'), [
    (b"'BIND' .. 2", b'2'),
    (b"'BIND' .. suffix", b'!'),
    (b"'BIND' .. ...", b'!'),
    (b"...", b''),
])
def test_nonliteral_argument_is_not_guessed(job, tmp_path, lua_bytes, expression, suffix):
    source = b"local suffix = '!'\nlocal function call(...)\n  send_command(EXPR)\nend\n"
    source = source.replace(b'EXPR', expression.replace(b'BIND', BIND))
    source += b"call('bind ' .. 'f1 input /echo Hello')\n" if expression == b'...' else b"call('!')\n"
    job.write_bytes(source)
    assert run_with_trace(lua_bytes, source)[0] == [BIND + suffix]
    assert not binds(tmp_path)


@pytest.mark.parametrize('source', [
    b"send_command('BIND', ...)",
    b"send_command 'BIND';\n(function() mark('next') end)()",
    b"local function f(s) send_command(s); return '' end\nlocal r = f('BIND') .. 'suffix'",
    pytest.param(
        b"local function f(s) send_command(s); return '' end\nlocal r = f'BIND' .. 'suffix'",
        marks=_gap('Concatenating the return of a quoted shorthand call hides its argument.'),
        id='short-call-return-concat',
    ),
    pytest.param(
        b"local function f(s) send_command(s); return '' end\nlocal r = f[[BIND]] .. 'suffix'",
        marks=_gap('Concatenating the return of a long-string shorthand call hides its argument.'),
        id='long-call-return-concat',
    ),
    pytest.param(
        b"local function f(s) send_command(s); return {'result'} end\nlocal r = f'BIND'\n[1]",
        marks=_gap('Indexing a shorthand call result on the next line hides the argument.'),
        id='next-line-index',
    ),
])
def test_scan_keeps_literal_used_as_call_argument(job, tmp_path, lua_bytes, source):
    source = source.replace(b'BIND', BIND)
    job.write_bytes(source)
    assert run_with_trace(lua_bytes, source)[0] == [BIND]
    assert _scanned(binds(tmp_path)) == [BIND]


@pytest.mark.parametrize('expression', [
    b"'prefix' .. ('BIND')",
    pytest.param(
        b"'different' or 'BIND'",
        marks=_gap('A literal operand of a larger logical expression is treated as a standalone bind.'),
        id='logical-operand',
    ),
    pytest.param(
        b"not ('BIND')",
        marks=_gap('A literal under unary not is listed although no bind string is passed.'),
        id='unary-not',
    ),
])
def test_scan_omits_literal_operands(job, tmp_path, lua_bytes, expression):
    source = b"windower.send_command(" + expression.replace(b'BIND', BIND) + b")"
    job.write_bytes(source)
    expected = {b"'prefix' .. ('BIND')": b'prefix' + BIND,
                b"'different' or 'BIND'": b'different', b"not ('BIND')": False}
    assert run_with_trace(lua_bytes, source)[0] == [expected[expression]]
    assert not binds(tmp_path)


@pytest.mark.parametrize('declaration', [
    b"local M = {}; function M.send_command(c) end\n",
    b"local send_commander = mark\n",
])
def test_unrelated_names_do_not_shadow(job, tmp_path, lua_bytes, declaration):
    source = declaration + b"send_command('BIND')".replace(b'BIND', BIND)
    job.write_bytes(source)
    assert run_with_trace(lua_bytes, source)[0] == [BIND]
    assert _scanned(binds(tmp_path)) == [BIND]


@_gap('Global assignment replaces the plain callee at runtime but Scan still reports it.')
def test_global_assignment_shadows_plain_calls(job, tmp_path, lua_bytes):
    source = b"send_command = function(c) mark(c) end\nsend_command('BIND')".replace(b'BIND', BIND)
    job.write_bytes(source)
    assert run_with_trace(lua_bytes, source) == ([], [BIND])
    assert not binds(tmp_path)


@pytest.mark.parametrize('line', [
    b'bind ^e\tinput /ma Cure <t>\n',
    b'bind ^e    input /ma Cure <t>  \r\n',
    b'bind ^e input /ma Cure <t>\r',
    b'bind ^e input /ma Cure <t> ; comment\n',
    b'BIND ^e input /ma Cure <t>\n',
    b'    bind ^e input /ma Cure <t>\n',
])
def test_unchanged_init_row_finds_its_own_line(tmp_path, line):
    script = tmp_path / 'scripts' / 'init.txt'
    script.parent.mkdir()
    script.write_bytes(line)

    def script_rows():
        return [row for row in hotkeys.scan_all_hotkeys_and_conflicts(str(tmp_path))
                if row.get('source_file') == str(script)]

    row, = script_rows()
    assert hotkeys.can_disable_bind(row, fresh=True)
    assert script.read_bytes() == line
    assert hotkeys.disable_bind(row)
    assert script.read_bytes() == b"// [disabled by Vana'diel Nexus] " + line
    assert not script_rows()


def _change(page, current, new, job=''):
    action = hp.describe(page._doc.scope(job)[current])
    assert page.assign(action, new, replace_chord=current, job=job)


def test_keep_here_after_two_key_changes(move_setup):
    page, _, _, rows, original = move_setup
    _stage(page, rows[0])
    _change(page, '^%e', '^%r')
    _change(page, '^%r', '^%t')
    page.keep_here(rows[0])
    assert page._doc.shared == {'^%e': original}
    assert not page._pending


@_gap('Undoing a relocated Move under a second Move loses the original binding on the old chord.')
def test_keep_here_after_change_key_and_second_move(move_setup):
    page, _, _, rows, original = move_setup
    _stage(page, rows[0])
    _change(page, '^%e', '^%r')
    _stage(page, rows[1])
    page.keep_here(rows[0])
    assert set(page._doc.shared) == {'^%e'}
    assert page._doc.shared['^%e'] == hs.plan_move(rows[1])[0].entry
    page.keep_here(rows[1])
    assert page._doc.shared == {'^%e': original}


def test_first_of_three_moves_goes_stale(move_setup):
    page, lib, lines, rows, original = move_setup
    for row in rows:
        _stage(page, row)
    lib.write_bytes(b'-- stale first\n' + b''.join(lines[1:]))
    page.apply()
    assert page.shown[-1][0] == 'Hotkeys not saved'
    assert list(page._pending) == [hs.entry_id(row) for row in rows[1:]]
    assert page._doc.shared == {'^%e': hs.plan_move(rows[2])[0].entry}
    page.keep_here(rows[2])
    assert page._doc.shared == {'^%e': hs.plan_move(rows[1])[0].entry}
    page.keep_here(rows[1])
    assert page._doc.shared == {'^%e': original}


def test_keep_here_on_job_move_reveals_shared_key(move_setup):
    page, _, _, rows, original = move_setup
    row = dict(rows[2], job='RDM')
    _stage(page, row)
    assert hp.resolve(page._doc, 'RDM')['^%e'].entry == hs.plan_move(row, ('RDM',))[0].entry
    assert page._doc.shared == {'^%e': original}
    page.keep_here(row)
    assert not page._doc.scope('RDM')
    assert hp.resolve(page._doc, 'RDM')['^%e'].entry == original


def test_keep_here_on_buried_move_before_apply(move_setup):
    page, _, _, rows, original = move_setup
    for row in rows:
        _stage(page, row)
    page.keep_here(rows[1])
    assert list(page._pending) == [hs.entry_id(rows[0]), hs.entry_id(rows[2])]
    assert page._doc.shared == {'^%e': hs.plan_move(rows[2])[0].entry}
    page.keep_here(rows[2])
    assert page._doc.shared == {'^%e': hs.plan_move(rows[0])[0].entry}
    page.keep_here(rows[0])
    assert page._doc.shared == {'^%e': original}


def _capture_nexus_save(page, tmp_path, monkeypatch):
    page.ctx = SimpleNamespace(data_dir=str(tmp_path), windower_dir=str(tmp_path), bridge=None)
    page._reader = None
    commits = []
    monkeypatch.setattr(hp, 'plan_hotkeys_save',
                        lambda *_a, **_kw: SimpleNamespace(doc=page._doc.copy(), revisions_after={}))
    monkeypatch.setattr(hp, 'commit_hotkeys_save', lambda plan, *_a, **_kw: commits.append(plan.doc))
    monkeypatch.setattr(hp, 'apply_live', lambda *_a: '')
    return commits


@_gap('A rescan replaces the approved action on a staged script row with the new action.')
def test_apply_after_rescan_preserves_same_key_replacement(tmp_path, monkeypatch):
    script = tmp_path / 'scripts' / 'init.txt'
    script.parent.mkdir()
    source = b'bind ^e input /ma Cure <t>\n'
    script.write_bytes(source)

    def scan():
        return hotkeys.scan_all_hotkeys_and_conflicts(str(tmp_path))

    page = _assignable_page(hp.HotkeyEntry('item', ('Echo Drops', '<me>')))
    row, = [row for row in scan() if row.get('source_file') == str(script)]
    _stage(page, row)
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    replacement = source.replace(b'Cure', b'Haste')
    script.write_bytes(replacement)
    page._scan_done(scan())
    page.apply()
    assert script.read_bytes() == replacement
    assert not commits


@_gap('Applying two conflicting Moves disables the first source even though the saved key only runs the second.')
def test_apply_keeps_source_for_displaced_move(move_setup, tmp_path, monkeypatch):
    page, lib, lines, rows, _ = move_setup
    first = hs.plan_move(rows[0])[0].entry
    _stage(page, rows[0])
    _stage(page, rows[1])
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    page.apply()
    if not commits:
        assert lib.read_bytes() == b''.join(lines)
        return
    saved_entries = commits[-1].shared.values()
    if not any(entry.same_as(first) for entry in saved_entries):
        assert lib.read_bytes().splitlines(keepends=True)[0] == lines[0]
