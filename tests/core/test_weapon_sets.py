"""S4 New Weapon Set… (2026-12-07): make, rename and delete weapons.<Name> through the framework writer."""
import base64
import json
from pathlib import Path

import pytest

pytest.importorskip('lupa')

from vanadiel_nexus.core import framework_adapter, framework_edit as fe, framework_install, framework_read  # noqa: E402
from vanadiel_nexus.core import set_manager, weapon_sets as ws  # noqa: E402
from vanadiel_nexus.core.item_res import SLOT_BITS, Item  # noqa: E402

V2 = Path(__file__).resolve().parents[2] / 'gearswap' / 'tests' / 'fixtures' / 'reader_v2.json'
RDM = 5
MAIN, SUB, RANGE = 1 << SLOT_BITS['main'], 1 << SLOT_BITS['sub'], 1 << SLOT_BITS['range']
ITEMS = {
    11: Item(11, 'Testblade', category='Weapon', slots=MAIN | SUB, jobs=1 << RDM, skill=3),
    12: Item(12, 'Testdagger', category='Weapon', slots=MAIN | SUB, jobs=1 << RDM, skill=2),
    13: Item(13, 'Testshield', category='Armor', slots=SUB, jobs=1 << RDM, shield_size=2),
    14: Item(14, 'Teststaff', category='Weapon', slots=MAIN, jobs=1 << RDM, skill=12),
    15: Item(15, 'Testgrip', category='Weapon', slots=SUB, jobs=1 << RDM, skill=0),
    16: Item(16, 'Testbow', category='Weapon', slots=RANGE, jobs=1 << RDM, skill=26),
    17: Item(17, 'Otherjob Axe', category='Weapon', slots=MAIN | SUB, jobs=1 << 1, skill=5),
}


def reader(profile_dir, expected):
    return framework_read.run({'profile_dir': profile_dir, 'expected': expected})


@pytest.fixture
def game():
    return set_manager.GameData(dict(ITEMS), {i.en.casefold(): [i.id] for i in ITEMS.values()}, {'RDM': RDM},
                                {'inventory': 'Inventory', 'wardrobe': 'Wardrobe'})


@pytest.fixture
def setup(tmp_path):
    vector = json.loads(V2.read_text(encoding='utf-8'))
    source = tmp_path / 'source'
    for name in ('Equipment.lua', 'Settings.lua', 'Hotkeys.lua', 'Sets/RDM.lua'):
        (source / name).parent.mkdir(parents=True, exist_ok=True)
        (source / name).write_bytes(base64.b64decode(vector['files_base64'][name]))
    windower = tmp_path / 'Windower4'
    (windower / 'addons' / 'GearSwap' / 'data').mkdir(parents=True)
    roaming = tmp_path / 'roaming'
    roaming.mkdir()
    app = tmp_path / 'app'
    framework_install.install(str(windower), str(app), profile_id='ws_test', character='Testchar', server=28,
                              source_dir=str(source), appdata=str(roaming), read_profile=reader)
    profile = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerProfiles' / 'ws_test'
    return windower, app, profile


def job_read(profile):
    result = reader(str(profile), None)
    return framework_adapter.to_job_read(result['response'], 'Testchar', 'RDM', 'NIN', str(profile), '',
                                         result['files'])


def row(item_id, bag='Wardrobe'):
    return {'item_id': item_id, 'name': ITEMS[item_id].en, 'bag': bag, 'bag_id': 8, 'augments': '', 'count': 1}


def weapon_set(profile, name):
    return next((s for s in job_read(profile).sets if s.path == f'sets.weapons.{name}'), None)


def make(setup, game, name, main, sub=None, ranged=None, subjobs=(), owned=None):
    windower, app, profile = setup
    owned = owned if owned is not None else [r for r in (main, sub, ranged) if r is not None]
    return ws.plan_new(job_read(profile), name, main, sub, ranged, subjobs, owned=owned, game=game,
                       install_dir=str(app), windower_dir=str(windower), server=28, reader=reader)


def edit(setup, name, new_name=''):
    windower, app, profile = setup
    kwargs = dict(owned=[], install_dir=str(app), windower_dir=str(windower), server=28, reader=reader)
    if new_name:
        return ws.plan_rename(job_read(profile), name, new_name, **kwargs)
    return ws.plan_delete(job_read(profile), name, **kwargs)


def test_new_weapon_set_is_written_with_a_backup_and_reads_back(setup, game, tmp_path):
    _, _, profile = setup
    blade, shield = row(11), row(13)
    plan = make(setup, game, 'Sword', blade, shield)
    assert isinstance(plan, fe.EditPlan), plan
    assert b"weaponsSword = { path = {'weapons', 'Sword'}, slots = {main = 'Testblade', sub = 'Testshield'} }," \
        in plan.candidate
    fe.commit(plan, str(tmp_path / 'journal'), reader=reader)
    made = weapon_set(profile, 'Sword')
    assert made.pieces['main'].name == 'Testblade' and made.pieces['sub'].name == 'Testshield'
    assert any((profile / '.backups').iterdir())


def test_subjob_limit_is_written_and_read(setup, game, tmp_path):
    _, _, profile = setup
    blade, dagger = row(11), row(12)
    plan = make(setup, game, 'SwordDW', blade, dagger, subjobs=('NIN', 'DNC'))
    assert isinstance(plan, fe.EditPlan), plan
    assert b"subjobs = {'NIN', 'DNC'}" in plan.candidate
    fe.commit(plan, str(tmp_path / 'journal'), reader=reader)
    made = weapon_set(profile, 'SwordDW')
    assert made.subjobs == ['NIN', 'DNC']
    assert set_manager.weapon_set_fit(made, game) == 'Dual wield, only on /NIN, /DNC'


