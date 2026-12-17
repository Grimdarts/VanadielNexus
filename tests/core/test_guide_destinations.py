"""Guide group → destination map (contract v1.2 §5) and the Auto-Build plan. Fictional gear in the unit tests."""
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from vanadiel_nexus.core import guide_destinations as gd, guide_seeding as gs

ROOT = Path(__file__).resolve().parents[2]
BAGS = [{'id': 8, 'en': 'Wardrobe', 'equippable': True}]


def test_every_mapped_guide_set_exists_for_its_job_and_no_destination_is_mapped_twice():
    catalog = json.loads((ROOT / 'docs' / 'catalog' / 'gear-guide-t7-candidate.json').read_text(encoding='utf-8'))
    jobs_of = {s['id']: s['jobs'] for s in catalog['sets']}
    mapping = gd.load()
    assert set(mapping) == {'BLM', 'BLU', 'BRD', 'COR', 'GEO', 'RDM', 'RUN', 'SCH', 'SMN', 'WHM',     # Waves 1-2
                            'WAR', 'MNK', 'THF', 'PLD', 'DRK', 'BST', 'RNG', 'SAM', 'NIN', 'DRG', 'PUP', 'DNC'}
    for job, rows in mapping.items():
        assert all(job in jobs_of.get(gid, ()) for gid in rows), job
        assert len(set(rows.values())) == len(rows), job
    for job, rows in gd.load_routes().items():       # loading validates every slot name
        for gid, r in rows.items():
            assert r.auto_build or r.note, (job, gid)  # an unticked row says why
            assert r.slots is None or r.note, (job, gid)


def test_every_mapped_path_is_a_destination_the_bundled_framework_declares(tmp_path):
    pytest.importorskip('lupa')
    from vanadiel_nexus.core import framework_read
    examples = ROOT / 'gearswap' / 'examples'
    shutil.copytree(examples, tmp_path / 'p')
    mapping = gd.load()
    jobs = ','.join(f"'{j}'" for j in sorted(mapping))
    (tmp_path / 'p' / 'Profile.lua').write_text(
        "return {kind='profile',schema=1,profile_id='map_check',character='Testchar',server=28,"
        f"created_by='nexus',framework_version='1.0.10',jobs={{{jobs}}}}}", encoding='utf-8')
    response = framework_read.run({'profile_dir': str(tmp_path / 'p')})['response']
    assert response['ok'], response['diagnostics']
    catalog = json.loads((ROOT / 'vanadiel_nexus' / 'resources' / 'gear_guides.json').read_text(encoding='utf-8'))
    utility = {('idle', 'Town'), *(('utility', name) for name in
               ('Kiting', 'PhalanxReceived', 'RefreshReceived', 'CursnaReceived', 'CureReceived'))}
    for job, rows in mapping.items():
        info = SimpleNamespace(destinations=response['jobs'][job]['destinations'])
        declared = {tuple(d['path']) for d in info.destinations}
        assert utility <= declared, job
        free_or_mapped = {
            tuple(row['path']) for row in info.destinations
            if not row.get('definition_id') or tuple(row['path']) in rows.values()
        }
        offered = {row.destination.path for row in gd.auto_build(job, info, catalog, [], 'Testchar')}
        assert utility & free_or_mapped <= offered, job
        missing = [p for p in rows.values() if p not in declared]
        assert not missing, (job, missing)


def test_every_starter_file_has_idle_engaged_and_its_auto_build_sets(tmp_path):
    """LC-12: a job added to a profile starts with real sets, never an empty Sets file.

    Every starter has idle and engaged, every path is one the framework declares, and every full set
    Auto-Build fills for that job is there to fill.
    """
    pytest.importorskip('lupa')
    from vanadiel_nexus.core import framework_read
    shutil.copytree(ROOT / 'gearswap' / 'examples', tmp_path / 'p')
    mapping = gd.load()
    jobs = ','.join(f"'{j}'" for j in sorted(mapping))
    (tmp_path / 'p' / 'Profile.lua').write_text(
        "return {kind='profile',schema=1,profile_id='starter_check',character='Testchar',server=28,"
        f"created_by='nexus',framework_version='1.0.10',jobs={{{jobs}}}}}", encoding='utf-8')
    response = framework_read.run({'profile_dir': str(tmp_path / 'p')})['response']
    assert response['ok'], response['diagnostics']
    for job in mapping:
        read = response['jobs'][job]
        defined = {tuple(d['path']) for d in read['definitions'].values()}
        declared = {tuple(d['path']) for d in read['destinations']}
        assert {('idle',), ('engaged',)} <= defined, job
        assert defined <= declared, (job, defined - declared)
    wave_one_two = {'BLM', 'BLU', 'BRD', 'COR', 'GEO', 'RDM', 'RUN', 'SCH', 'SMN', 'WHM'}   # hand-picked starters
    for job, routes in gd.load_routes().items():
        if job in wave_one_two:
            continue
        defined = {tuple(d['path']) for d in response['jobs'][job]['definitions'].values()}
        for route in routes.values():
            if route.auto_build and route.slots is None:
                assert tuple(route.path) in defined, (job, route.path)


