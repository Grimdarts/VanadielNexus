"""Unit tests for Controls.lua AST-span editor, manifest capability gate, tombstones, and Apply Now."""
import json
from pathlib import Path

import pytest

pytest.importorskip('lupa')

from vanadiel_nexus.core import controls_edit as ce, framework_install, framework_read, hotkey_profile as hp  # noqa: E402
from vanadiel_nexus.core.framework_edit import Refusal  # noqa: E402

FIXTURE = Path(__file__).resolve().parents[2] / 'gearswap' / 'tests' / 'fixtures' / 'rdm_slice1'


def reader(profile_dir, expected=None):
    return framework_read.run({'profile_dir': profile_dir, 'expected': expected})


@pytest.fixture
def installed_profile(tmp_path, request):
    job = getattr(request, 'param', 'RDM')
    windower = tmp_path / 'Windower4'
    (windower / 'addons' / 'GearSwap' / 'data').mkdir(parents=True)
    roaming = tmp_path / 'roaming'
    roaming.mkdir()
    app = tmp_path / 'app'
    framework_install.install(
        str(windower), str(app),
        profile_id='rdm_test', character='Testchar', server=28,
        jobs=(job,),
        source_dir=str(FIXTURE if job == 'RDM' else FIXTURE.parents[2] / 'examples'),
        appdata=str(roaming), read_profile=reader,
    )
    profile_dir = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerProfiles' / 'rdm_test'
    return windower, app, profile_dir


def test_enable_controls_file_creates_and_registers_provenance(installed_profile):
    windower, app, profile_dir = installed_profile
    profiles = ce.discover_profiles(str(app), str(windower))
    assert len(profiles) == 1
    assert profiles[0].has_controls is False and profiles[0].has_controls_provenance is False

    created = ce.enable_controls_file(str(windower), str(app), str(profile_dir), reader=reader)
    assert isinstance(created, str) and Path(created).is_file()

    # Refuses second call (never overwrites existing Controls.lua)
    second = ce.enable_controls_file(str(windower), str(app), str(profile_dir), reader=reader)
    assert isinstance(second, Refusal)

    after = ce.discover_profiles(str(app), str(windower))
    assert after[0].has_controls is True and after[0].has_controls_provenance is True


def test_key_copy_and_page_rename_keep_pet_scopes_byte_for_byte(installed_profile, tmp_path):
    windower, app, profile_dir = installed_profile
    ce.enable_controls_file(str(windower), str(app), str(profile_dir), reader=reader)
    profile = ce.discover_profiles(str(app), str(windower))[0]
    path = profile_dir / 'Controls.lua'
    pets = b"""pets = {
          ['Sample Pet'] = { M2 = { [4] = { remove = true } } }, -- keep comment and spacing
          args = { M1 = { [2] = { command = 'ps.help' } } },
        }"""
    path.write_bytes(b"""return {schema=1,kind='controls',jobs={RDM={
        all={M1={[1]={command='ps.help'}}},""" + pets + b"}}}")
    before = reader(str(profile_dir))['response']
    controls = ce.controls_from_response(before)
    copied = controls['jobs']['RDM']['all']['M1'][1]
    key_edit = ce.KeyEdit('sub', 'RDM', 'NIN', 'M3', 5, copied)
    rename = ce.PageNameEdit('all', 'RDM', 'M2', 'Travel')
    plan = ce.plan_controls_edits(profile, [key_edit], install_dir=str(app), windower_dir=str(windower),
                                  server=28, reader=reader, page_names=[rename])
    assert isinstance(plan, ce.ControlsEditPlan), plan
    ce.commit_controls_edit(plan, str(tmp_path / 'journal'), reader=reader)
    assert pets in path.read_bytes()
    after = reader(str(profile_dir))['response']
    assert ce.page_names_from_response(after)['jobs']['RDM']['M2'] == 'Travel'
    assert ce.controls_from_response(after)['jobs']['RDM']['subjobs']['NIN']['M3'][5] == copied
    assert set(after['controls']['jobs']['RDM']['pets']) == {'Sample Pet', 'args'}
    assert after['controls']['jobs']['RDM']['pets']['args']['pages']['M1']['keys']['2']['action']['command'] == 'ps.help'


