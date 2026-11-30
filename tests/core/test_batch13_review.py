"""LuaJIT and Apply re-check cross-checks for the batch 13 Hotkeys review."""

from pathlib import Path
import pytest

from tests.core.test_batch8_review import binds, job  # noqa: F401
from tests.core.test_batch10_review import lua_bytes  # noqa: F401
from vanadiel_nexus.core import hotkey_profile as hp, hotkey_sources as hs, hotkeys
from vanadiel_nexus.core.hotkey_sources import plan_move
from vanadiel_nexus.ui.pages.hotkeys import HotkeysPage


def run_with_trace(lua_bytes, source: bytes):
    lua_bytes.execute(b"""
        sent = {}
        trace = {}
        function send_command(command)
            sent[#sent + 1] = command
        end
        windower = {send_command = send_command}
        t = {
            send_command = function(a, b)
                if b ~= nil then send_command(b) else send_command(a) end
            end
        }
        function my_send_command(command)
            trace[#trace + 1] = 'my:' .. tostring(command)
        end
        function mark(tag)
            trace[#trace + 1] = tag
        end
    """)
    lua_bytes.execute(source)
    g = lua_bytes.globals()
    return list(g[b'sent'].values()), list(g[b'trace'].values())


def _page_stub(doc: hp.HotkeysDoc):
    """Lightweight HotkeysPage state harness so core tests never construct a QWidget or AppContext."""
    stub = HotkeysPage.__new__(HotkeysPage)
    stub._saved = doc.copy()
    stub._doc = doc.copy()
    stub._pending = {}
    stub.shown = []
    stub.saved_commits = 0
    stub.editable = lambda: True
    stub.changes = lambda: {} if stub._doc.same_bindings(stub._saved) else {'changed': True}
    stub.change_count = lambda: int(bool(stub.changes())) + len(stub._pending)
    stub._rebuild = lambda: None
    stub.rescan = lambda: None
    stub.status = lambda _msg: None
    stub.info = lambda title, text: stub.shown.append((title, text))
    return stub


@pytest.mark.parametrize('source', [
    pytest.param(
        b"mark('before')\nsend_command(--[[ note\nline 2 ]] 'bind f1 input /ma Cure <t>')\nmark('after')\n",
        id='block-comment-plain',
    ),
    pytest.param(
        b"mark('before')\nsend_command(--[==[ has ]=] inside\nline 2 ]==] 'bind f1 input /ma Cure <t>')\nmark('after')\n",
        id='block-comment-eq2',
    ),
    pytest.param(
        b"mark('before')\nsend_command(\n  'bind f1 input /ma Cure <t>' -- trailing note with ]=]\n)\nmark('after')\n",
        id='line-comment-before-close',
    ),
    pytest.param(
        b"mark('before')\nsend_command[==[bind f1 input /echo ]=]\nsecond]==]\nmark('after')\n",
        id='long-string-eq1-inside',
    ),
    pytest.param(
        b"mark('before')\nsend_command[===[bind f1 input /echo ]=] and ]==]\nsecond]===]\nmark('after')\n",
        id='long-string-eq2-inside',
    ),
    pytest.param(
        b"mark('before')\nsend_command('bind f1 first\\\nsecond')\nmark('after')\n",
        id='escaped-newline-quoted',
    ),
    pytest.param(
        b"mark('before')\nsend_command('bind f1 \\z\n   input /ma Cure <t>')\nmark('after')\n",
        id='backslash-z-quoted',
    ),
    pytest.param(
        b"mark('before')\rsend_command(\r  'bind f1 input /ma Cure <t>')\rmark('after')\r",
        id='cr-only-multiline',
    ),
    pytest.param(
        b"mark('before')\n\rsend_command(\n\r  'bind f1 input /ma Cure <t>')\n\rmark('after')\n\r",
        id='lfcr-multiline',
    ),
    pytest.param(
        b"mark('before')\nsend_command(\n  'bind f1 input /ma Cure <t>');\nmark('after')\n",
        id='trailing-semicolon',
    ),
    pytest.param(
        b"mark('before')\nsend_command(\n  'bind f1 input /ma Cure <t>') mark('same-line')\nmark('after')\n",
        id='code-after-on-last-line',
    ),
    pytest.param(
        b"mark('before') send_command(\n  'bind f1 input /ma Cure <t>') mark('same-line')\nmark('after')\n",
        id='mid-line-start-and-end',
    ),
])
def test_block_comment_wrap_preserves_other_code_in_luajit(job, tmp_path, lua_bytes, source):
    job.write_bytes(source)
    sent_before, trace_before = run_with_trace(lua_bytes, source)
    assert len(sent_before) == 1 and trace_before
    row, = binds(tmp_path)
    assert hotkeys.can_disable_bind(row, fresh=True)
    assert hotkeys.disable_bind(row)
    after = job.read_bytes()
    sent_after, trace_after = run_with_trace(lua_bytes, after)
    assert sent_after == []
    assert trace_after == trace_before
    assert binds(tmp_path) == []


