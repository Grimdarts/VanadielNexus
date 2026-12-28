import base64
import hashlib
import json
from pathlib import Path

import pytest
from lupa.luajit21 import LuaError, lua_type

FRAMEWORK = Path(__file__).resolve().parents[1]
PAYLOAD = FRAMEWORK / 'PlayerSystem'
FIXTURE = FRAMEWORK / 'tests' / 'fixtures' / 'rdm_slice1'


@pytest.fixture
def reader(lua):
    return lua.execute((PAYLOAD / 'core' / 'managed_data.lua').read_bytes())


@pytest.fixture
def options(lua):
    rdm = lua.execute((PAYLOAD / 'jobs' / 'RDM.lua').read_bytes())
    return lua.table_from({b'RDM': rdm[b'options']})


def read(lua, reader, options, sources, expected=None):
    return reader[b'read_profile'](lua.table_from(sources), options, expected)


def source_range(span):
    return slice(span[b'start'] - 1, span[b'finish'] - 1)


def at(sources, span):
    return sources[span[b'file']][source_range(span)]


def replace(sources, span, value):
    file = span[b'file']
    bounds = source_range(span)
    old = sources[file]
    return {**sources, file: old[:bounds.start] + value + old[bounds.stop:]}


def insert(sources, target, value):
    span = target[b'table_span']
    assert at(sources, span).startswith(b'{')
    offset = target[b'after'] - 1
    file = span[b'file']
    old = sources[file]
    separator = target[b'separator'] or b','
    prefix = b'' if target[b'empty'] or target[b'trailing_separator'] else separator
    return {**sources, file: old[:offset] + prefix + value + old[offset:]}


def projection(lua, reader, options, sources):
    result = read(lua, reader, options, sources)
    assert result[b'ok'], result[b'diagnostics'][1][b'message']
    return result


def json_value(value, key=None, parent=None):
    if lua_type(value) == 'table':
        arrays = {'diagnostics', 'jobs_list', 'path', 'bases', 'aliases', 'chain',
                  'augments', 'layers', 'definition_ids', 'destinations', 'canonical_path',
                  'protected_ammo', 'args'}
        if key in arrays and parent not in {'definitions', 'edit_targets', 'records', 'fields'}:
            return [json_value(value[i], parent=key) for i in range(1, len(value) + 1)]
        pairs = ((k.decode() if isinstance(k, bytes) else str(k), v) for k, v in value.items())
        return {k: json_value(v, 'jobs_list' if key == 'profile' and k == 'jobs' else k, key)
                for k, v in pairs}
    return value.decode() if isinstance(value, bytes) else value


def test_reader_states_paths_and_serialization(lua, reader, options, sources):
    result = projection(lua, reader, options, sources)
    assert result[b'response_version'] == 2
    rdm = result[b'jobs'][b'RDM']
    slots = rdm[b'definitions'][b'cure'][b'slots']
    assert len(list(slots)) == 16
    assert {slot: (slots[slot][b'state'], slots[slot][b'origin']) for slot in
            (b'body', b'head', b'neck', b'sub', b'ammo')} == {
        b'body': (b'set_here', b'local'), b'head': (b'inherited', b'inherited'),
        b'neck': (b'omitted', b'local'), b'sub': (b'unequip', b'inherited'),
        b'ammo': (b'not_specified', None),
    }
    assert slots[b'sub'][b'item'] is None
    assert slots[b'head'][b'provenance'][b'defining_set'] == b'healingBase'
    assert list(slots[b'head'][b'provenance'][b'chain'].values()) == [b'cure', b'healingBase']
    assert at(sources, slots[b'head'][b'provenance'][b'span']) == b"'Mendercloth Hood'"
    assert at(sources, slots[b'body'][b'provenance'][b'catalog_span']).startswith(b'{')
    alias = rdm[b'aliases'][1]
    assert list(alias[b'path'].values()) == [b'midcast', b'CureByTier', 1]
    assert alias[b'definition_id'] == b'cure'
    waist = rdm[b'definitions'][b'lightCure'][b'slots'][b'waist']
    assert waist[b'item'][b'bag'] == waist[b'provenance'][b'bag'] == b'Wardrobe 2'
    assert waist[b'item'][b'priority'] == waist[b'provenance'][b'priority'] == 4
    assert waist[b'provenance'][b'record_id'] == b'lightSash'

    dto = json.loads(json.dumps(json_value(result)))
    assert dto['diagnostics'] == []
    assert dto['profile']['jobs'] == ['RDM']
    assert dto['jobs']['RDM']['definitions']['cure']['slots']['body']['item']['augments'] == [
        'Cure potency +7%', 'Healing magic skill +3',
    ]
    assert 'augments' not in dto['jobs']['RDM']['definitions']['cure']['slots']['head']['item']
    assert dto['jobs']['RDM']['definitions']['lightCure']['slots']['waist']['item']['augments'] == []
    assert dto['jobs']['RDM']['edit_targets']['cure']['slots'].keys() == {'body', 'neck', 'ring1', 'ring2'}


def test_light_cure_layers_equal_cure_plus_its_sash(lua, reader, options, sources):
    rdm = json_value(projection(lua, reader, options, sources))['jobs']['RDM']
    assert rdm['layers'] == [{
        'action': 'cure_light_day_weather',
        'definition_ids': ['cure', 'lightCure'],
    }]
    definitions = rdm['definitions']

    def requests(definition_id):
        return {slot: entry for slot, entry in definitions[definition_id]['slots'].items()
                if entry['state'] not in ('omitted', 'not_specified')}

    equipped = {}
    for definition_id in rdm['layers'][0]['definition_ids']:
        equipped.update(requests(definition_id))

    sash = definitions['lightCure']['slots']['waist']
    assert sash['item'] == {'name': 'Dayglass Sash', 'bag': 'Wardrobe 2', 'priority': 4, 'augments': []}
    assert equipped == {**requests('cure'), 'waist': sash}
    assert equipped['sub']['state'] == 'unequip'
    assert equipped['head']['provenance']['defining_set'] == 'healingBase'


@pytest.mark.parametrize(('overlay_path', 'expected_ids'), [
    (b"{'midcast', 'OtherWeather'}", ['cure']),
    (b"{'midcast', 'OtherWeather'}, aliases = {{'midcast', 'Cure', 'LightDayWeather'}}",
     ['cure', 'renamedOverlay']),
])
def test_layers_resolve_declared_paths_and_aliases(lua, reader, options, sources, overlay_path, expected_ids):
    raw = sources[b'Sets/RDM.lua']
    sources[b'Sets/RDM.lua'] = raw.replace(b'lightCure =', b'renamedOverlay =').replace(
        b"{'midcast', 'Cure', 'LightDayWeather'}", overlay_path)
    rdm = json_value(projection(lua, reader, options, sources))['jobs']['RDM']
    assert rdm['layers'][0]['definition_ids'] == expected_ids


def test_slot_alias_replacement_edits_only_ring1(lua, reader, options, sources):
    rdm = projection(lua, reader, options, sources)[b'jobs'][b'RDM']
    edits = rdm[b'edit_targets'][b'cure'][b'slots']
    assert edits[b'left_ring'] is None
    span = edits[b'ring1'][b'value_span']
    assert at(sources, span) == b"'Menderglass Ring'"
    updated = replace(sources, span, b"'Replacement Ring'")
    assert b"left_ring = 'Replacement Ring'" in updated[b'Sets/RDM.lua']
    assert updated[b'Sets/RDM.lua'] == sources[b'Sets/RDM.lua'].replace(
        b"left_ring = 'Menderglass Ring'", b"left_ring = 'Replacement Ring'")
    slots = projection(lua, reader, options, updated)[b'jobs'][b'RDM'][b'definitions'][b'cure'][b'slots']
    assert slots[b'ring1'][b'item'][b'name'] == b'Replacement Ring'
    assert slots[b'ring2'][b'item'][b'name'] == b'Stillwind Ring'


def test_replace_slot_and_insert_override(lua, reader, options, sources):
    result = projection(lua, reader, options, sources)
    rdm = result[b'jobs'][b'RDM']
    edits = rdm[b'edit_targets'][b'cure']
    span = edits[b'slots'][b'body'][b'value_span']
    assert at(sources, span) == b"{ref = 'cureCoat'}"
    assert edits[b'slots'][b'head'] is None
    assert edits[b'slots'][b'body'][b'record_id'] == b'cureCoat'
    updated = replace(sources, span, b"'Fictional Spare Coat'")
    assert updated[b'Sets/RDM.lua'].replace(b"'Fictional Spare Coat'", at(sources, span)) == sources[b'Sets/RDM.lua']
    jobs = projection(lua, reader, options, updated)[b'jobs']
    assert jobs[b'RDM'][b'definitions'][b'cure'][b'slots'][b'body'][b'item'][b'name'] == b'Fictional Spare Coat'
    assert jobs[b'RDM'][b'definitions'][b'idle'][b'slots'][b'body'][b'item'][b'name'] == b'Fableweave Coat'
    assert jobs[b'RDM'][b'aliases'][1][b'definition_id'] == b'cure'

    added = b"\r\n                head = 'Spare Cap',\r\n                feet = 'Spare Shoes',"
    updated = insert(sources, edits[b'slots_table'], added)
    assert updated[b'Sets/RDM.lua'].replace(added, b'') == sources[b'Sets/RDM.lua']
    slots = projection(lua, reader, options, updated)[b'jobs'][b'RDM'][b'definitions'][b'cure'][b'slots']
    assert slots[b'head'][b'state'] == slots[b'feet'][b'state'] == b'set_here'

    base = rdm[b'edit_targets'][b'healingBase'][b'slots'][b'head'][b'value_span']
    updated = replace(sources, base, b"'New Base Cap'")
    definitions = projection(lua, reader, options, updated)[b'jobs'][b'RDM'][b'definitions']
    assert definitions[b'cure'][b'slots'][b'head'][b'item'][b'name'] == b'New Base Cap'
    assert definitions[b'cure'][b'slots'][b'head'][b'state'] == b'inherited'


