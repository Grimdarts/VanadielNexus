"""LuaJIT and staged-move cross-checks for the batch 14 Hotkeys review."""

import os
import stat
from types import SimpleNamespace

import pytest

from tests.core.test_batch8_review import binds, job  # noqa: F401
from tests.core.test_batch10_review import lua_bytes  # noqa: F401
from tests.core.test_batch13_review import _page_stub, run_with_trace
from vanadiel_nexus.core import hotkey_profile as hp, hotkey_sources as hs, hotkeys
from vanadiel_nexus.ui.pages.hotkeys import HotkeysPage


BIND = b'bind f1 input /ma Cure <t>'
OTHER = b'bind f2 input /ma Haste <me>'


@pytest.mark.parametrize('call', [
    pytest.param(b"send_command((('BIND')))", id='three-parens'),
    pytest.param(
        b"send_command( -- outer\n ( --[=[ inner ]=]\n 'BIND' -- literal\n ) -- after\n )",
        id='commented-multiline-parens',
    ),
    pytest.param(b"send_command(('BIND'), 'ignored')", id='first-of-two-args'),
    pytest.param(b"::a:: ::b:: send_command'BIND'", id='two-labels'),
    pytest.param(b"::a:: --[=[ label note ]=]\n -- another note\n send_command'BIND'",
                 id='label-with-comments'),
])
def test_literal_scan_and_turn_off_preserve_other_lua(job, tmp_path, lua_bytes, call):
    source = b"mark('before')\n" + call.replace(b'BIND', BIND) + (
        b"\nmark('after')\nsend_command('OTHER')\n".replace(b'OTHER', OTHER)
    )
    job.write_bytes(source)
    sent, trace = run_with_trace(lua_bytes, source)
    assert sent == [BIND, OTHER] and trace == [b'before', b'after']
    row, other = binds(tmp_path)
    assert f"bind {row['raw_key']} {row['action']}".encode() == BIND
    assert f"bind {other['raw_key']} {other['action']}".encode() == OTHER
    if hotkeys.can_disable_bind(row, fresh=True):
        assert hotkeys.disable_bind(row)
        assert run_with_trace(lua_bytes, job.read_bytes()) == ([OTHER], trace)
        assert [r['raw_key'] for r in binds(tmp_path)] == ['f2']
    else:
        assert not hotkeys.disable_bind(row)
        assert job.read_bytes() == source


@pytest.mark.parametrize(('call', 'expected'), [
    pytest.param(b"send_command(('BIND'):upper())", BIND.upper(), id='method'),
    pytest.param(b"send_command(('BIND') .. ' suffix')", BIND + b' suffix', id='nested-concat'),
    pytest.param(b"send_command('BIND' .. ' suffix')", BIND + b' suffix', id='concat'),
])
def test_computed_call_refuses_turn_off(job, tmp_path, lua_bytes, call, expected):
    source = call.replace(b'BIND', BIND)
    job.write_bytes(source)
    assert run_with_trace(lua_bytes, source)[0] == [expected]
    for row in binds(tmp_path):
        assert not hotkeys.can_disable_bind(row, fresh=True)
        assert not hotkeys.disable_bind(row)
    assert job.read_bytes() == source


@pytest.mark.parametrize(('source', 'sent'), [
    pytest.param(b"send_command(('BIND\\nnext'), 'ignored')", [BIND + b'\nnext'],
                 id='nested-first-of-two-args',
                 marks=pytest.mark.xfail(strict=True, raises=AssertionError,
                                         reason='Scan misses a grouped multiline first argument before a comma.')),
    pytest.param(b"send_command(('BIND'):upper())", [BIND.upper()], id='method',
                 marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason='Scan reports the literal before :upper().')),
    pytest.param(b"send_command(('BIND') .. ' suffix')", [BIND + b' suffix'], id='nested-concat',
                 marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason='Scan drops the nested concatenation suffix.')),
    pytest.param(b"send_command('BIND' .. ' suffix')", [BIND + b' suffix'], id='concat',
                 marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason='Scan drops the concatenation suffix.')),
    pytest.param(b"local function send_command(c) end\nsend_command('BIND')", [], id='local-shadow',
                 marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason='Scan treats a shadowed local function as Windower.')),
    pytest.param(b"local x, send_command\n('BIND\\nnext'):len()", [], id='multi-local',
                 marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason='Scan takes the last name in a local list as a call.')),
])
def test_scan_agrees_with_luajit(job, tmp_path, lua_bytes, source, sent):
    source = source.replace(b'BIND', BIND)
    job.write_bytes(source)
    assert run_with_trace(lua_bytes, source)[0] == sent
    scanned = [f"bind {r['raw_key']} {r['action']}".encode() for r in binds(tmp_path)]
    assert scanned == sent


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason='Turn off can remove a call to a local send_command and its unrelated side effect.')
def test_turn_off_does_not_remove_a_shadowed_local_call(job, tmp_path, lua_bytes):
    source = b"local function send_command(c) mark('local work') end\nsend_command('BIND')"
    source = source.replace(b'BIND', BIND)
    job.write_bytes(source)
    before = run_with_trace(lua_bytes, source)
    assert before == ([], [b'local work'])
    for row in binds(tmp_path):
        hotkeys.disable_bind(row)
    assert run_with_trace(lua_bytes, job.read_bytes()) == before


