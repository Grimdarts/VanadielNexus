"""Plain-English chat wording (owner, 2026-12-06: players should read what changed, not set-file names)."""
from pathlib import Path

from lupa.lua51 import LuaRuntime

WORDING = Path(__file__).resolve().parents[1] / 'PlayerSystem' / 'core' / 'wording.lua'


def _wording():
    lua = LuaRuntime(encoding=None, unpack_returned_tuples=True)
    return lua, lua.execute(WORDING.read_bytes())


def test_mode_changes_use_player_words():
    _lua, w = _wording()
    assert w.mode_change(b'Engaged', b'Accuracy') == b'Melee gear: \x1e\x02Accuracy\x1e\x01.'
    assert w.mode_change(b'Casting', b'MagicAccuracy') == b'Casting gear: \x1e\x02Magic Accuracy\x1e\x01.'
    assert w.mode_change(b'Burst', b'On') == b'Magic Burst gear turned \x1e\x02on\x1e\x01.'
    assert w.mode_change(b'CP', b'Off') == b'Capacity Point gear turned \x1e\x02off\x1e\x01.'
    assert w.mode_change(b'DWTier', b'DW15') == b'Dual Wield level: \x1e\x02Dual Wield 15\x1e\x01.'
    # A family or value with no entry still reads as words.
    assert w.mode_change(b'SomeNewMode', b'AccuracyLite') == b'Some New Mode: \x1e\x02Accuracy Lite\x1e\x01.'
    assert w.defense(b'idle Defensive') == b'idle defensive set'


def test_hotkeys_read_as_keys_and_actions():
    lua, w = _wording()
    assert w.chord(b'@%c') == b'Win+C'
    assert w.chord(b'^!f12') == b'Ctrl+Alt+F12'
    assert w.chord(b'%f9') == b'F9'
    assert w.chord(b'^%`') == b'Ctrl+`'
    action = lua.eval(b"function(c, a) return {command=c, args=a} end")
    table = lua.table_from
    assert w.action(action(b'ps.toggle', table([b'cp']))) == b'turn Capacity Point gear on or off'
    assert w.action(action(b'ps.cycle', table([b'weapon']))) == b'next Weapon Set'
    assert w.action(action(b'ps.cycle', table([b'engaged']))) == b'next Melee gear'
    assert w.action(action(b'ma', table([b'Stun', b'<t>']))) == b'cast Stun'


def test_weapon_items_list_main_sub_and_range():
    lua, w = _wording()
    definition = lua.eval(b"""{provenance={main={},sub={},range={omitted=true}},
        equipment={main='Naegling',sub={name='Genmei Shield'}}}""")
    assert w.weapon_items(definition) == b'Naegling + Genmei Shield'