def test_equipment_add_and_field_spans_preserve_original_bytes(lua, reader, options, sources):
    raw = sources[b'Equipment.lua']
    assert raw.startswith(b'\xef\xbb\xbf')
    assert b'\n' not in raw.replace(b'\r\n', b'')
    catalog = projection(lua, reader, options, sources)[b'catalog']
    coat = catalog[b'records'][b'cureCoat'][b'fields']
    sash = catalog[b'records'][b'lightSash'][b'fields']
    assert set(coat.keys()) == {b'name', b'augments'}
    assert at(sources, coat[b'augments']) == b"{'Cure potency +7%', 'Healing magic skill +3'}"
    assert at(sources, sash[b'augments']) == b'{}'
    assert at(sources, sash[b'bag']) == b"'Wardrobe 2'"
    assert at(sources, sash[b'priority']) == b'2'
    updated = replace(sources, coat[b'name'], b"'Changed Coat'")
    assert updated[b'Equipment.lua'].replace(b"'Changed Coat'", b"'Fableweave Coat'") == raw
    defs = projection(lua, reader, options, updated)[b'jobs'][b'RDM'][b'definitions']
    for key in (b'cure', b'idle'):
        assert defs[key][b'slots'][b'body'][b'item'][b'name'] == b'Changed Coat'
    added = b"\r\n        spare = {label = 'Spare', name = 'Fable Cap'},"
    updated = insert(sources, catalog[b'items_table'], added)
    assert updated[b'Equipment.lua'].replace(added, b'') == raw
    assert projection(lua, reader, options, updated)[b'catalog'][b'records'][b'spare']


def test_catalog_change_projects_consumers_across_all_profile_jobs(lua, reader, options, sources):
    sources[b'Profile.lua'] = sources[b'Profile.lua'].replace(b"{'RDM'}", b"{'RDM', 'RUN'}")
    sources[b'Sets/RUN.lua'] = sources[b'Sets/RDM.lua'].replace(b"job = 'RDM'", b"job = 'RUN'")
    options[b'RUN'] = options[b'RDM']  # A second maintained schema at the reader boundary.
    result = projection(lua, reader, options, sources)
    span = result[b'catalog'][b'records'][b'cureCoat'][b'fields'][b'name']
    updated = replace(sources, span, b"'Shared New Coat'")
    jobs = projection(lua, reader, options, updated)[b'jobs']
    for job in (b'RDM', b'RUN'):
        assert jobs[job][b'definitions'][b'cure'][b'slots'][b'body'][b'item'][b'name'] == b'Shared New Coat'
    del updated[b'Sets/RUN.lua']
    assert not read(lua, reader, options, updated)[b'ok']


def test_insertion_anchor_handles_empty_absent_and_nontrailing_slots(lua, reader, options, sources):
    sets = sources[b'Sets/RDM.lua'].replace(b"slots = {head = 'Swiftspell Hood'}", b'slots = {}')
    sets = sets.replace(b", slots = {main = 'Fableblade'}", b'')
    sources[b'Sets/RDM.lua'] = sets.replace(b"head = 'Stillwind Hood', body", b"head = 'Stillwind Hood'; body")
    targets = projection(lua, reader, options, sources)[b'jobs'][b'RDM'][b'edit_targets']
    assert targets[b'engaged'][b'slots_table'] is None
    empty = targets[b'fastCast'][b'slots_table']
    assert empty[b'empty'] and not empty[b'trailing_separator']
    assert projection(lua, reader, options, insert(sources, empty, b"head = 'New Hood'"))[b'ok']
    idle = targets[b'idle'][b'slots_table']
    assert idle[b'separator'] == b';' and not idle[b'trailing_separator']
    updated = insert(sources, idle, b" feet = 'Spare Shoes'")
    assert b"{ref = 'cureCoat'}; feet = 'Spare Shoes'" in updated[b'Sets/RDM.lua']
    assert projection(lua, reader, options, updated)[b'ok']


@pytest.mark.parametrize(('file', 'before', 'after', 'message'), [
    (b'Profile.lua', b"123", b"'123'", b'expected number'),
    (b'Profile.lua', b"123", b'0', b'positive numeric server ID'),
    (b'Profile.lua', b'rdm_slice1', b'../elsewhere', b'invalid profile folder ID'),
    (b'Profile.lua', b"'RDM'", b"'RDM', 'RDM'", b'duplicate job'),
    (b'Profile.lua', b"'RDM'", b"'RDM', 'RUN'", b'unsupported profile job RUN'),
    (b'Profile.lua', b'1.0.0', b'01.0.0', b'expected semantic version'),
    (b'Profile.lua', b'server =', b'unknown =', b'unknown field'),
    (b'Sets/RDM.lua', b"'cureCoat'", b"'missing'", b'missing catalog reference'),
])
def test_required_file_failures_are_atomic(lua, reader, options, sources, file, before, after, message):
    sources[file] = sources[file].replace(before, after, 1)
    result = read(lua, reader, options, sources)
    assert not result[b'ok']
    assert result[b'jobs'] is None
    diagnostic = result[b'diagnostics'][1]
    assert diagnostic[b'file'] == file
    assert message in diagnostic[b'message']


def test_malformed_fixture_is_only_used_when_substituted(lua, reader, options, sources):
    sources[b'Sets/RDM.lua'] = (FIXTURE / 'invalid_sets.lua').read_bytes()
    result = read(lua, reader, options, sources)
    diagnostic = result[b'diagnostics'][1]
    assert not result[b'ok']
    assert diagnostic[b'file'] == b'Sets/RDM.lua'
    assert diagnostic[b'line'] == 2
    assert diagnostic[b'column'] > 1
    assert b'custom-Lua copy workflow' in diagnostic[b'message']


def test_profile_binding_and_empty_starter(lua, reader, options, sources):
    for file in sources:
        if file != b'Profile.lua':
            sources[file] = (FRAMEWORK / 'examples' / file.decode()).read_bytes()
    binding = lua.table_from({b'profile_id': b'rdm_slice1', b'character': b'Fictionalred',
                              b'server': 123, b'job': b'RDM'})
    starter = read(lua, reader, options, sources, binding)
    assert starter[b'ok']
    assert not list(starter[b'catalog'][b'records'])
    rdm = starter[b'jobs'][b'RDM']
    assert rdm[b'edit_targets'][b'fastCast'][b'slots_table'][b'empty']
    assert all(slot[b'state'] == b'not_specified' for definition in rdm[b'definitions'].values()
               for slot in definition[b'slots'].values())
    binding[b'server'] = 321
    mismatch = read(lua, reader, options, sources, binding)
    assert b'binding mismatch' in mismatch[b'diagnostics'][1][b'message']


@pytest.fixture
def v2_sources(lua, options):
    vector = json.loads((FIXTURE.parent / 'reader_v2.json').read_text(encoding='utf-8'))
    sources = {name.encode(): base64.b64decode(data) for name, data in vector['files_base64'].items()}
    options[b'WHM'] = lua.execute((PAYLOAD / 'jobs' / 'WHM.lua').read_bytes().decode('utf-8'))[b'options']
    return vector, sources


@pytest.mark.parametrize('controls', ['controls_present', 'controls_absent'])
def test_v2_pinned_per_job_revisions(lua, reader, options, v2_sources, controls):
    vector, sources = v2_sources
    if controls == 'controls_absent':
        del sources[b'Controls.lua']
    response = json_value(projection(lua, reader, options, sources))
    assert {job: dto['revision'] for job, dto in response['jobs'].items()} == vector['revisions'][controls]
    assert ('controls' in response) is (controls == 'controls_present')
    assert response['jobs']['WHM']['protections']['protected_ammo'] == []
    assert not response['jobs']['WHM']['protections']['doom_hold']
    assert response['protections']['buff_cancel']['monomi']
    assert response['protections']['doom_hold']
    if controls == 'controls_present':
        layout = response['controls']['jobs']['RDM']
        assert layout['all']['pages']['M1']['keys']['10']['action']['args'] == ['Cure IV']
        assert layout['subjobs']['NIN']['pages']['M1']['keys']['10']['action'] == {'remove': True}


def test_v2_duplication_targets_round_trip(lua, reader, options, v2_sources):
    vector, sources = v2_sources
    result = projection(lua, reader, options, sources)
    rdm = result[b'jobs'][b'RDM']
    destinations = {tuple(row['path']): row for row in json_value(rdm)['destinations']}
    case = vector['duplication']
    occupied = destinations[tuple(case['occupied_path'])]
    assert occupied['definition_id'] == case['occupied_id']
    assert occupied['canonical_path'] == ['legacy', 'Crisis']
    free = destinations[tuple(case['free_path'])]
    assert free['family'] == 'utility' and 'definition_id' not in free
    source = rdm[b'definitions'][case['source_id'].encode()][b'slots']
    assert [source[slot][b'state'] for slot in (b'head', b'neck', b'sub', b'feet')] == [
        b'inherited', b'omitted', b'unequip', b'not_specified']
    assert at(sources, source[b'body'][b'provenance'][b'span']) == b"{ref = 'cureCoat'}"
    assert at(sources, result[b'equipment'][b'items_table'][b'table_span']).startswith(b'{')
    replacement = b"{head='Mendercloth Hood',neck={omit=true},sub={empty=true},body={ref='cureCoat'}}"
    base_only = rdm[b'edit_targets'][b'baseOnly']
    assert base_only[b'slots_table'] is None
    assert at(sources, base_only[b'bases_span']) == b"bases = {'healingBase'}"
    with_slots = insert(sources, base_only[b'slots_table_create'], b'slots=' + replacement)
    with_duplicate = insert(with_slots, projection(lua, reader, options, with_slots)[b'jobs'][b'RDM'][b'sets_table'],
                            b"newDoom={path={'utility','Doom'},slots=" + replacement + b"},")
    final = projection(lua, reader, options, with_duplicate)[b'jobs'][b'RDM']
    assert final[b'definitions'][b'newDoom'][b'slots'][b'body'][b'provenance'][b'record_id'] == b'cureCoat'
    assert final[b'definitions'][b'newDoom'][b'slots'][b'sub'][b'state'] == b'unequip'
    assert final[b'edit_targets'][b'baseOnly'][b'slots_table_create'] is None
    edited = replace(with_duplicate, final[b'edit_targets'][b'baseOnly'][b'bases_span'], b'')
    final = projection(lua, reader, options, edited)[b'jobs'][b'RDM']
    assert not list(final[b'definitions'][b'baseOnly'][b'bases'])
    assert final[b'definitions'][b'baseOnly'][b'slots'][b'waist'][b'state'] == b'not_specified'


