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
"""
import hashlib
import os
import sys

PROFILE_FILES = ('Profile.lua', 'Equipment.lua', 'Settings.lua', 'Hotkeys.lua', 'Controls.lua')   # all optional but Profile
MAX_FILE_BYTES = 2 * 1024 * 1024        # the reader's own `bytes` limit; larger files are refused before Lua
SUPPORTED_RESPONSE_VERSIONS = (1, 2)
READ_TIMEOUT = 15.0
# Keys whose values are arrays (v1 interface note, plus the v2 handoff); everything else that is a table is a map.
_ARRAYS = {'diagnostics', 'path', 'bases', 'aliases', 'chain', 'augments', 'layers', 'definition_ids',
           'destinations', 'canonical_path', 'protected_ammo', 'args'}
# Maps whose keys are names the player or the reader chose (set IDs, record IDs, record field names). A key in
# one of these is never an array marker: a set called `chain` or a record called `augments` is still a map.
_KEYED_BY_NAME = {'definitions', 'edit_targets', 'records', 'fields'}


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
    return {'response': normalize_response(to_json(result)), 'files': hashes}


def _list_of(value) -> list:
    """A Lua array that came back as a '1'..'n' keyed map (an undeclared key), as a list."""
    if isinstance(value, dict):
        return [value[k] for k in sorted(value, key=lambda k: int(k) if str(k).isdigit() else 0)]
    return list(value or [])


def normalize_features(features):
    """Fix the declared shapes of a `features` map in place (no_swap_gear.items is an array); returns it."""
    if isinstance(features, dict):
        no_swap = features.get('no_swap_gear')
        if isinstance(no_swap, dict) and 'items' in no_swap:
            no_swap['items'] = _list_of(no_swap['items'])
        moonshade = features.get('moonshade')
        if isinstance(moonshade, dict) and isinstance(moonshade.get('tp_bonus'), list):
            moonshade['tp_bonus'] = {}
    return features


def normalize_response(response: dict) -> dict:
    """The v1.1.0 additions with their declared shapes (see module docstring)."""
    if isinstance(response, dict):
        normalize_features(response.get('features'))
        for data in (response.get('jobs') or {}).values():
            if isinstance(data, dict):
                normalize_features(data.get('features'))
    return response


def read(profile_dir: str, expected: dict = None, timeout: float = READ_TIMEOUT) -> dict:
    """Parent side: run `managed_read` in the spawned worker. Returns the same shape as `run`."""
    from .gearswap_reader import _spawn
    result = _spawn({'op': 'managed_read', 'profile_dir': profile_dir, 'expected': expected,
                     'payload': payload_dir()}, timeout)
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


def installed_features(windower_dir: str) -> set:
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
    trusted = set(framework_install.TRUSTED_MANIFESTS.values()) | set(framework_install.PRIOR_MANIFESTS)
    if hashlib.sha256(raw).hexdigest() not in trusted:
        return set()
    return manifest_features(raw)
