"""B1 `managed_read`: read a Nexus framework profile through the trusted, app-bundled reader. Qt-free.

The worker loads only code the app ships (`gearswap/PlayerSystem/core/managed_data.lua` and the job modules under
`PlayerSystem/jobs/`). The player's profile files are passed in as bounded original bytes and parsed as literal data
by that reader; they are never loaded as code (contract §7, GEARSWAP-SLICE1-INTERFACE.md "Shared reader v1";
reader v2 from framework 1.0.6, VN-gearswap NEXT-CYCLE-STATUS.md "Contract v1.2 reader handoff").

`run(args)` is the child-process side (called by gs_worker.main for op 'managed_read', and in-process by tests).
`read(profile_dir, ...)` is the parent side: it spawns the child with a timeout, like the sandbox read.

Responses v1 and v2 come back as JSON-shaped Python: declared arrays stay lists (also when empty), maps stay dicts
with string keys (G-key maps are keyed '1'..'n', as after the JSON hop), Lua strings are decoded as UTF-8. An absent
`augments` stays absent; an explicit empty one is []. v2 adds fields only (`revision`, `sets_table`, `destinations`,
`equipment.items_table`, `protections`, optional `controls`). Framework 1.1.0 (contract v1.3) adds, still v2:
`features` (shared effective values) and `settings_edit_targets` at the top, and `features`, `lockstyle`, `macros`
per job. `features.no_swap_gear.items` is a list (normalized here). The bundled reader always returns these, so
whether the *installed* framework runs a feature is read from its manifest (`installed_features`).

Framework 1.2.0 (contract v1.4) adds, still v2: a top-level `settings_schema` and per-job `settings_schema`,
`mode_order`, `mode_defaults`, `default_modes`, a `sparse` flag on `destinations[]` rows and optional
`stale_settings_jobs`. Schema row paths start with their table (`features` or `protections`; see `schema_table`).
`normalize_response` gives every schema-declared list/map leaf its declared shape, so a 1.1.0 response (no schema)
and a 1.2.0 one read the same way.
"""
import hashlib
import os
import sys

from . import item_res

PROFILE_FILES = ('Profile.lua', 'Equipment.lua', 'Settings.lua', 'Hotkeys.lua', 'Controls.lua')   # all optional but Profile
MAX_FILE_BYTES = 2 * 1024 * 1024        # the reader's own `bytes` limit; larger files are refused before Lua
SUPPORTED_RESPONSE_VERSIONS = (1, 2)
READ_TIMEOUT = 15.0
# Keys whose values are arrays (v1 interface note, plus the v2 handoff); everything else that is a table is a map.
_ARRAYS = {'diagnostics', 'path', 'bases', 'aliases', 'chain', 'augments', 'layers', 'definition_ids',
           'destinations', 'canonical_path', 'protected_ammo', 'args',
           'settings_schema', 'values', 'stale_settings_jobs', 'custom_mode_destinations'}
# Maps whose keys are names the player or the reader chose (set IDs, record IDs, record field names, mode names).
# A key in one of these is never an array marker: a set called `chain` or a mode called `values` is still a map.
_KEYED_BY_NAME = {'definitions', 'edit_targets', 'records', 'fields', 'mode_order', 'mode_defaults',
                  'default_modes', 'features', 'entries', 'spellset_macros', 'avatar_macros',
                  'custom_modes', 'removed_custom_modes', 'pets'}
# v1.4 setting kinds (contract §7) and the list/map leaves 1.2.0 declares, used when a response has no schema.
SETTING_KINDS = ('bool', 'int', 'num', 'enum', 'string_list', 'id_list', 'map')
LIST_KINDS = ('string_list', 'id_list')
_KNOWN_LISTS = {('no_swap_gear', 'items'), ('run', 'ignore_sird'), ('aftermath', 'weapon_ids'),
                ('enchantment', 'allowed_items'), ('sam', 'proc_weapon_ids'), ('bst', 'always_swap_moves')}
_KNOWN_MAPS = {('moonshade', 'tp_bonus'), ('drg', 'breath_hpp'), ('smn', 'avatar_macros'),
               ('blu', 'spellset_macros')}


def payload_dir() -> str:
    """The bundled PlayerSystem folder: the repo's `gearswap/PlayerSystem` in dev, the bundled copy when frozen."""
    if getattr(sys, 'frozen', False):
        base = getattr(sys, '_MEIPASS', os.path.dirname(sys.executable))
        return os.path.join(base, 'gearswap', 'PlayerSystem')
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(os.path.dirname(os.path.dirname(here)), 'gearswap', 'PlayerSystem')


