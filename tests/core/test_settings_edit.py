"""Contract v1.3 §5: the narrow Settings.lua writer (D5 leaves, D10 lockstyle/macros, D11 missing features)."""
import os
import re
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip('lupa')

from vanadiel_nexus.core import framework_install, framework_read, framework_writer, settings_edit as se  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
TIER1 = ROOT / 'gearswap' / 'tests' / 'fixtures' / 'tier1'
E = se.SettingsEdit
ALL_FEATURES = {'elemental_belt', 'kiting', 'lockstyle', 'lugra', 'macros', 'moonshade', 'no_swap_gear', 'received',
                'sleep_wakeup', 'th', 'town_idle', 'transport_lock'}
# Framework 1.2.0 (contract v1.4): the 12 Tier 1 IDs above, 10 more shared IDs and the 22 lowercase job IDs.
FEATURES_120 = ALL_FEATURES | {'aftermath', 'ammo_tp_guard', 'ammo_warning', 'cp', 'dw_receiver', 'enchantment',
                               'macro_maps', 'required_gear', 'skillchain_observer', 'utsu_guard', 'weakness',
                               'unpack', 'warp_spells'} | {
    'war', 'mnk', 'whm', 'blm', 'rdm', 'thf', 'pld', 'drk', 'bst', 'brd', 'rng', 'sam', 'nin', 'drg', 'smn', 'blu',
    'cor', 'pup', 'dnc', 'sch', 'geo', 'run'}


def reader(profile_dir, expected=None):
    return framework_read.run({'profile_dir': profile_dir, 'expected': expected})


def install(tmp_path, settings_name='Settings.lua'):
    source = tmp_path / 'source'
    (source / 'Sets').mkdir(parents=True)
    for name in ('Equipment.lua', 'Hotkeys.lua', 'Sets/THF.lua', 'Sets/RDM.lua'):
        shutil.copyfile(TIER1 / name, source / name)
    shutil.copyfile(TIER1 / settings_name, source / 'Settings.lua')
    windower = tmp_path / 'Windower4'
    (windower / 'addons' / 'GearSwap' / 'data').mkdir(parents=True)
    roaming, app = tmp_path / 'roaming', tmp_path / 'app'
    roaming.mkdir()
    framework_install.install(str(windower), str(app), profile_id='tier1', character='Fictional', server=123,
                              jobs=('THF', 'RDM'), source_dir=str(source), appdata=str(roaming), read_profile=reader)
    profile_dir = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerProfiles' / 'tier1'
    profile = SimpleNamespace(profile_id='tier1', character='Fictional', profile_dir=str(profile_dir),
                              jobs=('THF', 'RDM'))
    return windower, app, profile


def plan(setup, edits, features=ALL_FEATURES):
    windower, app, profile = setup
    return se.plan_settings_edits(profile, edits, install_dir=str(app), windower_dir=str(windower), server=123,
                                  features=features, reader=reader)


def settings_bytes(setup) -> bytes:
    return (Path(setup[2].profile_dir) / 'Settings.lua').read_bytes()


def test_existing_leaves_are_replaced_and_lockstyle_macros_written_then_committed(tmp_path):
    setup = install(tmp_path)
    result = plan(setup, [E('feature', ('kiting', 'engaged'), True), E('feature', ('sleep_wakeup', 'hp_floor'), 500),
                          E('no_swap_add', value='Echad Ring II'), E('lockstyle', job='THF', value=20),
                          E('macros', job='RDM', value={'book': 5, 'set': 2,
                                                        'subjobs': {'WAR': {'book': 6, 'set': 3}}})])
    assert isinstance(result, se.SettingsEditPlan), result
    assert not result.inserted_block
    labels = {c.label: (c.before, c.after) for c in result.changes}
    assert labels['features.kiting.engaged'] == ('Off', 'On')
    assert result.overridden == {'kiting.engaged': ['THF']}       # THF's own features.kiting.engaged still wins
    assert labels['THF lockstyle'] == ('12', '20')
    assert labels['RDM macros'] == ('Not set', 'book 5, set 2; /WAR book 6 set 3')
    assert b'kiting = {movement_detect = false, engaged = true}' in result.candidate
    assert b"'Echad Ring II'," in result.candidate
    assert b'RDM = {macros = {book = 5, set = 2, subjobs = {WAR = {book = 6, set = 3}}}}' in result.candidate
    assert '-- Café before the first span.'.encode('utf-8') in result.candidate    # comments and UTF-8 kept
    commit = se.commit_settings_edit(result, str(tmp_path / 'journal'), reader=reader)
    assert settings_bytes(setup) == result.candidate
    assert os.path.isfile(commit.backup)
    after = reader(setup[2].profile_dir)['response']
    assert after['features']['kiting']['engaged'] is True
    assert after['jobs']['THF']['lockstyle'] == 20
    assert after['jobs']['RDM']['macros']['subjobs']['WAR'] == {'book': 6, 'set': 3}