def test_manifest_matches_every_payload_byte(reader):
    manifest = PAYLOAD / 'manifest.lua'
    doc = reader[b'parse'](manifest.read_bytes(), b'manifest.lua')
    result = reader[b'manifest'](doc)
    assert result[b'framework_version'] == b'1.4.9'
    assert list(result[b'reads_schema'].values()) == [1]
    hashes = {path.relative_to(PAYLOAD).as_posix().encode(): hashlib.sha256(path.read_bytes()).hexdigest().encode()
              for path in PAYLOAD.rglob('*.lua') if path != manifest}
    assert dict(result[b'files'].items()) == hashes


def test_wave1_jobs_starters_destinations_and_options(lua, reader, options, sources):
    expected_jobs = {
        'RDM': {
            'modes': {b'Enfeebling': b'Potency', b'Burst': b'Off', b'SIRD': b'Off'},
            'commands': (),
            'starter_paths': {(b'idle',), (b'engaged',), (b'precast', b'FC'), (b'midcast', b'Cure'),
                              (b'midcast', b'Cure', b'LightDayWeather')},
        },
        'RUN': {
            'modes': {b'Engaged': b'Tank', b'Casting': b'Normal'},
            'commands': (b'run.rune.use', b'run.rune.select', b'run.rune.apply'),
            'starter_paths': {(b'idle',), (b'idle', b'Defensive'), (b'engaged',), (b'precast', b'FC'),
                              (b'precast', b'WS', b'Dimidiation'), (b'midcast', b'Enmity'), (b'midcast', b'Phalanx')},
        },
        'SCH': {
            'modes': {b'Regen': b'Duration', b'Burst': b'Off'},
            'commands': (b'ps.scholar',),
            'starter_paths': {(b'idle',), (b'engaged',), (b'precast', b'FC'), (b'midcast', b'Cure'),
                              (b'midcast', b'Regen'), (b'midcast', b'Elemental'), (b'midcast', b'Helix')},
        },
        'BLU': {
            'modes': {b'Casting': b'Damage', b'TH': b'Off'},
            'commands': (),
            'starter_paths': {(b'idle',), (b'engaged',), (b'precast', b'FC'),
                              (b'midcast', b'BlueMagic', b'Physical'), (b'midcast', b'BlueMagic', b'Magical'),
                              (b'midcast', b'Cure'), (b'precast', b'WS', b'Savage Blade')},
        },
        'SMN': {
            'modes': {b'Idle': b'Normal', b'Pact': b'Normal'},
            'commands': (),
            'starter_paths': {(b'idle',), (b'idle', b'Perpetuation'), (b'engaged',), (b'precast', b'FC'),
                              (b'precast', b'BP'), (b'pet_midcast', b'Physical'), (b'pet_midcast', b'Magical'),
                              (b'pet_midcast', b'Ward')},
        },
        'GEO': {
            'modes': {b'Idle': b'Normal', b'Burst': b'Off'},
            'commands': (),
            'starter_paths': {(b'idle',), (b'idle', b'Pet'), (b'engaged',), (b'precast', b'FC'),
                              (b'midcast', b'Geomancy'), (b'midcast', b'Indicolure'), (b'midcast', b'Cure'),
                              (b'midcast', b'Elemental')},
        },
        'BRD': {
            'modes': {b'Song': b'Potency'},
            'commands': (),
            'starter_paths': {(b'idle',), (b'engaged',), (b'precast', b'FC'), (b'precast', b'FC', b'Song'),
                              (b'midcast', b'Song'), (b'midcast', b'Song', b'Dummy'), (b'midcast', b'Song', b'Debuff'),
                              (b'precast', b'WS', b'Savage Blade')},
        },
        'COR': {
            'modes': {b'Ranged': b'Normal', b'QD': b'Damage', b'Luzaf': b'On', b'Flurry': b'Auto', b'RollGear': b'Normal'},
            'commands': (),
            'starter_paths': {(b'idle',), (b'engaged',), (b'precast', b'FC'), (b'precast', b'RA'),
                              (b'midcast', b'RA'), (b'precast', b'JA', b'Phantom Roll'),
                              (b'precast', b'JA', b'Quick Draw'), (b'precast', b'WS', b'Leaden Salute')},
        },
        'WHM': {
            'modes': {b'Idle': b'Normal'},
            'commands': (),
            'starter_paths': {(b'idle',), (b'engaged',), (b'precast', b'FC'), (b'midcast', b'Cure'),
                              (b'midcast', b'Curaga'), (b'midcast', b'Cursna'), (b'midcast', b'StatusRemoval'),
                              (b'midcast', b'BarElement')},
        },
        'BLM': {
            'modes': {b'Idle': b'Normal', b'Casting': b'Normal', b'Burst': b'Off'},
            'commands': (),
            'starter_paths': {(b'idle',), (b'idle', b'ManaWall'), (b'engaged',), (b'precast', b'FC'),
                              (b'midcast', b'Elemental'), (b'midcast', b'Elemental', b'MagicBurst'),
                              (b'midcast', b'Death'), (b'midcast', b'DrainAspir')},
        },
    }

    for job, spec in expected_jobs.items():
        job_bytes = job.encode()
        job_mod = lua.execute((PAYLOAD / 'jobs' / f'{job}.lua').read_bytes().decode('utf-8'))
        mod_options = job_mod[b'options']
        options[job_bytes] = mod_options

        for mode_name, default_value in spec['modes'].items():
            assert mode_name in mod_options[b'mode_order']
            assert mod_options[b'mode_defaults'][mode_name] == default_value
        for command_key in spec['commands']:
            assert command_key in mod_options[b'commands']

        job_sources = {
            b'Profile.lua': sources[b'Profile.lua'].replace(b'RDM', job_bytes),
            b'Equipment.lua': (FRAMEWORK / 'examples' / 'Equipment.lua').read_bytes(),
            b'Settings.lua': (FRAMEWORK / 'examples' / 'Settings.lua').read_bytes(),
            b'Hotkeys.lua': (FRAMEWORK / 'examples' / 'Hotkeys.lua').read_bytes(),
            f'Sets/{job}.lua'.encode(): (FRAMEWORK / 'examples' / 'Sets' / f'{job}.lua').read_bytes(),
        }
        binding = lua.table_from({
            b'profile_id': b'rdm_slice1', b'character': b'Fictionalred', b'server': 123, b'job': job_bytes,
        })
        result = read(lua, reader, options, job_sources, binding)
        assert result[b'ok'], f"{job}: {[dict(d.items()) for d in result[b'diagnostics'].values()]}"
        assert result[b'response_version'] == 2
        job_out = result[b'jobs'][job_bytes]
        assert job_out[b'revision'].startswith(b'ps-rev-1:')
        assert job_out[b'sets_table'] is not None

        dest_paths = [tuple(dest[b'path'].values()) for dest in job_out[b'destinations'].values()]
        assert dest_paths
        assert len(dest_paths) == len(set(dest_paths))
        assert (b'utility', b'Doom') in dest_paths

        dest_by_path = {tuple(dest[b'path'].values()): dest for dest in job_out[b'destinations'].values()}
        for starter_path in spec['starter_paths']:
            assert starter_path in dest_by_path
            assert b'definition_id' in dest_by_path[starter_path]

        assert all(
            slot[b'state'] == b'not_specified'
            for definition in job_out[b'definitions'].values()
            for slot in definition[b'slots'].values()
        )



@pytest.mark.parametrize(('job', 'weapon', 'variants'), [
    (b'RUN', b'Epeolatry', (b'Accuracy', b'AccuracyLite', b'AccuracyMid', b'AccuracyFull', b'CappedHaste')),
    (b'BLU', b'Tizona', (b'Accuracy', b'AccuracyLite', b'AccuracyMid', b'AccuracyFull', b'CappedHaste', b'DualWield')),
])
def test_weapon_am3_destinations_are_declared_without_sets(lua, reader, sources, job, weapon, variants):
    sources[b'Profile.lua'] = sources[b'Profile.lua'].replace(b"'RDM'", b"'" + job + b"'")
    sources[b'Sets/' + job + b'.lua'] = b"return {schema=1,kind='sets',job='" + job + b"',definitions={}}"
    options = lua.execute((PAYLOAD / 'jobs' / (job.decode() + '.lua')).read_bytes())[b'options']
    result = read(lua, reader, lua.table_from({job: options}), sources)
    assert result[b'ok']
    destinations = {tuple(row[b'path'].values()): row for row in result[b'jobs'][job][b'destinations'].values()}
    base = (b'engaged', b'Aftermath', weapon, b'AM3')
    for path in [base] + [base + (variant,) for variant in variants]:
        assert destinations[path][b'sparse']
        assert destinations[path][b'definition_id'] is None


@pytest.mark.parametrize(('family', 'paths'), [
    (b'status', [(b'idle', b'Perpetuation', avatar) for avatar in
                 (b'Ifrit', b'Shiva', b'Garuda', b'Titan', b'Ramuh', b'Leviathan', b'Fenrir')]),
    (b'pet', [(b'pet_midcast', b'Magical', b'Ifrit', b'Accuracy')]),
    (b'status', [(b'idle', b'Spirit', name) for name in
                 (b'Air Spirit', b'Fire Spirit', b'Light Spirit')]),
    (b'status', [(b'engaged', b'Perpetuation')] + [
        (b'engaged', b'Perpetuation', role) for role in
        (b'AvatarEngaged', b'Weather', b'Cait Sith', b'Carbuncle', b'Air Spirit', b'Fire Spirit', b'Light Spirit')
    ]),
])
def test_smn_overlay_destinations_are_sparse_without_sets(lua, reader, sources, family, paths):
    sources[b'Profile.lua'] = sources[b'Profile.lua'].replace(b"'RDM'", b"'SMN'")
    sources[b'Sets/SMN.lua'] = b"return {schema=1,kind='sets',job='SMN',definitions={}}"
    options = lua.execute((PAYLOAD / 'jobs' / 'SMN.lua').read_bytes())[b'options']
    result = read(lua, reader, lua.table_from({b'SMN': options}), sources)
    assert result[b'ok']
    destinations = {tuple(row[b'path'].values()): row for row in result[b'jobs'][b'SMN'][b'destinations'].values()}
    for path in paths:
        row = destinations[path]
        assert row[b'sparse'] and row[b'family'] == family
        assert row[b'definition_id'] is None


