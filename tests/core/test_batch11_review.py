"""LuaJIT and byte-preservation checks for the batch 11 relay."""
import pytest

from tests.core.test_batch8_review import binds, job  # noqa: F401
from tests.core.test_batch10_review import lua_bytes  # noqa: F401
from tests.core.test_batch13_review import run_with_trace
from vanadiel_nexus.core import hotkey_profile as hp
from vanadiel_nexus.core.hotkey_sources import plan_move
from vanadiel_nexus.core.hotkeys import can_disable_bind, disable_bind, rebind


def commands(lua_bytes, source):
    sent = []
    lua_bytes.globals()[b'send_command'] = sent.append
    lua_bytes.execute(source)
    return sent


def action_bytes(row):
    return row['action'].encode('utf-8', 'surrogateescape')


@pytest.mark.parametrize('literal', [
    b"'bind ^f3 Before\xffAfter'",
    b"[[bind ^f3 Before\xffAfter]]",
    b"[==[bind ^f3 Before\xffAfter]==]",
], ids=['quoted', 'long', 'long-equals'])
def test_raw_action_and_unrelated_literal_survive_both_edits(job, tmp_path, lua_bytes, literal):
    source = b"local note = 'Keep\xff'; send_command(" + literal + b")\r\n-- Keep\xff too\r\n"
    job.write_bytes(source)
    row, = binds(tmp_path)
    assert commands(lua_bytes, source) == [b'bind ^f3 ' + action_bytes(row)]
    changed = source.replace(b'^f3', b'^f4', 1)
    assert rebind(row, 'CTRL+F4')
    assert job.read_bytes() == changed
    row, = binds(tmp_path)
    assert disable_bind(row)
    disabled = changed.replace(b'send_command(' + literal.replace(b'^f3', b'^f4') + b')',
                               b'--[=[disabled by Vana\'diel Nexus: send_command('
                               + literal.replace(b'^f3', b'^f4') + b')]=]')
    assert job.read_bytes() == disabled
    assert commands(lua_bytes, disabled) == []
    assert binds(tmp_path) == []


def test_raw_byte_in_key_does_not_create_a_bind_for_a_different_key(job, tmp_path, lua_bytes):
    source = b"send_command('bind ^f\xff3 OutsideAction'); send_command('bind ^f3 Active')\r\n"
    job.write_bytes(source)
    assert commands(lua_bytes, source) == [b'bind ^f\xff3 OutsideAction', b'bind ^f3 Active']
    row, = binds(tmp_path)
    assert (row['raw_key'], row['action']) == ('^f3', 'Active')
    assert rebind(row, 'CTRL+F4')
    changed = source.replace(b'^f3 Active', b'^f4 Active')
    assert job.read_bytes() == changed
    row, = binds(tmp_path)
    assert disable_bind(row)
    disabled = changed.replace(b"send_command('bind ^f4 Active')",
                               b"--[=[disabled by Vana'diel Nexus: send_command('bind ^f4 Active')]=]")
    assert job.read_bytes() == disabled
    assert commands(lua_bytes, disabled) == [b'bind ^f\xff3 OutsideAction']


@pytest.mark.parametrize('literal', [
    pytest.param(b'[[bind ^f3 Before\nAfter]]', id='long-LF'),
    pytest.param(b'[==[\r\nbind ^f3 Before\nAfter\n  ]==]', id='long-equals-trailing-LF'),
    pytest.param(b"'bind ^f3 Before\\\nAfter'", id='escaped-physical-LF'),
    pytest.param(b"'bind ^f3 Before\\\r\nAfter'", id='escaped-physical-CRLF'),
    pytest.param(b"'bind ^f3 Before\\z \r\n\tAfter'", id='z-joins-source-lines'),
    pytest.param(b'[[bind ^f3 Before\r\nAfter]]', id='long-CRLF'),
    pytest.param(b'[==[\n\rbind ^f3 Before\n\rAfter]==]', id='long-equals-LFCR'),
    pytest.param(b'[[bind ^f3 Before\rAfter]]', id='long-CR'),
])
def test_multiline_source_edit_rules_and_luajit_action(job, tmp_path, lua_bytes, literal):
    if b"\\" + b"\n" in literal:
        trace = [b'before', b'after']
        source = b"mark('before')\nsend_command(" + literal + b")\r\nmark('after')\n"
    else:
        trace = []
        source = b'send_command(' + literal + b')\r\n'
    job.write_bytes(source)
    row, = binds(tmp_path)
    sent, before = run_with_trace(lua_bytes, source)
    expected, = sent
    assert before == trace
    assert can_disable_bind(row, fresh=True)
    assert rebind(row, 'CTRL+F4')
    changed = source.replace(b'^f3', b'^f4')
    assert job.read_bytes() == changed
    changed_row, = binds(tmp_path)
    assert run_with_trace(lua_bytes, changed) == ([expected.replace(b'^f3', b'^f4')], trace)
    assert action_bytes(row) == action_bytes(changed_row) == expected.removeprefix(b'bind ^f3 ').rstrip()
    # Batch 12: a statement over several lines is turned off with a block comment around it.
    assert can_disable_bind(changed_row, fresh=True)
    assert disable_bind(changed_row)
    assert run_with_trace(lua_bytes, job.read_bytes()) == ([], trace)
    assert binds(tmp_path) == []


