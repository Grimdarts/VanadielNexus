"""Contract v1.4 (framework 1.2.0) on the app side, against a mock v1.4 reader: reader normalization,
schema-driven Settings.lua writes (enum, closed id_list, per-job features, default modes), stale-job tolerance and
the 1.1.0 fallback. The same paths against the real bundled reader are in `test_settings_edit_120.py`."""
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip('lupa')

from vanadiel_nexus.core import framework_install, framework_read, framework_writer, settings_edit as se  # noqa: E402
from tests.core import v14_mock  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
TIER1 = ROOT / 'gearswap' / 'tests' / 'fixtures' / 'tier1'
E = se.SettingsEdit


def real_reader(profile_dir, expected=None):
    return framework_read.run({'profile_dir': profile_dir, 'expected': expected})


@pytest.fixture
def setup(tmp_path):
    source = tmp_path / 'source'
    (source / 'Sets').mkdir(parents=True)
    for name in ('Equipment.lua', 'Hotkeys.lua', 'Settings.lua', 'Sets/THF.lua', 'Sets/RDM.lua'):
        shutil.copyfile(TIER1 / name, source / name)
    windower = tmp_path / 'Windower4'
    (windower / 'addons' / 'GearSwap' / 'data').mkdir(parents=True)
    roaming, app = tmp_path / 'roaming', tmp_path / 'app'
    roaming.mkdir()
    framework_install.install(str(windower), str(app), profile_id='tier1', character='Fictional', server=123,
                              jobs=('THF', 'RDM'), source_dir=str(source), appdata=str(roaming),
                              read_profile=real_reader)
    profile_dir = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerProfiles' / 'tier1'
    (profile_dir / 'Settings.lua').write_bytes(v14_mock.V14_SETTINGS)     # the player's 1.2.0-era settings
    profile = SimpleNamespace(profile_id='tier1', character='Fictional', profile_dir=str(profile_dir),
                              jobs=('THF', 'RDM'))
    return SimpleNamespace(windower=windower, app=app, profile=profile, reader=v14_mock.make_reader(),
                           path=profile_dir / 'Settings.lua', journal=str(tmp_path / 'journal'))


def plan(setup, edits, features=v14_mock.FEATURES, reader=None):
    return se.plan_settings_edits(setup.profile, edits, install_dir=str(setup.app), windower_dir=str(setup.windower),
                                  server=123, features=features, reader=reader or setup.reader)


def commit(setup, result):
    return se.commit_settings_edit(result, setup.journal, reader=setup.reader)


# ---- reader normalization -----------------------------------------------------------------------------------

def test_a_v14_response_normalizes_schema_lists_maps_modes_and_sparse_rows():
    response = framework_read.normalize_response({
        'settings_schema': {'1': {'path': {'1': 'enchantment', '2': 'allowed_items'}, 'kind': 'id_list',
                                  'values': {'1': 28540, '2': 26164}, 'default': {}},
                            '2': {'path': 'dw_receiver.source', 'kind': 'enum', 'values': {'1': 'Off', '2': 'GearInfo'},
                                  'default': 'Off'},
                            '3': {'path': ['smn', 'avatar_macros'], 'kind': 'map', 'default': []},
                            '4': {'path': ['bad'], 'kind': 'colour'}},
        'stale_settings_jobs': {'1': 'WAR'},
        'features': {'enchantment': {'allowed_items': {'1': 28540}}, 'run': {'ignore_sird': {}}},
        'jobs': {'SMN': {'features': {'smn': {'avatar_macros': []}, 'aftermath': {'weapon_ids': {}}},
                         'settings_schema': {'1': {'path': ['smn', 'pet_gear_timeout'], 'kind': 'num'}},
                         'mode_order': {'Favor': {'1': 'Normal', '2': 'MPSaver'}, 'Conduit': {}},
                         'mode_defaults': [], 'default_modes': [],
                         'destinations': [{'path': ['utility', 'CP'], 'sparse': True},
                                          {'path': ['idle', 'Town'], 'sparse': 1}]},
                 'COR': {'mode_order': []}}})
    assert response['settings_schema'][0]['values'] == [28540, 26164]
    assert response['settings_schema'][0]['default'] == []
    assert response['stale_settings_jobs'] == ['WAR']
    assert response['features']['enchantment']['allowed_items'] == [28540]
    assert response['features']['run']['ignore_sird'] == []
    smn = response['jobs']['SMN']
    assert smn['features']['smn']['avatar_macros'] == {} and smn['features']['aftermath']['weapon_ids'] == []
    assert smn['mode_order'] == {'Favor': ['Normal', 'MPSaver'], 'Conduit': []}
    assert smn['mode_defaults'] == {} and smn['default_modes'] == {}
    assert [r['sparse'] for r in smn['destinations']] == [True, False]
    assert response['jobs']['COR']['mode_order'] == {}
    schema = framework_read.normalize_schema(response['settings_schema'])
    assert set(schema) == {('enchantment', 'allowed_items'), ('dw_receiver', 'source'), ('smn', 'avatar_macros')}


