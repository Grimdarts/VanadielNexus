"""Contract v1.2 §5: fill declared destinations (free → new definition, occupied → D10 replace) in one plan."""
import base64
import json
from pathlib import Path

import pytest

pytest.importorskip('lupa')

from vanadiel_nexus.core import framework_adapter, framework_edit as fe, framework_install, framework_read  # noqa: E402
from vanadiel_nexus.core import set_manager  # noqa: E402
from vanadiel_nexus.core.item_res import SLOT_BITS, Item  # noqa: E402

V2 = Path(__file__).resolve().parents[2] / 'gearswap' / 'tests' / 'fixtures' / 'reader_v2.json'
RDM = 5
NAMES = {1: ('Duskweave Hood', 'head'), 2: ('Duskweave Coat', 'body'), 3: ('Emberglass Ring', 'ring1'),
         4: ('Duskweave Boots', 'feet')}


def reader(profile_dir, expected):
    return framework_read.run({'profile_dir': profile_dir, 'expected': expected})


@pytest.fixture
def game():
    items = {i: Item(i, name, slots=1 << SLOT_BITS[slot], jobs=1 << RDM, level=1) for i, (name, slot) in NAMES.items()}
    by_name = {name.casefold(): [i] for i, (name, _slot) in NAMES.items()}
    return set_manager.GameData(items, by_name, {'RDM': RDM},
                                {'inventory': 'Inventory', 'wardrobe': 'Wardrobe', 'wardrobe2': 'Wardrobe 2'})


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
    framework_install.install(str(windower), str(app), profile_id='fill_test', character='Testchar', server=28,
                              source_dir=str(source), appdata=str(roaming), read_profile=reader)
    profile = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerProfiles' / 'fill_test'
    return windower, app, profile


def job_read(profile):
    result = reader(str(profile), None)
    return framework_adapter.to_job_read(result['response'], 'Testchar', 'RDM', 'WHM', str(profile), '',
                                         result['files'])


def row(item_id, augments='', bag='Wardrobe', bag_id=8):
    return {'item_id': item_id, 'name': NAMES[item_id][0], 'bag': bag, 'bag_id': bag_id, 'augments': augments,
            'count': 1}


def fill(setup, game, fills, owned):
    windower, app, profile = setup
    return fe.plan_destination_fills(job_read(profile), fills, owned=owned, game=game, install_dir=str(app),
                                     windower_dir=str(windower), server=28, reader=reader)


def set_at(profile, path):
    return next(s for s in job_read(profile).sets if s.path == path)


def test_free_destination_gets_a_new_flat_definition_and_commits(setup, game, tmp_path):
    _, _, profile = setup
    hood, boots = row(1), row(4)
    plan = fill(setup, game, [fe.DestinationFill(('midcast', 'Aquaveil'), [('head', hood), ('feet', boots)])],
                [hood, boots])
    assert isinstance(plan, fe.EditPlan), plan
    assert not plan.two_file
    [result] = plan.fills
    assert (result.kind, result.definition_id, result.path) == ('new', 'midcastAquaveil', 'sets.midcast.Aquaveil')
    assert result.slots == [('head', "'Duskweave Hood'"), ('feet', "'Duskweave Boots'")]
    assert ("midcastAquaveil = { path = {'midcast', 'Aquaveil'}, slots = {head = 'Duskweave Hood', feet = "
            "'Duskweave Boots'} },").encode() in plan.candidate
    assert plan.candidate.startswith(plan.preimage[:200])   # the comment header and BOM/CRLF stay
    fe.commit(plan, str(tmp_path / 'journal'), reader=reader)
    aquaveil = set_at(profile, 'sets.midcast.Aquaveil')
    assert aquaveil.pieces['head'].name == 'Duskweave Hood' and aquaveil.pieces['feet'].name == 'Duskweave Boots'


def test_an_occupied_destination_needs_an_explicit_replace(setup, game):
    hood = row(1)
    result = fill(setup, game, [fe.DestinationFill(('idle', 'Defensive'), [('head', hood)])], [hood])
    assert isinstance(result, fe.Refusal) and 'already has a set' in result.reason


