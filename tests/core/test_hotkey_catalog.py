"""LC-47 H5: game actions for hotkeys (search, Add action…), built from Windower res files."""
from vanadiel_nexus.core import action_addons, addon_characters, hotkey_catalog as hc, hotkey_profile as hp, item_res

from tests.core.test_g13_actions import _write_fake_res

ITEMS = '\n'.join([
    'return {',
    '    [4148] = {id=4148,en="Panacea",enl="panacea",category="Usable",flags=0,stack=12,targets=1,type=7},',
    '    [4151] = {id=4151,en="Echo Drops",enl="flask of echo drops",category="Usable",flags=0,stack=12,targets=1,'
    'type=7},',
    '    [4609] = {id=4609,en="Cure IV",enl="scroll of Cure IV",category="Usable",flags=0,stack=12,targets=1,'
    'type=3},',
    '    [12345] = {id=12345,en="Leather Vest",enl="leather vest",category="Armor",flags=0,slots=32,jobs=1,'
    'level=1,targets=0,type=5},',
    '    [9999] = {id=9999,en="Bad;Name",enl="bad name",category="Usable",flags=0,stack=1,targets=1,type=7},',
    '}',
])


def _catalog(tmp_path):
    wdir = _write_fake_res(tmp_path / 'Windower4')
    (tmp_path / 'Windower4' / 'res' / 'items.lua').write_text(ITEMS, encoding='utf-8')
    item_res.clear()
    return hc.game_actions(wdir)


def test_catalog_holds_spells_abilities_pets_weapon_skills_and_usable_items(tmp_path):
    actions = _catalog(tmp_path)
    by = {(a.command, a.name): a for a in actions}
    assert ('ma', 'Cure IV') in by and ('ma', 'UnusableNPC') not in by
    assert by[('ma', 'Cure IV')].jobs == frozenset({'WHM', 'RDM', 'PLD', 'SCH'})
    assert by[('ma', 'Cure IV')].detail == 'WHM 41, RDM 48, PLD 55, SCH 55'
    assert by[('ma', 'Phalanx')].target == '<me>' and by[('ma', 'Stun')].target == '<t>'
    assert by[('ma', 'Utsusemi: San')].detail == 'NIN (job points)'
    assert by[('ja', 'Provoke')].jobs == frozenset({'WAR'}) and by[('ja', 'Provoke')].target == '<t>'
    assert ('pet', 'Assault') in by and ('ja', 'Assault') not in by
    assert ('ja', 'Pet commands') not in by and ('pet', 'Pet commands') not in by       # menu header
    assert by[('ws', 'Savage Blade')].detail == 'Sword'
    assert ('item', 'Echo Drops') in by and by[('item', 'Echo Drops')].target == '<me>'
    assert ('item', 'Cure IV') not in by          # the spell scroll
    assert ('item', 'Leather Vest') not in by     # not usable
    assert not any(';' in a.name for a in actions)
    assert hc.game_actions(str(tmp_path / 'Windower4')) is actions     # cached while the res files don't change


def test_search_puts_the_picked_jobs_actions_first_and_keeps_the_rest(tmp_path):
    actions = _catalog(tmp_path)
    assert hc.search(actions, '', 'RDM') == []
    hits = hc.search(actions, 'cure', 'RDM')
    assert [a.name for a in hits] == ['Cure IV', 'Cure V']
    assert hc.plain_line(hits[1], 'RDM').endswith("RDM doesn't get this (your sub job might)")
    assert hc.plain_line(hits[0], 'RDM') == 'Spell · WHM 41, RDM 48, PLD 55, SCH 55 · on a player you pick'
    assert [a.name for a in hc.search(actions, 'utsu ichi')] == ['Utsusemi: Ichi']
    names = [a.name for a in hc.search(actions, 'a', 'WAR', limit=3)]
    assert len(names) == 3 and names[0] in ('Provoke', 'Savage Blade', 'Warcry', 'Resolution', 'Dimidiation')


def test_find_names_and_wording_match_keys_already_in_the_file(tmp_path):
    actions = _catalog(tmp_path)
    found = hc.find(actions, 'ma', 'cure iv')
    assert found.name == 'Cure IV' and hc.find(actions, 'ja', 'Cure IV') is None
    assert 'Echo Drops' in hc.names_for(actions, 'item')
    hk = hc.as_hotkey_action(found)
    assert hk.name == 'Cast Cure IV' and hk.command == 'ma' and hk.args == ('Cure IV', '<stpc>')
    assert hk.id == hp.describe(hp.HotkeyEntry('ma', ('Cure IV', '<stpc>'))).id
    assert hc.as_hotkey_action(found, '<me>').args == ('Cure IV', '<me>')
    # A built-in action comes back with its built-in wording, so the page finds the existing row.
    echo = hc.as_hotkey_action(hc.find(actions, 'item', 'Echo Drops'))
    assert echo.name == 'Use Echo Drops' and echo.category == 'Items & rings'
    for a in actions:
        assert hp.validate_entry(a.entry()) == '', a


def test_no_windower_folder_gives_an_empty_list():
    assert hc.game_actions('') == ()


def test_addon_requirement_uses_startup_default_and_per_character_override(tmp_path):
    windower = tmp_path / 'Windower4'
    scripts = windower / 'scripts'
    scripts.mkdir(parents=True)
    (scripts / 'init.txt').write_text('lua load homepoints\n', encoding='utf-8')
    class Settings(dict):
        set = dict.__setitem__

    settings = Settings()
    store = addon_characters.Store(settings)
    action = hp.HotkeyEntry('addon', ('homepoint.warp', 'Bastok Mines 1'))
    addon = action_addons.addon_needed(action)
    assert addon == 'Homepoints'
    assert action_addons.addon_needed(hp.HotkeyEntry('item', ('Echo Drops',))) is None
    assert action_addons.addon_ticked(addon, 'Testchar', store=store, windower_dir=str(windower))
    store.set_enabled('windower.homepoints', 'testchar', False)
    assert not action_addons.addon_ticked(addon, 'Testchar', store=store, windower_dir=str(windower))
    action_addons.tick_addon(addon, 'Testchar', store=store)
    assert addon_characters.session_choices(settings, 'Testchar') == {'homepoints': True}
    assert addon_characters.session_choices(settings, 'Otherchar') == {}


def test_hotkey_addon_groups_only_contain_installed_framework_operations(monkeypatch, tmp_path):
    monkeypatch.setattr(hp, 'addon_hotkeys_available', lambda _windower: True)
    monkeypatch.setattr(hc.controls_edit, 'installed_addon_ops_support', lambda _windower: {'treasury.lotall'})
    actions = hc.framework_hotkey_actions(str(tmp_path))
    assert [a.entry() for a in actions if a.command == 'addon'] == [hp.HotkeyEntry('addon', ('treasury.lotall',))]