def test_a_110_response_without_schema_reads_as_before():
    raw = {'features': {'no_swap_gear': {'items': {'1': 'Warp Ring'}}, 'moonshade': {'tp_bonus': []}},
           'jobs': {'THF': {'features': {'kiting': {'engaged': True}}, 'destinations': [{'path': ['utility', 'TH']}]}}}
    response = framework_read.normalize_response(raw)
    assert 'settings_schema' not in response and 'stale_settings_jobs' not in response
    assert response['features']['no_swap_gear']['items'] == ['Warp Ring']
    assert 'mode_order' not in response['jobs']['THF'] and 'sparse' not in response['jobs']['THF']['destinations'][0]
    shared, jobs = se.schema_specs(response)
    assert shared == se.legacy_schema() and jobs == {}
    view = se.settings_view(response)
    assert view.legacy and view.mode_order == {'THF': {}}


def test_the_lua_to_json_hop_keeps_mode_names_and_feature_keys_as_maps():
    lua = pytest.importorskip('lupa').luajit21.LuaRuntime(encoding=None)
    table = lua.eval("{mode_order = {values = {'A', 'B'}}, features = {path = true}, settings_schema = {}}")
    out = framework_read.to_json(table)
    assert out['mode_order'] == {'values': {'1': 'A', '2': 'B'}}       # a mode called `values` stays a mode
    assert out['features'] == {'path': True} and out['settings_schema'] == []
    assert framework_read.normalize_response({'jobs': {'X': out}})['jobs']['X']['mode_order'] == {'values': ['A', 'B']}


# ---- schema view --------------------------------------------------------------------------------------------

def test_settings_view_reads_schema_modes_overrides_and_stale_jobs(setup):
    (setup.path).write_bytes(v14_mock.V14_SETTINGS.replace(b'THF = {lockstyle = 12}',
                                                           b'THF = {lockstyle = 12, features = {kiting = {engaged = true}}}'))
    response = v14_mock.make_reader(stale=('WAR',))(setup.profile.profile_dir)['response']
    view = se.settings_view(response)
    assert not view.legacy and view.stale_jobs == ['WAR']
    assert view.shared_schema[('dw_receiver', 'source')]['values'] == ['Off', 'GearInfo', 'HasteInfo']
    assert view.shared_schema[('town_idle',)]['kind'] == 'bool'
    assert view.shared_schema[('kiting', 'engaged')]['legacy'] == ('bool',)       # 1.1.0 rules still apply
    assert ('rdm', 'enspell_tp_ceiling') in view.job_schemas['RDM']
    assert view.mode_order['RDM']['SleepMode'] == ['Normal', 'Duration']
    assert view.default_modes['RDM'] == {'SleepMode': 'Normal'}
    assert view.overrides == {'THF': {('kiting', 'engaged')}}


# ---- shared writes ------------------------------------------------------------------------------------------

def test_enum_and_closed_id_list_leaves_are_replaced_and_committed(setup):
    result = plan(setup, [E('feature', ('dw_receiver', 'source'), 'GearInfo'),
                          E('feature', ('enchantment', 'allowed_items'), (28540, 26164))])
    assert isinstance(result, se.SettingsEditPlan), result
    assert b"dw_receiver = {source = 'GearInfo'}" in result.candidate
    assert b'allowed_items = {28540, 26164}' in result.candidate
    labels = {c.label: (c.before, c.after) for c in result.changes}
    assert labels['features.dw_receiver.source'] == ('Off', 'GearInfo')
    assert labels['features.enchantment.allowed_items'] == ('28540', '28540, 26164')
    assert result.candidate.startswith(b'-- v1.4 test profile settings')
    commit(setup, result)
    after = setup.reader(setup.profile.profile_dir)['response']
    assert after['features']['dw_receiver']['source'] == 'GearInfo'
    assert after['features']['enchantment']['allowed_items'] == [28540, 26164]