def test_smn_engaged_perpetuation_mode_accepts_on_as_configured_default(lua, reader, sources):
    sources[b'Profile.lua'] = sources[b'Profile.lua'].replace(b"'RDM'", b"'SMN'")
    sources[b'Sets/SMN.lua'] = b"return {schema=1,kind='sets',job='SMN',definitions={}}"
    sources[b'Settings.lua'] = b"return {schema=1,kind='settings',shared={},jobs={SMN={default_modes={EngagedPerpetuation='On'}}}}"
    options = lua.execute((PAYLOAD / 'jobs' / 'SMN.lua').read_bytes())[b'options']
    result = read(lua, reader, lua.table_from({b'SMN': options}), sources)
    assert result[b'ok']
    assert options[b'mode_defaults'][b'EngagedPerpetuation'] == b'Off'
    assert list(options[b'mode_order'][b'EngagedPerpetuation'].values()) == [b'Off', b'On']


def test_retired_run_epeolatry_definition_remains_readable(lua, reader, sources):
    sources[b'Profile.lua'] = sources[b'Profile.lua'].replace(b"'RDM'", b"'RUN'")
    sources[b'Sets/RUN.lua'] = b"""return {schema=1,kind='sets',job='RUN',definitions={
        legacy={path={'engaged','Aftermath','Epeolatry'},slots={head='Stillwind Hood'}},
        current={path={'engaged','Aftermath','Epeolatry','AM3'},slots={head='Swiftspell Hood'}},
    }}"""
    options = lua.execute((PAYLOAD / 'jobs' / 'RUN.lua').read_bytes())[b'options']
    result = read(lua, reader, lua.table_from({b'RUN': options}), sources)
    assert result[b'ok']
    job = result[b'jobs'][b'RUN']
    retired = (b'engaged', b'Aftermath', b'Epeolatry')
    destinations = {tuple(row[b'path'].values()): row for row in job[b'destinations'].values()}
    assert retired not in destinations
    assert tuple(job[b'definitions'][b'legacy'][b'path'].values()) == retired
    assert job[b'edit_targets'][b'legacy'][b'slots'][b'head'][b'value_span'] is not None
    assert destinations[retired + (b'AM3',)][b'definition_id'] == b'current'


def test_profile_loads_all_declared_destinations_for_all_jobs(lua, reader, sources):
    job_modules = sorted((PAYLOAD / 'jobs').glob('*.lua'))
    assert len(job_modules) == 22
    sources[b'Profile.lua'] = sources[b'Profile.lua'].replace(
        b"'RDM'", ', '.join(json.dumps(module.stem) for module in job_modules).encode()
    )

    options = {}
    expected_paths = {}
    for module in job_modules:
        job = module.stem
        job_key = job.encode()
        config = lua.execute(module.read_bytes())[b'options']
        options[job_key] = config
        paths = [tuple(destination[b'path'].values()) for destination in config[b'destinations'].values()]
        assert paths and len(set(paths)) == len(paths), job
        expected_paths[job_key] = set(paths)

        definitions = []
        for index, path in enumerate(paths, start=1):
            segments = ', '.join(json.dumps(segment.decode(), ensure_ascii=False) for segment in path)
            definitions.append(f'set_{index} = {{path = {{{segments}}}, slots = {{head = {{empty = true}}}}}}')
        sources[f'Sets/{job}.lua'.encode()] = (
            f"return {{schema = 1, kind = 'sets', job = '{job}', definitions = {{"
            + ', '.join(definitions) + '}}'
        ).encode()

    result = read(lua, reader, lua.table_from(options), sources)
    assert result[b'ok'], [dict(row.items()) for row in result[b'diagnostics'].values()]
    assert set(result[b'jobs']) == set(expected_paths)
    for job, paths in expected_paths.items():
        loaded = {
            tuple(destination[b'path'].values())
            for destination in result[b'jobs'][job][b'destinations'].values()
            if destination[b'definition_id'] is not None
        }
        assert loaded == paths, job


@pytest.mark.parametrize(('file', 'sha'), [(b'../escape.lua', b'a' * 64), (b'core/COM1.txt', b'a' * 64),
                                         (b'/root.lua', b'a' * 64), (b'ok.lua', b'z' * 64)])
def test_manifest_rejects_unsafe_paths_or_hashes(reader, file, sha):
    data = (b"return {schema=1, kind='framework_manifest', framework_version='1.0.0', reads_schema={1},"
            b"files={['" + file + b"']='" + sha + b"'}}")
    with pytest.raises(LuaError):
        reader[b'manifest'](reader[b'parse'](data, b'manifest.lua'))


def test_controls_and_hotkeys_accept_follow_targets_and_reject_unsafe_args(lua, reader, options, sources):
    sources[b'Settings.lua'] = (
        b"return { schema = 1, kind = 'settings', shared = { controls = { enabled = true } }, jobs = {} }"
    )
    sources[b'Hotkeys.lua'] = (
        b"return { schema = 1, kind = 'hotkeys', shared = { "
        b"['^f'] = { command = 'follow', args = {'Mainname'}, target_character = '@others' }, "
        b"['!f'] = { command = 'ma', args = {'Cure IV', '<bt>'}, target_character = 'Altbox' } "
        b"}, jobs = {} }"
    )
    sources[b'Controls.lua'] = (
        b"return { kind = 'controls', schema = 1, shared = { M3 = { "
        b"[1] = { command = 'follow', args = {'Mainname'}, target_character = '@all', label = 'Follow Main' }, "
        b"[2] = { command = 'ps.mode', args = {'Idle'}, target_character = '@others' }, "
        b"[3] = { command = 'ma', args = {'Geo-Frailty', '<bt>'}, target_character = 'Altbox' } "
        b"} }, jobs = {} }"
    )
    res = projection(lua, reader, options, sources)
    assert res[b'protections'] is not None
    keys = res[b'controls'][b'shared'][b'pages'][b'M3'][b'keys']
    assert keys[1][b'action'][b'command'] == b'follow'
    assert keys[1][b'action'][b'target_character'] == b'@all'
    assert keys[3][b'action'][b'target_character'] == b'Altbox'

    bad_controls = [
        b"return { kind = 'controls', schema = 1, shared = { M1 = { [1] = { command = 'ma', args = {'Cure;echo'} } } }, jobs = {} }",
        b"return { kind = 'controls', schema = 1, shared = { M1 = { [1] = { command = 'ma', args = {'Cure\"IV'} } } }, jobs = {} }",
        b"return { kind = 'controls', schema = 1, shared = { M1 = { [1] = { command = 'ma', args = {[[Cure\nIV]]} } } }, jobs = {} }",
        b"return { kind = 'controls', schema = 1, shared = { M1 = { [1] = { command = 'ma', args = {'Cure\x07IV'} } } }, jobs = {} }",
        b"return { kind = 'controls', schema = 1, shared = { M1 = { [1] = { command = 'follow', args = {'bad_name'} } } }, jobs = {} }",
        b"return { kind = 'controls', schema = 1, shared = { M1 = { [1] = { command = 'ma', args = {'Cure'}, target_character = 'ab' } } }, jobs = {} }",
        b"return { kind = 'controls', schema = 1, shared = { M1 = { [1] = { command = 'ma', args = {'Cure'}, target_character = '@everyone' } } }, jobs = {} }",
    ]
    for payload in bad_controls:
        bad_sources = {**sources, b'Controls.lua': payload}
        out = read(lua, reader, options, bad_sources)
        assert not out[b'ok']

    bad_hotkeys = (
        b"return { schema = 1, kind = 'hotkeys', shared = { "
        b"['^f'] = { command = 'follow', args = {'Main;bad'} } }, jobs = {} }"
    )
    out = read(lua, reader, options, {**sources, b'Hotkeys.lua': bad_hotkeys})
    assert out[b'ok']   # 1.2.13: the unsafe key is dropped with a warning, like the game runtime
    assert out[b'diagnostics'][1][b'severity'] == b'warning'
    assert b'unsafe action argument' in out[b'diagnostics'][1][b'message']


@pytest.mark.parametrize('job,expected', [
    ('PLD', ('midcast', 'Cure', 'Self')),
    ('WAR', ('precast', 'WS', 'Fencer')),
    ('SAM', ('engaged', 'Hasso')),
    ('DRK', ('engaged', 'CaladbolgAM3')),
    ('DRG', ('pet_midcast', 'HealingBreath')),
    ('MNK', ('engaged', 'Footwork')),
    ('THF', ('utility', 'TH')),
    ('DNC', ('precast', 'JA', 'Jig', 'Spectral Jig')),
    ('NIN', ('midcast', 'Utsusemi', 'Ichi')),
    ('RNG', ('midcast', 'RA', 'Crit')),
    ('BST', ('pet_midcast', 'Ready', 'MagicAccuracy')),
    ('PUP', ('idle', 'Frame', 'Stormwaker Frame')),
])
def test_wave3_and_wave4_real_job_registries_and_starters(lua, reader, job, expected):
    sources = {
        name.encode(): (FRAMEWORK / 'examples' / name).read_bytes()
        for name in ('Equipment.lua', 'Hotkeys.lua', 'Settings.lua', f'Sets/{job}.lua')
    }
    sources[b'Profile.lua'] = (FIXTURE / 'Profile.lua').read_bytes().replace(b"'RDM'", f"'{job}'".encode())
    options = lua.execute((PAYLOAD / 'jobs' / f'{job}.lua').read_bytes())[b'options']
    result = projection(lua, reader, lua.table_from({job.encode(): options}), sources)
    data = json_value(result)['jobs'][job]
    # LC-12 (2026-11-26): starters hold empty idle/engaged sets and the job's Auto-Build sets, never nothing
    defined = {tuple(d['path']) for d in data['definitions'].values()}
    assert {('idle',), ('engaged',)} <= defined
    destinations = {tuple(row['path']): row for row in data['destinations']}
    assert defined <= set(destinations)
    assert len(destinations) == len(data['destinations'])
    assert expected in destinations
    if job == 'DRG':
        assert destinations[expected]['family'] == 'pet'
        assert data['revision'] == 'ps-rev-1:baf740d9021848bcb44ffca3a3de9f3eb84c913465225d3cde1a9afcb582f081'
    if job == 'BST':
        assert destinations[expected]['family'] == 'pet'
        assert data['revision'] == 'ps-rev-1:14fb6a41bab5e429f6241a4bc36e673d7b8a7a615c23c1d5a3b14db279aee7ec'