@pytest.fixture(params=['init.txt', 'extra.txt'])
def script(tmp_path, request):
    path = tmp_path / 'scripts' / request.param
    path.parent.mkdir()
    return path


def _script_entry(path):
    if path.name == 'init.txt':
        row, = [r for r in hotkeys.scan_all_hotkeys_and_conflicts(str(path.parent.parent))
                if r.get('source_file') == str(path)]
        return row
    # Scan discovers init.txt only. Exercise the shared script editor with the corresponding row.
    return {'source_file': str(path), 'editable_file': True, 'system': 'Windower init.txt',
            'raw_key': '^e', 'norm_key': 'CTRL+E', 'line_num': 1, 'action': 'input /ma Cure <t>'}


@pytest.mark.parametrize('eol', [b'\n', b'\r\n'])
def test_script_dry_run_and_turn_off_preserve_bytes(script, eol):
    source = b'bind ^e input /ma Cure <t>\xff' + eol + b'// legacy \xff note' + eol
    script.write_bytes(source)
    entry = _script_entry(script)
    other_eol = b'\r\n' if eol == b'\n' else b'\n'
    source = source.replace(eol, other_eol)
    script.write_bytes(source)
    assert hotkeys.can_disable_bind(entry, fresh=True)
    assert script.read_bytes() == source
    assert hotkeys.disable_bind(entry)
    assert script.read_bytes() == b"// [disabled by Vana'diel Nexus] " + source


def test_script_dry_run_refuses_a_line_inserted_above(script):
    source = b'bind ^e input /ma Cure <t>\n'
    script.write_bytes(source)
    entry = _script_entry(script)
    changed = b'// inserted above\n' + source
    script.write_bytes(changed)
    assert not hotkeys.can_disable_bind(entry, fresh=True)
    assert not hotkeys.disable_bind(entry)
    assert script.read_bytes() == changed


def _assignable_page(original):
    page = _page_stub(hp.HotkeysDoc(shared={'^%e': original}))
    page._profile = SimpleNamespace(jobs=('RDM',), server=28)
    page.confirm = lambda *_args: True
    page._confirm_clash = lambda *_args: True
    page.nexus_rivals = lambda: []
    page.keyboard = SimpleNamespace(set_pressed=lambda: None)
    return page


def _stage(page, row):
    page.move_to_nexus(row)
    assert hs.entry_id(row) in page._pending


@pytest.mark.xfail(strict=True, raises=AssertionError, reason='Same-key script replacement passes the dry run.')
def test_script_dry_run_refuses_a_different_action_on_same_key(script):
    source = b'bind ^e input /ma Cure <t>\n'
    script.write_bytes(source)
    entry = _script_entry(script)
    changed = source.replace(b'Cure', b'Haste')
    script.write_bytes(changed)
    assert not hotkeys.can_disable_bind(entry, fresh=True)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason='Turn off comments out the replacement action.')
def test_script_turn_off_leaves_a_replacement_action_alone(script):
    source = b'bind ^e input /ma Cure <t>\n'
    script.write_bytes(source)
    entry = _script_entry(script)
    changed = source.replace(b'Cure', b'Haste')
    script.write_bytes(changed)
    assert not hotkeys.disable_bind(entry)
    assert script.read_bytes() == changed


@pytest.mark.skipif(os.name != 'nt', reason='Uses the Windows read-only file attribute.')
def test_read_only_script_reports_failure_after_saving_nexus(script, tmp_path, monkeypatch):
    source = b'bind ^e input /ma Cure <t>\n'
    script.write_bytes(source)
    entry = _script_entry(script)
    page = _assignable_page(hp.HotkeyEntry('item', ('Echo Drops', '<me>')))
    _stage(page, entry)
    page.ctx = SimpleNamespace(data_dir=str(tmp_path), windower_dir=str(tmp_path), bridge=None)
    page._reader = None
    save = SimpleNamespace(doc=page._doc.copy(), revisions_after={})
    saved = []
    notices = []
    page.status = notices.append
    monkeypatch.setattr(hp, 'plan_hotkeys_save', lambda *_a, **_kw: save)
    monkeypatch.setattr(hp, 'commit_hotkeys_save', lambda plan, *_a, **_kw: saved.append(plan.doc))
    monkeypatch.setattr(hp, 'apply_live', lambda *_a: '')

    script.chmod(stat.S_IREAD)
    try:
        assert hotkeys.can_disable_bind(entry, fresh=True)
        page.apply()
        assert saved == [save.doc] and page._saved == save.doc
        assert script.read_bytes() == source and not page._pending and not page.shown
        assert "Couldn't turn off Ctrl+E (the line has changed, or the file couldn't be saved)." in notices[-1]
    finally:
        script.chmod(stat.S_IREAD | stat.S_IWRITE)