def test_missing_shared_leaf_and_record_are_inserted_in_their_tables(setup):
    result = plan(setup, [E('feature', ('dw_receiver', 'timeout'), 10), E('feature', ('cp', 'enabled'), True),
                          E('feature', ('required_gear', 'allow_weapon_swap'), False)])
    assert isinstance(result, se.SettingsEditPlan), result
    text = result.candidate.decode()
    assert "dw_receiver = {source = 'Off', timeout = 10}" in text
    assert 'cp = {enabled = true},' in text and 'required_gear = {allow_weapon_swap = false},' in text
    assert result.effective_after['features']['required_gear']['allow_weapon_swap'] is False


def test_the_standard_block_carries_requested_v14_records_when_features_is_missing(setup):
    setup.path.write_bytes(b"return {\n    schema = 1, kind = 'settings',\n    shared = {\n        protections = {},\n"
                           b"    },\n}\n")
    result = plan(setup, [E('feature', ('dw_receiver', 'source'), 'HasteInfo')])
    assert isinstance(result, se.SettingsEditPlan), result
    assert result.inserted_block
    text = result.candidate.decode()
    assert "dw_receiver = {source = 'HasteInfo', timeout = 5}," in text and 'kiting = {' in text
    assert 'enchantment' not in text           # only the record the save asks for is added beyond the 1.1.0 block


@pytest.mark.parametrize('edit, reason', [
    (E('feature', ('dw_receiver', 'source'), 'Auto'), 'must be one of Off, GearInfo, HasteInfo'),
    (E('feature', ('enchantment', 'allowed_items'), [99999]), 'item IDs'),
    (E('feature', ('enchantment', 'allowed_items'), [28540, 12345]), 'not one of the choices'),
    (E('feature', ('enchantment', 'allowed_items'), [28540, 28540]), 'twice'),
    (E('feature', ('enchantment', 'allowed_items'), 28540), 'must be a list'),
    (E('feature', ('run', 'ignore_sird'), ['Phalanx\n']), 'plain names'),
    (E('feature', ('dw_receiver', 'timeout'), 0.5), 'must be 1–30'),
    (E('feature', ('th', 'tag_ttl'), 5.5), 'whole number'),
    (E('feature', ('moonshade', 'tp_bonus'), {'Dagger': 250}), 'not a setting the app edits'),
    (E('feature', ('dw_receiver', 'nope'), True), 'not a setting the app edits'),
    (E('job_feature', ('rdm', 'nope'), 1, 'RDM'), 'not a setting the app edits'),
    (E('job_feature', ('rdm', 'enspell_tp_ceiling'), 4000, 'RDM'), 'must be 0–3000'),
    (E('job_feature', ('rdm', 'enspell_tp_ceiling'), 100, 'WAR'), "not in this profile's jobs"),
    (E('default_mode', ('SleepMode',), 'Forever', 'RDM'), 'must be one of Normal, Duration'),
    (E('default_mode', ('RollMode',), 'Adaptive', 'RDM'), 'not a RDM mode'),
])
def test_bad_v14_values_are_refused_before_anything_is_written(setup, edit, reason):
    result = plan(setup, [edit])
    assert isinstance(result, se.Refusal) and reason in result.reason, result
    assert setup.path.read_bytes() == v14_mock.V14_SETTINGS


def test_features_the_installed_framework_does_not_run_are_refused(setup):
    without = v14_mock.FEATURES - {'dw_receiver', 'rdm'}
    shared = plan(setup, [E('feature', ('dw_receiver', 'source'), 'GearInfo')], features=without)
    assert isinstance(shared, se.Refusal) and 'does not run dw_receiver' in shared.reason
    job = plan(setup, [E('job_feature', ('rdm', 'enfeeble_timers'), True, 'RDM')], features=without)
    assert isinstance(job, se.Refusal) and 'does not run rdm' in job.reason
    modes = plan(setup, [E('default_mode', ('SleepMode',), 'Duration', 'RDM')], features=without)
    assert isinstance(modes, se.Refusal) and 'does not save RDM default modes' in modes.reason


