"""Contract v1.4 app foundation: empty "New set…" fills, the reader's `sparse` flag, single-item helpers for 1.2.0
routes, Sets tooltips/groups and the G13 job-mode and enchant actions."""
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip('lupa')

from vanadiel_nexus.core import (controls_edit, framework_adapter, framework_edit, framework_install,  # noqa: E402
                                 framework_read, g13_actions, overlay_items, set_manager)

ROOT = Path(__file__).resolve().parents[2]
TIER1 = ROOT / 'gearswap' / 'tests' / 'fixtures' / 'tier1'


def reader(profile_dir, expected=None):
    return framework_read.run({'profile_dir': profile_dir, 'expected': expected})


@pytest.fixture
def thf(tmp_path):
    source = tmp_path / 'source'
    (source / 'Sets').mkdir(parents=True)
    for name in ('Equipment.lua', 'Hotkeys.lua', 'Settings.lua', 'Sets/THF.lua', 'Sets/RDM.lua'):
        shutil.copyfile(TIER1 / name, source / name)
    windower = tmp_path / 'Windower4'
    (windower / 'addons' / 'GearSwap' / 'data').mkdir(parents=True)
    (tmp_path / 'roaming').mkdir()
    app = tmp_path / 'app'
    framework_install.install(str(windower), str(app), profile_id='tier1', character='Fictional', server=123,
                              jobs=('THF', 'RDM'), source_dir=str(source), appdata=str(tmp_path / 'roaming'),
                              read_profile=reader)
    profile = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerProfiles' / 'tier1'
    result = reader(str(profile))
    read = framework_adapter.to_job_read(result['response'], 'Fictional', 'THF', 'NIN', str(profile), '',
                                         result['files'])
    return SimpleNamespace(read=read, windower=windower, app=app, profile=profile, journal=str(tmp_path / 'journal'))


def plan_empty(thf, *paths):
    return framework_edit.plan_destination_fills(
        thf.read, [framework_edit.DestinationFill(p, empty=True) for p in paths], owned=[], game=None,
        install_dir=str(thf.app), windower_dir=str(thf.windower), server=123, reader=reader)


# ---- New set… -----------------------------------------------------------------------------------------------

def test_an_empty_set_is_written_at_a_free_destination_and_reads_back(thf):
    before = (thf.profile / 'Sets' / 'THF.lua').read_bytes()
    plan = plan_empty(thf, ('utility', 'Doom'), ('precast', 'WS', "Rudra's Storm"))
    assert isinstance(plan, framework_edit.EditPlan), plan
    text = plan.candidate.decode('utf-8')
    assert "path = {'utility', 'Doom'}, slots = {}" in text
    assert "path = {'precast', 'WS', \"Rudra's Storm\"}, slots = {}" in text or \
           "path = {'precast', 'WS', 'Rudra\\'s Storm'}, slots = {}" in text, text
    assert [r.kind for r in plan.fills] == ['new', 'new'] and all(not r.slots for r in plan.fills)
    assert not plan.changes and not plan.two_file
    assert plan.destinations_after[('utility', 'Doom')] == plan.fills[0].definition_id
    framework_edit.commit(plan, thf.journal, reader=reader)
    after = reader(str(thf.profile))['response']
    rows = {tuple(r['path']): r.get('definition_id') for r in after['jobs']['THF']['destinations']}
    assert rows[('utility', 'Doom')] == plan.fills[0].definition_id
    assert rows[('precast', 'WS', "Rudra's Storm")] == plan.fills[1].definition_id
    assert list((thf.profile / '.backups').iterdir())
    assert (thf.profile / 'Sets' / 'THF.lua').read_bytes() != before


def test_an_empty_set_is_refused_where_a_set_exists_or_with_pieces(thf):
    taken = plan_empty(thf, ('idle', 'Town'))
    assert isinstance(taken, framework_edit.Refusal) and 'already has a set' in taken.reason
    undeclared = plan_empty(thf, ('utility', 'NotAThing'))
    assert isinstance(undeclared, framework_edit.Refusal) and 'not a destination' in undeclared.reason
    with_pieces = framework_edit.plan_destination_fills(
        thf.read, [framework_edit.DestinationFill(('utility', 'Doom'), [('head', {})], empty=True)], owned=[{}],
        game=None, install_dir=str(thf.app), windower_dir=str(thf.windower), server=123, reader=reader)
    assert isinstance(with_pieces, framework_edit.Refusal) and 'no pieces' in with_pieces.reason


