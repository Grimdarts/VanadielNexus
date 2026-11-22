"""B1 managed_read: the trusted bundled reader over Nova's fictional rdm_slice1 profile."""
import base64
import hashlib
import json
import shutil
from pathlib import Path

import pytest

pytest.importorskip('lupa')

from vanadiel_nexus.core import framework_read  # noqa: E402

FIXTURE = Path(__file__).resolve().parents[2] / 'gearswap' / 'tests' / 'fixtures' / 'rdm_slice1'
V2_VECTOR = FIXTURE.parent / 'reader_v2.json'
FILES = ('Profile.lua', 'Equipment.lua', 'Settings.lua', 'Hotkeys.lua', 'Sets/RDM.lua')


@pytest.fixture
def profile(tmp_path):
    target = tmp_path / 'profile'
    for name in FILES:
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(FIXTURE / name, target / name)
    return target


def test_payload_is_the_repo_player_system_in_dev():
    assert Path(framework_read.payload_dir()) == FIXTURE.parents[2] / 'PlayerSystem'
    assert (Path(framework_read.payload_dir()) / 'core' / 'managed_data.lua').is_file()


def test_reads_the_fixture_as_json_shaped_response(profile):
    result = framework_read.run({'profile_dir': str(profile)})
    response = result['response']
    assert response['ok'], response['diagnostics']
    assert response['response_version'] == 2 and framework_read.check_version(response) == ''
    assert response['profile']['jobs'] == ['RDM'] and response['profile']['character'] == 'Fictionalred'
    rdm = response['jobs']['RDM']
    cure = rdm['definitions']['cure']
    assert len(cure['slots']) == 16
    assert cure['slots']['body']['state'] == 'set_here' and cure['slots']['head']['state'] == 'inherited'
    assert cure['slots']['neck']['state'] == 'omitted' and cure['slots']['sub']['state'] == 'unequip'
    assert rdm['layers'] == [{'action': 'cure_light_day_weather', 'definition_ids': ['cure', 'lightCure']}]
    assert isinstance(cure['path'], list) and isinstance(cure['bases'], list)
    records = response['catalog']['records']
    assert records['lightSash']['item']['augments'] == []          # explicit empty stays []
    assert 'augments' not in cure['slots']['head']['item']             # a bare name: absent stays absent
    json.dumps(response)                                            # plain data all the way down
    assert set(result['files']) == set(FILES)
    assert result['files']['Sets/RDM.lua'] == hashlib.sha256((FIXTURE / 'Sets/RDM.lua').read_bytes()).hexdigest()


def test_spans_slice_the_original_bytes_including_bom_and_crlf(profile):
    response = framework_read.run({'profile_dir': str(profile)})['response']
    target = response['jobs']['RDM']['edit_targets']['cure']['slots']['body']['value_span']
    raw = (profile / target['file']).read_bytes()
    value = raw[target['start'] - 1:target['finish'] - 1]
    assert value and b'\n' not in value


def test_expected_identity_mismatch_fails_the_whole_response(profile):
    response = framework_read.run({'profile_dir': str(profile),
                                   'expected': {'profile_id': 'rdm_slice1', 'character': 'Someoneelse',
                                                'server': 123}})['response']
    assert not response['ok'] and 'jobs' not in response and len(response['diagnostics']) == 1


def test_invalid_sets_file_gives_one_located_diagnostic(profile):
    shutil.copyfile(FIXTURE / 'invalid_sets.lua', profile / 'Sets' / 'RDM.lua')
    response = framework_read.run({'profile_dir': str(profile)})['response']
    assert not response['ok'] and 'catalog' not in response
    assert response['diagnostics'][0].get('file') == 'Sets/RDM.lua'


def test_missing_and_oversized_files_fail_before_lua(profile, monkeypatch):
    (profile / 'Profile.lua').unlink()
    response = framework_read.run({'profile_dir': str(profile)})['response']
    assert not response['ok'] and response['diagnostics'][0]['file'] == 'Profile.lua'
    shutil.copyfile(FIXTURE / 'Profile.lua', profile / 'Profile.lua')
    monkeypatch.setattr(framework_read, 'MAX_FILE_BYTES', 10)
    response = framework_read.run({'profile_dir': str(profile)})['response']
    assert not response['ok'] and 'larger than 10 bytes' in response['diagnostics'][0]['message']


def test_a_newer_response_version_is_copy_and_paste_only():
    assert 'not supported' in framework_read.check_version({'response_version': 3})