def _slot(name, item_id, label):
    return {'slot': name, 'state': 'selected', 'item_id': item_id, 'name': label, 'requirements': {}}


CATALOG = {
    'sets': [{'id': 'g:cure', 'jobs': ['RDM'], 'purpose': 'Midcast', 'target': 'Cure', 'default_revision_id': 'r2'},
             {'id': 'g:fc', 'jobs': ['RDM'], 'purpose': 'Precast', 'target': 'Fast Cast'},
             {'id': 'g:doom', 'jobs': ['RDM'], 'purpose': 'Utility', 'target': 'Doom'},
             {'id': 'g:unmapped', 'jobs': ['RDM'], 'purpose': 'Idle', 'target': 'Nowhere'}],
    'revisions': [
        {'id': 'r1', 'set_id': 'g:cure', 'label': 'Cure v1', 'version_order': 1,
         'slots': [_slot('ring1', 2, 'Quietglass Ring')]},
        {'id': 'r2', 'set_id': 'g:cure', 'label': 'Cure v2', 'version_order': 2,
         'slots': [_slot('body', 5, 'Plainweave Coat'), _slot('ring1', 6, 'Menderglass Ring')]},
        {'id': 'r3', 'set_id': 'g:fc', 'label': 'FC', 'version_order': 1, 'slots': [_slot('head', 3, 'Swiftspell Hood')]},
        {'id': 'r4', 'set_id': 'g:doom', 'label': 'Doom', 'version_order': 1, 'slots': [_slot('neck', 9, 'Nobody Torque')]},
        {'id': 'r5', 'set_id': 'g:unmapped', 'label': 'x', 'version_order': 1, 'slots': [_slot('head', 3, 'Swiftspell Hood')]},
    ]}
MAPPING = {'RDM': {'g:cure': ('midcast', 'Cure'), 'g:fc': ('precast', 'FC'), 'g:doom': ('utility', 'Doom'),
                   'g:gone': ('idle',)}}
INFO = SimpleNamespace(destinations=[
    {'path': ['midcast', 'Cure'], 'family': 'action', 'definition_id': 'cure', 'canonical_path': ['midcast', 'Cure']},
    {'path': ['precast', 'FC'], 'family': 'action'},
    {'path': ['utility', 'Doom'], 'family': 'utility'},
    {'path': ['idle'], 'family': 'status'}])


def inv(item_id, name):
    return {'item_id': item_id, 'name': name, 'bag': 'Wardrobe', 'bag_id': 8, 'augments': '', 'count': 1}


def test_only_mapped_declared_destinations_are_offered():
    rows = gd.mapped_destinations('RDM', INFO, CATALOG, MAPPING)
    assert [(r.guide_id, r.label, r.occupied) for r in rows] == [
        ('g:cure', 'sets.midcast.Cure', True), ('g:fc', 'sets.precast.FC', False), ('g:doom', 'sets.utility.Doom', False)]
    assert rows[0].guide_title == 'Midcast: Cure'


def test_auto_build_ticks_free_destinations_with_owned_pieces_and_uses_fallbacks():
    coat, quiet, hood = inv(5, 'Plainweave Coat'), inv(2, 'Quietglass Ring'), inv(3, 'Swiftspell Hood')
    rows = gd.auto_build('RDM', INFO, CATALOG, [coat, quiet, hood], 'Testchar', bags=BAGS, mapping=MAPPING)
    cure, fc, doom = rows
    assert (cure.ticked, cure.note) == (False, 'Has a set · tick to replace it')
    assert cure.revision['label'] == 'Cure v2' and cure.fallbacks == ['Cure v1']
    ring1 = next(p for p in cure.proposals if p.slot == 'ring1')
    assert ring1.status == 'fallback' and ring1.choice == gs.FALLBACK and ring1.row is quiet
    assert fc.ticked and fc.owned_count == 1
    assert (doom.ticked, doom.note) == (False, 'None owned yet')
    # Free destination: nothing to keep, so every non-written slot is "leave unset".
    assert all(p.choice in (gs.WRITE, gs.UNSET) for p in fc.proposals)
    fills = gd.fills(rows)
    assert [(f.path, f.picks, f.keep, f.replace) for f in fills] == [(('precast', 'FC'), [('head', hood)], (), False)]
    cure.ticked = True
    fills = gd.fills(rows)
    replace = fills[0]
    assert replace.path == ('midcast', 'Cure') and replace.replace
    assert sorted(replace.picks, key=lambda p: p[0]) == [('body', coat), ('ring1', quiet)]
    assert 'head' in replace.keep and 'body' not in replace.keep     # slots the guide leaves out keep their value