def test_unpack_round_trips_through_hotkeys_and_controls(installed_profile, tmp_path):
    windower, app, profile_dir = installed_profile
    ce.enable_controls_file(str(windower), str(app), str(profile_dir), reader=reader)
    profile = ce.discover_profiles(str(app), str(windower))[0]
    args = ('Toolbag (Shihe)',)
    entry = hp.HotkeyEntry('ps.unpack', args)
    doc = hp.set_key(hp.read_profile_hotkeys(str(profile_dir)), '%f9', entry)
    kw = dict(install_dir=str(app), windower_dir=str(windower), server=28, reader=reader)
    plan = hp.plan_hotkeys_save(profile, doc, **kw)
    assert isinstance(plan, hp.HotkeysSavePlan), plan
    hp.commit_hotkeys_save(plan, str(tmp_path / 'journal'), reader=reader)
    assert hp.read_profile_hotkeys(str(profile_dir)).shared['%f9'] == entry

    action = {'command': entry.command, 'args': list(args)}
    edit = ce.KeyEdit('shared', 'RDM', 'WHM', 'M1', 1, action)
    plan = ce.plan_controls_edits(profile, [edit], **kw)
    assert isinstance(plan, ce.ControlsEditPlan), plan
    ce.commit_controls_edit(plan, str(tmp_path / 'journal'), reader=reader)
    cmap = ce.controls_from_response(reader(str(profile_dir))['response'])
    saved = cmap['shared']['M1'][1]
    assert (saved['command'], saved['args']) == ('ps.unpack', list(args))


@pytest.mark.parametrize('args', [(), ('Bullet Pouch', '<me>'), ('',), ('Toolbag <me>',), ('Toolbag;input',)])
def test_unpack_refuses_bad_item_arguments(args):
    entry = hp.HotkeyEntry('ps.unpack', args)
    assert hp.validate_entry(entry)
    assert isinstance(ce.validate_and_render_action({'command': entry.command, 'args': args}, scope='shared'),
                      Refusal)


@pytest.mark.parametrize(('installed_profile', 'command'), [
    ('SMN', 'ps.siphon'),
    ('PUP', 'ps.maneuver'),
    ('RUN', 'run.rune.cycle'),
    ('RDM', 'run.rune.cycle'),
], indirect=['installed_profile'])
def test_shortcut_round_trips_without_arguments(installed_profile, command, tmp_path):
    windower, app, profile_dir = installed_profile
    ce.enable_controls_file(str(windower), str(app), str(profile_dir), reader=reader)
    profile = ce.discover_profiles(str(app), str(windower))[0]
    job, = profile.jobs
    sub = 'RUN' if job == 'RDM' else ''
    scope = 'sub' if sub else 'all'
    entry = hp.HotkeyEntry(command)
    kw = dict(install_dir=str(app), windower_dir=str(windower), server=28, reader=reader)
    doc = hp.set_key(hp.read_profile_hotkeys(str(profile_dir)), '%f9', entry, job=job)
    plan = hp.plan_hotkeys_save(profile, doc, **kw)
    assert isinstance(plan, hp.HotkeysSavePlan), plan
    hp.commit_hotkeys_save(plan, str(tmp_path / 'journal'), reader=reader)
    assert hp.read_profile_hotkeys(str(profile_dir)).jobs[job]['%f9'] == entry

    edit = ce.KeyEdit(scope, job, sub, 'M1', 1, {'command': command, 'args': []})
    plan = ce.plan_controls_edits(profile, [edit], **kw)
    assert isinstance(plan, ce.ControlsEditPlan), plan
    ce.commit_controls_edit(plan, str(tmp_path / 'journal'), reader=reader)
    saved_job = ce.controls_from_response(reader(str(profile_dir))['response'])['jobs'][job]
    pages = saved_job['subjobs'][sub] if sub else saved_job['all']
    saved = pages['M1'][1]
    assert (saved['command'], saved['args']) == (command, [])


@pytest.mark.parametrize('command', ['ps.siphon', 'ps.maneuver', 'run.rune.cycle'])
def test_shortcut_refuses_extra_arguments(command):
    entry = hp.HotkeyEntry(command, ('<me>',))
    assert hp.validate_entry(entry)
    assert isinstance(ce.validate_and_render_action({'command': entry.command, 'args': entry.args}, scope='all'),
                      Refusal)