@pytest.mark.parametrize('fields', [
    b"",
    b", args = {}",
    b", args = {'parse.pause', 'other'}",
    b", args = {'azuresets.load'}",
    b", args = {'azuresets.load', 'melee mode'}",
    b", args = {'azuresets.load', 'melee', 'clearfirst'}",
    b", args = {'homepoint.warp'}",
    b", args = {'homepoint.warp', ''}",
    b", args = {'homepoint.warp', 123}",
    b", args = {'homepoint.warp', [3]='Port Jeuno 1'}",
    b", args = {id='homepoint.warp', value='Port Jeuno 1'}",
    b", args = {'homepoint.warp', 'Port Jeuno 1'}, target_character = '@all'",
    b", args = {'homepoint.warp', 'Port Jeuno 1;parse reset'}",
    b", args = {'homepoint.warp', 'Port Jeuno \"1\"'}",
    b", args = {'homepoint.warp', 'Port Jeuno\\n1'}",
    b", args = {'homepoint.warp', 'Port Jeuno/1'}",
    b", args = {'homepoint.warp', 'Port\xc3\xa9 Jeuno 1'}",
    b", args = {'homepoint.warp', '" + b"A" * 41 + b"'}",
    b", args = { [2] = 'parse.pause' }",
    b", args = { [0] = 'parse.pause' }",
    b", args = { id = 'parse.pause' }",
    b", args = { 42 }",
    b", args = { '' }",
    b", args = { 'parse.missing' }",
    b", args = { 'lua c parse pause' }",
    b", args = { '/console lua c parse pause' }",
    b", args = { 'parse.pause now' }",
    b", args = { 'parse.pause;reset' }",
    b", args = { 'parse.\x22pause' }",
    b", args = { 'parse.\\npause' }",
    b", args = { 'parse.\x07pause' }",
    b", args = {'parse.pause'}, target_character = '@all'",
    b", args = {'parse.pause'}, target_character = '@others'",
    b", args = {'parse.pause'}, target_character = 'Altbox'",
    b", args = {'parse.pause'}, target_character = false",
])
def test_reader_rejects_invalid_addon_entries(lua, reader, options, sources, fields):
    sources[b'Controls.lua'] = (
        b"return { kind='controls', schema=1, jobs={RDM={subjobs={NIN={M2={"
        b"[7]={command='addon'" + fields + b"}}}}}}}"
    )
    output = read(lua, reader, options, sources)
    assert not output[b'ok']
    diagnostic = output[b'diagnostics'][1]
    assert diagnostic[b'file'] == b'Controls.lua'
    assert b'M2[7]' in diagnostic[b'message']


def test_reader_accepts_registered_addon_in_controls_and_hotkeys(lua, reader, options, sources):
    sources[b'Controls.lua'] = (
        b"return {kind='controls',schema=1,shared={M1={[7]={command='addon',args={'parse.pause'}}}}}"
    )
    result = projection(lua, reader, options, sources)
    action = result[b'controls'][b'shared'][b'pages'][b'M1'][b'keys'][7][b'action']
    assert action[b'command'] == b'addon'
    assert list(action[b'args'].values()) == [b'parse.pause']

    sources[b'Hotkeys.lua'] = (
        b"return {kind='hotkeys',schema=1,shared={['^f']={command='addon',args={'parse.pause'}}},jobs={}}"
    )
    result = read(lua, reader, options, sources)
    assert result[b'ok']
    assert not any(d[b'file'] == b'Hotkeys.lua' for d in result[b'diagnostics'].values())


@pytest.mark.parametrize('operations', [b"{'parse.pause','parse.pause'}", b"{'lua c parse pause'}",
                                        b"{[2]='parse.pause'}", b"{id='parse.pause'}"])
def test_manifest_rejects_malformed_addon_capability(reader, operations):
    fixture = (b"return {schema=1,kind='framework_manifest',framework_version='1.0.11',reads_schema={1},"
               b"files={['core/managed_data.lua']='" + b'a' * 64 + b"'},addon_operations=" + operations + b"}")
    with pytest.raises(LuaError, match='addon_operations'):
        reader[b'manifest'](reader[b'parse'](fixture, b'manifest.lua'))


def test_manifest_accepts_older_payload_without_addon_capability(reader):
    fixture = (b"return {schema=1,kind='framework_manifest',framework_version='1.0.10',reads_schema={1},"
               b"files={['core/managed_data.lua']='" + b'a' * 64 + b"'}}")
    assert reader[b'manifest'](reader[b'parse'](fixture, b'manifest.lua'))[b'addon_operations'] is None


@pytest.fixture
def tier1_profile(lua):
    folder = FRAMEWORK / 'tests' / 'fixtures' / 'tier1'
    names = ('Profile.lua', 'Equipment.lua', 'Settings.lua', 'Hotkeys.lua', 'Sets/THF.lua', 'Sets/RDM.lua')
    sources = {name.encode(): (folder / name).read_bytes() for name in names}
    raw = sources[b'Settings.lua'].replace(b'\r\n', b'\n')
    sources[b'Settings.lua'] = raw.replace(b'\n', b'\r\n')
    configs = {}
    for job in ('THF', 'RDM'):
        configs[job.encode()] = lua.execute((PAYLOAD / 'jobs' / f'{job}.lua').read_bytes())[b'options']
    return sources, lua.table_from(configs)



def test_reader_page_names_include_source_ranges_for_edits(lua, reader, options, sources):
    sources[b'Controls.lua'] = b"""
        return {kind='controls',schema=1,
            shared={pages={M1='Combat',M2='Utility'}, M1={[1]={command='ps.help'}}},
            jobs={RDM={all={pages={M2='Travel'}},subjobs={NIN={M2={[1]={remove=true}}}}}},
        }
    """
    result = projection(lua, reader, options, sources)
    shared = result[b'controls'][b'shared']
    job = result[b'controls'][b'jobs'][b'RDM']
    assert shared[b'page_names'][b'M1'][b'name'] == b'Combat'
    assert shared[b'page_names'][b'M3'] is None
    assert job[b'all'][b'page_names'][b'M1'] is None
    assert job[b'subjobs'][b'NIN'][b'page_names'] is None
    assert shared[b'pages'][b'M1'][b'keys'][1][b'action'][b'command'] == b'ps.help'

    override = job[b'all'][b'page_names'][b'M2']
    assert override[b'name'] == b'Travel'
    assert at(sources, override[b'entry_span']) == b"M2='Travel'"
    assert at(sources, override[b'value_span']) == b"'Travel'"
    assert at(sources, shared[b'page_names_entry_span']) == b"pages={M1='Combat',M2='Utility'},"
    updated = replace(sources, override[b'value_span'], b"'Routes'")
    updated = insert(updated, shared[b'page_names_table'], b"M3='Modes'")
    result = projection(lua, reader, options, updated)
    assert result[b'controls'][b'jobs'][b'RDM'][b'all'][b'page_names'][b'M2'][b'name'] == b'Routes'
    assert result[b'controls'][b'shared'][b'page_names'][b'M3'][b'name'] == b'Modes'


@pytest.mark.parametrize(('block', 'context'), [
    (b"shared={pages={M1=''}}", b'controls.shared.pages.M1'),
    (b"shared={pages={M1='1234567890123'}}", b'controls.shared.pages.M1'),
    (b"shared={pages={M1='Go;Now'}}", b'controls.shared.pages.M1'),
    (b"""shared={pages={M1='Travel"'}}""", b'controls.shared.pages.M1'),
    (br"shared={pages={M1='A\\B'}}", b'controls.shared.pages.M1'),
    (br"shared={pages={M1='A\nB'}}", b'controls.shared.pages.M1'),
    (b"shared={pages={M1='A\x07B'}}", b'controls.shared.pages.M1'),
    (b"shared={pages={M1='A\x7fB'}}", b'controls.shared.pages.M1'),
    (b"shared={pages={M1='Caf\xc3\xa9'}}", b'controls.shared.pages.M1'),
    (b"shared={pages={M4='Other'}}", b'controls.shared.pages.M4'),
    (b"shared={pages={'Combat'}}", b'controls.shared.pages'),
    (b"shared={pages={M1='Combat',M1='Other'}}", b'duplicate'),
    (b"jobs={RDM={all={pages={M2=123}}}}", b'controls.jobs.RDM.all.pages.M2'),
    (b"jobs={RDM={subjobs={NIN={pages={M2='Travel'}}}}}", b'controls.jobs.RDM.subjobs.NIN.pages'),
])
def test_reader_rejects_invalid_page_names(lua, reader, options, sources, block, context):
    sources[b'Controls.lua'] = b"return {kind='controls',schema=1," + block + b"}"
    result = read(lua, reader, options, sources)
    assert not result[b'ok']
    diagnostic = result[b'diagnostics'][1]
    assert diagnostic[b'file'] == b'Controls.lua'
    assert diagnostic[b'line'] == 1
    assert diagnostic[b'column'] >= 1
    assert context in diagnostic[b'message']


@pytest.mark.parametrize('pets', [
    b"{[1]={}}", b"{['']={}}", b"{[' ']={}}", b"{['Name ']={}}",
    b"{['" + b'a' * 33 + b"']={}}", br"{['Pet\nName']={}}",
    b"{['Pet Name']={},['PET NAME']={}}",
])
def test_reader_rejects_invalid_pet_names(lua, reader, options, sources, pets):
    sources[b'Controls.lua'] = b"return {kind='controls',schema=1,jobs={RDM={pets=" + pets + b"}}}"
    result = read(lua, reader, options, sources)
    assert not result[b'ok']
    diagnostic = result[b'diagnostics'][1]
    assert diagnostic[b'file'] == b'Controls.lua'
    assert b'controls.jobs.RDM.pets' in diagnostic[b'message']
    assert b'pet name' in diagnostic[b'message'] or b'expected named map' in diagnostic[b'message']


