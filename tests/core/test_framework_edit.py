"""B8: one slot edit in an installed framework profile: plan at the reader's spans, re-resolve, commit, read back."""
from pathlib import Path

import pytest

pytest.importorskip('lupa')

from vanadiel_nexus.core import framework_adapter, framework_edit as fe, framework_install, framework_read  # noqa: E402
from vanadiel_nexus.core import framework_writer, set_manager  # noqa: E402
from vanadiel_nexus.core.item_res import SLOT_BITS, Item  # noqa: E402

FIXTURE = Path(__file__).resolve().parents[2] / 'gearswap' / 'tests' / 'fixtures' / 'rdm_slice1'
RDM = 5
NAMES = {1: ('Fableweave Coat', 'body'), 2: ('Quietglass Ring', 'ring1'), 3: ('Swiftspell Hood', 'head'),
         4: ('Mendercloth Hood', 'head'), 5: ('Plainweave Coat', 'body'), 6: ('Menderglass Ring', 'ring1')}
COAT_AUGS = 'Cure potency +7%, Healing magic skill +3'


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
    windower = tmp_path / 'Windower4'
    (windower / 'addons' / 'GearSwap' / 'data').mkdir(parents=True)
    roaming = tmp_path / 'roaming'
    roaming.mkdir()
    app = tmp_path / 'app'
    framework_install.install(str(windower), str(app), profile_id='rdm_test', character='Testchar', server=28,
                              source_dir=str(FIXTURE), appdata=str(roaming), read_profile=reader)
    profile = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerProfiles' / 'rdm_test'
    return windower, app, profile


def job_read(profile, entry=''):
    result = reader(str(profile), None)
    return framework_adapter.to_job_read(result['response'], 'Testchar', 'RDM', 'WHM', str(profile), entry,
                                         result['files'])


def row(item_id, bag='Wardrobe', augments='', bag_id=8):
    return {'item_id': item_id, 'name': NAMES[item_id][0], 'bag': bag, 'bag_id': bag_id, 'augments': augments,
            'count': 1}


def plan(setup, game, set_path, slot, new_row, owned, **kwargs):
    windower, app, profile = setup
    args = dict(owned=owned, game=game, install_dir=str(app), windower_dir=str(windower), server=28, reader=reader)
    args.update(kwargs)
    return fe.plan_slot_edit(job_read(profile), set_path, slot, new_row, **args)


def test_replace_local_ring_keeps_its_spelling_and_commits(setup, game, tmp_path):
    _, _, profile = setup
    ring = row(2)
    result = plan(setup, game, 'sets.midcast.Cure', 'ring1', ring, [ring])
    assert isinstance(result, fe.EditPlan), result
    assert result.mode == 'replace' and result.old_text == "'Menderglass Ring'" and result.new_text == "'Quietglass Ring'"
    assert b"left_ring = 'Quietglass Ring'," in result.candidate
    assert result.candidate.replace(b'Quietglass', b'Menderglass') == result.preimage   # nothing else moved
    assert [(c.path, c.slot, c.before, c.after) for c in result.changes] == [
        ('sets.midcast.Cure', 'ring1', 'Menderglass Ring', 'Quietglass Ring')]
    assert result.changes[0].aliases == ['sets.midcast.CureByTier[1]']
    commit = fe.commit(result, str(tmp_path / 'journal'), reader=reader)
    sets = profile / 'Sets' / 'RDM.lua'
    assert sets.read_bytes() == result.candidate
    assert Path(commit.backup).read_bytes() == result.preimage and Path(commit.backup).parent == profile / '.backups'
    cure = job_read(profile).sets
    assert next(s for s in cure if s.path == 'sets.midcast.Cure').pieces['ring1'].name == 'Quietglass Ring'
    assert list((tmp_path / 'journal').glob('*.json')) == []


