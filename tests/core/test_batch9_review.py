"""LuaJIT and journal checks for the batch 8 writer changes."""
import os

import pytest

from tests.core.test_batch8_review import (
    binds, env, job, lua, lua_error, prune, write_entry,
)
from tests.core.test_framework_writer import NEW, NOW, OLD, _fake_backups, sha
from vanadiel_nexus.core import framework_writer as fw
from vanadiel_nexus.core.hotkeys import disable_bind, rebind


_invalid_escape = pytest.mark.xfail(strict=True, reason="Scanner offers a bind with a LuaJIT-invalid escape.")
_split_utf8 = pytest.mark.xfail(strict=True, reason="LuaJIT byte escapes are decoded one code point at a time.")


@pytest.mark.parametrize('escape', [
    pytest.param(r'\256', marks=_invalid_escape, id='decimal-over-255'),
    pytest.param(r'\xA', marks=_invalid_escape, id='hex-needs-two-digits'),
    pytest.param(r'\u{}', marks=_invalid_escape, id='empty-unicode'),
    pytest.param(r'\u{D800}', marks=_invalid_escape, id='surrogate'),
    pytest.param(r'\u{110000}', marks=_invalid_escape, id='unicode-over-limit'),
    pytest.param(r'\q', marks=_invalid_escape, id='unknown-escape'),
    pytest.param('\\١', marks=_invalid_escape, id='non-ascii-decimal'),
])
def test_scanner_hides_bind_with_invalid_escape(job, tmp_path, lua, escape):
    source = f"send_command('bind ^f3 Active{escape}')"
    with pytest.raises(lua_error()):
        lua.compile(source)
    job.write_text(source, encoding='utf-8')
    assert binds(tmp_path) == []


@pytest.mark.parametrize('suffix', ['\\', r'\z', '\\z \t\r\n'])
def test_unfinished_escape_at_eof_does_not_scan(job, tmp_path, lua, suffix):
    source = "send_command('bind ^f3 Active" + suffix
    with pytest.raises(lua_error()):
        lua.compile(source)
    job.write_bytes(source.encode())
    assert binds(tmp_path) == []


@pytest.mark.parametrize(('literal', 'value'), [
    (r'\x5e', '^'),
    (r'\u{000000005E}', '^'),
    (r'\u{10FFFF}', '\U0010ffff'),
    (r'\u{0}', '\0'),
    (r'\z' + ' \t', ''),
    pytest.param(r'\195\169', 'é', marks=_split_utf8),
    pytest.param(r'\xC3\xA9', 'é', marks=_split_utf8),
], ids=['hex', 'unicode-leading-zeroes', 'unicode-max', 'unicode-nul', 'ascii-z',
        'decimal-utf8', 'hex-utf8'])
def test_decoder_agrees_with_luajit(job, tmp_path, lua, literal, value):
    command = f"'bind ^f3 Before{literal}After'"
    assert lua.eval(command) == f'bind ^f3 Before{value}After'
    job.write_text(f'send_command({command})', encoding='utf-8')
    row, = binds(tmp_path)
    assert row['action'] == f'Before{value}After'


@pytest.mark.xfail(strict=True, reason="The decoder treats Unicode NBSP after backslash-z as Lua whitespace.")
def test_z_does_not_discard_non_ascii_space(job, tmp_path, lua):
    command = "'bind ^f3 Before\\z\u00a0After'"
    assert lua.eval(command) == 'bind ^f3 Before\u00a0After'
    job.write_text(f'send_command({command})', encoding='utf-8')
    row, = binds(tmp_path)
    assert row['action'] == 'Before\u00a0After'


def test_max_decimal_escape_can_be_rebound_without_changing_byte(job, tmp_path):
    lua_bytes = pytest.importorskip('lupa.luajit21').LuaRuntime(encoding=None)
    source = rb"return ('bind ^f3 Before\255After')"
    assert lua_bytes.execute(source) == b'bind ^f3 Before\xffAfter'
    job.write_bytes(source)
    row, = binds(tmp_path)
    assert rebind(row, 'CTRL+F4')
    result = job.read_bytes()
    assert result == source.replace(b'^f3', b'^f4')
    assert lua_bytes.execute(result) == b'bind ^f4 Before\xffAfter'


@pytest.mark.xfail(strict=True, reason="An unterminated long string is still scanned as a bind.")
def test_unfinished_long_string_does_not_scan(job, tmp_path, lua):
    source = 'send_command([=[bind ^f3 Active'
    with pytest.raises(lua_error()):
        lua.compile(source)
    job.write_text(source, encoding='utf-8')
    assert binds(tmp_path) == []


def _execute(lua, source):
    calls = []
    lua.globals().send_command = calls.append
    lua.globals().record = calls.append
    return lua.execute(source), calls