def test_bad_names_are_refused(setup, game):
    blade = row(11)
    for name, words in (('', 'Type a name'), ('Two Words', 'letters and numbers'), ('default', 'Default is'),
                        ('NextDW', 'command word'), ('9Lives', 'letters and numbers')):
        result = make(setup, game, name, blade)
        assert isinstance(result, fe.Refusal) and words in result.reason, (name, result)


def test_a_used_name_is_refused(setup, game, tmp_path):
    blade = row(11)
    fe.commit(make(setup, game, 'Sword', blade), str(tmp_path / 'journal'), reader=reader)
    result = make(setup, game, 'sword', blade)
    assert isinstance(result, fe.Refusal) and 'already a Weapon Set called' in result.reason


def test_rename_keeps_the_weapons(setup, game, tmp_path):
    _, _, profile = setup
    fe.commit(make(setup, game, 'Sword', row(11), row(13)), str(tmp_path / 'journal'), reader=reader)
    result = edit(setup, 'Sword', 'Blade')
    assert isinstance(result, ws.WeaponSetEdit), result
    fe.commit(result.plan, str(tmp_path / 'journal'), reader=reader)
    assert weapon_set(profile, 'Sword') is None
    renamed = weapon_set(profile, 'Blade')
    assert renamed.pieces['main'].name == 'Testblade' and renamed.pieces['sub'].name == 'Testshield'


def test_delete_removes_only_that_set(setup, game, tmp_path):
    _, _, profile = setup
    fe.commit(make(setup, game, 'Sword', row(11)), str(tmp_path / 'journal'), reader=reader)
    fe.commit(make(setup, game, 'Staff', row(14)), str(tmp_path / 'journal'), reader=reader)
    before = {s.path for s in job_read(profile).sets}
    result = edit(setup, 'Sword')
    assert isinstance(result, ws.WeaponSetEdit), result
    fe.commit(result.plan, str(tmp_path / 'journal'), reader=reader)
    assert {s.path for s in job_read(profile).sets} == before - {'sets.weapons.Sword'}
    assert weapon_set(profile, 'Staff').pieces['main'].name == 'Teststaff'


def test_rename_or_delete_of_a_missing_set_is_refused(setup):
    assert isinstance(edit(setup, 'Nothing'), fe.Refusal)
    assert isinstance(edit(setup, 'Nothing', 'Other'), fe.Refusal)


def test_subjobs_only_on_a_new_weapon_set(setup, game):
    windower, app, profile = setup
    blade = row(11)
    fill = fe.DestinationFill(('midcast', 'Aquaveil'), [('main', blade)], subjobs=('NIN',))
    result = fe.plan_destination_fills(job_read(profile), [fill], owned=[blade], game=game, install_dir=str(app),
                                       windower_dir=str(windower), server=28, reader=reader)
    assert isinstance(result, fe.Refusal) and 'subjob list' in result.reason


def test_dialog_lists_follow_the_main_hand(game):
    rows = [row(i) for i in ITEMS] + [row(13, bag='Mog Safe 2')]
    mains = [c.row['name'] for c in ws.main_choices(rows, game, 'RDM')]
    assert 'Otherjob Axe' not in mains and {'Testblade', 'Testdagger', 'Teststaff'} <= set(mains)
    one_handed = {c.row['name']: c.kind for c in ws.offhand_choices(rows, game, 'RDM', ITEMS[11]) if c.usable}
    assert one_handed == {'Testblade': 'weapon', 'Testdagger': 'weapon', 'Testshield': 'shield'}
    two_handed = {c.row['name'] for c in ws.offhand_choices(rows, game, 'RDM', ITEMS[14])}
    assert two_handed == {'Testgrip'}
    safe = [c for c in ws.offhand_choices(rows, game, 'RDM') if not c.usable]
    assert safe and 'move it to a wardrobe' in safe[0].label
    assert [c.row['name'] for c in ws.ranged_choices(rows, game, 'RDM')] == ['Testbow']


def test_dual_wield_line_wording(game):
    shield = ws.WeaponChoice('Testshield', row(13), ITEMS[13], 'shield')
    dagger = ws.WeaponChoice('Testdagger', row(12), ITEMS[12], 'weapon')
    assert ws.dual_wield_line(shield) == 'No: the off-hand is a shield, so Win+F8 offers this set on every subjob.'
    assert ws.dual_wield_line(None) == ('No: there is no off-hand weapon, so Win+F8 offers this set on every '
                                        'subjob.')
    assert ws.dual_wield_line(dagger, ('NIN',)) == 'Yes: this set dual wields, so Win+Shift+F8 offers it on /NIN.'


def test_definition_entries_find_paths_past_comments_and_strings():
    raw = (b"return { definitions = {\n  -- a } comment\n  a = { path = {'weapons', 'X'}, slots = {main = '}{'} },\n"
           b"  --[[ b = { path = {'weapons', 'Y'} } ]]\n  c = { path = {\"idle\"}, slots = {} },\n} }")
    open_at = raw.index(b'{', raw.index(b'definitions'))
    close_at = raw.rindex(b'}', 0, raw.rindex(b'}'))
    entries = ws.definition_entries(raw, {'table_span': {'start': open_at + 1, 'finish': close_at + 2}})
    assert [(e.key, e.path) for e in entries] == [('a', ('weapons', 'X')), ('c', ('idle',))]
    a = entries[0]
    assert raw[a.name_token[0]:a.name_token[1]] == b"'X'" and raw[a.end - 1:a.end] == b'}'