def test_precedence_tombstone_and_override_preview():
    controls = {
        'shared': {'M3': {10: {'command': 'ps.weapon', 'args': ['next'], 'label': 'Weapon Set'}}},
        'jobs': {
            'RUN': {
                'all': {'M3': {10: {'command': 'ps.lock', 'args': ['Defense'], 'label': 'RUN Def'}}},
                'subjobs': {
                    'WAR': {'M3': {10: {'remove': True}}},
                    'NIN': {'M3': {10: {'command': 'ma', 'args': ['Utsusemi: Ichi'], 'label': 'Utsu'}}},
                },
            },
        },
    }
    # Subjob tombstone stops lookup cleanly
    res_war = ce.resolve_controls_key(controls, 'RUN', 'WAR', 'M3', 10)
    assert res_war.is_tombstone is True and res_war.origin == 'subjob'

    # Other subjob inherits Main
    res_sam = ce.resolve_controls_key(controls, 'RUN', 'SAM', 'M3', 10)
    assert res_sam.is_tombstone is False and res_sam.origin == 'job' and res_sam.entry['label'] == 'RUN Def'

    # Unconfigured job inherits Shared
    res_blu = ce.resolve_controls_key(controls, 'BLU', 'WAR', 'M3', 10)
    assert res_blu.origin == 'shared' and res_blu.entry['label'] == 'Weapon Set'

    # Higher-scope override previews
    shared_hits = ce.find_higher_scope_overrides(controls, 'shared', 'RUN', 'M3', 10)
    assert [h.scope_label for h in shared_hits] == ['RUN', 'RUN/NIN', 'RUN/WAR (disabled)']
    main_hits = ce.find_higher_scope_overrides(controls, 'all', 'RUN', 'M3', 10)
    assert [h.scope_label for h in main_hits] == ['RUN/NIN', 'RUN/WAR (disabled)']


def test_read_installed_manifest_addon_ops_parses_literal_shapes_and_fails_closed(installed_profile):
    windower, _app, _profile_dir = installed_profile
    manifest_path = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerSystem' / 'manifest.lua'

    # Bundled 1.0.12 manifest declares all 27 Contract §11 ops (including azuresets.load and homepoint.warp)
    bundled_ops = ce.read_installed_manifest_addon_ops(str(windower))
    assert len(bundled_ops) == 27
    assert {'checkparam.self', 'azuresets.load', 'homepoint.warp'} <= bundled_ops
    assert ce.installed_addon_ops_support(str(windower)) == bundled_ops

    # Pre-1.0.11 manifest without addon_operations -> empty set
    manifest_path.write_text(
        "return {\n"
        "    schema = 1, kind = 'framework_manifest',\n"
        "    framework_version = '1.0.10', reads_schema = {1},\n"
        "    files = { ['core/bootstrap.lua'] = '" + ('0' * 64) + "' },\n"
        "}\n",
        encoding='utf-8',
    )
    assert ce.read_installed_manifest_addon_ops(str(windower)) == set()
    assert ce.installed_addon_ops_support(str(windower)) == set()

    # Array form (with 2-segment and 3-segment §11 IDs)
    manifest_path.write_text(
        "return {\n"
        "    schema = 1, kind = 'framework_manifest',\n"
        "    framework_version = '1.0.11', reads_schema = {1},\n"
        "    addon_operations = {'checkparam.self', 'scoreboard.report.party', 'treasury.lotall'},\n"
        "    files = { ['core/bootstrap.lua'] = '" + ('0' * 64) + "' },\n"
        "}\n",
        encoding='utf-8',
    )
    assert ce.read_installed_manifest_addon_ops(str(windower)) == {
        'checkparam.self', 'scoreboard.report.party', 'treasury.lotall',
    }
    # Response cannot grant ops absent from manifest, and can intersect
    assert ce.installed_addon_ops_support(
        str(windower), {'addon_operations': ['checkparam.self', 'aecho.reload']},
    ) == {'checkparam.self'}

    # Map form with false entry
    manifest_path.write_text(
        "return {\n"
        "    schema = 1, kind = 'framework_manifest',\n"
        "    framework_version = '1.0.11', reads_schema = {1},\n"
        "    addon_operations = { ['parse.report.party'] = true, ['temps.buy'] = false },\n"
        "    files = { ['core/bootstrap.lua'] = '" + ('0' * 64) + "' },\n"
        "}\n",
        encoding='utf-8',
    )
    assert ce.read_installed_manifest_addon_ops(str(windower)) == {'parse.report.party'}

    # Nested controls.addon_operations form
    manifest_path.write_text(
        "return {\n"
        "    schema = 1, kind = 'framework_manifest',\n"
        "    framework_version = '1.0.11', reads_schema = {1},\n"
        "    controls = { addon_operations = {'react.facemob'} },\n"
        "    files = { ['core/bootstrap.lua'] = '" + ('0' * 64) + "' },\n"
        "}\n",
        encoding='utf-8',
    )
    assert ce.read_installed_manifest_addon_ops(str(windower)) == {'react.facemob'}

    # Non-literal / corrupt manifest fails closed without executing Lua
    manifest_path.write_text("os.execute('calc')\nreturn { schema = 1 }", encoding='utf-8')
    assert ce.read_installed_manifest_addon_ops(str(windower)) == set()