@pytest.fixture
def move_setup(tmp_path):
    lib = tmp_path / 'addons' / 'GearSwap' / 'libs' / 'Mote-Globals.lua'
    lib.parent.mkdir(parents=True)
    lines = [
        b"send_command('bind ^e gs c cycle IdleMode')\n",
        b"send_command('bind ^e gs c cycle OffenseMode')\n",
        b"send_command('bind ^e input /ma Cure <t>')\n",
    ]
    lib.write_bytes(b''.join(lines))
    rows = [r for r in binds(tmp_path) if r['source_file'] == str(lib)]
    assert [r['line_num'] for r in rows] == [1, 2, 3]
    original = hp.HotkeyEntry('item', ('Echo Drops', '<me>'))
    return _assignable_page(original), lib, lines, rows, original


@pytest.mark.xfail(strict=True, raises=AssertionError, reason='Later undo restores a stale middle Move instead of the surviving first Move.')
def test_three_moves_unstage_middle_then_last(move_setup):
    page, lib, lines, rows, original = move_setup
    for row in rows:
        _stage(page, row)
    lib.write_bytes(lines[0] + b'-- stale middle\n' + lines[2])
    page.apply()
    assert page.shown[-1][0] == 'Hotkeys not saved'
    assert list(page._pending) == [hs.entry_id(rows[0]), hs.entry_id(rows[2])]
    assert page._doc.shared['^%e'] == hs.plan_move(rows[2])[0].entry
    page.keep_here(rows[2])
    assert page._doc.shared['^%e'] == hs.plan_move(rows[0])[0].entry
    page.keep_here(rows[0])
    assert page._doc.shared['^%e'] == original


@pytest.mark.xfail(strict=True, raises=AssertionError, reason='Stale Move leaves its rekeyed action and drops the displaced original.')
def test_stale_move_after_change_key_restores_original(move_setup):
    page, lib, lines, rows, original = move_setup
    _stage(page, rows[0])
    moved = page._doc.shared['^%e']
    assert page.assign(hp.describe(moved), '^%r', replace_chord='^%e', job='')
    lib.write_bytes(b'-- stale\n' + b''.join(lines[1:]))
    page.apply()
    assert not page._pending and page.shown[-1][0] == 'Hotkeys not saved'
    assert page._doc.shared == {'^%e': original}


@pytest.mark.xfail(strict=True, raises=AssertionError, reason='Undo duplicates the displaced action after the player gives it a new key.')
def test_stale_move_preserves_explicit_new_key_for_displaced_action(move_setup):
    page, lib, lines, rows, original = move_setup
    _stage(page, rows[0])
    assert page.assign(hp.describe(original), '^%r', job='')
    lib.write_bytes(b'-- stale\n' + b''.join(lines[1:]))
    page.apply()
    assert not page._pending and page.shown[-1][0] == 'Hotkeys not saved'
    assert page._doc.shared == {'^%r': original}


@pytest.mark.xfail(strict=True, raises=AssertionError, reason='Move treats a key targeting another character as the same action.')
def test_move_does_not_replace_untargeted_source_with_another_characters_action(move_setup):
    _, _, _, rows, _ = move_setup
    desired = hs.plan_move(rows[0])[0].entry
    targeted = hp.HotkeyEntry(desired.command, desired.args, target_character='Altchar')
    page = _assignable_page(targeted)
    _stage(page, rows[0])
    assert page._doc.shared['^%e'] == desired


@pytest.mark.xfail(strict=True, raises=AssertionError, reason='Unstage overwrites a later edit that changes only the target character.')
def test_unstage_preserves_a_later_target_character_edit(move_setup):
    page, lib, lines, rows, _ = move_setup
    _stage(page, rows[0])
    current = page._doc.shared['^%e']
    targeted = hp.HotkeyEntry(current.command, current.args, target_character='Altchar')
    page._doc = hp.set_key(page._doc, '^%e', targeted)
    lib.write_bytes(b'-- stale\n' + b''.join(lines[1:]))
    page.apply()
    assert not page._pending and page.shown[-1][0] == 'Hotkeys not saved'
    assert page._doc.shared['^%e'] == targeted