def test_map_rows_accept_a_path_or_an_options_object():
    assert gd.route(['idle']) == gd.Route(('idle',))
    r = gd.route({'path': ['midcast', 'Cure'], 'slots': ['hands'], 'auto_build': False, 'note': 'why'})
    assert (r.path, r.slots, r.auto_build, r.note) == (('midcast', 'Cure'), ('hands',), False, 'why')
    with pytest.raises(ValueError):
        gd.route({'path': ['idle'], 'slots': ['glove']})


def test_sparse_route_seeds_only_its_slots_and_an_excluded_route_starts_unticked():
    coat, ring, hood = inv(5, 'Plainweave Coat'), inv(6, 'Menderglass Ring'), inv(3, 'Swiftspell Hood')
    mapping = {'RDM': {'g:cure': ('midcast', 'Cure'),
                       'g:fc': {'path': ['precast', 'FC'], 'auto_build': False, 'note': 'Overlaps burst'}}}
    info = SimpleNamespace(destinations=[{'path': ['midcast', 'Cure'], 'family': 'action'},
                                         {'path': ['precast', 'FC'], 'family': 'action'}])
    rows = gd.auto_build('RDM', info, CATALOG, [coat, ring, hood], 'Testchar', bags=BAGS, mapping=mapping)
    assert [(r.ticked, r.note) for r in rows] == [(True, ''), (False, 'Overlaps burst')]
    assert rows[1].owned_count == 1
    mapping['RDM']['g:cure'] = {'path': ['midcast', 'Cure'], 'slots': ['ring1'], 'note': 'ring only'}
    cure = gd.auto_build('RDM', info, CATALOG, [coat, ring, hood], 'Testchar', bags=BAGS, mapping=mapping)[0]
    assert cure.destination.slots == ('ring1',) and cure.destination.note == 'ring only'
    body = next(p for p in cure.proposals if p.slot == 'body')
    assert body.status == 'not_in_guide' and body.choice == gs.UNSET
    assert [(f.path, f.picks) for f in gd.fills([cure])] == [(('midcast', 'Cure'), [('ring1', ring)])]


WEAPON_CATALOG = {
    'sets': [{'id': 'g:ws', 'jobs': ['RNG'], 'purpose': 'Weapon Skill', 'target': 'Trueshot'},
             {'id': 'g:idle', 'jobs': ['RNG'], 'purpose': 'Idle', 'target': 'Refresh'}],
    'revisions': [
        {'id': 'w1', 'set_id': 'g:ws', 'label': 'WS', 'version_order': 1,
         'slots': [_slot('main', 11, 'Oakbranch Dagger'), _slot('sub', 12, 'Pinewood Buckler'),
                   _slot('range', 13, 'Elmstring Bow'), _slot('ammo', 14, 'Reed Arrow'), _slot('head', 15, 'Fern Cap')]},
        {'id': 'w2', 'set_id': 'g:idle', 'label': 'Idle', 'version_order': 1,
         'slots': [_slot('main', 11, 'Oakbranch Dagger'), _slot('ammo', 16, 'Mossy Tathlum')]},
    ]}
WEAPON_INFO = SimpleNamespace(destinations=[{'path': ['precast', 'WS'], 'family': 'action'},
                                            {'path': ['idle'], 'family': 'status', 'definition_id': 'idle'}])
WEAPON_INV = [inv(11, 'Oakbranch Dagger'), inv(12, 'Pinewood Buckler'), inv(13, 'Elmstring Bow'),
              inv(14, 'Reed Arrow'), inv(15, 'Fern Cap'), inv(16, 'Mossy Tathlum')]


def _weapon_rows(ws_row):
    mapping = {'RNG': {'g:ws': ws_row, 'g:idle': ('idle',)}}
    return gd.auto_build('RNG', WEAPON_INFO, WEAPON_CATALOG, WEAPON_INV, 'Testchar', bags=BAGS, mapping=mapping)