def test_validate_and_render_action_enforces_contract_11_rules():
    # Tombstone rules
    assert isinstance(ce.validate_and_render_action({'remove': True}, scope='shared'), Refusal)
    assert ce.validate_and_render_action({'remove': True, 'label': 'ignored'}, scope='all') == '{remove = true}'

    # Unsafe chars rejected
    for bad in ('Cure;echo', 'Cure"IV', 'Cure\nIV', 'Cure\x07IV'):
        assert isinstance(
            ce.validate_and_render_action({'command': 'ma', 'args': [bad]}, scope='all'),
            Refusal,
        )

    # Addon rules: fail closed on None or empty set; reject any target_character; accept 2- and 3-segment IDs
    for empty_ops in (None, set()):
        assert isinstance(
            ce.validate_and_render_action(
                {'command': 'addon', 'args': ['checkparam.self']},
                scope='shared', supported_addon_ops=empty_ops,
            ),
            Refusal,
        )
    for target in ('Altname', '@others', '@all'):
        assert isinstance(
            ce.validate_and_render_action(
                {'command': 'addon', 'args': ['checkparam.self'], 'target_character': target},
                scope='shared', supported_addon_ops={'checkparam.self'},
            ),
            Refusal,
        )
    assert isinstance(
        ce.validate_and_render_action(
            {'command': 'addon', 'args': ['org', 'tidy']},
            scope='shared', supported_addon_ops={'checkparam.self'},
        ),
        Refusal,
    )
    assert isinstance(
        ce.validate_and_render_action(
            {'command': 'addon', 'args': ['aecho.reload']},
            scope='shared', supported_addon_ops={'checkparam.self'},
        ),
        Refusal,
    )
    rendered_2 = ce.validate_and_render_action(
        {'command': 'addon', 'args': ['checkparam.self'], 'label': 'Check Gear Stats'},
        scope='shared', supported_addon_ops={'checkparam.self'},
    )
    assert rendered_2 == "{command = 'addon', args = {'checkparam.self'}, label = 'Check Gear Stats'}"

    rendered_3 = ce.validate_and_render_action(
        {'command': 'addon', 'args': ['scoreboard.report.party'], 'label': 'Report DPS (Party)'},
        scope='shared', supported_addon_ops={'scoreboard.report.party', 'parse.report.party'},
    )
    assert rendered_3 == "{command = 'addon', args = {'scoreboard.report.party'}, label = 'Report DPS (Party)'}"

    # Contract §11 picked operations (1.0.12): 2 args, strict character class, spaces allowed for homepoint only
    rendered_az = ce.validate_and_render_action(
        {'command': 'addon', 'args': ['azuresets.load', 'melee'], 'label': 'BLU: melee'},
        scope='all', supported_addon_ops={'azuresets.load'},
    )
    assert rendered_az == "{command = 'addon', args = {'azuresets.load', 'melee'}, label = 'BLU: melee'}"
    assert isinstance(
        ce.validate_and_render_action(
            {'command': 'addon', 'args': ['azuresets.load', 'bad name']},
            scope='all', supported_addon_ops={'azuresets.load'},
        ),
        Refusal,
    )
    assert isinstance(
        ce.validate_and_render_action(
            {'command': 'addon', 'args': ['azuresets.load']},
            scope='all', supported_addon_ops={'azuresets.load'},
        ),
        Refusal,
    )
    rendered_hp = ce.validate_and_render_action(
        {'command': 'addon', 'args': ['homepoint.warp', "Southern San d'Oria [S] 1"], 'label': "HP: San d'Oria [S] 1"},
        scope='shared', supported_addon_ops={'homepoint.warp'},
    )
    assert rendered_hp == "{command = 'addon', args = {'homepoint.warp', 'Southern San d\\'Oria [S] 1'}, label = 'HP: San d\\'Oria [S] 1'}"
    for bad_hp in ('Port;Jeuno', 'Port"Jeuno', 'A' * 41):
        assert isinstance(
            ce.validate_and_render_action(
                {'command': 'addon', 'args': ['homepoint.warp', bad_hp]},
                scope='shared', supported_addon_ops={'homepoint.warp'},
            ),
            Refusal,
        )