def test_a_profile_without_features_gets_the_standard_block(tmp_path):
    setup = install(tmp_path, 'Settings.legacy.lua')
    result = plan(setup, [E('feature', ('transport_lock', 'enabled'), True), E('lockstyle', job='THF', value=7)])
    assert isinstance(result, se.SettingsEditPlan), result
    assert result.inserted_block
    text = result.candidate.decode('utf-8')
    for key in se.FEATURE_SCHEMA:
        assert re.search(rf'\b{key} = ', text), key
    assert 'transport_lock = {enabled = true, window = 180}' in text
    assert 'THF = {lockstyle = 7}' in text
    features = result.effective_after['features']
    assert features['transport_lock']['enabled'] is True and features['town_idle'] is True
    assert features['no_swap_gear']['items'][0] == 'Warp Ring'


def test_a_partial_block_gains_only_the_missing_key_and_leaf(tmp_path):
    setup = install(tmp_path, 'Settings.partial.lua')
    before = settings_bytes(setup)
    result = plan(setup, [E('feature', ('kiting', 'engaged'), True), E('feature', ('transport_lock', 'enabled'), True)])
    assert isinstance(result, se.SettingsEditPlan), result
    assert not result.inserted_block
    assert b'kiting = { movement_detect = true, engaged = true };' in result.candidate
    assert b'transport_lock = {enabled = true, window = 180};\r\n' in result.candidate
    assert b'-- Keep this profile comment through both edits.' in result.candidate
    assert result.candidate.count(b'\n') == result.candidate.count(b'\r\n')         # CRLF stays CRLF
    head = before.index(b'kiting')
    assert result.candidate[:head] == before[:head]                                 # untouched bytes stay


def test_clearing_lockstyle_and_macros_removes_only_those_entries(tmp_path):
    setup = install(tmp_path)
    result = plan(setup, [E('lockstyle', job='THF', value=None), E('macros', job='THF', value=None)])
    assert isinstance(result, se.SettingsEditPlan), result
    assert b'lockstyle = 12' not in result.candidate and b'subjobs = {NIN' not in result.candidate
    assert b'features = {kiting = {engaged = true}, moonshade = {tp_bonus = {Dagger = 250}}}' in result.candidate
    assert result.effective_after['jobs']['THF'] == {'lockstyle': None, 'macros': None}


def test_clearing_one_entry_and_adding_another_in_a_one_line_job_table(tmp_path):
    setup = install(tmp_path)
    first = plan(setup, [E('lockstyle', job='RDM', value=5)])
    assert isinstance(first, se.SettingsEditPlan) and b'RDM = {lockstyle = 5}' in first.candidate, first
    se.commit_settings_edit(first, str(tmp_path / 'journal'), reader=reader)
    result = plan(setup, [E('lockstyle', job='RDM', value=None), E('macros', job='RDM', value={'book': 2, 'set': 3})])
    assert isinstance(result, se.SettingsEditPlan), result
    assert b'RDM = {macros = {book = 2, set = 3}}' in result.candidate
    assert result.effective_after['jobs']['RDM'] == {'lockstyle': None, 'macros': {'book': 2, 'set': 3}}


def test_enabling_no_swap_and_adding_an_item_together_on_a_block_without_it(tmp_path):
    setup = install(tmp_path, 'Settings.partial.lua')
    path = Path(setup[2].profile_dir) / 'Settings.lua'
    raw = path.read_bytes()
    path.write_bytes(re.sub(rb"[ \t]*no_swap_gear = \{ items = \{'Warp Ring'\} \},\r?\n", b'', raw))
    assert b'no_swap_gear' not in path.read_bytes()
    result = plan(setup, [E('feature', ('no_swap_gear', 'enabled'), False), E('no_swap_add', value='Echad Ring')])
    assert isinstance(result, se.SettingsEditPlan), result
    no_swap = result.effective_after['features']['no_swap_gear']
    assert no_swap['enabled'] is False and 'Echad Ring' in no_swap['items']


@pytest.mark.parametrize('edit, reason', [
    (E('lockstyle', job='THF', value=201), 'lockstyle must be 1–200'),
    (E('macros', job='THF', value={'book': 41, 'set': 1}), 'book must be 1–40'),
    (E('macros', job='THF', value={'book': 1, 'set': 11}), 'set must be 1–10'),
    (E('macros', job='THF', value={'book': 1, 'set': 1, 'subjobs': {'XYZ': {'book': 1, 'set': 1}}}),
     'not a job code'),
    (E('lockstyle', job='WAR', value=3), "not in this profile's jobs"),
    (E('feature', ('moonshade', 'tp_bonus'), 250), 'not a setting the app edits'),
    (E('feature', ('kiting', 'engaged'), 'yes'), 'on or off'),
    (E('feature', ('moonshade', 'threshold'), 3001), '0–3000'),
    (E('feature', ('received', 'timeout'), float('nan')), 'must be a number'),
    (E('feature', ('transport_lock', 'window'), float('inf')), 'must be a number'),
])
def test_out_of_range_or_unknown_values_are_refused(tmp_path, edit, reason):
    result = plan(install(tmp_path), [edit])
    assert isinstance(result, se.Refusal) and reason in result.reason, result