def test_controls_key_range_diagnostic_uses_en_dash(lua, reader, options, sources):
    sources[b'Controls.lua'] = (
        b"return {schema=1, kind='controls', shared={M1={[23]={command='ps.help'}}}}"
    )
    result = read(lua, reader, options, sources)
    assert not result[b'ok']
    diagnostic = result[b'diagnostics'][1]
    assert diagnostic[b'file'] == b'Controls.lua'
    assert diagnostic[b'message'] == 'controls.shared.M1: key must be 1–22'.encode('utf-8')


def test_tier1_fixture_declares_routes_and_preserves_thf_alias(lua, reader, tier1_profile):
    sources, configs = tier1_profile
    data = json_value(projection(lua, reader, configs, sources))
    assert data['response_version'] == 2
    thf = data['jobs']['THF']
    destinations = {tuple(d['path']): d for d in thf['destinations']}
    assert destinations['utility', 'TH']['definition_id'] == 'tagging'
    assert destinations['utility', 'TH']['canonical_path'] == ['engaged', 'TH']
    assert set(thf['definitions']) == {
        row['definition_id'] for row in destinations.values() if 'definition_id' in row
    }
    assert {path[1] for path, row in destinations.items() if row['family'] == 'overlay'} == {
        'Hachirin', 'Orpheus', 'MaxTP', 'Lugra', 'Fotia',
    }
    assert not data['features']['kiting']['engaged']
    assert thf['features']['kiting']['engaged']
    assert thf['features']['moonshade']['tp_bonus'] == {'Dagger': 250}


def test_tier1_settings_writer_spans_round_trip(lua, reader, tier1_profile):
    sources, configs = tier1_profile
    def targets():
        return projection(lua, reader, configs, sources)[b'settings_edit_targets']

    shared = targets()[b'shared']
    floor = shared[b'features'][b'sleep_wakeup'][b'hp_floor']
    assert at(sources, floor) == b'300'
    sources = replace(sources, floor, b'450')
    shared = targets()[b'shared']
    monomi = shared[b'protections'][b'buff_cancel'][b'monomi']
    assert at(sources, monomi) == b'false'
    sources = replace(sources, monomi, b'true')
    sources = insert(sources, targets()[b'shared'][b'no_swap_items_table'], b"'Fictional Keepsake',")
    thf = targets()[b'jobs'][b'THF']
    assert at(sources, thf[b'lockstyle_span']) == b'12'
    assert at(sources, thf[b'lockstyle_entry_span']) == b'lockstyle = 12,'
    sources = replace(sources, thf[b'lockstyle_entry_span'], b'')
    thf = targets()[b'jobs'][b'THF']
    assert at(sources, thf[b'subjobs'][b'NIN'][b'value_span']) == b'{book = 4, set = 2}'
    sources = insert(sources, thf[b'subjobs_table'], b"WHM = {book = 3, set = 9}")
    assert targets()[b'jobs'][b'RDM'][b'table'] is None
    sources = insert(sources, targets()[b'jobs_table'], b"RDM = {lockstyle = 200, macros = {book = 40, set = 10}},")
    dto = projection(lua, reader, configs, sources)
    assert dto[b'features'][b'sleep_wakeup'][b'hp_floor'] == 450
    assert dto[b'protections'][b'buff_cancel'][b'monomi'] is True
    assert b'Fictional Keepsake' in dto[b'features'][b'no_swap_gear'][b'items'].values()
    assert dto[b'jobs'][b'THF'][b'lockstyle'] is None
    assert dto[b'jobs'][b'THF'][b'macros'][b'subjobs'][b'WHM'][b'set'] == 9
    assert dto[b'jobs'][b'RDM'][b'lockstyle'] == 200
    assert dto[b'jobs'][b'RDM'][b'macros'][b'book'] == 40


def test_tier1_legacy_settings_get_defaults_without_phantom_spans(lua, reader, tier1_profile):
    sources, configs = tier1_profile
    legacy = FRAMEWORK / 'tests' / 'fixtures' / 'tier1' / 'Settings.legacy.lua'
    sources[b'Settings.lua'] = legacy.read_bytes()
    dto = projection(lua, reader, configs, sources)
    assert dto[b'features'][b'macros'][b'enabled'] is False
    edits = dto[b'settings_edit_targets']
    assert edits[b'jobs_table'] is None
    assert not dict(edits[b'shared'][b'features'])
    assert edits[b'shared'][b'no_swap_items_table'] is None
    updated = insert(sources, edits[b'root_table'], b'jobs = {RDM = {lockstyle = 9}}')
    assert projection(lua, reader, configs, updated)[b'jobs'][b'RDM'][b'lockstyle'] == 9


def test_d11_insert_canonical_features_into_legacy_settings(lua, reader, tier1_profile):
    sources, configs = tier1_profile
    folder = FRAMEWORK / 'tests' / 'fixtures' / 'tier1'
    settings_name = b'Settings.lua'
    sources[settings_name] = (folder / 'Settings.legacy.lua').read_bytes()
    original = projection(lua, reader, configs, sources)
    targets = original[b'settings_edit_targets'][b'shared']
    assert targets[b'features_table'] is None
    assert not dict(targets[b'feature_tables'])
    assert targets[b'table'][b'empty']

    example = (FRAMEWORK / 'examples' / 'Settings.lua').read_bytes()
    doc = reader[b'parse'](example, settings_name)
    entry_span = doc[b'root'][b'value'][b'shared'][b'entries'][b'features']
    block = example[source_range(entry_span)]
    assert block.startswith(b'features = {')
    updated = insert(sources, targets[b'table'], b'\n        ' + block + b'\n    ')
    result = projection(lua, reader, configs, updated)
    assert json_value(result[b'features']) == json_value(original[b'features'])
    shared = result[b'settings_edit_targets'][b'shared']
    assert shared[b'features_table'] is not None
    assert set(shared[b'feature_tables']) == {
        b'kiting', b'sleep_wakeup', b'received', b'moonshade', b'lugra', b'th',
        b'no_swap_gear', b'transport_lock', b'lockstyle', b'macros',
        b'aftermath', b'ammo_tp_guard', b'ammo_warning', b'cp', b'dw_receiver', b'enchantment',
        b'required_gear', b'skillchain_observer', b'utsu_guard', b'weakness', b'unpack',
    }
    assert shared[b'feature_tables'][b'tp_bonus'] is None


def test_d11_insert_shared_missing_feature_and_leaf_without_rewriting_bytes(lua, reader, tier1_profile):
    sources, configs = tier1_profile
    partial = FRAMEWORK / 'tests' / 'fixtures' / 'tier1' / 'Settings.partial.lua'
    original = partial.read_bytes()
    assert b'\r\n' in original and b'\n' not in original.replace(b'\r\n', b'')
    sources[b'Settings.lua'] = original
    dto = projection(lua, reader, configs, sources)
    shared = dto[b'settings_edit_targets'][b'shared']
    assert shared[b'features'][b'transport_lock'] is None
    assert shared[b'features'][b'kiting'][b'engaged'] is None
    assert shared[b'features_table'][b'trailing_separator']
    assert shared[b'features_table'][b'separator'] == b';'
    assert set(shared[b'feature_tables']) == {b'kiting'}

    feature = b'\r\n            transport_lock = {enabled = true, window = 120};'
    updated = insert(sources, shared[b'features_table'], feature)
    shared = projection(lua, reader, configs, updated)[b'settings_edit_targets'][b'shared']
    kiting = shared[b'feature_tables'][b'kiting']
    assert not kiting[b'trailing_separator']
    leaf = b' engaged = true'
    updated = insert(updated, kiting, leaf)
    expected = original.replace(
        b'kiting = { movement_detect = true };',
        b'kiting = { movement_detect = true,' + leaf + b' };' + feature,
        1,
    )
    assert updated[b'Settings.lua'] == expected
    result = projection(lua, reader, configs, updated)
    features = result[b'features']
    assert not features[b'town_idle']
    assert features[b'transport_lock'][b'enabled'] and features[b'transport_lock'][b'window'] == 120
    assert features[b'kiting'][b'movement_detect'] and features[b'kiting'][b'engaged']
    assert not result[b'jobs'][b'THF'][b'features'][b'kiting'][b'engaged']
    job_targets = result[b'settings_edit_targets'][b'jobs'][b'THF']
    assert job_targets[b'features_table'] is not None
    assert job_targets[b'feature_tables'][b'kiting'] is not None
    assert job_targets[b'no_swap_items_table'] is not None


@pytest.mark.parametrize(('entry', 'diagnostic'), [
    ('THF = {lockstyle = 201}', b'THF.lockstyle'),
    ('THF = {macros = {book = 3.5, set = 2}}', b'THF.macros.book'),
    ('THF = {macros = {book = 3, set = 2, subjobs = {FOO = {book = 1, set = 2}}}}',
     b'THF.macros.subjobs.FOO'),
    ('THF = {macros = {book = 3, set = 2, subjobs = {NIN = {book = 1}}}}',
     b'THF.macros.subjobs.NIN.set'),
])
def test_tier1_settings_reject_invalid_fixed_job_fields(lua, reader, tier1_profile, entry, diagnostic):
    sources, configs = tier1_profile
    sources[b'Settings.lua'] = f"return {{schema=1,kind='settings',shared={{}},jobs={{{entry}}}}}".encode()
    result = read(lua, reader, configs, sources)
    assert not result[b'ok']
    assert result[b'diagnostics'][1][b'file'] == b'Settings.lua'
    assert diagnostic in result[b'diagnostics'][1][b'message']