def failure(message: str, file: str = '') -> dict:
    diagnostic = {'message': message}
    if file:
        diagnostic['file'] = file
    return {'response_version': 1, 'ok': False, 'diagnostics': [diagnostic]}


def to_json(value, key=None, parent=None):
    """A Lua response value as JSON-shaped Python, using the declared collection shapes."""
    from lupa import luajit21 as lupa
    if lupa.lua_type(value) == 'table':
        if (key in _ARRAYS and parent not in _KEYED_BY_NAME) or (key == 'jobs' and parent == 'profile'):
            return [to_json(value[i], None, key) for i in range(1, len(value) + 1)]
        pairs = ((k.decode('utf-8') if isinstance(k, bytes) else str(int(k) if isinstance(k, float) else k), v)
                 for k, v in value.items())
        return {k: to_json(v, k, key) for k, v in pairs}
    if isinstance(value, bytes):
        return value.decode('utf-8', errors='replace')
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _read_bounded(path: str):
    """(bytes, error): the file's original bytes, or why they weren't read."""
    try:
        size = os.path.getsize(path)
    except OSError:
        return None, 'missing'
    if size > MAX_FILE_BYTES:
        return None, f'larger than {MAX_FILE_BYTES} bytes'
    try:
        with open(path, 'rb') as handle:
            return handle.read(MAX_FILE_BYTES + 1), ''
    except OSError as error:
        return None, str(error)


def _lua_value(lua, value):
    if isinstance(value, dict):
        return lua.table_from({k.encode('utf-8') if isinstance(k, str) else k: _lua_value(lua, v)
                               for k, v in value.items()})
    if isinstance(value, (list, tuple)):
        return lua.table_from([_lua_value(lua, v) for v in value])
    return value.encode('utf-8') if isinstance(value, str) else value


def _find_windower_dir(profile_dir: str, windower_dir: str = None) -> str:
    """Windower folder holding `res/items.lua`: explicit `windower_dir`, else an ancestor of `profile_dir`."""
    if windower_dir and os.path.isfile(os.path.join(windower_dir, 'res', 'items.lua')):
        return windower_dir
    current = os.path.abspath(profile_dir)
    for _ in range(7):
        if os.path.isfile(os.path.join(current, 'res', 'items.lua')):
            return current
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent
    return ''


def _format_set_location(path, def_id: str) -> str:
    segments = [str(p) for p in (path or ()) if p]
    return 'Sets › ' + ' › '.join(segments) if segments else def_id


def check_item_eligibility(name: str, slot: str, job: str, items_by_id: dict, names_index: dict,
                           job_id: int | None, set_location: str = '') -> tuple[str, str]:
    """Check one item against Windower resources using the same rule as `core/eligibility.lua`.

    Several item IDs can share a name (e.g. Relic/Mythic/Empyrean stages), so a name passes when any
    item with that name fits both `slot` and `job_id`. Unknown items (not in `names_index`) are skipped
    so missing or older resource files never block a read.

    Returns `(reason, message)` where `reason` is `''` (eligible or unknown), `'wrong_slot'`, or
    `'not_eligible_job'`.
    """
    if not name or not names_index:
        return '', ''
    ids = names_index.get(name.casefold())
    if not ids:
        return '', ''
    where = f' ({set_location}, {slot})' if set_location else f' ({slot})'
    fitting = [items_by_id[i] for i in ids if i in items_by_id and item_res.fits(items_by_id[i], slot)]
    if not fitting:
        return 'wrong_slot', f"{name} can't be equipped in {slot}{where}."
    if job_id is not None and not any(bool(item.jobs & (1 << job_id)) for item in fitting):
        return 'not_eligible_job', f"{name} can't be worn by {job}{where}."
    return '', ''