def test_plan_and_commit_preserves_bom_crlf_comments_and_creates_missing_tables(installed_profile, tmp_path):
    windower, app, profile_dir = installed_profile
    ce.enable_controls_file(str(windower), str(app), str(profile_dir), reader=reader)
    controls_path = profile_dir / 'Controls.lua'

    # Replace starter with UTF-8 BOM, CRLF, comments, and an initial shared bind
    bom_crlf = (
        b'\xef\xbb\xbf-- Player G13 bindings\r\n'
        b'return {\r\n'
        b'    kind = "controls",\r\n'
        b'    schema = 1,\r\n'
        b'    shared = {\r\n'
        b'        M3 = {\r\n'
        b'            [1] = { command = "ps.cycle", args = { "Idle" }, label = "Idle" }, -- keep comment\r\n'
        b'            [2] = { command = "ps.lock", args = { "Defense" }, label = "Defense" },\r\n'
        b'        },\r\n'
        b'    },\r\n'
        b'    jobs = {},\r\n'
        b'}\r\n'
    )
    controls_path.write_bytes(bom_crlf)

    prof = ce.discover_profiles(str(app), str(windower))[0]
    edits = [
        # Replace shared M3 [1]
        ce.KeyEdit('shared', 'RDM', 'WHM', 'M3', 1, {'command': 'ps.cycle', 'args': ['Offense'], 'label': 'TP Mode'}),
        # Delete shared M3 [2]
        ce.KeyEdit('shared', 'RDM', 'WHM', 'M3', 2, None),
        # Insert into shared M3 [10]
        ce.KeyEdit('shared', 'RDM', 'WHM', 'M3', 10, {'command': 'ps.weapon', 'args': ['next'], 'label': 'Weapon'}),
        # Create missing RDM -> all -> M1[1] and RDM -> subjobs -> WHM -> M2[1]
        ce.KeyEdit('all', 'RDM', 'WHM', 'M1', 1, {'command': 'ma', 'args': ['Phalanx', '<me>'], 'label': 'Phalanx'}),
        ce.KeyEdit('sub', 'RDM', 'WHM', 'M2', 1, {'command': 'ma', 'args': ['Cure IV', '<stpc>'], 'label': 'Cure IV'}),
    ]
    plan = ce.plan_controls_edits(
        prof, edits, install_dir=str(app), windower_dir=str(windower), server=28, reader=reader,
    )
    assert isinstance(plan, ce.ControlsEditPlan), plan
    assert plan.candidate.startswith(b'\xef\xbb\xbf-- Player G13 bindings\r\n')
    assert b'-- keep comment\r\n' in plan.candidate
    assert b'[2] = ' not in plan.candidate

    commit = ce.commit_controls_edit(plan, str(tmp_path / 'journal'), reader=reader)
    assert controls_path.read_bytes() == plan.candidate
    assert Path(commit.backup).read_bytes() == bom_crlf

    readback = reader(str(profile_dir))['response']
    assert readback['ok'] is True
    cmap = ce.controls_from_response(readback)
    assert cmap['shared']['M3'][1]['label'] == 'TP Mode'
    assert 2 not in cmap['shared']['M3']
    assert cmap['shared']['M3'][10]['command'] == 'ps.weapon'
    assert cmap['jobs']['RDM']['all']['M1'][1]['args'] == ['Phalanx', '<me>']
    assert cmap['jobs']['RDM']['subjobs']['WHM']['M2'][1]['args'] == ['Cure IV', '<stpc>']


