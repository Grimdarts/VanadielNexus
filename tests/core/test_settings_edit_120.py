"""Framework 1.2.0 (contract v1.4) against the real bundled reader, beside the mock-reader tests in
`test_settings_edit_v14.py`: trusted manifest, schema shapes, per-job modes, stale jobs, staged guide rows, and a
schema-driven Settings.lua save that the real reader validates and reads back."""
import hashlib
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip('lupa')

from vanadiel_nexus.core import (framework_install, framework_read, guide_destinations as gd,  # noqa: E402
                                 settings_edit as se)

ROOT = Path(__file__).resolve().parents[2]
PAYLOAD = ROOT / 'gearswap' / 'PlayerSystem'
TIER2 = ROOT / 'gearswap' / 'tests' / 'fixtures' / 'tier2'
E = se.SettingsEdit
ALL_JOBS = ('WAR', 'MNK', 'WHM', 'BLM', 'RDM', 'THF', 'PLD', 'DRK', 'BST', 'BRD', 'RNG', 'SAM', 'NIN', 'DRG',
            'SMN', 'BLU', 'COR', 'PUP', 'DNC', 'SCH', 'GEO', 'RUN')
SHA_121 = '58db139f992a6bff6c65181b7c8a93639a7918762bf63c51db59e17a64a3137b'
SHA_123 = '00da17de5747657ced191d4fc780546cf061bdd2cc3f97854ec82efd3bbcbdb5'
SHA_124 = 'e4848f2348e991c6d32cdf77dbb5d3da4bfbab13aa8c209bf498fa6de4102633'
SHA_125 = '31269189546fe59c905b6501535ccbb7244a144f95aab250fc5bc641d7aa4563'
SHA_126 = 'c0df744a4914f8d3c8582faa688edc014449641c24f2df859b414e7314796b17'
SHA_127 = 'e6a64759f1dc06eee064c4bd14b9b31828e671dd65a9f2eededf68a4c394e98a'
SHA_128 = '0c6ea8f568db61cdbd9d673c9ac2fcd0e8eed010a3045031bbcb4bc8ce09cdac'
SHA_129 = 'b51fc6b46127954ee2322cc0b611cce3a8125858f4e0482229799cd78f945357'
SHA_1210 = '74767111f1e3c4c19cc683a860fe0c2692a87ab21df057eb7fc5c735f8ea01b8'
SHA_1211 = '9e7a7b1f049b0df5ee0a7067e87283b0b67a57b7e4736b155fcf640c081ca258'
SHA_1219 = '863a0ee0673c29b885a25d02dcbf5def115ca4d6dbde0e02a78a9a205295d098'
SHA_1220 = 'e58565bbd1c2bd10c6836b5356a7012336e8f5eeb2b04d9f99310f3bc4fb622c'
SHA_1221 = '52e4b83cff62094d958d3309cf8a0c6a8a2f8bb51ca0ccc1fb8d56ef18fbf978'
SHA_1222 = '116a9d52c7ff344bdf7905326a3abb5b2ebf0a43e8a15f78503fb84bc4b93c69'
SHA_1223 = 'fd853978cffb496ce38316f4c0efb5b2bd4a046e7a46626dae1b041c9a78127b'
SHA_1224 = 'ab1261ce6f21c3b1cbb2d2d92fea3405f4920a3872c595e1d010c54c5ac0b3a4'
SHA_1225 = '22e62b3a8ff0bc4e55c230c623c9fe4765353bcb191260b16b3a49877c47bbc0'
SHA_1226 = '51b80e91959d475392580eb0b23ab7393d4fc3b341164502ff178969bc218c79'
SHA_1227 = '91660cfe98d95e4147d4b79e2f376f5ffd9d9e5f646f334ef8a0887fc373d3dd'
SHA_1228 = 'b645933cb8dfd53330292ce1c86ff26701cdbe3b562ea8d7ae0a25a69dda48b3'
SHA_1230 = '0ae6c6bddc5c289306e1e942378001b2ec076aa1df991e03ab2a2f50e813a58d'
SHA_1231 = 'caa89d5f78bb5e35b3c1259e92105007d610ccc5b649fd85b2e497de7ebc2c05'
SHA_1232 = '38447edcb0143fd0100ed350b9f5cbeaeda253cea4bb34a205a24a57f58d9c58'
SHA_1235 = 'f0b0c674630c037e92b7160e372b9ed25d26de57c95ba49e9c53f467048dba0a'
SHA_141 = 'b0ad53285dc1124e6201b0b1e4ca1b6ba20665475448533090ee773caba7f0c2'
SHA_142 = 'b66d7dd97c722025418d2f9d5c37e7e1cc50d5a1a093eb587496f8987d60c800'
SHA_143 = '7c98bfd16a3c96457b7ae7219ee2202d97e5baa73aea1a74ea56ec51b8d8e50b'
SHA_147 = '7ceca6849aba830cfb0972dec42a6bb561afc37b07ab12bf4232247b62db7808'
SHA_149 = '971ef5709da71ad477d3243d535b3ff9a521642d0b12909610c0a25a30425a59'
SHA_133 = '7470401bfbd0d65c08960be8d71362b21305a6f556cddae9c551dce67950ecf7'
SHA_132 = 'b2a1a823c9b99dbb482eb0a079999c42f4d690b34d3ba32ed77dcae3b01e44fd'
SHA_131 = 'ae6d5c5e3878636defae7a38cf770ba139678d2881201eca3c31f71f13e96d07'
SHA_130 = '8bd7822ed13b353fed99ca034db77af4a419534f30a9e9c8423f7df0a85a6048'
SHA_1239 = '7530fabd59be3a4374812785f728dbd112b131a94e8595f79e0542a41e41f6f6'
SHA_1240 = '5f229e7d3bf9a9dee1e51744415e3a57f0b5b9ad1f8d2dad95c3386cbccdb3bc'
SHA_1238 = '6c08ad7193341394e445b895bb468a602376061469702b41335347aab21c7df8'
SHA_1237 = '1ae8cfddf9eb3280a09f150719af2c2ec1f1369f3b7a7728b4b40e2ab568537f'
SHA_120 = '77e8eeea0069b32af4c8059260410b0ff37ffd0316fc29665e8be0e376917b23'
SHA_110 = '137c0ea43c1011176d5511fbc7419668482080625a923aaf0ba99e1cc1e8814b'
MANIFEST_FEATURES = framework_read.manifest_features((PAYLOAD / 'manifest.lua').read_bytes())


