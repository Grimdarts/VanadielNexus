"""LuaJIT and writer controls from the batch 10 review."""
import os

import pytest

from tests.core import test_framework_writer as single
from tests.core import test_framework_writer_pair as pair
from tests.core.test_batch8_review import binds, job, lua_error  # noqa: F401
from vanadiel_nexus.core import framework_writer as fw
from vanadiel_nexus.core.hotkeys import _lua_lex, disable_bind, rebind


@pytest.fixture
def lua_bytes():
    return pytest.importorskip('lupa.luajit21').LuaRuntime(encoding=None)


@pytest.mark.parametrize('action', [
    'Café'.encode() + rb'\xC3\169',
    rb'Before\xC3\x28After',
    rb'Before\0After',
    b'Before\0After',
], ids=['mixed-utf8', 'invalid-utf8-escape', 'escaped-nul', 'literal-nul'])
def test_action_matches_luajit_and_edits_preserve_source(job, tmp_path, lua_bytes, action):
    literal = b"'bind ^f3 " + action + b"'"
    source = b'  send_command(' + literal + b')\r\n-- unrelated \xff\r\n'
    expected = lua_bytes.eval(literal).removeprefix(b'bind ^f3 ')
    job.write_bytes(source)
    row, = binds(tmp_path)
    assert row['action'].encode('utf-8', 'surrogateescape') == expected
    changed = source.replace(b'^f3', b'^f4')
    assert rebind(row, 'CTRL+F4')
    assert job.read_bytes() == changed
    row, = binds(tmp_path)
    assert disable_bind(row)
    assert job.read_bytes() == b"-- [disabled by Vana'diel Nexus] " + changed
    assert binds(tmp_path) == []


def test_literal_non_utf8_action_matches_luajit(job, tmp_path, lua_bytes):
    literal = b"'bind ^f3 Before\xffAfter'"
    job.write_bytes(b'send_command(' + literal + b')')
    row, = binds(tmp_path)
    assert row['action'].encode('utf-8', 'surrogateescape') == lua_bytes.eval(literal)[len(b'bind ^f3 '):]


@pytest.mark.parametrize('edit', [
    pytest.param(lambda row: rebind(row, 'CTRL+F4'), id='change-key'),
    pytest.param(disable_bind, id='turn-off'),
])
def test_edit_literal_non_utf8_action_preserves_bytes(job, tmp_path, edit):
    source = b"send_command('bind ^f3 Before\xffAfter')\r\n"
    job.write_bytes(source)
    row, = binds(tmp_path)
    changed = edit(row)
    if edit is disable_bind:
        expected = b"-- [disabled by Vana'diel Nexus] " + source
    else:
        expected = source.replace(b'^f3', b'^f4')
    assert (changed, job.read_bytes()) == (True, expected)


def test_escaped_crlf_is_one_break_before_action(job, tmp_path, lua_bytes):
    literal = b"'bind ^f3 " + b'\\\r\n' + b"Active'"
    assert lua_bytes.eval(literal) == b'bind ^f3 \nActive'
    source = b'send_command(' + literal + b')\r\n'
    job.write_bytes(source)
    row, = binds(tmp_path)
    assert (row['line_num'], row['action']) == (1, 'Active')
    assert rebind(row, 'CTRL+F4')
    assert job.read_bytes() == source.replace(b'^f3', b'^f4')


def test_escaped_crlf_inside_action_still_lists_the_bind(job, tmp_path, lua_bytes):
    literal = b"'bind ^f3 Before" + b'\\\r\n' + b"After'"
    assert lua_bytes.eval(literal) == b'bind ^f3 Before\nAfter'
    job.write_bytes(b'send_command(' + literal + b')')
    assert [(row['raw_key'], row['action']) for row in binds(tmp_path)] == [('^f3', 'Before\nAfter')]


@pytest.mark.parametrize('bad_escape', [rb'\x', rb'\u{', rb'\u', b'\\\xc3\xa9'],
                         ids=['empty-hex', 'open-unicode', 'bare-unicode', 'non-ascii-letter'])
@pytest.mark.parametrize('closing', [b"')\r\nsend_command('bind ^f4 Later')", b''],
                         ids=['closed-literal', 'end-of-file'])
def test_invalid_escape_hides_only_its_literal(job, tmp_path, lua_bytes, bad_escape, closing):
    source = b"send_command('bind ^f3 Broken" + bad_escape + closing
    with pytest.raises(lua_error()):
        lua_bytes.compile(source)
    job.write_bytes(source)
    assert [row['raw_key'] for row in binds(tmp_path)] == (['^f4'] if closing else [])


@pytest.mark.parametrize(('opener', 'kind'), [(b'--[[', 'comment'), (b'local text = [[', 'ulstr')])
def test_unclosed_long_token_keeps_prior_bind_editable(job, tmp_path, lua_bytes, opener, kind):
    source = (b"send_command('bind ^f3 Active')\r\n" + opener +
              b"\r\nsend_command('bind ^f2 Hidden')\r\nreturn 42\r\n")
    with pytest.raises(lua_error()):
        lua_bytes.compile(source)
    assert _lua_lex(source.decode())[-1][0] == kind
    job.write_bytes(source)
    row, = binds(tmp_path)
    assert row['raw_key'] == '^f3'
    assert rebind(row, 'CTRL+F4')
    changed = source.replace(b'^f3', b'^f4')
    assert job.read_bytes() == changed
    row, = binds(tmp_path)
    assert disable_bind(row)
    assert job.read_bytes() == b"-- [disabled by Vana'diel Nexus] " + changed
    assert binds(tmp_path) == []


@pytest.fixture(params=['single', 'pair'])
def writer(request):
    module = single if request.param == 'single' else pair
    return module.commit, request.getfixturevalue(f'{request.param}_env'), 1 if module is single else 2


single_env = single.env
pair_env = pair.env


@pytest.mark.skipif(os.name != 'nt', reason='Exercises native Windows writer transactions.')
def test_sweep_accepts_journal_written_by_transaction(writer, monkeypatch):
    commit, env, count = writer
    write_journal = fw._write_journal
    observed = []

    def inspect(directory, payload):
        journal = write_journal(directory, payload)
        rows = payload['files'] if count == 2 else [payload]
        backups = fw._journal_backups(directory)
        assert backups == {os.path.normcase(os.path.abspath(row['backup'])) for row in rows}
        observed.append(journal)
        return journal

    monkeypatch.setattr(fw, '_write_journal', inspect)
    commit(env)
    assert len(observed) == 1


def test_raw_byte_or_multiline_action_is_not_moved_to_nexus():
    from vanadiel_nexus.core.hotkey_sources import nexus_entry_for

    for action in ('input /ma "Cure\udcff" <t>', 'input /ma "Cure\nIV" <t>', 'input /ma "Cure\0" <t>'):
        assert nexus_entry_for(action)[0] is None
    assert nexus_entry_for('input /ma "Cure IV" <t>')[0] is not None