def check_eligibility(response: dict, windower_dir: str, *, job: str = None) -> list[dict]:
    """Return warning diagnostics for locally assigned pieces that the job cannot wear or equip in that slot.

    Uses Windower's `res/items.lua` and `res/jobs.lua` via `item_res`. Skips when resources are absent
    or an item name is unknown, so a read is never blocked.
    """
    if not windower_dir or not isinstance(response, dict) or not response.get('ok'):
        return []
    items_by_id = item_res.items(windower_dir)
    job_map = item_res.jobs(windower_dir)
    if not items_by_id or not job_map:
        return []
    names_index = item_res.by_name(windower_dir)
    jobs_data = response.get('jobs') or {}
    target_jobs = [job] if job and job in jobs_data else sorted(jobs_data)
    diagnostics = []
    for job_code in target_jobs:
        job_entry = job_map.get(job_code)
        if not job_entry:
            continue
        job_id = job_entry[0]
        data = jobs_data.get(job_code) or {}
        definitions = data.get('definitions') or {}
        edit_targets = data.get('edit_targets') or {}
        ordered_defs = sorted(
            definitions.items(),
            key=lambda kv: (tuple(str(p) for p in (kv[1].get('path') or ())), kv[0]),
        )
        for def_id, definition in ordered_defs:
            path = list(definition.get('path') or [])
            location = _format_set_location(path, def_id)
            slots_map = definition.get('slots') or {}
            target_slots = (edit_targets.get(def_id) or {}).get('slots') or {}
            for slot in sorted(slots_map):
                record = slots_map[slot]
                if not isinstance(record, dict) or record.get('state') != 'set_here':
                    continue
                item = record.get('item') or {}
                name = item.get('name') or ''
                reason, message = check_item_eligibility(
                    name, slot, job_code, items_by_id, names_index, job_id, location
                )
                if not reason:
                    continue
                diag = {
                    'severity': 'warning',
                    'kind': 'eligibility',
                    'reason': reason,
                    'file': f'Sets/{job_code}.lua',
                    'job': job_code,
                    'set': def_id,
                    'path': path,
                    'slot': slot,
                    'item': name,
                    'message': message,
                }
                span = (target_slots.get(slot) or {}).get('value_span') or {}
                if span.get('line') is not None:
                    diag['line'] = span['line']
                diagnostics.append(diag)
    return diagnostics


def run(args: dict) -> dict:
    """args: profile_dir, expected (optional {profile_id, character, server, job}), payload (optional folder).

    Returns {'response': <response v1 or v2>, 'files': {relative name: sha256 of the bytes read}}.
    """
    try:
        from lupa import luajit21 as lupa
    except ImportError:
        return {'response': failure('Lua runtime missing (lupa)'), 'files': {}}
    profile_dir = os.path.abspath(args['profile_dir'])
    payload = args.get('payload') or payload_dir()
    lua = lupa.LuaRuntime(encoding=None, unpack_returned_tuples=True, register_eval=False, register_builtins=False)
    try:
        with open(os.path.join(payload, 'core', 'managed_data.lua'), 'rb') as handle:
            reader = lua.execute(handle.read())
    except (OSError, lupa.LuaError) as error:
        return {'response': failure(f'The bundled framework reader could not load: {error}'), 'files': {}}

    sources, hashes = {}, {}

    def take(name: str) -> str:
        data, error = _read_bounded(os.path.join(profile_dir, *name.split('/')))
        if data is None:
            return error
        sources[name.encode('utf-8')] = data
        hashes[name] = hashlib.sha256(data).hexdigest()
        return ''

    error = take('Profile.lua')
    if error:
        return {'response': failure(f'Profile.lua: {error}', 'Profile.lua'), 'files': hashes}
    try:
        profile = reader[b'profile'](reader[b'parse'](sources[b'Profile.lua'], b'Profile.lua'), None)
    except lupa.LuaError as error:
        return {'response': failure(str(error).splitlines()[0] if str(error) else 'Profile.lua is not valid',
                                    'Profile.lua'), 'files': hashes}
    jobs = to_json(profile[b'jobs'], 'jobs', 'profile')
    for name in PROFILE_FILES[1:]:
        error = take(name)
        if error and error != 'missing':
            return {'response': failure(f'{name}: {error}', name), 'files': hashes}
    options = {}
    for job in jobs:
        error = take(f'Sets/{job}.lua')
        if error and error != 'missing':
            return {'response': failure(f'Sets/{job}.lua: {error}', f'Sets/{job}.lua'), 'files': hashes}
        module = os.path.join(payload, 'jobs', f'{job}.lua')
        if os.path.isfile(module):   # a job without a bundled module fails inside the reader, with its diagnostic
            try:
                with open(module, 'rb') as handle:
                    options[job.encode('utf-8')] = lua.execute(handle.read())[b'options']
            except (OSError, lupa.LuaError) as error:
                return {'response': failure(f'The bundled {job} module could not load: {error}'), 'files': hashes}
    expected = args.get('expected')
    try:
        result = reader[b'read_profile'](lua.table_from(sources), lua.table_from(options),
                                         _lua_value(lua, expected) if expected else None)
    except lupa.LuaError as error:
        text = str(error)
        return {'response': failure(text.splitlines()[0] if text else 'Lua error'), 'files': hashes}
    response = normalize_response(to_json(result))
    if response.get('ok'):
        wdir = _find_windower_dir(profile_dir, args.get('windower_dir'))
        if wdir:
            job_filter = expected.get('job') if isinstance(expected, dict) else None
            eligibility = check_eligibility(response, wdir, job=job_filter)
            if eligibility:
                response.setdefault('diagnostics', []).extend(eligibility)
    return {'response': response, 'files': hashes}