def real_reader(profile_dir, expected=None):
    return framework_read.run({'profile_dir': profile_dir, 'expected': expected})


@pytest.fixture(scope='module')
def examples_response(tmp_path_factory):
    """The real reader over the bundled starter files with every job in the profile."""
    profile = tmp_path_factory.mktemp('examples') / 'p'
    shutil.copytree(ROOT / 'gearswap' / 'examples', profile)
    (profile / 'Profile.lua').write_text(
        "return {kind='profile',schema=1,profile_id='examples_120',character='Testchar',server=28,"
        f"created_by='nexus',framework_version='1.2.0',jobs={{{','.join(repr(j) for j in ALL_JOBS)}}}}}",
        encoding='utf-8')
    response = real_reader(str(profile))['response']
    assert response['ok'], response['diagnostics']
    return response


@pytest.fixture
def tier2(tmp_path):
    """Nova's 1.2.0 tier2 fixture (COR, RDM, a stale SMN entry) installed the way the app installs a profile."""
    source = tmp_path / 'source'
    (source / 'Sets').mkdir(parents=True)
    for name in ('Equipment.lua', 'Hotkeys.lua', 'Settings.lua', 'Sets/COR.lua', 'Sets/RDM.lua'):
        shutil.copyfile(TIER2 / name, source / name)
    windower = tmp_path / 'Windower4'
    (windower / 'addons' / 'GearSwap' / 'data').mkdir(parents=True)
    roaming, app = tmp_path / 'roaming', tmp_path / 'app'
    roaming.mkdir()
    framework_install.install(str(windower), str(app), profile_id='tier2', character='Fictional', server=123,
                              jobs=('COR', 'RDM'), source_dir=str(source), appdata=str(roaming),
                              read_profile=real_reader)
    profile_dir = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerProfiles' / 'tier2'
    shutil.copyfile(TIER2 / 'Settings.lua', profile_dir / 'Settings.lua')       # keeps the stale SMN entry
    profile = SimpleNamespace(profile_id='tier2', character='Fictional', profile_dir=str(profile_dir),
                              jobs=('COR', 'RDM'))
    return SimpleNamespace(windower=windower, app=app, profile=profile, path=profile_dir / 'Settings.lua',
                           journal=str(tmp_path / 'journal'))