def test_override_inherited_slot_adds_a_line_in_the_files_layout(setup, game):
    hood = row(3)
    result = plan(setup, game, 'sets.midcast.Cure', 'head', hood, [hood])
    assert isinstance(result, fe.EditPlan), result
    assert result.mode == 'add'
    assert b"                ring2 = 'Stillwind Ring',\r\n                head = 'Swiftspell Hood',\r\n            }," \
        in result.candidate
    assert [(c.path, c.slot) for c in result.changes] == [('sets.midcast.Cure', 'head')]
    assert result.target_path == 'sets.midcast.Cure'


def test_base_target_changes_the_base_and_lists_heirs(setup, game):
    hood = row(3)
    result = plan(setup, game, 'sets.midcast.Cure', 'head', hood, [hood], target='base')
    assert isinstance(result, fe.EditPlan), result
    assert result.mode == 'replace' and result.target_path == 'sets.midcast.HealingMagic'
    assert {(c.path, c.slot) for c in result.changes} == {('sets.midcast.HealingMagic', 'head'),
                                                         ('sets.midcast.Cure', 'head')}


def test_augmented_copy_uses_its_record_and_inserts_into_a_one_line_table(setup, game):
    coat = row(1, augments=COAT_AUGS)
    result = plan(setup, game, 'sets.engaged', 'body', coat, [coat])
    assert isinstance(result, fe.EditPlan), result
    assert b"slots = {main = 'Fableblade', body = {ref = 'cureCoat'}} }" in result.candidate
    assert not result.names_bag


def test_record_gets_a_per_use_bag_only_when_that_singles_out_the_copy(setup, game):
    coat = row(1, bag='Wardrobe 2', augments=COAT_AUGS, bag_id=10)
    other = row(1, bag='Wardrobe', augments=COAT_AUGS)
    result = plan(setup, game, 'sets.engaged', 'body', coat, [coat, other])
    assert isinstance(result, fe.EditPlan), result
    assert b"body = {ref = 'cureCoat', bag = 'Wardrobe 2'}" in result.candidate and result.names_bag


REASONS = {'augments_without_record': 'no record in Equipment.lua', 'two_plain_copies': 'more than one copy',
           'server_unknown': 'Server unknown', 'not_owned': 'not an owned copy', 'wrong_slot': "can't be worn",
           'stored': "can't equip from"}


@pytest.mark.parametrize('case', ['augments_without_record', 'two_plain_copies', 'server_unknown', 'not_owned',
                                  'wrong_slot', 'stored'])
def test_refusals(setup, game, case):
    windower, app, profile = setup
    owned = None
    if case == 'augments_without_record':
        new = row(5, augments='Enmity-5')
    elif case == 'two_plain_copies':
        new = row(4)
        owned = [new, row(4, bag='Wardrobe 2', bag_id=10)]
    elif case == 'not_owned':
        new, owned = row(2), [row(6)]
    elif case == 'wrong_slot':
        new = row(1, augments=COAT_AUGS)
    elif case == 'stored':
        new = row(2, bag='Storage')
    else:
        new = row(2)
    owned = owned if owned is not None else [new]
    kwargs = {'server': None} if case == 'server_unknown' else {}
    slot = 'head' if case in ('two_plain_copies', 'wrong_slot') else 'body' if case == 'augments_without_record' \
        else 'ring1'
    result = plan(setup, game, 'sets.midcast.Cure', slot, new, owned, **kwargs)
    assert isinstance(result, fe.Refusal)
    assert REASONS[case] in result.reason, result.reason
    assert (profile / 'Sets' / 'RDM.lua').read_bytes() == (FIXTURE / 'Sets' / 'RDM.lua').read_bytes()


def test_a_profile_nexus_did_not_create_is_refused(setup, game, tmp_path):
    windower, _, _ = setup
    ring = row(2)
    result = plan(setup, game, 'sets.midcast.Cure', 'ring1', ring, [ring], install_dir=str(tmp_path / 'no-record'))
    assert isinstance(result, fe.Refusal) and 'did not create' in result.reason