def test_undeclared_paths_and_empty_fills_are_refused(setup, game):
    hood = row(1)
    result = fill(setup, game, [fe.DestinationFill(('made', 'Up'), [('head', hood)])], [hood])
    assert isinstance(result, fe.Refusal) and 'not a destination' in result.reason
    result = fill(setup, game, [fe.DestinationFill(('midcast', 'Aquaveil'), [])], [hood])
    assert isinstance(result, fe.Refusal) and 'nothing to write' in result.reason


def test_replacing_a_bases_only_set_stops_inheriting(setup, game, tmp_path):
    _, _, profile = setup
    assert set_at(profile, 'sets.engaged.Defensive').pieces['head'].name == 'Mendercloth Hood'   # inherited
    hood = row(1)
    plan = fill(setup, game, [fe.DestinationFill(('engaged', 'Defensive'), [('head', hood)], replace=True)], [hood])
    assert isinstance(plan, fe.EditPlan), plan
    [result] = plan.fills
    assert result.kind == 'replace' and result.stops_inheriting == ['sets.midcast.HealingMagic']
    assert b"baseOnly = { path = {'engaged', 'Defensive'}, slots = {head = 'Duskweave Hood'} }," in plan.candidate
    fe.commit(plan, str(tmp_path / 'journal'), reader=reader)
    after = set_at(profile, 'sets.engaged.Defensive')
    assert after.pieces['head'].name == 'Duskweave Hood'
    assert set(after.pieces) == {'head'}          # nothing inherited underneath any more


def test_replace_keeps_chosen_slots_flattened_and_removes_bases(setup, game, tmp_path):
    _, _, profile = setup
    before = set_at(profile, 'sets.midcast.Cure')
    hood = row(1)
    plan = fill(setup, game, [fe.DestinationFill(('midcast', 'Cure'), [('head', hood)], keep=('body', 'sub', 'waist'),
                                                 replace=True)], [hood])
    assert isinstance(plan, fe.EditPlan), plan
    [result] = plan.fills
    assert result.stops_inheriting == ['sets.midcast.HealingMagic'] and result.shared_records == ['cureCoat']
    assert dict(result.slots)['body'] == "{ref = 'cureCoat'}"
    assert b"bases = {'healingBase'}" not in plan.candidate.split(b'cure = {')[1].split(b'slots = {')[0]
    fe.commit(plan, str(tmp_path / 'journal'), reader=reader)
    after = set_at(profile, 'sets.midcast.Cure')
    assert after.pieces['head'].name == 'Duskweave Hood'
    assert after.pieces['body'].name == before.pieces['body'].name
    assert after.pieces['waist'].name == before.pieces['waist'].name == 'Stillwind Sash'   # was inherited
    assert 'sub' in after.pieces                                                          # kept unequip
    assert 'ring1' not in after.pieces and 'neck' not in after.omitted                     # left unset
    # The set that inherits from Cure (LightDayWeather is separate; aliases keep pointing at the same ID).
    assert any(s.path == 'sets.midcast.Cure' and 'sets.midcast.CureByTier[1]' in s.aliases
               for s in job_read(profile).sets)


def test_one_plan_fills_several_destinations_and_shares_one_new_record(setup, game, tmp_path):
    _, _, profile = setup
    ring = row(3, augments='Fast Cast +2%')
    hood = row(1)
    plan = fill(setup, game, [
        fe.DestinationFill(('midcast', 'Aquaveil'), [('ring1', ring)]),
        fe.DestinationFill(('engaged', 'Defensive'), [('head', hood), ('ring1', ring)], replace=True),
    ], [ring, hood])
    assert isinstance(plan, fe.EditPlan), plan
    assert plan.two_file and [r[0] for r in plan.new_records] == ['emberglassRing']
    assert [f.new_records for f in plan.fills] == [['emberglassRing'], ['emberglassRing']]
    assert plan.candidate.count(b"ring1 = {ref = 'emberglassRing'}") == 2
    committed = fe.commit(plan, str(tmp_path / 'journal'), reader=reader)
    assert len(committed.results) == 2
    assert set_at(profile, 'sets.midcast.Aquaveil').pieces['ring1'].name == 'Emberglass Ring'
    assert set_at(profile, 'sets.engaged.Defensive').pieces['ring1'].name == 'Emberglass Ring'