def _list_of(value) -> list:
    """A Lua array that came back as a '1'..'n' keyed map (an undeclared key), as a list."""
    if isinstance(value, dict):
        return [value[k] for k in sorted(value, key=lambda k: int(k) if str(k).isdigit() else 0)]
    return list(value or [])


def schema_path(value) -> tuple:
    """A schema `path` (array of segments, or a dotted string) as a tuple of strings."""
    if isinstance(value, str):
        return tuple(p for p in value.split('.') if p)
    if isinstance(value, dict):
        value = _list_of(value)
    return tuple(str(p) for p in (value or ()))


SCHEMA_TABLES = ('features', 'protections')


def schema_table(path: tuple):
    """('features' | 'protections', path inside that table) for a schema row path.

    Framework 1.2.0 writes the table first (`{'features','dw_receiver','source'}`, `{'protections','doom_hold'}`;
    a job's rows are `{'features','cor','roll_tp_ceiling'}` inside its Settings.lua job block). A path without
    a table prefix (early v1.4 drafts) is read as relative to `features`."""
    path = tuple(path)
    if len(path) > 1 and path[0] in SCHEMA_TABLES:
        return path[0], path[1:]
    return 'features', path


def normalize_schema(rows, table: str = 'features') -> dict:
    """{path tuple: spec} for the rows of a v1.4 `settings_schema` array that belong to `table` ('features' or
    'protections'), keyed by the path *inside* that table (so `('dw_receiver', 'source')`, `('doom_hold',)`).
    `spec['full_path']` keeps the reader's own path. Rows with an unknown kind or no path are dropped; `values`
    and list defaults become lists."""
    out = {}
    for row in _list_of(rows):
        if not isinstance(row, dict):
            continue
        full, kind = schema_path(row.get('path')), row.get('kind')
        if not full or kind not in SETTING_KINDS:
            continue
        where, path = schema_table(full)
        if where != table or not path:
            continue
        spec = dict(row)
        spec['path'] = path
        spec['full_path'] = full
        spec['table'] = where
        if 'values' in spec:
            spec['values'] = _list_of(spec['values'])
        if kind in LIST_KINDS:
            spec['default'] = _list_of(spec.get('default'))
        elif kind == 'map' and not isinstance(spec.get('default'), dict):
            spec['default'] = {}
        out[path] = spec
    return out


def _shape(features, path, kind) -> None:
    node = features
    for key in path[:-1]:
        node = node.get(key) if isinstance(node, dict) else None
    if not isinstance(node, dict) or path[-1] not in node:
        return
    if kind in LIST_KINDS:
        node[path[-1]] = _list_of(node[path[-1]])
    elif kind == 'map' and not isinstance(node[path[-1]], dict):
        node[path[-1]] = {}            # an empty Lua table came back as []


def normalize_features(features, schema=None):
    """Fix the declared shapes of a `features` map in place; returns it. `schema` is a normalized
    `settings_schema` ({path: spec}); the 1.1.0/1.2.0 list and map leaves are always fixed."""
    if isinstance(features, dict):
        for path in _KNOWN_LISTS:
            _shape(features, path, 'string_list')
        for path in _KNOWN_MAPS:
            _shape(features, path, 'map')
        for path, spec in (schema or {}).items():
            if spec.get('kind') in LIST_KINDS or spec.get('kind') == 'map':
                _shape(features, path, spec['kind'])
    return features