# ---- the bundled payload is the trusted 1.2.0 ---------------------------------------------------------------

def test_the_bundled_manifest_is_the_trusted_120_and_110_is_a_known_prior():
    assert hashlib.sha256((PAYLOAD / 'manifest.lua').read_bytes()).hexdigest() == SHA_149
    assert framework_install.TRUSTED_MANIFESTS == {'1.4.9': SHA_149}
    assert framework_install.PRIOR_MANIFESTS[SHA_147] == '1.4.7'
    assert framework_install.PRIOR_MANIFESTS[SHA_143] == '1.4.3'
    assert framework_install.PRIOR_MANIFESTS[SHA_142] == '1.4.2'
    assert framework_install.PRIOR_MANIFESTS[SHA_141] == '1.4.1'
    assert framework_install.PRIOR_MANIFESTS[SHA_133] == '1.3.3'
    assert framework_install.PRIOR_MANIFESTS[SHA_132] == '1.3.2'
    assert framework_install.PRIOR_MANIFESTS[SHA_1240] == '1.2.40'
    assert framework_install.PRIOR_MANIFESTS[SHA_131] == '1.3.1'
    assert framework_install.PRIOR_MANIFESTS[SHA_130] == '1.3.0'
    assert framework_install.PRIOR_MANIFESTS[SHA_1239] == '1.2.39'
    assert framework_install.PRIOR_MANIFESTS[SHA_1238] == '1.2.38'
    assert framework_install.PRIOR_MANIFESTS[SHA_1237] == '1.2.37'
    assert framework_install.PRIOR_MANIFESTS[SHA_1235] == '1.2.35'
    assert framework_install.PRIOR_MANIFESTS[SHA_1232] == '1.2.32'
    assert framework_install.PRIOR_MANIFESTS[SHA_1231] == '1.2.31'
    assert framework_install.PRIOR_MANIFESTS[SHA_1230] == '1.2.30'
    assert framework_install.PRIOR_MANIFESTS[SHA_1228] == '1.2.28'
    assert framework_install.PRIOR_MANIFESTS[SHA_1227] == '1.2.27'
    assert framework_install.PRIOR_MANIFESTS[SHA_1226] == '1.2.26'
    assert framework_install.PRIOR_MANIFESTS[SHA_1225] == '1.2.25'
    assert framework_install.PRIOR_MANIFESTS[SHA_1224] == '1.2.24'
    assert framework_install.PRIOR_MANIFESTS[SHA_1223] == '1.2.23'
    assert framework_install.PRIOR_MANIFESTS[SHA_1222] == '1.2.22'
    assert framework_install.PRIOR_MANIFESTS[SHA_1221] == '1.2.21'
    assert framework_install.PRIOR_MANIFESTS[SHA_1220] == '1.2.20'
    assert framework_install.PRIOR_MANIFESTS[SHA_1219] == '1.2.19'
    assert framework_install.PRIOR_MANIFESTS[SHA_1211] == '1.2.11'
    assert framework_install.PRIOR_MANIFESTS[SHA_1210] == '1.2.10'
    assert framework_install.PRIOR_MANIFESTS[SHA_129] == '1.2.9'
    assert framework_install.PRIOR_MANIFESTS[SHA_128] == '1.2.8'
    assert framework_install.PRIOR_MANIFESTS[SHA_127] == '1.2.7'
    assert framework_install.PRIOR_MANIFESTS[SHA_126] == '1.2.6'
    assert framework_install.PRIOR_MANIFESTS[SHA_125] == '1.2.5'
    assert framework_install.PRIOR_MANIFESTS[SHA_124] == '1.2.4'
    assert framework_install.PRIOR_MANIFESTS[SHA_123] == '1.2.3'
    assert framework_install.PRIOR_MANIFESTS[SHA_121] == '1.2.1'
    assert framework_install.PRIOR_MANIFESTS[SHA_120] == '1.2.0'
    assert framework_install.PRIOR_MANIFESTS[SHA_110] == '1.1.0'
    manifest = framework_install.verify_payload()
    assert manifest.framework_version == '1.4.9'
    assert (PAYLOAD / 'core' / 'tier2.lua').is_file()