# ---- per-job features ---------------------------------------------------------------------------------------

def test_per_job_features_replace_insert_leaf_insert_record_and_create_the_table(setup):
    result = plan(setup, [E('job_feature', ('rdm', 'enspell_tp_ceiling'), 500, 'RDM'),
                          E('job_feature', ('rdm', 'enfeeble_timers'), True, 'RDM'),
                          E('job_feature', ('aftermath', 'weapon_ids'), [20515], 'RDM'),
                          E('job_feature', ('thf', 'sata_feint'), True, 'THF'),
                          E('job_feature', ('kiting', 'engaged'), True, 'THF')])
    assert isinstance(result, se.SettingsEditPlan), result
    text = result.candidate.decode()
    assert 'features = {rdm = {enspell_tp_ceiling = 500, enfeeble_timers = true}, aftermath = {weapon_ids = {20515}}}' \
        in text, text
    assert 'THF = {lockstyle = 12, features = {thf = {sata_feint = true}, kiting = {engaged = true}}}' in text, text
    labels = {c.label: (c.before, c.after) for c in result.changes}
    assert labels['RDM features.rdm.enspell_tp_ceiling'] == ('0', '500')
    assert labels['THF features.kiting.engaged'] == ('Off', 'On')
    commit(setup, result)
    after = setup.reader(setup.profile.profile_dir)['response']['jobs']
    assert after['RDM']['features']['aftermath']['weapon_ids'] == [20515]
    assert after['THF']['features']['thf']['sata_feint'] is True
    assert after['THF']['features']['kiting']['engaged'] is True


def test_a_job_without_a_table_gets_one_with_its_features_and_modes(setup):
    setup.path.write_bytes(v14_mock.V14_SETTINGS.replace(b'        THF = {lockstyle = 12},\n', b''))
    result = plan(setup, [E('job_feature', ('thf', 'sata_feint'), True, 'THF'),
                          E('default_mode', ('TH',), 'SATA', 'THF'), E('lockstyle', job='THF', value=9)])
    assert isinstance(result, se.SettingsEditPlan), result
    assert (b"THF = {lockstyle = 9, features = {thf = {sata_feint = true}}, default_modes = {TH = 'SATA'}}"
            in result.candidate), result.candidate.decode()


def test_shared_change_notes_jobs_that_keep_their_own_value_unless_the_same_save_sets_it(setup):
    setup.path.write_bytes(v14_mock.V14_SETTINGS.replace(
        b'THF = {lockstyle = 12}', b'THF = {lockstyle = 12, features = {kiting = {engaged = false}}}'))
    alone = plan(setup, [E('feature', ('kiting', 'engaged'), True)])
    assert isinstance(alone, se.SettingsEditPlan) and alone.overridden == {'kiting.engaged': ['THF']}
    both = plan(setup, [E('feature', ('kiting', 'engaged'), True), E('job_feature', ('kiting', 'engaged'), True, 'THF')])
    assert isinstance(both, se.SettingsEditPlan) and both.overridden == {}
    assert b'THF = {lockstyle = 12, features = {kiting = {engaged = true}}}' in both.candidate


# ---- default modes ------------------------------------------------------------------------------------------

def test_default_modes_replace_insert_and_clear(setup):
    result = plan(setup, [E('default_mode', ('SleepMode',), 'Duration', 'RDM'),
                          E('default_mode', ('EnspellMode',), 'Fencer', 'RDM')])
    assert isinstance(result, se.SettingsEditPlan), result
    assert b"default_modes = {SleepMode = 'Duration', EnspellMode = 'Fencer'}" in result.candidate
    commit(setup, result)
    cleared = plan(setup, [E('default_mode', ('SleepMode',), None, 'RDM')])
    assert isinstance(cleared, se.SettingsEditPlan), cleared
    assert b"default_modes = { EnspellMode = 'Fencer'}" in cleared.candidate     # same removal rule as lockstyle
    labels = {c.label: (c.before, c.after) for c in cleared.changes}
    assert labels['RDM default SleepMode'] == ('Duration', 'Not set')
    assert cleared.effective_after['default_modes']['RDM'] == {'EnspellMode': 'Fencer'}