def test_file_changed_after_the_preview_is_not_written(setup, game, tmp_path):
    _, _, profile = setup
    ring = row(2)
    result = plan(setup, game, 'sets.midcast.Cure', 'ring1', ring, [ring])
    sets = profile / 'Sets' / 'RDM.lua'
    edited = sets.read_bytes() + b'-- edited by hand\r\n'
    sets.write_bytes(edited)
    with pytest.raises(framework_writer.WriterRefused, match='changed since the preview'):
        fe.commit(result, str(tmp_path / 'journal'), reader=reader)
    assert sets.read_bytes() == edited


def test_insertion_layouts():
    multi = b"x = {\n    a = 1, -- note\n}\n"
    start = multi.index(b'{') + 1
    target = {'table_span': {'start': start, 'finish': multi.index(b'}') + 2}, 'after': multi.index(b',') + 2,
              'empty': False, 'trailing_separator': True, 'separator': ','}
    edits = fe._insertion(multi, target, 'head', "'H'")
    assert fe._apply_edits(multi, edits) == b"x = {\n    a = 1, -- note\n    head = 'H',\n}\n"
    no_sep = b"x = {\n    a = 1\n}\n"
    target = {'table_span': {'start': 5, 'finish': no_sep.index(b'}') + 2}, 'after': no_sep.index(b'1') + 2,
              'empty': False, 'trailing_separator': False}
    assert fe._apply_edits(no_sep, fe._insertion(no_sep, target, 'head', "'H'")) == \
        b"x = {\n    a = 1,\n    head = 'H',\n}\n"
    empty = b"x = {}"
    target = {'table_span': {'start': 5, 'finish': 7}, 'after': 6, 'empty': True, 'trailing_separator': False}
    assert fe._apply_edits(empty, fe._insertion(empty, target, 'head', "'H'")) == b"x = { head = 'H' }"
    odd = b"x = {\n    a = 1, --[[ long\n]]\n}\n"
    target = {'table_span': {'start': 5, 'finish': odd.index(b'}', odd.index(b']]') + 2) + 2},
              'after': odd.index(b',') + 2, 'empty': False, 'trailing_separator': True}
    assert isinstance(fe._insertion(odd, target, 'head', "'H'"), fe.Refusal)


def test_apply_into_the_starter_profiles_empty_cure_set(tmp_path, game):
    """The live check's path: starter files (empty sets, a commented example line) + one owned piece added."""
    windower = tmp_path / 'Windower4'
    (windower / 'addons' / 'GearSwap' / 'data').mkdir(parents=True)
    roaming = tmp_path / 'roaming'
    roaming.mkdir()
    app = tmp_path / 'app'
    framework_install.install(str(windower), str(app), profile_id='rdm_live', character='Testchar', server=28,
                              appdata=str(roaming), read_profile=reader)
    profile = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerProfiles' / 'rdm_live'
    hood = row(3)
    for set_path, expect in (('sets.midcast.Cure', b"slots = {\n                head = 'Swiftspell Hood',\n"
                                                    b"                -- body = { ref = 'cure_body' },\n"),
                             ('sets.precast.FC', b"slots = { head = 'Swiftspell Hood' } }")):
        result = fe.plan_slot_edit(job_read(profile), set_path, 'head', hood, owned=[hood], game=game,
                                   install_dir=str(app), windower_dir=str(windower), server=28, reader=reader)
        assert isinstance(result, fe.EditPlan), result
        assert expect in result.candidate.replace(b'\r\n', b'\n')
        assert [(c.path, c.before, c.after) for c in result.changes] == [(set_path, 'Not set', 'Swiftspell Hood')]
        fe.commit(result, str(tmp_path / 'journal'), reader=reader)
    sets = {s.path: s for s in job_read(profile).sets}
    assert sets['sets.midcast.Cure'].pieces['head'].name == 'Swiftspell Hood'
    assert sets['sets.precast.FC'].pieces['head'].name == 'Swiftspell Hood'
    assert len(list((profile / '.backups').iterdir())) == 2