@pytest.mark.parametrize(('source', 'expected_sent', 'expected_scan', 'expected_turn_off'), [
    pytest.param(
        b"function send_command(cmd)\n  local s = [[bind f1 a\nb]]\nend\n",
        [], 0, None, id='function-def-multiline-body',
    ),
    pytest.param(
        b"local send_command = nil\nlocal s = [[bind f1 a\nb]]\n",
        [], 0, None, id='local-assign-then-next-line-var',
    ),
    pytest.param(
        b"local tbl = {send_command = [[bind f1 a\nb]]}\n",
        [], 0, None, id='table-key-multiline',
    ),
    pytest.param(
        b"t.send_command = [[bind f1 a\nb]]\n",
        [], 0, None, id='dot-field-assign-multiline',
    ),
    pytest.param(
        b"t:send_command([[bind f1 a\nb]])\n",
        [b'bind f1 a\nb'], 1, False, id='colon-method-call-multiline',
    ),
    pytest.param(
        b"local function f() return send_command'bind f1 a' end\nf()\n",
        [b'bind f1 a'], 1, False, id='after-return-keyword',
    ),
    pytest.param(
        b"mark('a') do send_command'bind f1 a' end mark('b')\n",
        [b'bind f1 a'], 1, True, id='after-do-keyword',
    ),
    pytest.param(
        b"my_send_command'bind f1 a\\nb'\n",
        [], 0, None, id='identifier-ending-in-send-command-multiline',
    ),
    pytest.param(
        b"my_send_command'bind f1 a'\n",
        [], 1, False, id='identifier-ending-in-send-command-oneline',
    ),
])
def test_call_head_contexts_against_luajit(
    job, tmp_path, lua_bytes, source, expected_sent, expected_scan, expected_turn_off
):
    job.write_bytes(source)
    sent_before, trace_before = run_with_trace(lua_bytes, source)
    assert sent_before == expected_sent
    rows = binds(tmp_path)
    assert len(rows) == expected_scan
    if expected_turn_off is not None:
        row, = rows
        assert hotkeys.can_disable_bind(row, fresh=True) is expected_turn_off
        assert hotkeys.disable_bind(row) is expected_turn_off
        if expected_turn_off:
            sent_after, trace_after = run_with_trace(lua_bytes, job.read_bytes())
            assert sent_after == [] and trace_after == trace_before


def test_two_moves_with_one_stale_leaves_fresh_move_staged(job, tmp_path):
    job.write_bytes(
        b"send_command('bind ^f11 gs c cycle IdleMode')\n"
        b"send_command('bind ^f10 gs c cycle OffenseMode')\n"
    )
    rows = {r['raw_key']: r for r in binds(tmp_path)}
    stub = _page_stub(hp.HotkeysDoc())
    for key in ('^f11', '^f10'):
        entry = rows[key]
        plan, _ = plan_move(entry, ['RDM'])
        assert plan is not None
        prev = stub._doc.scope(plan.job).get(plan.chord)
        stub._pending[hs.entry_id(entry)] = (entry, plan, prev)
        stub._doc = hp.set_key(stub._doc, plan.chord, plan.entry, job=plan.job)

    job.write_bytes(
        b"send_command('bind ^f11 gs c cycle IdleMode')\n"
        b"if send_command('bind ^f10 gs c cycle OffenseMode') then end\n"
    )
    HotkeysPage.apply(stub)
    assert stub.shown and stub.shown[-1][0] == 'Hotkeys not saved'
    assert 'Ctrl+F10' in stub.shown[-1][1] and 'Ctrl+F11' not in stub.shown[-1][1]
    assert list(stub._pending) == [hs.entry_id(rows['^f11'])]
    assert '^%f11' in stub._doc.scope('RDM') and '^%f10' not in stub._doc.scope('RDM')


@pytest.mark.parametrize('source', [
    pytest.param(
        b"local send_command\n('bind f1 first\\nsecond'):len()\n",
        id='local-declaration-without-equals',
    ),
    pytest.param(
        b"if false then\n  goto send_command\n  ('bind f1 first\\nsecond'):len()\nend\n::send_command::\n",
        id='luajit-goto-target-name',
    ),
])
@pytest.mark.xfail(strict=True, reason='_call_head treats a parenthesized expression after local/goto send_command as a call.')
def test_multiline_scan_ignores_non_call_after_local_or_goto(job, tmp_path, lua_bytes, source):
    job.write_bytes(source)
    sent, _ = run_with_trace(lua_bytes, source)
    assert sent == []
    assert binds(tmp_path) == []


@pytest.mark.xfail(strict=True, reason='_call_head does not check for binary operators after the literal inside send_command(...).')
def test_multiline_scan_ignores_literal_compared_inside_call(job, tmp_path, lua_bytes):
    source = b"send_command([[bind f1 first\nsecond]] == 'x' and 'unbind f1' or 'unbind f2')\n"
    job.write_bytes(source)
    sent, _ = run_with_trace(lua_bytes, source)
    assert sent == [b'unbind f2']
    assert binds(tmp_path) == []