def test_a_readback_that_loses_the_new_set_fails_the_commit(thf):
    plan = plan_empty(thf, ('utility', 'Doom'))
    assert isinstance(plan, framework_edit.EditPlan), plan
    plan.destinations_after = {**plan.destinations_after, ('utility', 'Doom'): 'someOtherId'}
    with pytest.raises(framework_edit.framework_writer.WriteFailed):
        framework_edit.commit(plan, thf.journal, reader=reader)


def test_free_destinations_lists_only_unoccupied_rows(thf):
    free = [tuple(r['path']) for r in framework_edit.free_destinations(thf.read.framework)]
    assert ('utility', 'Doom') in free and ('idle', 'Town') not in free and ('utility', 'TH') not in free
    choices = set_manager.new_set_choices(framework_edit.free_destinations(thf.read.framework))
    groups = [c[0] for c in choices]
    assert groups == sorted(groups, key=set_manager.NEW_SET_GROUPS.index)       # dialog order
    doom = next(c for c in choices if c[1] == ('utility', 'Doom'))
    assert doom[0] == 'Utility' and doom[2] == 'utility.Doom' and 'Doomed' in doom[3]
    ws = next(c for c in choices if c[1] == ('precast', 'WS', 'Evisceration'))
    assert ws[0] == 'Weapon skills' and ws[3] == 'When you use the weapon skill Evisceration.'


# ---- sparse flag --------------------------------------------------------------------------------------------

def test_the_readers_sparse_flag_marks_an_overlay_alongside_the_built_in_list():
    assert framework_edit.sparse_destination(('engaged', 'Aftermath', 'AM1'), 'status', True)
    assert not framework_edit.sparse_destination(('engaged', 'Aftermath', 'AM1'), 'status', None)
    assert framework_edit.sparse_destination(('utility', 'TH'), 'utility', None)            # 1.1.0 fallback
    assert framework_edit.sparse_destination(('overlay', 'Lugra'), 'overlay', False)        # family still wins
    assert not framework_edit.sparse_destination(('idle', 'Town'), 'status', False)


def test_a_fill_into_a_reader_marked_sparse_destination_needs_slots(thf):
    for row in thf.read.framework.destinations:
        if tuple(row['path']) == ('utility', 'Doom'):
            row['sparse'] = True
    fill = framework_edit.DestinationFill(('utility', 'Doom'), [('head', {'name': 'x'})])
    plan = framework_edit.plan_destination_fills(thf.read, [fill], owned=[{'name': 'x'}], game=None,
                                                 install_dir=str(thf.app), windower_dir=str(thf.windower), server=123,
                                                 reader=reader)
    assert isinstance(plan, framework_edit.Refusal) and 'effect set laid over other gear' in plan.reason


# ---- single-item helpers ------------------------------------------------------------------------------------

def _info(*rows):
    return SimpleNamespace(destinations=[dict(r) for r in rows], provenance={})


def test_single_item_routes_are_offered_only_when_declared_and_gated():
    info = _info({'path': ['utility', 'CP'], 'family': 'utility', 'sparse': True},
                 {'path': ['midcast', 'Dispelga'], 'family': 'action', 'definition_id': 'dispelga'},
                 {'path': ['precast', 'FC', 'Impact'], 'family': 'action', 'sparse': True},
                 {'path': ['midcast', 'Song', 'Honor March'], 'family': 'action'},
                 {'path': ['overlay', 'Lugra'], 'family': 'overlay'})
    everything = {'cp', 'required_gear', 'lugra'}
    paths = [d.path for d in overlay_items.destinations(info, everything)]
    assert paths == [('overlay', 'Lugra'), ('utility', 'CP'), ('midcast', 'Dispelga'), ('precast', 'FC', 'Impact'),
                     ('midcast', 'Song', 'Honor March')]
    assert [d.path for d in overlay_items.destinations(info, {'lugra'})] == [('overlay', 'Lugra')]
    by_path = {d.path: d for d in overlay_items.destinations(info, everything)}
    assert by_path[('utility', 'CP')].slots == ('back',) and by_path[('utility', 'CP')].strict
    assert by_path[('midcast', 'Dispelga')].known == ('Daybreak',) and not by_path[('midcast', 'Dispelga')].sparse
    assert 'head slot empty' in by_path[('precast', 'FC', 'Impact')].note
    assert by_path[('midcast', 'Song', 'Honor March')].slots == ('range',)