def test_plan_main_all_with_tombstone_and_d6_clear_subjob_overrides(installed_profile, tmp_path):
    windower, app, profile_dir = installed_profile
    ce.enable_controls_file(str(windower), str(app), str(profile_dir), reader=reader)
    (profile_dir / 'Controls.lua').write_text(
        "return {\n"
        "    kind = 'controls', schema = 1,\n"
        "    shared = { M3 = { [4] = { command = 'ps.lock', args = {'Defense'}, label = 'Defense' } } },\n"
        "    jobs = {\n"
        "        RDM = {\n"
        "            all = { M1 = { [5] = { command = 'ma', args = {'Haste', '<stpc>'}, label = 'Haste' } } },\n"
        "            subjobs = { WHM = { M1 = { [5] = { command = 'ma', args = {'Cure IV', '<stpc>'}, label = 'Cure4' } } } },\n"
        "        },\n"
        "    },\n"
        "}\n",
        encoding='utf-8',
    )
    prof = ce.discover_profiles(str(app), str(windower))[0]
    edits = [
        # Block inherited shared M3[4] in RDM all
        ce.KeyEdit('all', 'RDM', 'WHM', 'M3', 4, {'remove': True}),
        # Update RDM all M1[5] AND clear WHM override (Contract D6)
        ce.KeyEdit('all', 'RDM', 'WHM', 'M1', 5, {'command': 'ma', 'args': ['Temper', '<me>'], 'label': 'Temper'}),
    ]
    plan = ce.plan_controls_edits(
        prof, edits, install_dir=str(app), windower_dir=str(windower), server=28,
        clear_subjob_overrides=True, reader=reader,
    )
    assert isinstance(plan, ce.ControlsEditPlan), plan
    assert any(h.scope_label == 'RDM/WHM' for h in plan.overrides_warned)
    ce.commit_controls_edit(plan, str(tmp_path / 'journal'), reader=reader)

    cmap = ce.controls_from_response(reader(str(profile_dir))['response'])
    # Tombstone blocks M3[4]
    res_m3 = ce.resolve_controls_key(cmap, 'RDM', 'WHM', 'M3', 4)
    assert res_m3.is_tombstone is True
    # Subjob override was cleared, so RDM/WHM now sees Temper
    res_m1 = ce.resolve_controls_key(cmap, 'RDM', 'WHM', 'M1', 5)
    assert res_m1.entry['label'] == 'Temper' and res_m1.origin == 'job'


def test_addon_op_refused_cleanly_before_framework_support(installed_profile, tmp_path):
    windower, app, profile_dir = installed_profile
    ce.enable_controls_file(str(windower), str(app), str(profile_dir), reader=reader)
    prof = ce.discover_profiles(str(app), str(windower))[0]

    # Bundled 1.0.12 manifest accepts declared 1.0.11 ops and 1.0.12 picked ops cleanly through the real reader
    ok_edit = ce.KeyEdit('shared', 'RDM', 'WHM', 'M3', 20, {'command': 'addon', 'args': ['checkparam.self'], 'label': 'Check Gear Stats'})
    az_edit = ce.KeyEdit('shared', 'RDM', 'WHM', 'M3', 21, {'command': 'addon', 'args': ['azuresets.load', 'melee'], 'label': 'BLU: melee'})
    hp_edit = ce.KeyEdit('shared', 'RDM', 'WHM', 'M3', 22, {'command': 'addon', 'args': ['homepoint.warp', "Southern San d'Oria [S] 1"], 'label': "HP: San d'Oria [S]"})
    ok_plan = ce.plan_controls_edits(
        prof, [ok_edit, az_edit, hp_edit], install_dir=str(app), windower_dir=str(windower), server=28, reader=reader,
    )
    assert isinstance(ok_plan, ce.ControlsEditPlan), ok_plan
    ce.commit_controls_edit(ok_plan, str(tmp_path / 'journal'), reader=reader)
    cmap = ce.controls_from_response(reader(str(profile_dir))['response'])
    assert cmap['shared']['M3'][21]['args'] == ['azuresets.load', 'melee']
    assert cmap['shared']['M3'][22]['args'] == ['homepoint.warp', "Southern San d'Oria [S] 1"]

    # Simulated 1.0.11 manifest (without picked ops) refuses azuresets.load cleanly at the manifest gate
    manifest_path = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerSystem' / 'manifest.lua'
    manifest_path.write_text(
        "return {\n"
        "    schema = 1, kind = 'framework_manifest',\n"
        "    framework_version = '1.0.11', reads_schema = {1},\n"
        "    addon_operations = {'checkparam.self'},\n"
        "    files = { ['core/bootstrap.lua'] = '" + ('0' * 64) + "' },\n"
        "}\n",
        encoding='utf-8',
    )
    picked_refusal = ce.plan_controls_edits(
        prof, [az_edit], install_dir=str(app), windower_dir=str(windower), server=28, reader=reader,
    )
    assert isinstance(picked_refusal, Refusal) and 'manifest' in picked_refusal.reason.lower()

    # Pre-1.0.11 manifest (no addon_operations) refuses all addon ops at the manifest gate before write
    manifest_path.write_text(
        "return {\n"
        "    schema = 1, kind = 'framework_manifest',\n"
        "    framework_version = '1.0.10', reads_schema = {1},\n"
        "    files = { ['core/bootstrap.lua'] = '" + ('0' * 64) + "' },\n"
        "}\n",
        encoding='utf-8',
    )
    refusal = ce.plan_controls_edits(
        prof, [ok_edit], install_dir=str(app), windower_dir=str(windower), server=28, reader=reader,
    )
    assert isinstance(refusal, Refusal) and 'manifest' in refusal.reason.lower()

    # Unknown operation ID still fails closed at reader validation even if forced past manifest gate
    bad_edit = ce.KeyEdit('shared', 'RDM', 'WHM', 'M3', 20, {'command': 'addon', 'args': ['aecho.reload'], 'label': 'Bad'})
    forced = ce.plan_controls_edits(
        prof, [bad_edit], install_dir=str(app), windower_dir=str(windower), server=28,
        supported_addon_ops={'aecho.reload'}, reader=reader,
    )
    assert isinstance(forced, Refusal) and 'addon operation' in forced.reason.lower()