def test_clearing_one_default_and_adding_another_in_a_one_line_table(setup):
    result = plan(setup, [E('default_mode', ('SleepMode',), None, 'RDM'),
                          E('default_mode', ('EnspellMode',), 'ZeroDamage', 'RDM')])
    assert isinstance(result, se.SettingsEditPlan), result
    assert b"default_modes = {EnspellMode = 'ZeroDamage'}" in result.candidate, result.candidate.decode()


def test_a_v13_reader_cannot_save_default_modes(setup):
    legacy = v14_mock.make_reader(legacy=True)
    result = plan(setup, [E('default_mode', ('SleepMode',), 'Duration', 'RDM')], reader=legacy)
    assert isinstance(result, se.Refusal) and 'cannot save default modes' in result.reason
    insert = plan(setup, [E('job_feature', ('kiting', 'engaged'), True, 'THF')], reader=legacy)
    assert isinstance(insert, se.Refusal) and 'has no value in Settings.lua' in insert.reason


# ---- readback -----------------------------------------------------------------------------------------------

def test_a_save_whose_job_values_do_not_read_back_is_put_back(setup):
    result = plan(setup, [E('job_feature', ('rdm', 'enspell_tp_ceiling'), 500, 'RDM')])
    assert isinstance(result, se.SettingsEditPlan), result
    result.effective_after['job_features']['RDM']['rdm']['enspell_tp_ceiling'] = 1   # what the readback won't show
    with pytest.raises(framework_writer.WriteFailed):
        commit(setup, result)
    assert setup.path.read_bytes() == v14_mock.V14_SETTINGS


def test_a_candidate_the_reader_rejects_is_refused(setup, monkeypatch):
    reader = setup.reader
    calls = []

    def rejecting(profile_dir, expected=None):
        calls.append(profile_dir)
        if len(calls) > 1:
            return {'response': {'ok': False, 'diagnostics': [{'message': 'jobs.RDM.features.rdm is closed'}]},
                    'files': {}}
        return reader(profile_dir, expected)
    result = plan(setup, [E('job_feature', ('rdm', 'enfeeble_timers'), True, 'RDM')], reader=rejecting)
    assert isinstance(result, se.Refusal) and 'did not validate (jobs.RDM.features.rdm is closed)' in result.reason


# ---- framework 1.2.0 exact reader paths (Step 3) -------------------------------------------------------------

def test_schema_rows_start_with_their_table_and_protections_have_no_gate():
    rows = [{'path': ['features', 'dw_receiver', 'source'], 'kind': 'enum', 'values': ['Off', 'GearInfo'],
             'feature': 'dw_receiver'},
            {'path': ['features', 'town_idle'], 'kind': 'bool', 'feature': 'town_idle'},
            {'path': ['protections', 'crisis_defense'], 'kind': 'bool', 'default': True},
            {'path': ['protections', 'buff_cancel', 'monomi'], 'kind': 'bool', 'default': False},
            {'path': ['kiting', 'engaged'], 'kind': 'bool', 'feature': 'kiting'}]       # early-draft relative path
    features = framework_read.normalize_schema(rows)
    assert set(features) == {('dw_receiver', 'source'), ('town_idle',), ('kiting', 'engaged')}
    assert features[('dw_receiver', 'source')]['full_path'] == ('features', 'dw_receiver', 'source')
    protections = framework_read.normalize_schema(rows, 'protections')
    assert set(protections) == {('crisis_defense',), ('buff_cancel', 'monomi')}
    assert all(spec.get('feature') is None for spec in protections.values())
    assert framework_read.schema_table(('features', 'cor', 'roll_tp_ceiling')) == ('features', ('cor', 'roll_tp_ceiling'))
    assert framework_read.schema_table(('protections',)) == ('features', ('protections',))   # a bare word is a key