@pytest.mark.xfail(strict=True, reason='_call_head only skips a single opening parenthesis before the bind literal.')
def test_extra_parentheses_around_multiline_argument_appear_in_scan(job, tmp_path, lua_bytes):
    source = b"send_command(('bind f1 first\\nsecond'))\n"
    job.write_bytes(source)
    sent, _ = run_with_trace(lua_bytes, source)
    assert sent == [b'bind f1 first\nsecond']
    assert len(binds(tmp_path)) == 1


@pytest.mark.xfail(strict=True, reason='_call_head only skips a single opening parenthesis so Turn off refuses send_command((...)).')
def test_extra_parentheses_around_one_line_argument_can_turn_off(job, tmp_path, lua_bytes):
    source = b"send_command(('bind f1 input /ma Cure <t>'))\n"
    job.write_bytes(source)
    sent, _ = run_with_trace(lua_bytes, source)
    assert sent == [b'bind f1 input /ma Cure <t>']
    row, = binds(tmp_path)
    assert hotkeys.can_disable_bind(row, fresh=True)
    assert hotkeys.disable_bind(row)


@pytest.mark.xfail(strict=True, reason='_BAD_BEFORE_RE treats the closing colon of a LuaJIT ::label:: as a method operator.')
def test_turn_off_accepts_standalone_call_after_luajit_label(job, tmp_path, lua_bytes):
    source = b"::ready::\nsend_command('bind f1 input /ma Cure <t>')\n"
    job.write_bytes(source)
    sent, _ = run_with_trace(lua_bytes, source)
    assert sent == [b'bind f1 input /ma Cure <t>']
    row, = binds(tmp_path)
    assert hotkeys.can_disable_bind(row, fresh=True)
    assert hotkeys.disable_bind(row)


@pytest.mark.xfail(strict=True, reason='can_disable_bind and HotkeysPage.apply skip stale-file checks for non-.lua sources.')
def test_can_disable_bind_and_apply_catch_stale_init_txt_move(tmp_path):
    init_txt = tmp_path / 'scripts' / 'init.txt'
    init_txt.parent.mkdir(parents=True)
    init_txt.write_text('bind ^f11 input /ma Cure <t>\n', encoding='utf-8')
    entry = next(
        r for r in hotkeys.scan_all_hotkeys_and_conflicts(str(tmp_path))
        if r.get('source_file') == str(init_txt)
    )
    plan, _ = plan_move(entry, ['RDM'])
    assert plan is not None

    # A line inserted above shifts the bind to line 2, so disabling line 1 fails.
    init_txt.write_text('// header\nbind ^f11 input /ma Cure <t>\n', encoding='utf-8')
    assert not hotkeys.disable_bind(entry)
    assert not hotkeys.can_disable_bind(entry, fresh=True)


@pytest.mark.xfail(strict=True, reason='plan_move skips can_disable_bind when the scanned .lua file no longer exists.')
def test_plan_move_refuses_missing_lua_file(job, tmp_path):
    job.write_bytes(b"send_command('bind ^f9 input /ma Haste <me>')\n")
    row, = binds(tmp_path)
    job.rename(job.with_suffix('.gone'))
    assert not hotkeys.can_disable_bind(row, fresh=True)
    plan, reason = plan_move(row, ['RDM'])
    assert plan is None and reason


@pytest.mark.xfail(strict=True, reason='Unstaging two stale moves on the same chord in staging order restores the first move instead of the original key.')
def test_unstaging_two_stale_moves_on_same_chord_restores_original_key(tmp_path):
    lib = tmp_path / 'addons' / 'GearSwap' / 'libs' / 'Mote-Globals.lua'
    lib.parent.mkdir(parents=True)
    lib.write_bytes(
        b"send_command('bind ^e gs c cycle IdleMode')\n"
        b"send_command('bind ^e gs c cycle OffenseMode')\n"
    )
    rows = [
        r for r in hotkeys.scan_all_hotkeys_and_conflicts(str(tmp_path))
        if r.get('source_file') == str(lib)
    ]
    r_idle = next(r for r in rows if 'IdleMode' in r['action'])
    r_off = next(r for r in rows if 'OffenseMode' in r['action'])

    original = hp.HotkeyEntry('item', ('Echo Drops', '<me>'))
    stub = _page_stub(hp.HotkeysDoc(shared={'^%e': original}))
    for entry in (r_idle, r_off):
        plan, _ = plan_move(entry, ['RDM'])
        assert plan is not None
        prev = stub._doc.scope(plan.job).get(plan.chord)
        stub._pending[hs.entry_id(entry)] = (entry, plan, prev)
        stub._doc = hp.set_key(stub._doc, plan.chord, plan.entry, job=plan.job)

    lib.rename(lib.with_suffix('.gone'))
    HotkeysPage.apply(stub)
    assert not stub._pending
    assert stub._doc.shared.get('^%e') == original