class _Game:
    def __init__(self, items):
        self.items = items
        self.job_ids = {'RDM': 5}


def test_strict_helpers_offer_only_the_item_that_works(monkeypatch):
    monkeypatch.setattr(overlay_items.item_res, 'fits', lambda item, slot: item.slot == slot)
    monkeypatch.setattr(overlay_items.item_res, 'wearable', lambda item, job: True)
    game = _Game({1: SimpleNamespace(slot='main'), 2: SimpleNamespace(slot='main'), 3: SimpleNamespace(slot='back'),
                  4: SimpleNamespace(slot='back')})
    owned = [{'item_id': 1, 'name': 'Daybreak', 'bag': 'Wardrobe'}, {'item_id': 2, 'name': 'Crocea Mors', 'bag': 'Wardrobe'},
             {'item_id': 3, 'name': 'Mecistopins Mantle', 'bag': 'Inventory'},
             {'item_id': 4, 'name': 'Sucellos\'s Cape', 'bag': 'Inventory'}]
    info = _info({'path': ['midcast', 'Dispelga']}, {'path': ['utility', 'CP']}, {'path': ['overlay', 'Lugra']})
    found = {d.path: d for d in overlay_items.destinations(info, None)}
    assert [r['name'] for r in overlay_items.candidates(found[('midcast', 'Dispelga')], 'main', owned, game, 'RDM')] \
        == ['Daybreak']
    assert [r['name'] for r in overlay_items.candidates(found[('utility', 'CP')], 'back', owned, game, 'RDM')] \
        == ['Mecistopins Mantle']


def test_a_full_required_item_set_keeps_its_other_slots_and_overlays_stay_sparse():
    info = SimpleNamespace(destinations=[{'path': ['midcast', 'Dispelga'], 'definition_id': 'dispelga'},
                                         {'path': ['utility', 'CP'], 'definition_id': 'cp', 'sparse': True}],
                           provenance={('dispelga', 'head'): {'state': 'set_here'},
                                       ('dispelga', 'body'): {'state': 'inherited'},
                                       ('dispelga', 'main'): {'state': 'set_here'},
                                       ('dispelga', 'feet'): {'state': 'not_specified'}})
    found = {d.path: d for d in overlay_items.destinations(info, None)}
    row = {'name': 'Daybreak'}
    fill = overlay_items.fill(found[('midcast', 'Dispelga')], 'main', row, info)
    assert fill.replace and fill.keep == ('head', 'body') and fill.slots == ('main',)
    cape = overlay_items.fill(found[('utility', 'CP')], 'back', {'name': 'Mecistopins Mantle'}, info)
    assert cape.keep == () and cape.slots == ('back',)


# ---- Sets tooltips and groups -------------------------------------------------------------------------------

def test_v14_routes_have_tooltips_and_aftermath_lists_with_overlays():
    assert 'weakened' in set_manager.applies_when(['utility', 'Weakness'])
    assert 'CP mode' in set_manager.applies_when(['utility', 'CP'])
    assert 'AM1, AM2 or AM3' in set_manager.applies_when(['engaged', 'Aftermath', 'AM2'])
    assert 'Ranged attacks' in set_manager.applies_when(['midcast', 'RA', 'Aftermath', 'AM3'])
    assert 'Dual Wield tier' in set_manager.applies_when(['engaged', 'DW', 'DW15'])
    assert set_manager.framework_group(['engaged', 'Aftermath', 'AM1']) == set_manager.OVERLAYS
    assert set_manager.framework_group(['engaged', 'Aftermath']) is None           # the bare namespace is not
    assert set_manager.framework_group(['utility', 'Cover']) == set_manager.UTILITY
    assert set_manager.classify(['engaged', 'DW', 'DW30']) != set_manager.OTHER
    assert set_manager.destination_group(['engaged', 'Aftermath', 'AM3']) == 'Overlays'
    assert set_manager.destination_group(['precast', 'JA', 'Feint']) == 'Job abilities'
    assert set_manager.destination_group(['midcast', 'RA', 'TrueShot']) == 'Ranged'


