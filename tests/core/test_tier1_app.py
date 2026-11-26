"""Contract v1.3 app side: sparse fills (overlay/Received/TH), single-item overlays, G13 Tier 1 actions, Sets groups."""
import base64
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from vanadiel_nexus.core import framework_edit as fe, g13_actions, overlay_items, set_manager
from vanadiel_nexus.core.item_res import SLOT_BITS, Item

ROOT = Path(__file__).resolve().parents[2]
V2 = ROOT / 'gearswap' / 'tests' / 'fixtures' / 'reader_v2.json'
RDM = 5
NAMES = {1: ('Duskweave Hood', 'head'), 2: ('Duskweave Coat', 'body'), 3: ('Hachirin-no-Obi', 'waist'),
         4: ('Plain Rope', 'waist'), 5: ('Stillwind Hood', 'head')}


@pytest.fixture
def game():
    items = {i: Item(i, name, slots=1 << SLOT_BITS[slot], jobs=1 << RDM, level=1) for i, (name, slot) in NAMES.items()}
    by_name = {name.casefold(): [i] for i, (name, _slot) in NAMES.items()}
    return set_manager.GameData(items, by_name, {'RDM': RDM},
                                {'inventory': 'Inventory', 'wardrobe': 'Wardrobe', 'wardrobe2': 'Wardrobe 2'})


def row(item_id):
    return {'item_id': item_id, 'name': NAMES[item_id][0], 'bag': 'Wardrobe', 'bag_id': 8, 'augments': '', 'count': 1}


def test_sparse_destinations_are_overlays_received_sets_and_th():
    assert fe.sparse_destination(('overlay', 'Lugra'))
    assert fe.sparse_destination(('utility', 'PhalanxReceived')) and fe.sparse_destination(('utility', 'TH'))
    assert fe.sparse_destination(('anything',), 'overlay')
    assert not fe.sparse_destination(('utility', 'Kiting')) and not fe.sparse_destination(('idle', 'Town'))


def test_overlay_destinations_follow_the_installed_manifest_and_rank_known_pieces(game):
    info = SimpleNamespace(destinations=[
        {'path': ['overlay', 'Hachirin'], 'family': 'overlay'},
        {'path': ['overlay', 'MaxTP'], 'family': 'overlay', 'definition_id': 'overlayMaxTP'},
        {'path': ['overlay', 'Lugra'], 'family': 'overlay'}])
    assert overlay_items.destinations(info, set()) == []
    found = overlay_items.destinations(info, {'elemental_belt', 'moonshade'})
    assert [(d.set_path, d.occupied) for d in found] == [('sets.overlay.Hachirin', False),
                                                         ('sets.overlay.MaxTP', True)]
    owned = [row(4), row(3), row(1)]
    picks = overlay_items.candidates(found[0], 'waist', owned, game, 'RDM')
    assert [r['name'] for r in picks] == ['Hachirin-no-Obi', 'Plain Rope']     # known first, head piece left out
    fill = overlay_items.fill(found[1], 'ear2', {'name': 'x'})
    assert fill.slots == ('ear1', 'ear2') and fill.replace     # a replace drops the other ear's old piece


def test_every_sparse_guide_route_names_its_slots():
    from vanadiel_nexus.core import guide_destinations as gd
    for job, routes in gd.load_routes().items():
        for key, route in routes.items():
            if fe.sparse_destination(route.path):
                assert route.slots is not None and not route.auto_build, (job, key, route.path)


def test_apply_now_request_numbers_only_go_up():
    from vanadiel_nexus.core import controls_edit
    first, second = controls_edit.next_request_no(), controls_edit.next_request_no()
    assert second > first > 1_000_000_000


def test_g13_offers_kiting_and_th_only_when_the_manifest_declares_them():
    def commands(features):
        category = g13_actions._build_gearswap_controls([], frozenset(features))
        return {(s.command, s.args) for group in category.subgroups for s in group.items}
    assert ('ps.toggle', ('kiting',)) not in commands(()) and ('ps.mode', ('TH',)) not in commands(())
    both = commands({'kiting', 'th'})
    assert ('ps.toggle', ('kiting',)) in both and ('ps.mode', ('TH',)) in both


def test_utility_and_overlay_sets_get_their_own_sets_page_groups():
    assert set_manager.framework_group(['utility', 'TH']) == set_manager.UTILITY
    assert set_manager.framework_group(['overlay', 'Orpheus']) == set_manager.OVERLAYS
    assert set_manager.framework_group(['idle', 'Town']) is None
    assert set_manager.PURPOSE_ORDER[-3:] == [set_manager.UTILITY, set_manager.OVERLAYS, set_manager.OTHER]
    assert 'Moonshade' in set_manager.applies_when(['overlay', 'MaxTP'])
    assert set_manager.applies_when(['midcast', 'Cure']) == ''


