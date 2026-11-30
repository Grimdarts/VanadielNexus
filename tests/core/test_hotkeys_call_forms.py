"""Turn off for every Lua call form: no brackets, the call head on an earlier line, a string that runs over
several lines. Each case is run in LuaJIT before and after, so 'turned off' means the bind is really gone."""

import pytest

from tests.core.test_batch8_review import binds, job  # noqa: F401
from tests.core.test_batch10_review import lua_bytes  # noqa: F401
from tests.core.test_batch12_review import sent_commands
from vanadiel_nexus.core import hotkeys
from vanadiel_nexus.core.hotkey_sources import plan_move


@pytest.mark.parametrize('source', [
    pytest.param(b"send_command 'bind f3 gs c cycle CastingMode'\n", id='quoted-no-brackets'),
    pytest.param(b"x = 1 send_command[==[bind f8 input /ma Haste <me>]==] y = 2\n", id='long-no-brackets-mid-line'),
    pytest.param(b"send_command(\n    'bind f9 input /ma Protect <me>')\n", id='head-on-previous-line'),
    pytest.param(b"send_command([[bind f10 input /ma Shell <me>\n]])\n", id='break-before-closing'),
    pytest.param(b"windower.send_command(--[[why]]\n[[bind f1 first\nsecond]]);\nz = 3\n", id='multiline-action'),
    pytest.param(b"send_command(--[=[" + b"x" * 250 + b"]=] 'bind f2 a')\n", id='long-comment-gap'),
])
def test_turn_off_removes_the_bind_in_luajit(job, tmp_path, lua_bytes, source):
    job.write_bytes(source)
    assert len(sent_commands(lua_bytes, source)) == 1
    row, = binds(tmp_path)
    assert hotkeys.can_disable_bind(row)
    assert hotkeys.disable_bind(row)
    after = job.read_bytes()
    assert sent_commands(lua_bytes, after) == []
    assert binds(tmp_path) == []
    # Other code on those lines still runs.
    lua_bytes.execute(after)


@pytest.mark.parametrize('source', [
    pytest.param(b"if send_command 'bind f5 input /ma Dia <t>' then end\n", id='if-test'),
    pytest.param(b"obj = {send_command = function() end}\nobj:send_command[[bind f6 a\nb]]\n", id='method-call'),
    pytest.param(b"local r = send_command(\n'bind f7 a')\n", id='assignment'),
    pytest.param(b"send_command'bind f4 a''more'\n", id='chained-call'),
])
def test_turn_off_still_refuses_calls_that_are_part_of_other_code(job, tmp_path, source):
    job.write_bytes(source)
    row, = binds(tmp_path)
    assert not hotkeys.can_disable_bind(row)
    assert not hotkeys.disable_bind(row)
    assert job.read_bytes() == source


def test_second_argument_is_not_a_bind(job, tmp_path):
    job.write_bytes(b"send_command('ignored', [[bind f1 a\nb]])\n")
    assert binds(tmp_path) == []


def test_move_accepts_a_no_bracket_call_now(job, tmp_path):
    job.write_bytes(b"send_command 'bind ^f9 input /ma Haste <me>'\n")
    row, = binds(tmp_path)
    assert plan_move(row, ['RDM'])[0] is not None