def test_unusable_pieces_and_duplicate_destinations_are_refused(setup, game):
    hood = row(1)
    result = fill(setup, game, [fe.DestinationFill(('midcast', 'Aquaveil'), [('body', hood)])], [hood])
    assert isinstance(result, fe.Refusal) and 'not usable in body on RDM' in result.reason
    result = fill(setup, game, [fe.DestinationFill(('midcast', 'Aquaveil'), [('head', hood)]),
                                fe.DestinationFill(('midcast', 'Aquaveil'), [('head', hood)])], [hood])
    assert isinstance(result, fe.Refusal) and 'chosen twice' in result.reason



def test_auto_build_skips_an_ambiguous_copy_and_keeps_the_rest(setup, game):
    # LC-37: two identical copies GearSwap can't tell apart refuse one slot, not the whole Auto-Build batch.
    hood_a, hood_b, boots = row(1), row(1), row(4)
    fills = [fe.DestinationFill(('midcast', 'Aquaveil'), [('head', hood_a), ('feet', boots)])]
    refused = fill(setup, game, fills, [hood_a, hood_b, boots])
    assert isinstance(refused, fe.Refusal) and 'Duskweave Hood' in refused.reason
    windower, app, profile = setup
    plan = fe.plan_destination_fills(job_read(profile), fills, owned=[hood_a, hood_b, boots], game=game,
                                     install_dir=str(app), windower_dir=str(windower), server=28, reader=reader,
                                     skip_ambiguous=True)
    assert isinstance(plan, fe.EditPlan), plan
    assert [(label, slot, name) for label, slot, name, _reason in plan.skipped_slots] == [
        ('sets.midcast.Aquaveil', 'head', 'Duskweave Hood')]
    assert plan.fills[0].slots == [('feet', "'Duskweave Boots'")]
    only_hood = [fe.DestinationFill(('midcast', 'Aquaveil'), [('head', hood_a)])]
    nothing = fe.plan_destination_fills(job_read(profile), only_hood, owned=[hood_a, hood_b], game=game,
                                        install_dir=str(app), windower_dir=str(windower), server=28, reader=reader,
                                        skip_ambiguous=True)
    assert isinstance(nothing, fe.Refusal) and 'Duskweave Hood' in nothing.reason

def test_framework_120_marks_utility_doom_sparse_so_a_fill_must_name_its_slots(setup, game):
    hood = row(1)
    refused = fill(setup, game, [fe.DestinationFill(('utility', 'Doom'), [('head', hood)])], [hood])
    assert isinstance(refused, fe.Refusal) and 'names none' in refused.reason
    plan = fill(setup, game, [fe.DestinationFill(('utility', 'Doom'), [('head', hood)], slots=('head',))], [hood])
    assert isinstance(plan, fe.EditPlan), plan
    assert plan.fills[0].path == 'sets.utility.Doom'


def test_stable_ids_are_identifiers_and_never_collide():
    assert fe._definition_id(['midcast', 'Cure', 'LightDayWeather'], []) == 'midcastCureLightDayWeather'
    assert fe._definition_id(['utility', 'Doom'], ['UTILITYDOOM']) == 'utilityDoom2'
    assert fe._definition_id(['1st', 'x'], []) == 'set1stX'


def test_auto_build_can_commit_an_empty_set_and_a_guide_fill_together(setup, game, tmp_path):
    from vanadiel_nexus.core import guide_destinations as gd, guide_seeding as gs

    _, _, profile = setup
    hood = row(1)
    aquaveil = gd.MappedDestination('guide:aqua', 'Aquaveil', ('midcast', 'Aquaveil'), 'sets.midcast.Aquaveil')
    kiting = gd.MappedDestination('', '', ('utility', 'Kiting'), 'sets.utility.Kiting')
    pick = gs.SlotProposal('head', hood['name'], hood['item_id'], 'owned', hood,
                           choice=gs.WRITE, choices=(gs.WRITE, gs.UNSET))
    rows = [gd.AutoBuildRow(aquaveil, {}, [pick], True, owned_count=1),
            gd.AutoBuildRow(kiting, {}, [], True, empty=True)]
    plan = fill(setup, game, gd.fills(rows), [hood])
    assert isinstance(plan, fe.EditPlan), plan
    assert not plan.two_file
    assert [result.path for result in plan.fills] == ['sets.midcast.Aquaveil', 'sets.utility.Kiting']
    fe.commit(plan, str(tmp_path / 'journal'), reader=reader)
    assert set_at(profile, 'sets.midcast.Aquaveil').pieces['head'].name == hood['name']
    assert set_at(profile, 'sets.utility.Kiting').pieces == {}