def normalize_response(response: dict) -> dict:
    """The v1.1.0 and v1.4 additions with their declared shapes (see module docstring)."""
    if not isinstance(response, dict):
        return response
    shared_schema = None
    if 'settings_schema' in response:
        response['settings_schema'] = _list_of(response['settings_schema'])
        shared_schema = normalize_schema(response['settings_schema'])
        for row in response['settings_schema']:
            if isinstance(row, dict):
                if 'values' in row:
                    row['values'] = _list_of(row['values'])
                if row.get('kind') in LIST_KINDS:
                    row['default'] = _list_of(row.get('default'))
    if 'stale_settings_jobs' in response:
        response['stale_settings_jobs'] = [str(j) for j in _list_of(response['stale_settings_jobs'])]
    normalize_features(response.get('features'), shared_schema)
    for data in (response.get('jobs') or {}).values():
        if not isinstance(data, dict):
            continue
        job_schema = None
        if 'settings_schema' in data:
            data['settings_schema'] = _list_of(data['settings_schema'])
            job_schema = normalize_schema(data['settings_schema'])
        merged = dict(shared_schema or {})
        merged.update(job_schema or {})
        normalize_features(data.get('features'), merged)
        if isinstance(data.get('mode_order'), dict):
            data['mode_order'] = {str(mode): [str(v) for v in _list_of(values)]
                                  for mode, values in data['mode_order'].items()}
        elif 'mode_order' in data:
            data['mode_order'] = {}                    # an empty table came back as []
        for key in ('mode_defaults', 'default_modes'):
            if key in data and not isinstance(data[key], dict):
                data[key] = {}
        for key in ('custom_modes', 'removed_custom_modes'):
            if key in data:
                values = data[key] if isinstance(data[key], dict) else {}
                data[key] = {family: _list_of(row) for family, row in values.items()}
        for row in data.get('destinations') or ():
            if isinstance(row, dict) and 'sparse' in row:
                row['sparse'] = row['sparse'] is True
    return response


def read(profile_dir: str, expected: dict = None, timeout: float = READ_TIMEOUT,
         windower_dir: str = None) -> dict:
    """Parent side: run `managed_read` in the spawned worker. Returns the same shape as `run`."""
    from .gearswap_reader import _spawn
    payload_args = {'op': 'managed_read', 'profile_dir': profile_dir, 'expected': expected,
                    'payload': payload_dir()}
    if windower_dir:
        payload_args['windower_dir'] = windower_dir
    result = _spawn(payload_args, timeout)
    if 'response' not in result:   # the child failed to answer (timeout, crash)
        return {'response': failure(result.get('error') or 'The framework read did not answer'), 'files': {}}
    normalize_response(result.get('response'))
    return result


def check_version(response: dict) -> str:
    """'' when the app understands this response; else the player-facing reason (copy-and-paste only)."""
    version = response.get('response_version')
    if version not in SUPPORTED_RESPONSE_VERSIONS:
        return f'Framework version not supported (reader response {version}). Copy and paste still works.'
    return ''


def manifest_features(raw: bytes) -> set:
    """The `features` a framework manifest declares (contract v1.3 §3), read as literal data by the bundled strict
    manifest validator. An older manifest without `features`, or one that doesn't validate, declares none."""
    try:
        from lupa import luajit21 as lupa
    except ImportError:
        return set()
    try:
        with open(os.path.join(payload_dir(), 'core', 'managed_data.lua'), 'rb') as handle:
            managed = handle.read()
        lua = lupa.LuaRuntime(encoding=None, unpack_returned_tuples=True, register_eval=False, register_builtins=False)
        reader = lua.execute(managed)
        result = reader[b'manifest'](reader[b'parse'](raw, b'manifest.lua'))
    except (OSError, lupa.LuaError):
        return set()
    features = result[b'features']
    if features is None:
        return set()
    return {features[i].decode('utf-8') for i in range(1, len(features) + 1) if isinstance(features[i], bytes)}


def installed_features(windower_dir: str, *, min_version: tuple[int, ...] = ()) -> set:
    """Tier 1 feature IDs the framework installed under `windower_dir` runs: the app offers a Tier 1 toggle,
    destination or command only when this names it (contract v1.3 §3 gate)."""
    if not windower_dir:
        return set()
    from . import framework_install, framework_writer
    root = framework_install.data_root(windower_dir)
    path = os.path.join(root, 'PlayerSystem', 'manifest.lua')
    try:
        framework_writer._check_no_redirect(root, path)
        if os.path.getsize(path) > MAX_FILE_BYTES:
            return set()
        with open(path, 'rb') as handle:
            raw = handle.read(MAX_FILE_BYTES + 1)
    except (OSError, framework_writer.WriterRefused):
        return set()
    # Only an installed manifest the app trusts unlocks features: a hand-edited or other-lane manifest gets none.
    trusted = dict(framework_install.PRIOR_MANIFESTS)
    trusted.update((digest, version) for version, digest in framework_install.TRUSTED_MANIFESTS.items())
    version = trusted.get(hashlib.sha256(raw).hexdigest())
    if version is None or framework_install._version_key(version) < min_version:
        return set()
    return manifest_features(raw)