def test_job_schema_rows_inside_the_job_block_map_to_its_features(setup):
    response = v14_mock.make_reader(jobs=('THF', 'RDM', 'COR'))(setup.profile.profile_dir)['response']
    _shared, jobs = se.schema_specs(response)
    assert set(jobs['COR']) == {('ammo', 'ranged_id'), ('cor', 'roll_restore_timeout'), ('cor', 'roll_tp_ceiling')}
    assert {jobs['COR'][p]['feature'] for p in jobs['COR']} == {'cor'}
    assert jobs['RDM'][('aftermath', 'weapon_ids')]['feature'] == 'aftermath'
    view = se.settings_view(response)
    assert set(view.protection_schema) == {('ammo_guard',), ('buff_cancel',), ('crisis_defense',), ('doom_hold',),
                                           ('buff_cancel', 'monomi')}
    assert view.protections['doom_hold'] is True


def test_a_protection_written_in_settings_lua_is_saved_without_a_manifest_gate(setup):
    setup.path.write_bytes(v14_mock.V14_SETTINGS.replace(
        b'    shared = {\n', b'    shared = {\n        protections = {doom_hold = true, buff_cancel = {monomi = false}},\n'))
    view = se.settings_view(setup.reader(setup.profile.profile_dir)['response'])
    assert view.protection_written == {('doom_hold',), ('buff_cancel', 'monomi')}
    result = plan(setup, [E('protection', ('doom_hold',), False), E('protection', ('buff_cancel', 'monomi'), True)],
                  features={'kiting'})                            # no protection is gated by the manifest
    assert isinstance(result, se.SettingsEditPlan), result
    assert b'protections = {doom_hold = false, buff_cancel = {monomi = true}}' in result.candidate
    labels = {c.label: (c.before, c.after) for c in result.changes}
    assert labels['protections.doom_hold'] == ('On', 'Off')
    assert labels['protections.buff_cancel.monomi'] == ('Off', 'On')
    missing = plan(setup, [E('protection', ('crisis_defense',), False)])
    assert isinstance(missing, se.Refusal) and 'not written in Settings.lua' in missing.reason
    unknown = plan(setup, [E('protection', ('ammo_guard', 'extra'), False)])
    assert isinstance(unknown, se.Refusal) and 'on/off protection switches' in unknown.reason


def test_adding_to_a_list_inserts_at_its_feature_list_table_and_keeps_its_layout(setup):
    setup.path.write_bytes(v14_mock.V14_SETTINGS.replace(
        b'allowed_items = {28540}', b'allowed_items = {\n                28540, -- Warp Ring\n            }'))
    response = setup.reader(setup.profile.profile_dir)['response']
    shared = response['settings_edit_targets']['shared']
    assert se.list_table(shared, ('enchantment', 'allowed_items')) is not None
    assert se._is_span(shared['features']['enchantment']['allowed_items'])          # the whole value span
    result = plan(setup, [E('feature', ('enchantment', 'allowed_items'), (28540, 26164))])
    assert isinstance(result, se.SettingsEditPlan), result
    assert b'28540, -- Warp Ring' in result.candidate and b'26164' in result.candidate
    commit(setup, result)
    assert setup.reader(setup.profile.profile_dir)['response']['features']['enchantment']['allowed_items'] == \
        [28540, 26164]
    # Removing an entry is not an append: the whole list span is replaced.
    smaller = plan(setup, [E('feature', ('enchantment', 'allowed_items'), (26164,))])
    assert isinstance(smaller, se.SettingsEditPlan), smaller
    assert b'allowed_items = {26164}' in smaller.candidate


def test_no_swap_adds_use_the_legacy_table_or_feature_list_tables(setup):
    setup.path.write_bytes(v14_mock.V14_SETTINGS.replace(
        b"            kiting =", b"            no_swap_gear = {enabled = true, items = {'Warp Ring'}},\n            kiting ="))
    shared = setup.reader(setup.profile.profile_dir)['response']['settings_edit_targets']['shared']
    assert shared['no_swap_items_table'] == shared['feature_list_tables']['no_swap_gear']['items']
    without_legacy = {k: v for k, v in shared.items() if k != 'no_swap_items_table'}
    assert se.list_table(without_legacy, ('no_swap_gear', 'items')) == shared['no_swap_items_table']
    result = plan(setup, [E('no_swap_add', value='Dim. Ring (Holla)')])
    assert isinstance(result, se.SettingsEditPlan), result
    assert b"items = {'Warp Ring', 'Dim. Ring (Holla)'}" in result.candidate