def test_read_runs_in_the_spawned_worker(profile):
    result = framework_read.read(str(profile), {'profile_id': 'rdm_slice1', 'character': 'Fictionalred',
                                                'server': 123, 'job': 'RDM'}, timeout=30)
    assert result['response']['ok'], result['response']['diagnostics']
    assert result['response']['jobs']['RDM']['definitions']['lightCure']['path']


@pytest.mark.parametrize('name', ['chain', 'path', 'layers', 'aliases', 'bases', 'augments', 'diagnostics'])
def test_a_set_or_record_named_like_a_response_array_stays_a_map(profile, name):
    # Review 2026-11-15: the JSON shaping chose arrays by key name alone, so a set called `chain` came back as [].
    sets = profile / 'Sets' / 'RDM.lua'
    text = sets.read_bytes()
    marker = b'definitions = {'
    assert marker in text
    sets.write_bytes(text.replace(marker, marker + b"\n        " + name.encode() +
                                  b" = { path = {'ws', 'probe'}, slots = {} },", 1))
    equipment = profile / 'Equipment.lua'
    text = equipment.read_bytes()
    marker = b'items = {'
    assert marker in text
    equipment.write_bytes(text.replace(marker, marker + b"\n        " + name.encode() +
                                       b" = { label = 'Probe', name = 'Probe Ring', augments = {'DEX+1'} },", 1))
    response = framework_read.run({'profile_dir': str(profile)})['response']
    assert response['ok'], response['diagnostics']
    rdm = response['jobs']['RDM']
    assert rdm['definitions'][name]['path'] == ['ws', 'probe'] and isinstance(rdm['definitions'][name]['slots'], dict)
    assert isinstance(rdm['edit_targets'][name], dict)
    record = response['catalog']['records'][name]
    assert record['item']['augments'] == ['DEX+1']
    assert isinstance(record['fields']['augments'], dict) and 'start' in record['fields']['augments']


def test_version_check_accepts_v1_and_v2_only():
    assert framework_read.check_version({'response_version': 1}) == ''
    assert framework_read.check_version({'response_version': 2}) == ''
    assert 'not supported' in framework_read.check_version({'response_version': 3})


def _v2_profile(tmp_path, controls=True):
    vector = json.loads(V2_VECTOR.read_text(encoding='utf-8'))
    target = tmp_path / 'v2'
    for name, data in vector['files_base64'].items():
        if name == 'Controls.lua' and not controls:
            continue
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        (target / name).write_bytes(base64.b64decode(data))
    return vector, target


@pytest.mark.parametrize('controls', [True, False])
def test_app_read_matches_vespers_reader_v2_vector(tmp_path, controls):
    """The app's own path (bundled modules, JSON shaping) gives the per-job revisions pinned in reader_v2.json."""
    vector, target = _v2_profile(tmp_path, controls)
    result = framework_read.run({'profile_dir': str(target)})
    response = result['response']
    assert response['ok'], response['diagnostics']
    assert response['response_version'] == 2
    key = 'controls_present' if controls else 'controls_absent'
    assert {job: dto['revision'] for job, dto in response['jobs'].items()} == vector['revisions'][key]
    assert ('Controls.lua' in result['files']) is controls and ('controls' in response) is controls
    assert response['jobs']['WHM']['protections']['protected_ammo'] == []
    if controls:
        layout = response['controls']['jobs']['RDM']
        assert layout['all']['pages']['M1']['keys']['10']['action']['args'] == ['Cure IV']
    json.dumps(response)


def test_v2_destinations_and_insertion_targets_reach_the_app(tmp_path):
    vector, target = _v2_profile(tmp_path)
    response = framework_read.run({'profile_dir': str(target)})['response']
    rdm = response['jobs']['RDM']
    case = vector['duplication']
    rows = {tuple(row['path']): row for row in rdm['destinations']}
    occupied = rows[tuple(case['occupied_path'])]
    assert occupied['definition_id'] == case['occupied_id'] and occupied['canonical_path'] == ['legacy', 'Crisis']
    free = rows[tuple(case['free_path'])]
    assert free['family'] == 'utility' and 'definition_id' not in free
    assert rdm['sets_table']['table_span']['file'] == 'Sets/RDM.lua'
    assert response['equipment']['items_table']['table_span']['file'] == 'Equipment.lua'
    base_only = rdm['edit_targets'][case['bases_only_id']]
    assert 'slots_table' not in base_only and base_only['slots_table_create'] and base_only['bases_span']