def test_live_state_send_apply_now_and_contract_status_states(tmp_path):
    profile_dir = tmp_path / 'PlayerProfiles' / 'rdm_test'
    (profile_dir / '.live').mkdir(parents=True)
    now = 1795400000.0
    state_file = profile_dir / '.live' / 'state.json'

    def write_live(**overrides):
        payload = {
            'schema': 1, 'kind': 'live_state', 'session_nonce': 'nonce-abc',
            'profile_id': 'rdm_test', 'character': 'Testchar', 'server': 28,
            'main': 'RDM', 'sub': 'WHM', 'active_revision': 'ps-rev-1:' + 'a' * 64,
            'request': None, 'controls': {'page': 'M1', 'labels': {}},
            'seq': 3, 'heartbeat_at': now - 1.0, 'updated_at': now - 1.0,
        }
        payload.update(overrides)
        state_file.write_text(json.dumps(payload), encoding='utf-8')

    # 1. Live matching revision
    write_live()
    live = ce.read_live_state(str(profile_dir), now=now)
    assert live is not None and live.fresh is True
    assert ce.evaluate_apply_status(
        live, profile_id='rdm_test', character='Testchar', server=28,
        main_job='RDM', sub_job='WHM', saved_revision='ps-rev-1:' + 'a' * 64,
    )[0] == 'live'

    # 2. Pending request
    new_rev = 'ps-rev-1:' + 'b' * 64
    write_live(request={'request_no': 4, 'revision': new_rev, 'state': 'pending'})
    live = ce.read_live_state(str(profile_dir), now=now)
    assert ce.evaluate_apply_status(
        live, profile_id='rdm_test', character='Testchar', server=28,
        main_job='RDM', sub_job='WHM', saved_revision=new_rev,
        pending_nonce='nonce-abc', pending_req_no=4,
    ) == ('pending', 'Saved · waiting for the action to finish')

    # 3. Rejected request
    write_live(request={'request_no': 4, 'revision': new_rev, 'state': 'rejected', 'reason': 'no safe moment'})
    live = ce.read_live_state(str(profile_dir), now=now)
    code, msg = ce.evaluate_apply_status(
        live, profile_id='rdm_test', character='Testchar', server=28,
        main_job='RDM', sub_job='WHM', saved_revision=new_rev,
        pending_nonce='nonce-abc', pending_req_no=4,
    )
    assert code == 'rejected' and 'no safe moment' in msg

    # 4. Different job running
    assert ce.evaluate_apply_status(
        live, profile_id='rdm_test', character='Testchar', server=28,
        main_job='BLU', sub_job='WAR', saved_revision=new_rev,
    ) == ('other_job', 'Saved · loads when you next switch to BLU')

    # 5. Stale / closed heartbeat -> offline
    write_live(heartbeat_at=0)
    stale = ce.read_live_state(str(profile_dir), now=now)
    assert stale is not None and stale.fresh is False
    assert ce.evaluate_apply_status(
        stale, profile_id='rdm_test', character='Testchar', server=28,
        main_job='RDM', sub_job='WHM', saved_revision=new_rev,
    ) == ('offline', 'Saved · game not running')

    # 6. send_apply_now strict targeting (multibox safe)
    class FakeBridge:
        def __init__(self):
            self.sent = []
        def sessions(self):
            return [{'character': 'Testchar', 'server': 28}]
        def send_to(self, char, srv, msg):
            self.sent.append((char, srv, msg))
            return char == 'Testchar' and srv == 28

    bridge = FakeBridge()
    assert ce.send_apply_now(bridge, live, request_no=4, sub_id=3, revision=new_rev) is True
    assert bridge.sent == [('Testchar', 28, f'GS|ps apply nonce-abc 4 3 {new_rev}')]


# --- LC-46: M-page names (framework 1.2.3) -------------------------------------------------------------------------