@pytest.mark.parametrize('eol', ['\n', '\r\n', '\r'], ids=['LF', 'CRLF', 'CR'])
@pytest.mark.parametrize(('statement', 'trailer', 'rest', 'other'), [
    ("send_command('bind ^f3 Active');", ' record(1) --[[', 'long comment\n]]', 1),
    ("send_command('bind ^f3 Active');", ' local text = [=[', 'long string\n]=]\nrecord(text)', 'long string\n'),
    ("send_command('bind ^f3 Active ]=]');", ' --[[', 'long comment\n]]\nrecord(2)', 2),
], ids=['two-statements-and-comment', 'separate-long-string', 'delimiter-in-statement'])
def test_turn_off_wraps_only_the_call(job, tmp_path, lua, eol, statement, trailer, rest, other):
    source = eol.join((statement + trailer, *rest.split('\n'), 'return 42', ''))
    result, calls = _execute(lua, source)
    assert result == 42 and calls[1:] == [other]
    job.write_bytes(source.encode())
    row, = binds(tmp_path)
    assert disable_bind(row)
    rewritten = job.read_bytes().decode()
    level = '==' if ']=]' in statement else '='
    expected = f'--[{level}[disabled by Vana\'diel Nexus: {statement}]{level}]'
    assert rewritten == source.replace(statement, expected, 1)
    assert _execute(lua, rewritten) == (42, [other])
    assert binds(tmp_path) == []


def test_turn_off_refuses_a_long_string_argument_after_the_call(job, tmp_path, lua):
    source = "send_command('bind ^f3 Active') [[\nextra argument\n]]\n"
    assert lua.compile(source)
    job.write_bytes(source.encode())
    row, = binds(tmp_path)
    assert not disable_bind(row)
    assert job.read_bytes() == source.encode()


@pytest.mark.parametrize('source', [
    "while\n--[=[ comment ]=]\nsend_command('bind ^f3 Active') do break end",
    "while not send_command('bind ^f3 Active') do break end",
    "while true and send_command('bind ^f3 Active') do break end",
    "for i = 1, send_command('bind ^f3 Active') do break end",
    "for i = 1, 2, send_command('bind ^f3 Active') do break end",
    "for k in send_command('bind ^f3 Active') do break end",
    "for k in next, send_command('bind ^f3 Active') do break end",
], ids=['while-comment', 'while-not', 'while-and', 'for-upper', 'for-step', 'for-in', 'for-in-comma'])
def test_turn_off_refuses_expression_immediately_before_do(job, tmp_path, lua, source):
    assert lua.compile(source)
    job.write_bytes(source.encode())
    row, = binds(tmp_path)
    assert not disable_bind(row)
    assert job.read_bytes() == source.encode()


def _single_row(env, backup):
    return {'destination': str(env.dest), 'preimage_sha256': sha(OLD),
            'new_sha256': sha(NEW), 'backup': backup}


def _journal(env, **fields):
    return {'version': fw.JOURNAL_VERSION, 'root': str(env.root), 'created': NOW.isoformat(), **fields}


@pytest.mark.skipif(os.name != 'nt', reason='Tests Windows backup archival.')
@pytest.mark.parametrize('shape', [
    'wrong-kind', 'three-rows', 'non-string-backup', 'single-with-files',
    pytest.param('mixed-pair', marks=pytest.mark.xfail(
        strict=True, reason="A mixed journal can lose the backup named at the top level.")),
    pytest.param('pair-without-files', marks=pytest.mark.xfail(
        strict=True, reason="A pair journal without file rows is accepted as a single journal.")),
])
def test_prune_stops_on_ambiguous_journal_shape(env, shape):
    old, newest = _fake_backups(env, 2)
    nested = _single_row(env, str(env.backups / 'Other.lua'))
    top = _single_row(env, str(env.backups / old))
    fields = {
        'wrong-kind': dict(kind='unknown', files=[nested, nested]),
        'three-rows': dict(kind='pair', files=[nested, nested, nested]),
        'non-string-backup': dict(kind='pair', files=[nested, dict(nested, backup=3)]),
        'single-with-files': dict(top, files=[nested, nested]),
        'mixed-pair': dict(top, kind='pair', files=[nested, nested]),
        'pair-without-files': dict(nested, kind='pair'),
    }[shape]
    write_entry(env, 'pending.json', _journal(env, **fields))
    assert prune(env) == []
    assert all((env.backups / name).is_file() for name in (old, newest))


@pytest.mark.skipif(os.name != 'nt', reason='Tests Windows backup archival.')
def test_prune_accepts_single_and_pair_writer_shapes_across_514_journals(env):
    single, paired, movable, newest = _fake_backups(env, 4)
    for index in range(512):
        row = _single_row(env, str(env.backups / f'Other.{index}.lua'))
        write_entry(env, f'{index:04d}.json', _journal(env, **row))
    write_entry(env, '0512.json', _journal(env, **_single_row(env, str(env.backups / single))))
    row = _single_row(env, str(env.backups / paired))
    other = dict(row, destination=str(env.root / 'Another.lua'), backup=str(env.backups / 'Another.lua'))
    write_entry(env, '0513.json', _journal(env, kind='pair', files=[row, other]))
    assert prune(env) == [env.backups / 'archive' / movable]
    assert all((env.backups / name).is_file() for name in (single, paired, newest))