def test_the_120_manifest_declares_44_features_with_the_job_gates():
    features = MANIFEST_FEATURES
    assert len(features) == 51, sorted(features)
    for job in ALL_JOBS:
        assert job.lower() in features, job                     # each job's own record is gated by its lowercase ID
    assert {'enchantment', 'dw_receiver', 'required_gear', 'aftermath', 'weakness', 'cp'} <= features


# ---- real reader shapes (Nova's Step 3 handoff numbers) ------------------------------------------------------

def test_the_real_reader_projects_44_shared_and_102_job_rows(examples_response):
    response = examples_response
    assert response['response_version'] == 2
    assert len(response['settings_schema']) == 46
    assert sum(len(response['jobs'][job].get('settings_schema', ())) for job in ALL_JOBS) == 188
    for job in ALL_JOBS:
        paths = {tuple(row['path']) for row in response['jobs'][job]['settings_schema']}
        assert {('features', 'aftermath', 'enabled'), ('features', 'aftermath', 'weapon_ids')} <= paths, job


def test_the_app_reads_the_real_schema_as_a_v14_view(examples_response):
    view = se.settings_view(examples_response)
    assert not view.legacy
    shared = view.shared_schema
    assert shared[('dw_receiver', 'source')]['values'] == ['Off', 'GearInfo', 'HasteInfo']
    assert shared[('dw_receiver', 'source')]['source'] == 'reader'
    assert shared[('enchantment', 'allowed_items')]['kind'] == 'id_list'
    assert shared[('required_gear', 'allow_weapon_swap')]['kind'] == 'bool'
    assert set(view.protection_schema) == {('ammo_guard',), ('buff_cancel',), ('buff_cancel', 'monomi'),
                                           ('crisis_defense',), ('doom_hold',)}
    assert len(shared) + len(view.protection_schema) == 46
    assert set(view.job_schemas['RDM']) == {('aftermath', 'enabled'), ('aftermath', 'weapon_ids'),
                                            ('rdm', 'buff_weapon_tp_ceiling'), ('rdm', 'enfeeble_timers'),
                                            ('rdm', 'enspell_tp_ceiling'), ('rdm', 'instant_precise_gear'),
                                            ('rdm', 'latent_refresh_mpp'), ('rdm', 'quick_magic'),
                                            ('rdm', 'self_phalanx_upgrade'), ('emergency_hp_ws', 'enabled'),
                                            ('emergency_hp_ws', 'hpp')}
    assert ('cor', 'roll_tp_ceiling') in view.job_schemas['COR']
    assert ('run', 'embolden_hold') in view.job_schemas['RUN']
    assert ('nin', 'day_movement') in view.job_schemas['NIN']
    assert ('smn', 'pet_gear_timeout') in view.job_schemas['SMN']
    assert ('bst', 'ready_tp_bonus_below') in view.job_schemas['BST']
    assert ('sch', 'klimaform_weather_only') in view.job_schemas['SCH']
    assert ('blu', 'unbridled_notice') in view.job_schemas['BLU']