def test_tier1_manifest_gates_new_features_and_accepts_legacy_manifest(reader):
    payload = (PAYLOAD / 'manifest.lua').read_bytes()
    parsed = reader[b'manifest'](reader[b'parse'](payload, b'manifest.lua'))
    assert set(parsed[b'features'].values()) == {
        b'town_idle', b'kiting', b'sleep_wakeup', b'received', b'elemental_belt', b'moonshade',
        b'lugra', b'th', b'no_swap_gear', b'transport_lock', b'lockstyle', b'macros',
        b'aftermath', b'ammo_tp_guard', b'ammo_warning', b'cp', b'dw_receiver', b'enchantment',
        b'required_gear', b'skillchain_observer', b'utsu_guard', b'weakness', b'unpack', b'macro_maps',
        b'warp_spells', b'hotkey_addon_ops', b'custom_modes', b'status_panel', b'emergency_hp_ws',
    } | {p.stem.lower().encode() for p in (PAYLOAD / 'jobs').glob('*.lua')}
    legacy = payload[:payload.index(b'    features = {')] + payload[payload.index(b'    addon_operations = {'):]
    legacy = legacy.replace(b"'1.2.0'", b"'1.0.16'")
    assert reader[b'manifest'](reader[b'parse'](legacy, b'manifest.lua'))[b'features'] is None
    duplicate = payload.replace(b"'kiting'", b"'elemental_belt'")
    with pytest.raises(LuaError, match='duplicate feature'):
        reader[b'manifest'](reader[b'parse'](duplicate, b'manifest.lua'))


@pytest.fixture
def tier2_profile(lua):
    folder = FRAMEWORK / 'tests' / 'fixtures' / 'tier2'
    sources = {p.relative_to(folder).as_posix().encode(): p.read_bytes() for p in folder.rglob('*.lua')}
    configs = {code: lua.execute((PAYLOAD / 'jobs' / (code.decode() + '.lua')).read_bytes())[b'options']
               for code in (b'COR', b'RDM')}
    return sources, lua.table_from(configs)


def test_tier2_settings_schema_spans_and_stale_jobs(lua, reader, tier2_profile):
    sources, configs = tier2_profile
    result = projection(lua, reader, configs, sources)
    assert result[b'response_version'] == 2
    assert list(result[b'stale_settings_jobs'].values()) == [b'SMN']
    cor = result[b'jobs'][b'COR']
    assert cor[b'mode_defaults'][b'RollMode'] == b'Adaptive'
    assert list(cor[b'mode_order'][b'RollMode'].values()) == [b'Adaptive', b'PreserveTP', b'AllowSwap']
    assert cor[b'default_modes'][b'DWTier'] == b'Auto'
    descriptor = {tuple(x[b'path'].values()): x for x in cor[b'settings_schema'].values()}
    ceiling = descriptor[(b'features', b'cor', b'roll_tp_ceiling')]
    assert (ceiling[b'kind'], ceiling[b'min'], ceiling[b'max'], ceiling[b'default'], ceiling[b'feature']) == (
        b'int', 0, 3000, 300, b'cor',
    )
    descriptor = {tuple(x[b'path'].values()): x for x in result[b'settings_schema'].values()}
    ring_ids = descriptor[(b'features', b'enchantment', b'allowed_items')]
    assert ring_ids[b'kind'] == b'id_list'
    assert descriptor[(b'features', b'moonshade', b'tp_bonus')][b'kind'] == b'map'
    target = result[b'settings_edit_targets']
    cor_targets = target[b'jobs'][b'COR']
    settings = sources[b'Settings.lua']
    def span_text(span):
        return settings[source_range(span)]
    assert span_text(cor_targets[b'features'][b'cor'][b'roll_tp_ceiling']) == b'300'
    assert span_text(cor_targets[b'features'][b'aftermath'][b'weapon_ids']) == b'{22112}'
    assert span_text(cor_targets[b'default_modes'][b'RollMode'][b'value_span']) == b"'Adaptive'"
    assert span_text(cor_targets[b'default_modes'][b'RollMode'][b'entry_span']) == b"RollMode = 'Adaptive',"
    assert target[b'shared'][b'feature_list_tables'][b'enchantment'][b'allowed_items']
    assert cor_targets[b'features_table'] and cor_targets[b'feature_tables'][b'cor']
    assert cor_targets[b'default_modes_table'] and target[b'jobs'][b'SMN'] is None
    routes = {tuple(x[b'path'].values()): x for x in cor[b'destinations'].values()}
    assert routes[(b'precast', b'JA', b'Phantom Roll', b'Weapon')][b'sparse']
    assert routes[(b'engaged', b'DW', b'DW15')][b'sparse']
    assert routes[(b'idle', b'Aftermath', b'AM3')][b'sparse']
    assert routes[(b'idle',)][b'sparse'] is None


@pytest.mark.parametrize(('old', 'new', 'diagnostic'), [
    (b"'Adaptive'", b"'Legacy'", b'default_modes.RollMode'),
    (b'roll_tp_ceiling = 300', b'roll_tp_ceiling = 3001', b'features.cor.roll_tp_ceiling'),
    (b'weapon_ids = {22112}', b"weapon_ids = {'bad'}", b'features.aftermath.weapon_ids'),
])
def test_tier2_rejects_invalid_active_settings(lua, reader, tier2_profile, old, new, diagnostic):
    sources, configs = tier2_profile
    sources[b'Settings.lua'] = sources[b'Settings.lua'].replace(old, new, 1)
    result = read(lua, reader, configs, sources)
    assert not result[b'ok']
    assert diagnostic in result[b'diagnostics'][1][b'message']


def _all_jobs_settings_projection(lua, reader):
    examples = FRAMEWORK / 'examples'
    sources = {path.relative_to(examples).as_posix().encode(): path.read_bytes()
               for path in examples.rglob('*.lua')}
    jobs = [path.stem for path in sorted((PAYLOAD / 'jobs').glob('*.lua'))]
    sources[b'Profile.lua'] = ('''return {schema=1,kind='profile',framework_version='1.2.0',
        profile_id='alljobs',character='Fictional',server=123,created_by='nexus',jobs={'''
        + ','.join(repr(job) for job in jobs) + '}}').encode()
    sources[b'Settings.lua'] = b'''return {schema=1,kind='settings',shared={},jobs={
        RDM={features={rdm={enfeeble_timers=true}}},
        SMN={features={smn={pact_hud=true}}},
    }}'''
    configs = {job.encode(): lua.execute((PAYLOAD / 'jobs' / f'{job}.lua').read_bytes())[b'options']
               for job in jobs}
    return projection(lua, reader, lua.table_from(configs), sources)


def _schema_paths(node):
    return {'.'.join(part.decode() for part in row[b'path'].values())
            for row in node[b'settings_schema'].values()}


def test_tier2_settings_schema_only_projects_live_shared_and_job_fields(lua, reader):
    result = _all_jobs_settings_projection(lua, reader)
    shared_features = {
        'town_idle': '', 'elemental_belt': '',
        'kiting': 'movement_detect engaged',
        'sleep_wakeup': 'enabled hp_floor cancel_stoneskin',
        'received': 'enabled timeout',
        'moonshade': 'enabled threshold tp_bonus',
        'lugra': 'enabled engaged',
        'th': 'enabled tag_ttl',
        'weakness': 'enabled',
        'cp': 'enabled',
        'aftermath': 'enabled',
        'dw_receiver': 'source timeout',
        'utsu_guard': 'enabled min_shadows',
        'ammo_tp_guard': 'enabled',
        'skillchain_observer': 'enabled',
        'required_gear': 'enabled allow_weapon_swap',
        'enchantment': 'enabled timeout allowed_items',
        'ammo_warning': 'enabled threshold',
        'no_swap_gear': 'enabled items',
        'transport_lock': 'enabled window',
        'lockstyle': 'enabled delay',
        'macros': 'enabled',
        'unpack': 'enabled',
        'warp_spells': 'delay',
    }
    expected = {f'features.{name}.{field}' if field else f'features.{name}'
                for name, fields in shared_features.items() for field in fields.split() or ['']}
    expected |= {'protections.ammo_guard', 'protections.buff_cancel', 'protections.buff_cancel.monomi',
                 'protections.crisis_defense', 'protections.doom_hold'}
    assert _schema_paths(result) == expected

    # Every projected job field below has an explicit consumer in its job or a shared module.
    job_fields = {
        'BLM': 'spaekona_auto spaekona_mpp seidr_mpp quick_magic latent_dt_hpp latent_refresh_mpp mana_wall_hold',
        'BLU': 'unbridled_notice replace_stoneskin latent_refresh_mpp crowd_control_timers spellset_macros',
        'BRD': 'nightingale_instant troubadour_duration miracle_cheer auto_pianissimo song_timers',
        'BST': 'jug_item_id jug_prefer_hq ready_tp_bonus_below always_swap_moves single_fallback_shield loyalty_call_beast_fallback',
        'COR': 'roll_tp_ceiling roll_restore_timeout light_shot_timer true_shot true_shot_min true_shot_max',
        'DNC': 'stance_cancel waltz_full_hp_guard closed_position',
        'DRG': 'dismiss_guard high_tp spirit_bond_cancel',
        'DRK': 'spikes_hold drain_aspir_downgrade',
        'GEO': 'pet_hpp_floor pet_max_distance blaze_hold seidr_mpp entrust_self_guard active_luopan_notice',
        'MNK': 'impetus_hits impetus_accuracy_hits boost_grace boost_warcry_guard',
        'NIN': 'migawari_notice ni_cancel nagi_swap day_movement tool_warning',
        'PLD': 'latch_seconds rampart_sird_merits duban_fallback_hp',
        'PUP': 'pet_ws_tp strobe_seconds flashbulb_seconds overdrive_hold oil_item_id maneuver_command',
        'RDM': 'instant_precise_gear quick_magic self_phalanx_upgrade latent_refresh_mpp enspell_tp_ceiling buff_weapon_tp_ceiling enfeeble_timers',
        'RNG': 'camouflage_hold true_shot true_shot_min true_shot_max shadowbind_timer',
        'RUN': 'ignore_sird embolden_hold ward_cancel rayke_gambit_timers',
        'SAM': 'meikyo_hold meikyo_cancel_low_tp',
        'SCH': 'seidr_mpp latent_refresh_mpp klimaform_weather_only',
        'SMN': 'enticer_merit_tp enticer_rage_tp pet_gear_timeout lag_retry siphon_zodiac avatar_macros siphon_command',
        'THF': 'sata_feint',
        'WAR': 'stance_cancel',
        'WHM': 'paralyna_no_swap latent_refresh_mpp devotion_min_hpp',
    }
    ammo_fields = {'ranged_id', 'accuracy_id', 'ws_id', 'magic_id', 'qd_id', 'melee_ws_id', 'reserve'}
    assert len(list(result[b'jobs'])) == 22
    for key, job in result[b'jobs'].items():
        code = key.decode()
        expected = {'features.aftermath.enabled', 'features.aftermath.weapon_ids'}
        expected |= {f'features.{code.lower()}.{field}' for field in job_fields.get(code, '').split()}
        if code in 'WAR RDM PLD DRK BLU RUN THF BST BRD RNG SAM NIN DRG COR DNC'.split():
            expected |= {'features.emergency_hp_ws.enabled', 'features.emergency_hp_ws.hpp'}
        if code in {'COR', 'NIN', 'RNG'}:
            fields = ammo_fields - {'accuracy_id'} if code == 'NIN' else ammo_fields
            expected |= {f'features.ammo.{field}' for field in fields}
        assert _schema_paths(job) == expected, code
    assert result[b'jobs'][b'RDM'][b'features'][b'rdm'][b'enfeeble_timers']
    assert result[b'jobs'][b'SMN'][b'features'][b'smn'][b'pact_hud']


