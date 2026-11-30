"""LuaJIT cross-checks for the batch 12 Hotkeys review."""

import os

import pytest

from tests.core.test_batch8_review import binds, job  # noqa: F401
from tests.core.test_batch10_review import lua_bytes  # noqa: F401
from vanadiel_nexus.core import hotkey_sources as hs, hotkeys
from vanadiel_nexus.core.hotkey_sources import plan_move


def sent_commands(lua_bytes, source):
    lua_bytes.execute(b"""
        sent = {}
        function send_command(command)
            sent[#sent + 1] = command
        end
        windower = {send_command = send_command}
        obj = {send_command = function(self, command) send_command(command) end}
    """)
    lua_bytes.execute(source)
    return list(lua_bytes.globals()[b'sent'].values())


@pytest.mark.parametrize(('opener', 'closer'), [
    pytest.param(b'send_command[[', b']]', id='global-long'),
    pytest.param(b'windower.send_command"', b'"', id='windower-quoted'),
    pytest.param(b"send_command'", b"'", id='global-quoted'),
])
def test_parenless_one_line_can_be_turned_off(job, tmp_path, lua_bytes, opener, closer):
    source = opener + b'bind f1 input /ma Cure <t>' + closer
    job.write_bytes(source)
    assert sent_commands(lua_bytes, source) == [b'bind f1 input /ma Cure <t>']
    row, = binds(tmp_path)
    assert hotkeys.rebind(row, 'F2')
    assert sent_commands(lua_bytes, job.read_bytes()) == [b'bind f2 input /ma Cure <t>']
    row, = binds(tmp_path)
    assert hotkeys.disable_bind(row)
    assert sent_commands(lua_bytes, job.read_bytes()) == []


@pytest.mark.parametrize(('prefix', 'body', 'suffix'), [
    pytest.param(b"send_command'", b'first\\nsecond', b"'", id='global-quoted'),
    pytest.param(b'send_command[[', b'first\nsecond', b']]', id='global-long'),
    pytest.param(b'windower.send_command"', b'first\\\nsecond', b'"', id='windower-quoted'),
    pytest.param(b'obj:send_command([[', b'first\nsecond', b']])', id='method-call'),
    pytest.param(b'send_command(--[=[' + b'x' * 201 + b']=][[', b'first\nsecond', b']])', id='long-comment-gap'),
])
def test_executed_multiline_bind_appears_in_scan(job, tmp_path, lua_bytes, prefix, body, suffix):
    source = prefix + b'bind f1 ' + body + suffix
    job.write_bytes(source)
    assert sent_commands(lua_bytes, source) == [b'bind f1 first\nsecond']
    assert [(row['raw_key'], row['action']) for row in binds(tmp_path)] == [('f1', 'first\nsecond')]


@pytest.mark.parametrize('replace_file', [False, True], ids=['rewrite', 'rename-and-replace'])
def test_move_rechecks_same_size_same_mtime_lua(job, tmp_path, replace_file):
    bind = b"send_command('bind f1 input /ma Cure <t>')"
    standalone = b'    ' + bind + b' ' * len(b' then end')
    conditional = b'if  ' + bind + b' then end'
    job.write_bytes(standalone)
    row, = binds(tmp_path)
    assert plan_move(row, ['RDM'])[0] is not None

    saved = job.stat()
    if replace_file:
        job.rename(job.with_suffix('.previous'))
    job.write_bytes(conditional)
    os.utime(job, ns=(saved.st_atime_ns, saved.st_mtime_ns))
    assert job.stat().st_size == saved.st_size
    assert job.stat().st_mtime_ns == saved.st_mtime_ns
    # Same place, key and action (the line text and file fingerprint are new, which is the point)
    assert [hs.entry_id(r) for r in binds(tmp_path)] == [hs.entry_id(row)]
    assert binds(tmp_path)[0]['action'] == row['action']
    assert not hotkeys.disable_bind(row)
    assert job.read_bytes() == conditional
    assert plan_move(row, ['RDM'])[0] is None