def test_real_mode_axes_cover_cor_rolls_and_weapon_styles(examples_response):
    jobs = examples_response['jobs']
    assert jobs['COR']['mode_order']['RollMode'] == ['Adaptive', 'PreserveTP', 'AllowSwap']
    assert jobs['COR']['mode_defaults']['RollMode'] == 'Adaptive'
    assert jobs['DRK']['mode_order']['Weapon'] == ['Scythe', 'Greatsword']
    assert jobs['SAM']['mode_order']['Weapon'] == ['Masamune', 'Dojikiri']
    view = se.settings_view(examples_response)
    assert view.mode_order['COR']['RollMode'][0] == 'Adaptive'


def test_the_real_reader_marks_effect_sets_sparse(examples_response):
    jobs = examples_response['jobs']
    sparse = {tuple(d['path']) for d in jobs['RDM']['destinations'] if d.get('sparse')}
    full = {tuple(d['path']) for d in jobs['RDM']['destinations'] if not d.get('sparse')}
    assert ('utility', 'Doom') in sparse
    assert ('idle',) in full or any(p[0] == 'idle' for p in full)


# ---- staged guide rows activate with 1.2.0 -------------------------------------------------------------------

def test_the_staged_120_guide_rows_are_active_with_the_bundled_framework():
    assert gd.bundled_framework_version() == '1.4.9'
    assert gd.staged_active()
    routes = gd.load_routes()
    assert routes['RNG']['nexus:rng:preshot-gastraphetes-f1'].path == ('precast', 'RA', 'Gastraphetes', 'Flurry1')
    assert routes == gd.load_routes(staged=True)


# ---- real Settings.lua save on Nova's tier2 fixture ----------------------------------------------------------

def test_tier2_reads_its_values_and_reports_the_stale_smn_entry(tier2):
    response = real_reader(tier2.profile.profile_dir)['response']
    assert response['ok'], response['diagnostics']
    assert response['stale_settings_jobs'] == ['SMN']
    assert response['features']['dw_receiver']['source'] == 'HasteInfo'
    assert response['jobs']['COR']['default_modes'] == {'RollMode': 'Adaptive', 'DWTier': 'Auto'}
    view = se.settings_view(response)
    assert view.stale_jobs == ['SMN']
    assert view.default_modes['COR'] == {'RollMode': 'Adaptive', 'DWTier': 'Auto'}


def test_a_schema_driven_save_is_validated_and_read_back_by_the_real_reader(tier2):
    before = tier2.path.read_bytes()
    features = MANIFEST_FEATURES
    result = se.plan_settings_edits(
        tier2.profile,
        [E('feature', ('dw_receiver', 'source'), 'GearInfo'),
         E('job_feature', ('rdm', 'enspell_tp_ceiling'), 800, 'RDM'),
         E('job_feature', ('cor', 'roll_tp_ceiling'), 500, 'COR'),
         E('default_mode', ('RollMode',), 'PreserveTP', 'COR')],
        install_dir=str(tier2.app), windower_dir=str(tier2.windower), server=123, features=features,
        reader=real_reader)
    assert isinstance(result, se.SettingsEditPlan), result
    labels = {c.label: (c.before, c.after) for c in result.changes}
    assert labels['features.dw_receiver.source'] == ('HasteInfo', 'GearInfo')
    assert labels['RDM features.rdm.enspell_tp_ceiling'] == ('500', '800')
    assert labels['COR default RollMode'] == ('Adaptive', 'PreserveTP')
    assert b'SMN = {lockstyle = 999' in result.candidate          # the stale entry is never written to
    se.commit_settings_edit(result, tier2.journal, reader=real_reader)
    after = real_reader(tier2.profile.profile_dir)['response']
    assert after['ok'], after['diagnostics']
    assert after['features']['dw_receiver']['source'] == 'GearInfo'
    assert after['jobs']['RDM']['features']['rdm']['enspell_tp_ceiling'] == 800
    assert after['jobs']['COR']['features']['cor']['roll_tp_ceiling'] == 500
    assert after['jobs']['COR']['default_modes']['RollMode'] == 'PreserveTP'
    assert after['stale_settings_jobs'] == ['SMN']
    assert tier2.path.read_bytes() != before