def test_weapon_skill_sets_never_take_weapons_or_a_ranged_weapons_ammo_but_other_sets_do():
    # the owner, 2026-12-06: sets take the guide's owned weapons; Weapon Lock stops them changing weapons. A swap right
    # before a weapon skill wipes TP, so WS (and JA) sets still hold their weapon slots.
    ws, idle = _weapon_rows(('precast', 'WS'))
    status = {p.slot: p.status for p in ws.proposals}
    assert [s for s in ('main', 'sub', 'range', 'ammo') if status[s] == gs.WEAPON_KEPT] == ['main', 'sub', 'range', 'ammo']
    assert [slot for slot, _row in gd.fills([ws])[0].picks] == ['head']
    assert ws.owned_count == 1
    # Idle takes the owned guide weapon. No ranged weapon in the guide: its ammo is armor-like and is written.
    idle.ticked = True
    fill = gd.fills([idle])[0]
    assert [slot for slot, _row in fill.picks] == ['main', 'ammo']
    assert gd.mid_fight_action(('precast', 'JA', 'Provoke')) and not gd.mid_fight_action(('midcast', 'Cure'))


def test_a_named_exception_may_write_its_weapon_slot():
    ws, _idle = _weapon_rows({'path': ['precast', 'WS'], 'weapon_slots': ['range'], 'note': 'needs the bow'})
    assert ws.destination.weapon_slots == ('range',)
    assert sorted(slot for slot, _row in gd.fills([ws])[0].picks) == ['ammo', 'head', 'range']
    with pytest.raises(ValueError):
        gd.route({'path': ['idle'], 'weapon_slots': ['head']})


def test_every_weapon_exception_in_the_map_says_why():
    for job, rows in gd.load_routes().items():
        for gid, r in rows.items():
            assert not r.weapon_slots or r.note, (job, gid)

def test_unmapped_destinations_are_opt_in_and_never_replace_existing_sets():
    info = SimpleNamespace(destinations=[
        *INFO.destinations,
        {'path': ['idle', 'Town'], 'family': 'status'},
        {'path': ['utility', 'Kiting'], 'family': 'utility', 'definition_id': 'kite'},
        {'path': ['utility', 'RefreshReceived'], 'family': 'utility'},
    ])
    mapping = {
        'RDM': {**MAPPING['RDM'], 'g:fc': ('utility', 'RefreshReceived')},
        'empty_when_unmapped': [['idle', 'Town'], ['utility', 'Kiting'], ['utility', 'RefreshReceived']],
    }
    rows = gd.auto_build('RDM', info, CATALOG, [], 'Testchar', mapping=mapping)
    empty, = [row for row in rows if row.empty]
    assert empty.destination.path == ('idle', 'Town')
    assert empty.can_apply and not empty.ticked
    assert gd.fills(rows) == []
    empty.ticked = True
    fill, = gd.fills(rows)
    assert fill.path == ('idle', 'Town') and fill.empty and not fill.replace and not fill.picks


@pytest.mark.parametrize('job, suffix, weapon', [('SAM', 'doji', 'Dojikiri'), ('DRK', 'greatsword', 'Greatsword')])
def test_new_weapon_mode_guides_are_opt_in_armor_overlays(job, suffix, weapon):
    mapping = gd.load_routes()[job]
    for mode, path_suffix in [('balanced', ()), ('dt', ('Defensive',)), ('accuracy', ('Accuracy',))]:
        route = mapping[f'nexus:{job.lower()}:engaged-{mode}-{suffix}']
        assert route.path == ('engaged', 'Weapon', weapon, *path_suffix)
        assert not route.auto_build and route.slots and not route.weapon_slots
        assert not set(route.slots) & set(gd.WEAPON_SLOTS)

def test_auto_build_uses_empty_paths_from_the_supplied_mapping(monkeypatch, tmp_path):
    monkeypatch.setattr(gd, 'MAP_FILE', str(tmp_path / 'missing.json'))
    info = SimpleNamespace(destinations=[
        *INFO.destinations,
        {'path': ['idle', 'Town'], 'family': 'status'},
        {'path': ['utility', 'Learning'], 'family': 'utility'},
    ])
    mapping = {
        'RDM': {'g:cure': ['midcast', 'Cure']},
        'empty_when_unmapped': [['midcast', 'Cure'], ['utility', 'Learning']],
    }
    rows = gd.auto_build('RDM', info, CATALOG, [], 'Testchar', mapping=mapping)
    assert [(row.destination.path, row.empty) for row in rows] == [
        (('midcast', 'Cure'), False),
        (('utility', 'Learning'), True),
    ]

    rows = gd.auto_build('RDM', info, CATALOG, [], 'Testchar', mapping={})
    assert rows == []


def test_auto_build_keeps_the_shipped_empty_paths_by_default():
    info = SimpleNamespace(destinations=[{'path': ['idle', 'Town'], 'family': 'status'}])
    row, = gd.auto_build('RDM', info, CATALOG, [], 'Testchar')
    assert row.destination.path == ('idle', 'Town') and row.empty