def test_validate_page_name_rules():
    assert ce.validate_page_name('  Routes ') == 'Routes'
    assert ce.validate_page_name("Bob's Keys") == "Bob's Keys"
    for bad in ('', '   ', 'x' * 13, 'a;b', 'a"b', 'a\\b', 'Café'):
        assert isinstance(ce.validate_page_name(bad), Refusal), bad


def test_resolve_page_name_job_first_then_shared():
    names = {'shared': {'M1': 'Combat', 'M2': 'Travel'}, 'jobs': {'RDM': {'M2': 'Routes'}}}
    assert ce.resolve_page_name(names, 'rdm', 'M2') == 'Routes'
    assert ce.resolve_page_name(names, 'RDM', 'M1') == 'Combat'
    assert ce.resolve_page_name(names, 'WAR', 'M2') == 'Travel'
    assert ce.resolve_page_name(names, 'WAR', 'M3') == ''


def test_page_names_insert_from_starter_then_replace_and_remove(installed_profile, tmp_path):
    windower, app, profile_dir = installed_profile
    ce.enable_controls_file(str(windower), str(app), str(profile_dir), reader=reader)
    controls_path = profile_dir / 'Controls.lua'
    prof = ce.discover_profiles(str(app), str(windower))[0]

    # 1. Starter file has empty shared/jobs: names go in as new `pages` maps, alongside a key edit in one save.
    plan = ce.plan_controls_edits(
        prof, [ce.KeyEdit('shared', 'RDM', 'WHM', 'M1', 1, {'command': 'ps.help', 'label': 'Help'})],
        install_dir=str(app), windower_dir=str(windower), server=28, reader=reader,
        page_names=[ce.PageNameEdit('shared', '', 'M1', 'Combat'), ce.PageNameEdit('shared', '', 'M2', 'Travel'),
                    ce.PageNameEdit('all', 'rdm', 'M2', "Red's Way")],
    )
    assert isinstance(plan, ce.ControlsEditPlan), plan
    assert {(c.scope_label, c.bank, c.after) for c in plan.changes if c.key == 0} == {
        ('Shared', 'M1', 'Combat'), ('Shared', 'M2', 'Travel'), ('RDM', 'M2', "Red's Way")}
    ce.commit_controls_edit(plan, str(tmp_path / 'journal'), reader=reader)
    resp = reader(str(profile_dir))['response']
    assert resp['ok'] is True
    names = ce.page_names_from_response(resp)
    assert names == {'shared': {'M1': 'Combat', 'M2': 'Travel'}, 'jobs': {'RDM': {'M2': "Red's Way"}}}
    assert ce.controls_from_response(resp)['shared']['M1'][1]['command'] == 'ps.help'

    # 2. Rename one in place, remove the job override (RDM falls back to the shared name), add M3 to the map.
    prof = ce.discover_profiles(str(app), str(windower))[0]
    plan = ce.plan_controls_edits(
        prof, [], install_dir=str(app), windower_dir=str(windower), server=28, reader=reader,
        page_names=[ce.PageNameEdit('shared', '', 'M2', 'Routes'), ce.PageNameEdit('all', 'RDM', 'M2', None),
                    ce.PageNameEdit('shared', '', 'M3', 'Modes')],
    )
    assert isinstance(plan, ce.ControlsEditPlan), plan
    ce.commit_controls_edit(plan, str(tmp_path / 'journal'), reader=reader)
    names = ce.page_names_from_response(reader(str(profile_dir))['response'])
    assert names['shared'] == {'M1': 'Combat', 'M2': 'Routes', 'M3': 'Modes'}
    assert 'RDM' not in names['jobs']
    assert ce.resolve_page_name(names, 'RDM', 'M2') == 'Routes'
    assert b'Combat' in controls_path.read_bytes()


def test_page_name_refusals(installed_profile):
    windower, app, profile_dir = installed_profile
    ce.enable_controls_file(str(windower), str(app), str(profile_dir), reader=reader)
    prof = ce.discover_profiles(str(app), str(windower))[0]
    kwargs = dict(install_dir=str(app), windower_dir=str(windower), server=28, reader=reader)
    assert isinstance(ce.plan_controls_edits(prof, [], **kwargs), Refusal)
    bad = ce.plan_controls_edits(prof, [], page_names=[ce.PageNameEdit('shared', '', 'M1', 'a;b')], **kwargs)
    assert isinstance(bad, Refusal) and ';' in bad.reason
    assert isinstance(ce.plan_controls_edits(prof, [], page_names=[ce.PageNameEdit('sub', 'RDM', 'M1', 'x')], **kwargs),
                      Refusal)