# ---- G13 actions --------------------------------------------------------------------------------------------

def _controls(features=frozenset(), mode_order=None, enchant=()):
    category = g13_actions._build_gearswap_controls([], frozenset(features), mode_order, enchant)
    return {s.id: s.items for s in category.subgroups}


def test_g13_offers_job_modes_from_the_readers_mode_order():
    groups = _controls(mode_order={'RollMode': ['PreserveTP', 'Adaptive', 'AllowSwap'], 'Idle': ['Normal'],
                                   'bad mode': ['X'], 'MainQD': ['Fire', 'Light']})
    items = groups['gs:job_modes']
    commands = [(i.command, i.args) for i in items]
    assert ('ps.mode', ('RollMode',)) in commands and ('ps.mode', ('RollMode', 'Adaptive')) in commands
    assert ('ps.mode', ('MainQD', 'Light')) in commands
    assert not any(args[0] in ('Idle', 'bad mode') for _c, args in commands)        # fixed rows and bad names skipped
    assert all(len(i.label) <= 12 for i in items)
    assert 'gs:job_modes' not in _controls(mode_order={})


def test_g13_offers_enchant_only_when_the_manifest_declares_it():
    assert 'gs:enchant' not in _controls(enchant=('Warp Ring',))
    items = _controls({'enchantment'}, enchant=('Warp Ring', 'Dim. Ring (Holla)', 'bad;name'))['gs:enchant']
    assert [(i.command, i.args) for i in items] == [('ps.enchant', ('Warp Ring',)),
                                                     ('ps.enchant', ('Dim. Ring (Holla)',))]
    assert controls_edit._PS_COMMAND_ARITY['ps.enchant'] == (1, 1)


def test_build_action_tree_passes_modes_and_enchant_items_through(monkeypatch):
    monkeypatch.setattr(g13_actions, '_active_jobs', lambda rules, **kw: [])
    tree = g13_actions.build_action_tree('', main_job='COR', scope='shared', supported_features={'enchantment'},
                                         mode_order={'RollMode': ['PreserveTP', 'Adaptive']},
                                         enchant_items=('Warp Ring',))
    ids = [s.id for s in tree[0].subgroups]
    assert 'gs:job_modes' in ids and 'gs:enchant' in ids


# ---- one-shot job commands (framework 1.2.0, Step 3) ----------------------------------------------------------

def _active(main, sub=''):
    rows = [(main, 0, 99, True)]
    if sub:
        rows.append((sub, 0, 49, False))
    return rows


def _groups(active, features, pacts=()):
    category = g13_actions._build_gearswap_controls(active, frozenset(features), None, (), pacts)
    return {s.id: s.items for s in category.subgroups}


@pytest.mark.parametrize('command', ['ps.step', 'ps.rune', 'ps.qd', 'ps.ready', 'ps.pact', 'ps.ninjutsu'])
def test_one_shot_commands_take_one_argument(command):
    assert controls_edit._PS_COMMAND_ARITY[command] == (1, 1)
    text = controls_edit.validate_and_render_action({'command': command, 'args': ['select Ignis']}, scope='job')
    assert text == f"{{command = '{command}', args = {{'select Ignis'}}}}"         # a multiword name is one argument
    for args in ([], ['a', 'b']):
        refused = controls_edit.validate_and_render_action({'command': command, 'args': args}, scope='job')
        assert isinstance(refused, controls_edit.Refusal) and 'expects 1..1' in refused.reason