@pytest.mark.parametrize('escape', [rb'\n', rb'\r'])
def test_decoded_break_on_one_source_line_can_be_turned_off(job, tmp_path, lua_bytes, escape):
    literal = b"'bind ^f3 Before" + escape + b"After'"

    source = b'send_command(' + literal + b')\r\n'
    job.write_bytes(source)
    row, = binds(tmp_path)
    assert commands(lua_bytes, source) == [b'bind ^f3 ' + action_bytes(row)]
    assert disable_bind(row)
    assert job.read_bytes() == b"-- [disabled by Vana'diel Nexus] " + source


@pytest.mark.parametrize('action', [b'Before\xffAfter', rb'Before\nAfter'], ids=['raw-byte', 'decoded-break'])
@pytest.mark.parametrize('index', [0, 1], ids=['unusual-row', 'plain-row'])
def test_file_edits_distinguish_two_binds_on_one_line(job, tmp_path, lua_bytes, action, index):
    calls = [b"send_command('bind ^f3 " + action + b"');", b"send_command('bind ^f3 Plain')"]
    source = b' '.join(calls) + b'\r\n'
    job.write_bytes(source)
    rows = sorted(binds(tmp_path), key=lambda row: row['bind_col'])
    assert commands(lua_bytes, source) == [b'bind ^f3 ' + action_bytes(row) for row in rows]
    assert rebind(rows[index], 'CTRL+F4')
    calls[index] = calls[index].replace(b'^f3', b'^f4')
    assert job.read_bytes() == b' '.join(calls) + b'\r\n'
    row, = [row for row in binds(tmp_path) if row['raw_key'] == '^f4']
    assert action_bytes(row) == action_bytes(rows[index])
    assert disable_bind(row)
    calls[index] = b"--[=[disabled by Vana'diel Nexus: " + calls[index] + b']=]'
    assert job.read_bytes() == b' '.join(calls) + b'\r\n'
    assert commands(lua_bytes, job.read_bytes()) == [b'bind ^f3 ' + action_bytes(rows[1 - index])]


def test_unused_multiline_text_is_not_an_executed_bind(job, tmp_path, lua_bytes):
    source = b'local example = [==[bind f1 a\nb]==]\n'
    job.write_bytes(source)
    assert commands(lua_bytes, source) == []
    assert binds(tmp_path) == []


@pytest.mark.parametrize('literal', [
    b"'bind ^f3 input /ma \"Cure\xff\" <t>'",
    rb"""'bind ^f3 input /ma "Cure\255" <t>'""",
    rb"""'bind ^f3 input /ma "Cure\nIV" <t>'""",
    rb"""'bind ^f3 input /ma "Cure\rIV" <t>'""",
    rb"""'bind ^f3 input /ma "Cure\0" <t>'""",
    b"'bind ^f3 input /ma \"Caf\xc3\xa9\" <t>'",
], ids=['raw-byte', 'escaped-byte', 'LF', 'CR', 'NUL', 'utf8'])
def test_scanned_action_is_refused_or_serializes_to_valid_lua(job, tmp_path, lua_bytes, literal):
    source = b'send_command(' + literal + b')\r\n'
    job.write_bytes(source)
    row, = binds(tmp_path)
    action = action_bytes(row)
    assert commands(lua_bytes, source) == [b'bind ^f3 ' + action]
    plan, reason = plan_move(row, ['RDM'])
    if any(byte in action for byte in (b'\xff', b'\r', b'\n', b'\0')):
        assert plan is None and reason
        return
    assert plan is not None
    doc = hp.set_key(hp.HotkeysDoc(), plan.chord, plan.entry, job=plan.job)
    rendered = hp.render_hotkeys(doc, like=b'-- Sample\r\n')
    saved = lua_bytes.execute(rendered)
    assert saved[b'jobs'][b'RDM'][plan.chord.encode()][b'args'][1] == b'Caf\xc3\xa9'


@pytest.mark.parametrize('literal', [
    b"""[==[bind ^f3 input /ma "Cure" <t>\r\n]==]""",
    b"'bind ^f3 input /ma \"Cu\\z\r\n  re\" <t>'",
], ids=['trailing-source-newline', 'z-joins-source-lines'])
def test_move_never_accepts_a_multiline_source_it_cannot_turn_off(job, tmp_path, lua_bytes, literal):
    source = b'send_command(' + literal + b')\r\n'
    job.write_bytes(source)
    row, = binds(tmp_path)
    assert commands(lua_bytes, source)[0].rstrip() == b'bind ^f3 ' + action_bytes(row)
    plan, reason = plan_move(row, ['RDM'])
    if plan is None:
        assert reason
    else:
        assert disable_bind(row)
        assert commands(lua_bytes, job.read_bytes()) == []
