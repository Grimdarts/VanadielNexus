"""LC-47 H4: plain wording for keys set outside Nexus, and moving them into Hotkeys.lua."""
import os

from vanadiel_nexus.core import hotkey_profile as hp, hotkey_sources as hs, hotkeys

LIB = os.path.join('W', 'addons', 'GearSwap', 'libs', 'Mote-Globals.lua')


def _lua(raw_key, action, *, job='', inactive=False, path=LIB):
    return {'raw_key': raw_key, 'norm_key': hotkeys.normalize_hotkey_string(raw_key), 'action': action,
            'system': f'GearSwap Lua ({os.path.basename(path)})', 'source_file': path, 'line_num': 3,
            'editable_file': True, 'gearswap': True, 'job': job, 'inactive': inactive}


def test_tabs_and_source_wording():
    assert hs.tab_of({'system': 'FFXI Base Game'}) == 'Game'
    assert hs.tab_of({'system': 'Windower init.txt'}) == 'Windower & addons'
    assert hs.tab_of({'system': 'Windower Core (settings.xml)'}) == 'Windower & addons'
    assert hs.tab_of(_lua('f9', 'gs c cycle OffenseMode')) == 'Job files'
    assert hs.source_info(_lua('f9', 'x')).group == 'Mote-Globals.lua · GearSwap library'
    job = _lua('^e', 'x', job='BLU', path=os.path.join('W', 'addons', 'GearSwap', 'data', 'Someonesmall_BLU.lua'))
    assert hs.source_info(job).group == 'Someonesmall_BLU.lua · your BLU job file'
    assert 'never' in hs.source_info(_lua('^e', 'x', inactive=True)).group


def test_plain_action_reads_like_a_sentence():
    assert hs.plain_action({'system': 'FFXI Base Game', 'action': 'Target Nearest PC (Player)'}) == \
        'Targets the nearest player.'
    assert hs.plain_action(_lua('f9', 'gs c cycle OffenseMode')) == 'Steps to your next set for fighting with ' \
                                                                     'your weapon out.'
    assert hs.plain_action(_lua('^f9', 'gs c cycle HybridMode')) == 'GearSwap: switches your hybrid mode.'
    assert hs.plain_action(_lua('f10', 'gs c set DefenseMode Physical')) == \
        'GearSwap: sets your defense mode to Physical.'
    assert hs.plain_action(_lua('^-', 'gs c toggle selectnpctargets')) == \
        'GearSwap: turns picking monsters as targets on or off.'
    init = {'system': 'Windower init.txt'}
    assert hs.plain_action({**init, 'action': 'input /ta <a20>'}) == 'Targets member 1 of alliance party 2.'
    assert hs.plain_action({**init, 'action': 'input /ma "Cure IV" <t>'}) == 'Casts Cure IV on your target.'
    assert hs.plain_action({**init, 'action': 'paste'}) == 'Pastes text into the chat box.'
    assert hs.plain_action({**init, 'action': 'lua r gearswap'}) == 'Reloads the gearswap addon.'
    assert hs.plain_action({**init, 'action': 'drawdistance set 1'}) == \
        'Runs the Windower command "drawdistance set 1".'


def test_nexus_entry_for_known_commands_only():
    assert hs.nexus_entry_for('input /ma "Cure IV" <t>')[0] == hp.HotkeyEntry('ma', ('Cure IV', '<t>'))
    assert hs.nexus_entry_for('input /ja "Provoke" <t>')[0] == hp.HotkeyEntry('ja', ('Provoke', '<t>'))
    assert hs.nexus_entry_for('input /item "Echo Drops" <me>')[0] == hp.HotkeyEntry('item', ('Echo Drops', '<me>'))
    assert hs.nexus_entry_for('input /ws "Savage Blade" <t>')[0] == hp.HotkeyEntry('ws', ('Savage Blade', '<t>'))
    assert hs.nexus_entry_for('gs c cycle OffenseMode')[0] == hp.HotkeyEntry('ps.cycle', ('engaged',))
    assert hs.nexus_entry_for('gs c cycle IdleMode')[0] == hp.HotkeyEntry('ps.cycle', ('idle',))
    assert hs.nexus_entry_for('gs c toggle Kiting')[0] == hp.HotkeyEntry('ps.toggle', ('kiting',))
    assert hs.nexus_entry_for('gs c ps lock weapon')[0] == hp.HotkeyEntry('ps.lock', ('weapon',))
    for action in ('paste', 'input /ta <a20>', 'gs c cycle HybridMode', 'gs c set DefenseMode Physical',
                   'gs c ps nonsense', 'input /item'):
        entry, why = hs.nexus_entry_for(action)
        assert entry is None and why, action
    entry, why = hs.nexus_entry_for('input /ma "Cure" <a20>')
    assert entry is None and 'target' in why


def test_plan_move_scope_key_and_refusals(monkeypatch):
    # These rows name files that don't exist; this test is about keys and scope, so the file check passes.
    monkeypatch.setattr(hotkeys, 'can_disable_bind', lambda entry, fresh=False: True)
    plan, why = hs.plan_move(_lua('^f12', 'gs c cycle IdleMode'), ('RDM',))
    assert why == '' and plan.chord == '^%f12' and plan.job == '' and plan.scope_words == 'all jobs'
    assert plan.entry == hp.HotkeyEntry('ps.cycle', ('idle',))
    data = os.path.join('W', 'addons', 'GearSwap', 'data')
    rdm = _lua('%!f1', 'input /ma "Dia" <t>', job='RDM', path=os.path.join(data, 'Someonesmall_RDM.lua'))
    plan, _ = hs.plan_move(rdm, ('RDM',))
    assert plan.chord == '!%f1' and plan.job == 'RDM'
    blu = _lua('^e', 'input /ma "Cocoon" <me>', job='BLU', path=os.path.join(data, 'Someonesmall_BLU.lua'))
    plan, why = hs.plan_move(blu, ('RDM',))
    assert plan is None and "BLU doesn't use the Nexus gear framework" in why
    assert hs.plan_move(_lua('f9', 'gs c cycle IdleMode', inactive=True), ())[0] is None
    assert hs.plan_move({'system': 'FFXI Base Game', 'raw_key': 'F9', 'action': 'x'}, ())[0] is None
    assert hs.plan_move(_lua('^[', 'gs c cycle IdleMode'), ())[0] is None
    assert hs.plan_move(_lua('f9', 'paste'), ())[0] is None


def test_scanner_reads_quoted_commands_to_the_closing_quote(tmp_path):
    lua = tmp_path / 'addons' / 'GearSwap' / 'data' / 'Testchar_RDM.lua'
    lua.parent.mkdir(parents=True)
    lua.write_text("send_command('bind ^f1 input /ma \"Cure IV\" <t>')\n"
                   "send_command(\"bind ^f2 input /ja \\\"Convert\\\" <me>\")\n"
                   "send_command('bind f9 gs c cycle OffenseMode')\n", encoding='utf-8')
    found = {e['raw_key']: e['action'] for e in hotkeys.scan_all_hotkeys_and_conflicts(str(tmp_path))
             if e.get('gearswap')}
    assert found == {'^f1': 'input /ma "Cure IV" <t>', '^f2': 'input /ja "Convert" <me>',
                     'f9': 'gs c cycle OffenseMode'}