def test_a_value_outside_the_real_schema_is_refused(tier2):
    features = MANIFEST_FEATURES
    before = tier2.path.read_bytes()
    result = se.plan_settings_edits(tier2.profile, [E('default_mode', ('RollMode',), 'Forever', 'COR')],
                                    install_dir=str(tier2.app), windower_dir=str(tier2.windower), server=123,
                                    features=features, reader=real_reader)
    assert isinstance(result, se.Refusal) and 'Adaptive' in result.reason, result
    stale = se.plan_settings_edits(tier2.profile, [E('job_feature', ('smn', 'pet_gear_timeout'), 5, 'SMN')],
                                   install_dir=str(tier2.app), windower_dir=str(tier2.windower), server=123,
                                   features=features, reader=real_reader)
    assert isinstance(stale, se.Refusal), stale
    assert tier2.path.read_bytes() == before


def test_emergency_hp_ws_saves_per_job_with_the_real_reader(tier2):
    options = dict(install_dir=str(tier2.app), windower_dir=str(tier2.windower), server=123, reader=real_reader)
    enabled, hpp = ('emergency_hp_ws', 'enabled'), ('emergency_hp_ws', 'hpp')
    edits = [E('job_feature', enabled, True, 'RDM'), E('job_feature', hpp, 42, 'RDM'),
             E('job_feature', hpp, 60, 'COR')]
    old = se.plan_settings_edits(tier2.profile, edits, features=MANIFEST_FEATURES - {'emergency_hp_ws'}, **options)
    assert isinstance(old, se.Refusal) and 'Update' in old.reason
    invalid = se.plan_settings_edits(tier2.profile, [E('job_feature', hpp, 0, 'RDM')],
                                    features=MANIFEST_FEATURES, **options)
    assert isinstance(invalid, se.Refusal)
    plan = se.plan_settings_edits(tier2.profile, edits, features=MANIFEST_FEATURES, **options)
    assert isinstance(plan, se.SettingsEditPlan), plan
    assert plan.candidate.startswith(b'return {')
    assert b'emergency_hp_ws = {enabled = true, hpp = 42}' in plan.candidate
    assert b'emergency_hp_ws = {hpp = 60}' in plan.candidate
    se.commit_settings_edit(plan, tier2.journal, reader=real_reader)

    replacement = se.plan_settings_edits(tier2.profile, [E('job_feature', hpp, 45, 'RDM')],
                                         features=MANIFEST_FEATURES, **options)
    assert isinstance(replacement, se.SettingsEditPlan), replacement
    assert replacement.candidate == plan.candidate.replace(b'enabled = true, hpp = 42', b'enabled = true, hpp = 45')
    se.commit_settings_edit(replacement, tier2.journal, reader=real_reader)
    jobs = real_reader(tier2.profile.profile_dir)['response']['jobs']
    assert jobs['RDM']['features']['emergency_hp_ws'] == {'enabled': True, 'hpp': 45}
    assert jobs['COR']['features']['emergency_hp_ws'] == {'enabled': False, 'hpp': 60}