@pytest.mark.parametrize('shared, job, shared_enabled, job_enabled', [
    (b'', b'', False, False),
    (b'true', b'', True, True),
    (b'{ enabled = false }', b'', False, False),
    (b'{ enabled = true }', b'false', True, False),
    (b'true', b'{ enabled = false }', True, False),
    (b'{ enabled = true }', b'{}', True, True),
    (b'true', b'{ remove = true }', True, False),
])
def test_reader_controls_settings_and_edit_targets(
        lua, reader, options, sources, shared, job, shared_enabled, job_enabled):
    def entry(value):
        return b'controls = ' + value if value else b''

    sources[b'Settings.lua'] = (
        b"return { kind = 'settings', schema = 1, shared = {" + entry(shared)
        + b"}, jobs = {RDM = {" + entry(job) + b"}} }"
    )
    result = projection(lua, reader, options, sources)
    assert result[b'controls_enabled'] is shared_enabled
    assert result[b'jobs'][b'RDM'][b'controls_enabled'] is job_enabled
    targets = result[b'settings_edit_targets']
    for value, scope in [(shared, targets[b'shared']), (job, targets[b'jobs'][b'RDM'])]:
        if value:
            assert at(sources, scope[b'controls_span']) == value
            assert at(sources, scope[b'controls_entry_span']) == entry(value)
        else:
            assert scope[b'controls_span'] is None
            assert scope[b'controls_entry_span'] is None
        if value.startswith(b'{'):
            assert at(sources, scope[b'controls_table'][b'table_span']) == value
            if b'enabled' in value:
                assert at(sources, scope[b'enabled_span']) == value.split()[-2]
            else:
                assert scope[b'enabled_span'] is None
        else:
            assert scope[b'controls_table'] is None
            assert scope[b'enabled_span'] is None


def test_unknown_hotkey_is_skipped_with_one_warning(lua, reader, options, sources):
    # A newer framework's command (ps.overlay came in 1.2.2) must not refuse the whole profile in an older reader.
    sources[b'Hotkeys.lua'] = sources[b'Hotkeys.lua'].replace(
        b'shared = {}', b"shared = {f1 = {command = 'ps.cycle', args = {'idle'}}, f2 = {command = 'ps.brand_new'}}", 1)
    result = read(lua, reader, options, sources)
    assert result[b'ok'] and result[b'jobs'] is not None
    warnings = [result[b'diagnostics'][i] for i in range(1, len(result[b'diagnostics']) + 1)]
    assert len(warnings) == 1   # shared keys are checked per job; reported once
    warning = warnings[0]
    assert warning[b'severity'] == b'warning' and warning[b'file'] == b'Hotkeys.lua'
    assert warning[b'line'] and warning[b'column']
    assert warning[b'message'] == b'hotkeys.shared.f2: unknown or inapplicable command ps.brand_new'


def test_clean_profile_has_no_diagnostics(lua, reader, options, sources):
    result = read(lua, reader, options, sources)
    assert result[b'ok'] and len(result[b'diagnostics']) == 0


def test_macro_map_edit_targets_for_blu_and_smn_only(lua, reader):
    examples = FRAMEWORK / 'examples'
    sources = {path.relative_to(examples).as_posix().encode(): path.read_bytes()
               for path in examples.rglob('*.lua')}
    sources[b'Profile.lua'] = (
        b"return {schema=1,kind='profile',framework_version='1.2.28',"
        b"profile_id='macromaps',character='Fictional',server=123,created_by='nexus',jobs={'BLU','SMN'}}"
    )
    sources[b'Settings.lua'] = b'''-- keep this header comment
return {
    schema = 1, kind = 'settings',
    shared = {
        features = {
            moonshade = { enabled = true, tp_bonus = { ['Naegling'] = 250 } },
        },
    },
    jobs = {
        BLU = {
            features = {
                blu = {
                    spellset_macros = {
                        AOE = { book = 3, set = 2 },
                        ['Cleave Set'] = { book = 4, set = 1 },
                        OldSet = { remove = true },
                    },
                },
            },
        },
        SMN = {
            features = {
                smn = {
                    avatar_macros = {},
                },
            },
        },
    },
}
'''
    configs = {
        b'BLU': lua.execute((PAYLOAD / 'jobs' / 'BLU.lua').read_bytes())[b'options'],
        b'SMN': lua.execute((PAYLOAD / 'jobs' / 'SMN.lua').read_bytes())[b'options'],
    }
    result = projection(lua, reader, lua.table_from(configs), sources)
    targets = result[b'settings_edit_targets']
    raw = sources[b'Settings.lua']

    # Non-macro maps (moonshade.tp_bonus) stay read-only and are not exposed in feature_map_tables.
    assert targets[b'shared'][b'feature_map_tables'][b'moonshade'] is None

    # BLU existing map: entry_span, value_span, table insertion, and remove=true entry all exposed.
    blu_map = targets[b'jobs'][b'BLU'][b'feature_map_tables'][b'blu'][b'spellset_macros']
    assert blu_map is not None
    assert blu_map[b'table'][b'empty'] is False
    assert raw[source_range(blu_map[b'entries'][b'AOE'][b'value_span'])] == b'{ book = 3, set = 2 }'
    assert raw[source_range(blu_map[b'entries'][b'AOE'][b'entry_span'])] == b'AOE = { book = 3, set = 2 },'
    assert raw[source_range(blu_map[b'entries'][b'Cleave Set'][b'value_span'])] == b'{ book = 4, set = 1 }'
    assert raw[source_range(blu_map[b'entries'][b'OldSet'][b'value_span'])] == b'{ remove = true }'
    # Effective map omits OldSet because of { remove = true }.
    blu_eff = result[b'jobs'][b'BLU'][b'features'][b'blu'][b'spellset_macros']
    assert blu_eff[b'AOE'][b'book'] == 3 and blu_eff[b'AOE'][b'set'] == 2
    assert blu_eff[b'Cleave Set'][b'book'] == 4 and blu_eff[b'Cleave Set'][b'set'] == 1
    assert blu_eff[b'OldSet'] is None

    # SMN empty map: table insertion reports empty=True and entries is empty.
    smn_map = targets[b'jobs'][b'SMN'][b'feature_map_tables'][b'smn'][b'avatar_macros']
    assert smn_map is not None
    assert smn_map[b'table'][b'empty'] is True
    assert list(smn_map[b'entries']) == []

    # Splice only AOE's value_span: Cleave Set, OldSet, header comment, and unrelated bytes stay untouched.
    aoe_span = blu_map[b'entries'][b'AOE'][b'value_span']
    edited = dict(sources)
    edited[b'Settings.lua'] = raw[:aoe_span[b'start'] - 1] + b'{ book = 5, set = 9 }' + raw[aoe_span[b'finish'] - 1:]
    assert edited[b'Settings.lua'].startswith(b'-- keep this header comment\n')
    assert b"['Cleave Set'] = { book = 4, set = 1 }," in edited[b'Settings.lua']
    assert b'OldSet = { remove = true },' in edited[b'Settings.lua']
    after = projection(lua, reader, lua.table_from(configs), edited)
    assert after[b'jobs'][b'BLU'][b'features'][b'blu'][b'spellset_macros'][b'AOE'][b'book'] == 5
    assert after[b'jobs'][b'BLU'][b'features'][b'blu'][b'spellset_macros'][b'AOE'][b'set'] == 9


def test_macro_map_missing_and_inherited_remove(lua, reader):
    # Missing map produces no feature_map_tables entry; M.settings removes an inherited row via { remove = true }.
    examples = FRAMEWORK / 'examples'
    sources = {path.relative_to(examples).as_posix().encode(): path.read_bytes()
               for path in examples.rglob('*.lua')}
    sources[b'Profile.lua'] = (
        b"return {schema=1,kind='profile',framework_version='1.2.28',"
        b"profile_id='macromissing',character='Fictional',server=123,created_by='nexus',jobs={'BLU'}}"
    )
    sources[b'Settings.lua'] = b"return {schema=1,kind='settings',shared={},jobs={BLU={}}}"
    configs = {b'BLU': lua.execute((PAYLOAD / 'jobs' / 'BLU.lua').read_bytes())[b'options']}
    result = projection(lua, reader, lua.table_from(configs), sources)
    assert result[b'settings_edit_targets'][b'jobs'][b'BLU'][b'feature_map_tables'][b'blu'] is None
    assert list(result[b'jobs'][b'BLU'][b'features'][b'blu'][b'spellset_macros']) == []

    # Inherited map row removed for one job with { remove = true }.
    doc = reader[b'parse'](
        b"return {schema=1,kind='settings',"
        b"shared={macros={Ifrit={book=1,set=1},Garuda={book=2,set=1}}},"
        b"jobs={SMN={macros={Ifrit={remove=true},Shiva={book=3,set=2}}}}}",
        b'Settings.lua',
    )
    schema = lua.eval(
        "{type='map',fields={macros={type='map',values={type='map',fields="
        "{book={type='integer',min=1,max=40,required=true},set={type='integer',min=1,max=10,required=true}}}}}}"
    )
    merged = reader[b'settings'](doc, b'SMN', schema, lua.eval('{macros={}}'))
    assert merged[b'macros'][b'Ifrit'] is None
    assert merged[b'macros'][b'Garuda'][b'book'] == 2
    assert merged[b'macros'][b'Shiva'][b'book'] == 3 and merged[b'macros'][b'Shiva'][b'set'] == 2