def test_a_feature_the_installed_framework_does_not_run_is_refused(tmp_path):
    result = plan(install(tmp_path), [E('feature', ('kiting', 'engaged'), True)], features=set())
    assert isinstance(result, se.Refusal) and 'does not run kiting' in result.reason


def test_protections_are_existing_leaves_only(tmp_path):
    setup = install(tmp_path)
    ok = plan(setup, [E('protection', ('doom_hold',), False)])
    assert isinstance(ok, se.SettingsEditPlan) and b'doom_hold = false' in ok.candidate
    missing = plan(setup, [E('protection', ('ammo_guard',), False)])
    assert isinstance(missing, se.Refusal) and 'leaves it to you' in missing.reason


def test_no_change_and_foreign_profiles_are_refused(tmp_path):
    setup = install(tmp_path)
    same = plan(setup, [E('feature', ('town_idle',), True)])
    assert isinstance(same, se.Refusal) and 'nothing to save' in same.reason
    windower, app, profile = setup
    other = se.plan_settings_edits(profile, [E('feature', ('town_idle',), False)], install_dir=str(app),
                                   windower_dir=str(windower), server=999, reader=reader)
    assert isinstance(other, se.Refusal) and 'another character or server' in other.reason


def test_a_settings_file_nexus_did_not_install_is_refused(tmp_path):
    windower, app, profile = install(tmp_path)
    foreign = Path(profile.profile_dir).parent / 'handmade'
    shutil.copytree(profile.profile_dir, foreign)
    before = (foreign / 'Settings.lua').read_bytes()
    other = SimpleNamespace(profile_id='tier1', character='Fictional', profile_dir=str(foreign), jobs=('THF', 'RDM'))
    result = se.plan_settings_edits(other, [E('feature', ('kiting', 'engaged'), True)], install_dir=str(app),
                                    windower_dir=str(windower), server=123, features=ALL_FEATURES, reader=reader)
    assert isinstance(result, se.Refusal) and 'did not create' in result.reason, result
    assert (foreign / 'Settings.lua').read_bytes() == before


def test_a_hand_edit_after_the_preview_is_never_overwritten(tmp_path):
    setup = install(tmp_path)
    result = plan(setup, [E('feature', ('kiting', 'engaged'), True)])
    assert isinstance(result, se.SettingsEditPlan), result
    path = Path(setup[2].profile_dir) / 'Settings.lua'
    edited = path.read_bytes() + b'\n-- the player typed this after the preview\n'
    path.write_bytes(edited)
    with pytest.raises(framework_writer.WriterRefused):
        se.commit_settings_edit(result, str(tmp_path / 'journal'), reader=reader)
    assert path.read_bytes() == edited


def test_a_save_that_does_not_re_resolve_is_put_back(tmp_path):
    setup = install(tmp_path)
    before = settings_bytes(setup)
    result = plan(setup, [E('feature', ('kiting', 'engaged'), True)])
    assert isinstance(result, se.SettingsEditPlan), result
    result.effective_after['features']['kiting']['engaged'] = False      # what the readback will not show
    with pytest.raises(framework_writer.WriteFailed):
        se.commit_settings_edit(result, str(tmp_path / 'journal'), reader=reader)
    assert settings_bytes(setup) == before


def test_reader_normalizes_feature_shapes_and_the_manifest_gate():
    response = framework_read.normalize_response({'features': {'no_swap_gear': {'items': {'1': 'A', '2': 'B'}},
                                                               'moonshade': {'tp_bonus': []}},
                                                  'jobs': {'THF': {'features': {'no_swap_gear': {'items': {}}}}}})
    assert response['features']['no_swap_gear']['items'] == ['A', 'B']
    assert response['features']['moonshade']['tp_bonus'] == {}
    assert response['jobs']['THF']['features']['no_swap_gear']['items'] == []
    manifest = (ROOT / 'gearswap' / 'PlayerSystem' / 'manifest.lua').read_bytes()
    assert framework_read.manifest_features(manifest) == FEATURES_120 and len(FEATURES_120) == 47
    older = re.sub(rb'features = \{.*?\},', b'', manifest, count=1, flags=re.S)
    assert framework_read.manifest_features(older) == set()


def test_installed_features_reads_the_installed_manifest(tmp_path):
    windower, _app, _profile = install(tmp_path)
    assert framework_read.installed_features(str(windower)) == FEATURES_120
    assert framework_read.installed_features(str(tmp_path / 'nowhere')) == set()


def test_a_missing_top_level_switch_is_added_inside_the_existing_block(tmp_path):
    setup = install(tmp_path, 'Settings.partial.lua')
    result = plan(setup, [E('feature', ('elemental_belt',), False)])
    assert isinstance(result, se.SettingsEditPlan), result
    assert b'elemental_belt = false;' in result.candidate and not result.inserted_block
    assert result.effective_after['features']['elemental_belt'] is False


def test_an_untrusted_installed_manifest_unlocks_no_features(tmp_path):
    windower, _app, _profile = install(tmp_path)
    manifest = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerSystem' / 'manifest.lua'
    manifest.write_bytes(manifest.read_bytes() + b'-- hand edit')
    assert framework_read.installed_features(str(windower)) == set()