def test_custom_mode_round_trip_preserves_sets_and_unrelated_settings(tier2):
    opts = dict(install_dir=str(tier2.app), windower_dir=str(tier2.windower), server=123,
                features=MANIFEST_FEATURES, reader=real_reader)
    profile = tier2.profile
    before = tier2.path.read_bytes()
    sets = tier2.path.parent / 'Sets' / 'COR.lua'
    set_bytes = sets.read_bytes().replace(b'    definitions = {', b"""    definitions = {
        odyssey = {path = {'idle','Odyssey'}, slots = {head = {ref = 'head'}}},""")
    sets.write_bytes(set_bytes)

    def commit(plan):
        assert isinstance(plan, se.SettingsEditPlan), plan
        se.commit_settings_edit(plan, tier2.journal, reader=real_reader)
        assert tier2.path.read_bytes() == plan.candidate
        assert sets.read_bytes() == set_bytes
        job = real_reader(profile.profile_dir)['response']['jobs']['COR']
        return job

    added = se.plan_add_custom_mode(profile, 'COR', 'Idle', 'Odyssey', **opts)
    assert isinstance(added, se.SettingsEditPlan), added
    assert b"custom_modes = {Idle = {'Odyssey'}}" in added.candidate
    assert b'SMN = {lockstyle = 999' in added.candidate
    assert b"default_modes = {RollMode = 'Adaptive', DWTier = 'Auto'}" in added.candidate
    assert b'dw_receiver = {source = \'HasteInfo\', timeout = 5}' in added.candidate
    assert before != added.candidate
    job = commit(added)
    assert job['mode_order']['Idle'][-1] == 'Odyssey'
    assert job['custom_mode_destinations'] == [
        {'family': 'Idle', 'value': 'Odyssey', 'state': 'custom', 'path': ['idle', 'Odyssey'],
         'definition_id': 'odyssey'}]
    commit(se.plan_settings_edits(profile, [E('default_mode', ('Idle',), 'Odyssey', 'COR')], **opts))
    job = commit(se.plan_remove_custom_mode(profile, 'COR', 'Idle', 'Odyssey', **opts))
    assert 'Odyssey' not in job['mode_order']['Idle']
    assert 'Idle' not in job['default_modes']
    assert job['custom_mode_destinations'][0]['state'] == 'removed'
    assert job['custom_mode_destinations'][0]['definition_id'] == 'odyssey'
    assert isinstance(se.plan_add_custom_mode(profile, 'COR', 'Idle', 'odyssey', **opts), se.Refusal)
    job = commit(se.plan_restore_custom_mode(profile, 'COR', 'Idle', 'Odyssey', **opts))
    assert job['mode_order']['Idle'][-1] == 'Odyssey'
    assert job['custom_mode_destinations'][0]['state'] == 'custom'


def test_custom_mode_validation_and_old_framework_gate(tier2):
    opts = dict(install_dir=str(tier2.app), windower_dir=str(tier2.windower), server=123,
                features=MANIFEST_FEATURES, reader=real_reader)
    original = tier2.path.read_bytes()
    for family,name in [('Idle','normal'), ('Idle','1st'), ('Idle','Bad Name'), ('Idle','a'*17), ('Fake','A')]:
        assert isinstance(se.plan_add_custom_mode(tier2.profile, 'COR', family, name, **opts), se.Refusal)
    old = dict(opts, features=MANIFEST_FEATURES-{'custom_modes'})
    assert isinstance(se.plan_add_custom_mode(tier2.profile, 'COR', 'Idle', 'Custom', **old), se.Refusal)
    assert tier2.path.read_bytes() == original
    full = original.replace(b'COR = {', b"COR = {custom_modes={Idle={'A','B','C','D','E','F','G','H'}},")
    tier2.path.write_bytes(full)
    denied = se.plan_add_custom_mode(tier2.profile, 'COR', 'Idle', 'Custom', **opts)
    assert isinstance(denied, se.Refusal) and '8' in denied.reason
    assert tier2.path.read_bytes() == full


def test_saving_th_tag_ttl_on_a_pre_110_profile_without_features_block(tier2):
    """LC-20 regression: a pre-1.1.0 Settings.lua without shared.features must preserve 1.2.0 leaf th.tag_ttl."""
    tier2.path.write_text("return { schema = 1, kind = 'settings', shared = {}, jobs = {} }\n", encoding='utf-8')
    result = se.plan_settings_edits(
        tier2.profile,
        [E('feature', ('th', 'tag_ttl'), 178)],
        install_dir=str(tier2.app), windower_dir=str(tier2.windower), server=123,
        features=MANIFEST_FEATURES, reader=real_reader)
    assert isinstance(result, se.SettingsEditPlan), result
    se.commit_settings_edit(result, tier2.journal, reader=real_reader)
    after = real_reader(tier2.profile.profile_dir)['response']
    assert after['ok'], after['diagnostics']
    assert after['features']['th']['tag_ttl'] == 178
