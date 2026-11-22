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


def json_value(value, key=None):
    if lua_type(value) == 'table':
        arrays = {'diagnostics', 'jobs_list', 'path', 'bases', 'aliases', 'chain',
                  'augments', 'layers', 'definition_ids'}
        if key in arrays:
            return [json_value(value[i]) for i in range(1, len(value) + 1)]
        return {k.decode(): json_value(v, 'jobs_list' if key == 'profile' and k == b'jobs'
                                       else k.decode()) for k, v in value.items()}
    return value.decode() if isinstance(value, bytes) else value


def test_reader_states_paths_and_serialization(lua, reader, options, sources):
    result = projection(lua, reader, options, sources)
    assert result[b'response_version'] == 1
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
    (b'Hotkeys.lua', b'shared = {}', b"shared = {f1 = {command = 'arbitrary'}}", b'unknown or inapplicable command'),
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


def test_manifest_matches_every_payload_byte(reader):
    manifest = PAYLOAD / 'manifest.lua'
    doc = reader[b'parse'](manifest.read_bytes(), b'manifest.lua')
    result = reader[b'manifest'](doc)
    assert result[b'framework_version'] == b'1.0.4'
    assert list(result[b'reads_schema'].values()) == [1]
    hashes = {path.relative_to(PAYLOAD).as_posix().encode(): hashlib.sha256(path.read_bytes()).hexdigest().encode()
              for path in PAYLOAD.rglob('*.lua') if path != manifest}
    assert dict(result[b'files'].items()) == hashes


@pytest.mark.parametrize(('file', 'sha'), [(b'../escape.lua', b'a' * 64), (b'core/COM1.txt', b'a' * 64),
                                         (b'/root.lua', b'a' * 64), (b'ok.lua', b'z' * 64)])
def test_manifest_rejects_unsafe_paths_or_hashes(reader, file, sha):
    data = (b"return {schema=1, kind='framework_manifest', framework_version='1.0.0', reads_schema={1},"
            b"files={['" + file + b"']='" + sha + b"'}}")
    with pytest.raises(LuaError):
        reader[b'manifest'](reader[b'parse'](data, b'manifest.lua'))