@pytest.mark.parametrize('main, sub, feature, group, first', [
    ('DNC', '', 'dnc', 'gs:step', ('ps.step', ('main',))),
    ('WAR', 'DNC', 'dnc', 'gs:step', ('ps.step', ('main',))),            # steps work as /DNC too
    ('RUN', '', 'run', 'gs:rune', ('ps.rune', ('apply',))),
    ('COR', '', 'cor', 'gs:qd', ('ps.qd', ('main',))),
    ('BST', '', 'bst', 'gs:ready', ('ps.ready', ('Physical',))),
    ('NIN', '', 'nin', 'gs:ninjutsu', ('ps.ninjutsu', ('selected',))),
])
def test_one_shot_keys_need_the_job_and_its_manifest_feature(main, sub, feature, group, first):
    groups = _groups(_active(main, sub), {feature})
    assert (groups[group][0].command, groups[group][0].args) == first
    assert all(len(i.label) <= 12 for i in groups[group])
    assert group not in _groups(_active(main, sub), set())                 # 1.1.0 manifest: hidden
    assert group not in _groups(_active('THF'), {feature})                 # another job: hidden


def test_main_job_only_commands_are_hidden_as_a_subjob():
    for sub, feature, group in (('NIN', 'nin', 'gs:ninjutsu'), ('COR', 'cor', 'gs:qd'), ('RUN', 'run', 'gs:rune')):
        assert group not in _groups(_active('WAR', sub), {feature})


def test_rune_select_and_use_are_one_argument_and_next_rune_stays():
    groups = _groups(_active('RUN'), {'run'})
    args = [i.args for i in groups['gs:rune']]
    assert ('use Ignis',) in args and ('select Tenebrae',) in args and len(args) == 17
    specials = [(i.command, i.args) for i in groups['gs:specials']]
    assert ('run.rune.select', ('next',)) in specials
    assert not any(c in ('run.rune.apply', 'run.rune.use') for c, _a in specials)
    legacy = [(i.command, i.args) for i in _groups(_active('RUN'), set())['gs:specials']]   # 1.1.0 keeps all
    assert ('run.rune.apply', ()) in legacy and ('run.rune.use', ('Lux',)) in legacy


def test_ready_families_send_the_runtimes_words():
    args = [i.args[0] for i in _groups(_active('BST'), {'bst'})['gs:ready']]
    assert args == ['Physical', 'MultiHit', 'Magic', 'Debuff', 'PhysicalDebuff', 'Support', '1', '2', '3', '4', '5']


def test_blood_pacts_come_from_resources_and_skip_unsafe_names():
    groups = _groups(_active('SMN'), {'smn'}, pacts=('Searing Light', 'Level ? Holy', 'Bad;Name', 'Searing Light'))
    assert [i.args for i in groups['gs:pact']] == [('Searing Light',), ('Level ? Holy',)]   # once each; no ';'
    assert 'gs:pact' not in _groups(_active('SMN'), {'smn'}, pacts=())


def test_weapon_mode_keys_cycle_the_weapon_style():
    category = g13_actions._build_gearswap_controls([], frozenset(), {'Weapon': ['Scythe', 'Greatsword']}, ())
    items = {s.id: s.items for s in category.subgroups}['gs:job_modes']
    cycle = items[0]
    assert cycle.args == ('Weapon',) and cycle.title == 'Cycle Weapon Style'
    assert 'Weapon Sets cycle separately' in cycle.description
    assert items[1].args == ('Weapon', 'Scythe') and items[1].title == 'Weapon Style: Scythe'


def test_one_shot_eligibility_explains_the_job_needed(monkeypatch):
    monkeypatch.setattr(g13_actions, '_active_jobs', lambda rules, **kw: _active(kw['main_job'], kw['sub_job']))
    ok, _ = g13_actions.check_action_eligibility({'command': 'ps.step', 'args': ['main']}, '', main_job='WAR',
                                                 sub_job='DNC')
    assert ok
    ok, reason = g13_actions.check_action_eligibility({'command': 'ps.qd', 'args': ['main']}, '', main_job='WAR',
                                                      sub_job='COR')
    assert not ok and reason == 'This key needs COR as your main job.'
