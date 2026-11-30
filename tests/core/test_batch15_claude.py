"""Claude's batch 15 regressions around the batch 14 fixes: computed commands, shadowed send_command and
staged moves that follow Change key."""

import pytest

from tests.core.test_batch8_review import binds, job  # noqa: F401
from tests.core.test_batch10_review import lua_bytes  # noqa: F401
from tests.core.test_batch13_review import run_with_trace
from tests.core.test_batch14_review import _assignable_page, _stage, move_setup  # noqa: F401
from vanadiel_nexus.core import hotkey_profile as hp, hotkeys


def _scanned(tmp_path):
    return [(r['raw_key'], r['action']) for r in binds(tmp_path)]


def test_windower_send_command_still_counts_after_a_local_shadow(job, tmp_path, lua_bytes):
    source = (b"local function send_command(c) end\nsend_command('bind f1 local only')\n"
              b"windower.send_command('bind f2 input /ma Haste <me>')\n")
    job.write_bytes(source)
    assert run_with_trace(lua_bytes, source)[0] == [b'bind f2 input /ma Haste <me>']
    assert _scanned(tmp_path) == [('f2', 'input /ma Haste <me>')]


def test_binds_before_the_shadow_still_count(job, tmp_path):
    job.write_bytes(b"send_command('bind f1 input /ma Cure <t>')\nlocal send_command = print\n"
                    b"send_command('bind f2 printed')\n")
    assert _scanned(tmp_path) == [('f1', 'input /ma Cure <t>')]


def test_table_literals_still_count_but_concat_operands_do_not(job, tmp_path):
    job.write_bytes(b"local t = {'bind f1 input /ma Cure <t>'}\n"
                    b"local x = 'bind f2 input /ma Haste' .. target\n")
    assert _scanned(tmp_path) == [('f1', 'input /ma Cure <t>')]


def test_lower_and_concat_are_worked_out_and_turn_off_refuses(job, tmp_path, lua_bytes):
    source = b"send_command(('BIND F3 INPUT /MA CURE'):lower() .. ' <t>')\n"
    job.write_bytes(source)
    assert run_with_trace(lua_bytes, source)[0] == [b'bind f3 input /ma cure <t>']
    row, = binds(tmp_path)
    assert (row['raw_key'], row['action']) == ('f3', 'input /ma cure <t>')
    assert not hotkeys.can_disable_bind(row, fresh=True) and not hotkeys.disable_bind(row)
    assert job.read_bytes() == source


def test_return_value_of_the_call_concatenated_is_still_the_plain_literal(job, tmp_path):
    job.write_bytes(b"local r = send_command('bind f4 input /ma Cure <t>') .. ''\n")
    assert _scanned(tmp_path) == [('f4', 'input /ma Cure <t>')]


def test_keep_here_after_change_key_restores_the_original_key(move_setup):
    page, _lib, _lines, rows, original = move_setup
    _stage(page, rows[0])
    moved = page._doc.shared['^%e']
    assert page.assign(hp.describe(moved), '^%r', replace_chord='^%e', job='')
    page.keep_here(rows[0])
    assert page._doc.shared == {'^%e': original} and not page._pending


def test_keep_here_leaves_a_later_edit_on_the_key(move_setup):
    page, _lib, _lines, rows, original = move_setup
    _stage(page, rows[0])
    other = hp.HotkeyEntry('item', ('Remedy', '<me>'))
    page._doc = hp.set_key(page._doc, '^%e', other)
    page.keep_here(rows[0])
    assert page._doc.shared == {'^%e': other}


@pytest.mark.parametrize('target', ['', 'Altchar'])
def test_same_as_includes_the_recipient(target):
    a = hp.HotkeyEntry('item', ('Echo Drops', '<me>'))
    b = hp.HotkeyEntry('item', ('echo drops', '<me>'), target_character=target)
    assert a.same_as(b) is (target == '')
    assert not a.same_as(hp.HotkeyEntry(remove=True)) and hp.HotkeyEntry(remove=True).same_as(
        hp.HotkeyEntry(remove=True))