# ---- sparse fills through the real planner and writer -----------------------------------------------------------

lupa = pytest.importorskip('lupa')
from vanadiel_nexus.core import framework_adapter, framework_install, framework_read  # noqa: E402


def reader(profile_dir, expected):
    return framework_read.run({'profile_dir': profile_dir, 'expected': expected})


@pytest.fixture
def setup(tmp_path):
    vector = json.loads(V2.read_text(encoding='utf-8'))
    source = tmp_path / 'source'
    for name in ('Equipment.lua', 'Settings.lua', 'Hotkeys.lua', 'Sets/RDM.lua'):
        (source / name).parent.mkdir(parents=True, exist_ok=True)
        (source / name).write_bytes(base64.b64decode(vector['files_base64'][name]))
    windower = tmp_path / 'Windower4'
    (windower / 'addons' / 'GearSwap' / 'data').mkdir(parents=True)
    (tmp_path / 'roaming').mkdir()
    framework_install.install(str(windower), str(tmp_path / 'app'), profile_id='tier1_fill', character='Testchar',
                              server=28, source_dir=str(source), appdata=str(tmp_path / 'roaming'),
                              read_profile=reader)
    return windower, tmp_path / 'app', windower / 'addons' / 'GearSwap' / 'data' / 'PlayerProfiles' / 'tier1_fill'


def job_read(profile):
    result = reader(str(profile), None)
    return framework_adapter.to_job_read(result['response'], 'Testchar', 'RDM', 'WHM', str(profile), '',
                                         result['files'])


def plan(setup, game, fills, owned):
    windower, app, profile = setup
    return fe.plan_destination_fills(job_read(profile), fills, owned=owned, game=game, install_dir=str(app),
                                     windower_dir=str(windower), server=28, reader=reader)


def set_at(profile, path):
    return next(s for s in job_read(profile).sets if s.path == path)


def test_bundled_framework_declares_every_tier1_destination(setup):
    declared = {tuple(d['path']): d['family'] for d in job_read(setup[2]).framework.destinations}
    for path in overlay_items.OVERLAYS:
        if path[0] == 'overlay':          # this THF/RDM profile; every job's single-item routes are checked in
            assert declared.get(path) == 'overlay', path   # test_guide_destinations_staged.py (framework 1.2.0)
    assert declared[('utility', 'PhalanxReceived')] == 'utility' and declared[('idle', 'Town')] == 'status'


def test_a_sparse_fill_without_a_slot_list_is_refused(setup, game):
    obi = row(3)
    refused = plan(setup, game, [fe.DestinationFill(('overlay', 'Hachirin'), [('waist', obi)])], [obi])
    assert isinstance(refused, fe.Refusal) and 'names none' in refused.reason
    hood = row(1)
    outside = plan(setup, game, [fe.DestinationFill(('utility', 'PhalanxReceived'), [('head', hood)],
                                                    slots=('body',))], [hood])
    assert isinstance(outside, fe.Refusal) and 'not one of the slots' in outside.reason


def test_use_owned_item_writes_one_slot_and_a_sparse_replace_keeps_the_rest(setup, game, tmp_path):
    _, _, profile = setup
    obi = row(3)
    made = plan(setup, game, [fe.DestinationFill(('overlay', 'Hachirin'), [('waist', obi)], slots=('waist',))],
                [obi])
    assert isinstance(made, fe.EditPlan), made
    fe.commit(made, str(tmp_path / 'journal'), reader=reader)
    assert set(set_at(profile, 'sets.overlay.Hachirin').pieces) == {'waist'}

    hood, coat, other_hood = row(1), row(2), row(5)
    first = plan(setup, game, [fe.DestinationFill(('utility', 'PhalanxReceived'), [('head', hood), ('body', coat)],
                                                  slots=('head', 'body'))], [hood, coat])
    assert isinstance(first, fe.EditPlan), first
    fe.commit(first, str(tmp_path / 'journal'), reader=reader)
    second = plan(setup, game, [fe.DestinationFill(('utility', 'PhalanxReceived'), [('head', other_hood)],
                                                   replace=True, slots=('head',))], [other_hood, coat])
    assert isinstance(second, fe.EditPlan), second
    fe.commit(second, str(tmp_path / 'journal'), reader=reader)
    pieces = set_at(profile, 'sets.utility.PhalanxReceived').pieces
    assert pieces['head'].name == 'Stillwind Hood' and pieces['body'].name == 'Duskweave Coat'
