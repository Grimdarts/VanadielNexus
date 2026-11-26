"""A mock contract v1.4 reader for app tests (written while `gearswap/` was Framework 1.1.0; kept for edge cases).

It parses `Settings.lua` with the bundled framework's literal parser (`managed_data.parse`, so spans and insertion
targets are real byte offsets) and answers with the v1.4 additions the app reads: `settings_schema`, per-job
`settings_schema` / `mode_order` / `mode_defaults` / `default_modes`, `stale_settings_jobs`, and the extended
`settings_edit_targets` (enum/list spans, per-job `features_table` / `feature_tables`, `default_modes_table`,
`default_modes.<Mode>.{value_span,entry_span}`). It validates the closed schema like the real reader would, so a
bad candidate comes back `ok = false`.
"""
import hashlib
import os

from lupa import luajit21 as lupa

from vanadiel_nexus.core import framework_read

_PAYLOAD = framework_read.payload_dir()
_RUNTIME = {}


def _parser():
    if 'M' not in _RUNTIME:
        lua = lupa.LuaRuntime(encoding=None, unpack_returned_tuples=True, register_eval=False,
                              register_builtins=False)
        with open(os.path.join(_PAYLOAD, 'core', 'managed_data.lua'), 'rb') as handle:
            _RUNTIME['M'] = lua.execute(handle.read())
    return _RUNTIME['M']


# Row shapes exactly as framework 1.2.0's `managed_data.lua` `describe()` writes them: every path starts with its
# table (`features` or `protections`), `protections.*` rows carry no `feature`, and a job's rows sit inside its
# Settings.lua job block (`{'features','cor','roll_tp_ceiling'}`). Two rows use other path spellings the reader
# normalizes (a '1'..'n' map, a dotted string) so the app keeps accepting them.
SHARED_SCHEMA = [
    {'path': {'1': 'features', '2': 'town_idle'}, 'kind': 'bool', 'default': True, 'feature': 'town_idle'},
    {'path': ['features', 'kiting', 'movement_detect'], 'kind': 'bool', 'default': False, 'feature': 'kiting'},
    {'path': ['features', 'kiting', 'engaged'], 'kind': 'bool', 'default': False, 'feature': 'kiting'},
    {'path': ['features', 'th', 'enabled'], 'kind': 'bool', 'default': True, 'feature': 'th'},
    {'path': ['features', 'th', 'tag_ttl'], 'kind': 'int', 'min': 30, 'max': 600, 'default': 180, 'feature': 'th'},
    {'path': ['features', 'moonshade', 'tp_bonus'], 'kind': 'map', 'default': [], 'feature': 'moonshade'},
    {'path': ['features', 'no_swap_gear', 'enabled'], 'kind': 'bool', 'default': True, 'feature': 'no_swap_gear'},
    {'path': ['features', 'no_swap_gear', 'items'], 'kind': 'string_list', 'default': [],
     'feature': 'no_swap_gear'},
    {'path': ['features', 'cp', 'enabled'], 'kind': 'bool', 'default': False, 'feature': 'cp'},
    {'path': ['features', 'dw_receiver', 'source'], 'kind': 'enum', 'values': ['Off', 'GearInfo', 'HasteInfo'],
     'default': 'Off', 'feature': 'dw_receiver'},
    {'path': ['features', 'dw_receiver', 'timeout'], 'kind': 'num', 'min': 1, 'max': 30, 'default': 5,
     'feature': 'dw_receiver'},
    {'path': ['features', 'enchantment', 'enabled'], 'kind': 'bool', 'default': False, 'feature': 'enchantment'},
    {'path': ['features', 'enchantment', 'allowed_items'], 'kind': 'id_list',
     'values': [28540, 26164, 26165, 27556], 'default': {'1': 28540}, 'feature': 'enchantment'},
    {'path': 'features.required_gear.allow_weapon_swap', 'kind': 'bool', 'default': True,
     'feature': 'required_gear'},
    {'path': ['features', 'run', 'ignore_sird'], 'kind': 'string_list', 'default': [], 'feature': 'run'},
    {'path': ['protections', 'ammo_guard'], 'kind': 'bool', 'default': True},
    {'path': ['protections', 'buff_cancel'], 'kind': 'bool', 'default': True},
    {'path': ['protections', 'crisis_defense'], 'kind': 'bool', 'default': True},
    {'path': ['protections', 'doom_hold'], 'kind': 'bool', 'default': True},
    {'path': ['protections', 'buff_cancel', 'monomi'], 'kind': 'bool', 'default': False},
]
JOB_SCHEMA = {
    'RDM': [
        {'path': ['features', 'aftermath', 'enabled'], 'kind': 'bool', 'default': False, 'feature': 'aftermath'},
        {'path': ['features', 'aftermath', 'weapon_ids'], 'kind': 'id_list', 'default': [],
         'feature': 'aftermath'},
        {'path': ['features', 'rdm', 'enfeeble_timers'], 'kind': 'bool', 'default': False, 'feature': 'rdm'},
        {'path': ['features', 'rdm', 'enspell_tp_ceiling'], 'kind': 'int', 'min': 0, 'max': 3000, 'default': 0,
         'feature': 'rdm'},
    ],
    'THF': [{'path': ['features', 'thf', 'sata_feint'], 'kind': 'bool', 'default': False, 'feature': 'thf'}],
    'COR': [
        {'path': ['features', 'ammo', 'ranged_id'], 'kind': 'int', 'min': 0, 'max': 65535, 'default': 0,
         'feature': 'cor'},
        {'path': ['features', 'cor', 'roll_restore_timeout'], 'kind': 'int', 'min': 1, 'max': 30, 'default': 3,
         'feature': 'cor'},
        {'path': ['features', 'cor', 'roll_tp_ceiling'], 'kind': 'int', 'min': 0, 'max': 3000, 'default': 300,
         'feature': 'cor'},
    ],
}
PROTECTION_DEFAULTS = {'crisis_defense': True, 'doom_hold': True, 'buff_cancel': True, 'ammo_guard': True}
# The list fields framework 1.2.0 gives `feature_list_tables` insertion metadata for (`setting_targets` `lists`).
LIST_FIELDS = {'no_swap_gear': 'items', 'enchantment': 'allowed_items', 'aftermath': 'weapon_ids',
               'sam': 'proc_weapon_ids', 'run': 'ignore_sird', 'bst': 'always_swap_moves'}
MODE_ORDER = {'RDM': {'SleepMode': ['Normal', 'Duration'], 'EnspellMode': ['Normal', 'Fencer', 'ZeroDamage']},
              'THF': {'TH': ['None', 'Tag', 'Fulltime', 'SATA']},
              'COR': {'RollMode': ['Adaptive', 'PreserveTP', 'AllowSwap']}}
MODE_DEFAULTS = {'RDM': {'SleepMode': 'Normal', 'EnspellMode': 'Normal'}, 'THF': {'TH': 'Tag'},
                 'COR': {'RollMode': 'Adaptive'}}
FEATURES = {'elemental_belt', 'kiting', 'lockstyle', 'lugra', 'macros', 'moonshade', 'no_swap_gear', 'received',
            'sleep_wakeup', 'th', 'town_idle', 'transport_lock', 'cp', 'dw_receiver', 'enchantment',
            'required_gear', 'aftermath', 'rdm', 'thf', 'run', 'cor'}


def _key(k):
    return k.decode('utf-8') if isinstance(k, bytes) else int(k) if isinstance(k, float) else k


def _node(lnode):
    value = lnode[b'value']
    span = {'start': int(lnode[b'span'][b'start']), 'finish': int(lnode[b'span'][b'finish'])}
    if lupa.lua_type(value) == 'table':
        children = {_key(k): _node(v) for k, v in value.items()}
        tail = lnode[b'tail']
        entries = lnode[b'entries']
        return {'table': True, 'shape': (lnode[b'shape'] or b'').decode(), 'children': children, 'span': span,
                'tail': None if tail is None else {
                    'after': int(tail[b'after']) if tail[b'after'] is not None else None,
                    'separator': (tail[b'separator'] or b',').decode(), 'trailing': bool(tail[b'trailing'])},
                'entries': {_key(k): {'start': int(v[b'start']), 'finish': int(v[b'finish'])}
                            for k, v in (entries.items() if entries is not None else ())}}
    if isinstance(value, bytes):
        value = value.decode('utf-8')
    elif isinstance(value, float) and value.is_integer():
        value = int(value)
    return {'table': False, 'value': value, 'span': span}


def _plain(node):
    if not node['table']:
        return node['value']
    if node['shape'] == 'array':
        return [_plain(node['children'][i]) for i in sorted(node['children'])]
    return {k: _plain(v) for k, v in node['children'].items()}


def _insertion(node):
    if node is None or not node['table']:
        return None
    tail = node['tail'] or {}
    return {'table_span': node['span'], 'after': tail.get('after') or node['span']['start'] + 1,
            'separator': tail.get('separator'), 'trailing_separator': tail.get('trailing', False),
            'empty': node['tail'] is None}


def _spans(node, schema, prefix=()):
    """Spans of every leaf a schema declares (scalars, enums, lists) and of 1.1.0 scalars, nested like the tree."""
    out = {}
    for key, child in (node or {}).get('children', {}).items():
        path = prefix + (key,)
        if not child['table'] or path in schema:
            if child['table'] and schema.get(path, {}).get('kind') == 'map':
                continue
            out[key] = child['span']
        elif child['shape'] != 'array':
            out[key] = _spans(child, schema, path)
    return out


def _schema(rows, table='features'):
    return framework_read.normalize_schema(rows, table)


def _list_targets(features_node, spans):
    """`feature_list_tables` and the whole-list spans, as framework 1.2.0's `setting_targets` writes them."""
    out = {}
    for key, record in (features_node or {}).get('children', {}).items():
        name = LIST_FIELDS.get(key)
        if not record['table'] or record['shape'] == 'array' or not name:
            continue
        child = record['children'].get(name)
        if child is None or not child['table']:
            continue
        out[key] = {name: _insertion(child)}
        spans.setdefault(key, {})[name] = child['span']
    return out


def _check(features, schema, where):
    """A diagnostic for the first value that breaks the closed schema, else None."""
    def walk(node, prefix):
        for key, value in (node or {}).items():
            path = prefix + (key,)
            spec = schema.get(path)
            if spec is None:
                if isinstance(value, dict) and any(p[:len(path)] == path for p in schema):
                    problem = walk(value, path)
                    if problem:
                        return problem
                    continue
                return f'{where}.{".".join(path)} is not a known setting'
            kind = spec['kind']
            if kind in ('string_list', 'id_list') and value == {}:
                value = []                      # an empty Lua table
            if kind == 'bool' and not isinstance(value, bool):
                return f'{where}.{".".join(path)} must be true or false'
            if kind in ('int', 'num') and (isinstance(value, bool) or not isinstance(value, (int, float))
                                           or ('min' in spec and value < spec['min'])
                                           or ('max' in spec and value > spec['max'])):
                return f'{where}.{".".join(path)} is out of range'
            if kind == 'enum' and value not in spec['values']:
                return f'{where}.{".".join(path)} must be one of {spec["values"]}'
            if kind in ('string_list', 'id_list'):
                if not isinstance(value, list) or ('values' in spec and any(v not in spec['values'] for v in value)):
                    return f'{where}.{".".join(path)} has a value that is not allowed'
        return None
    return walk(features, ())


def _merge(base, over):
    out = {k: (dict(v) if isinstance(v, dict) else list(v) if isinstance(v, list) else v) for k, v in base.items()}
    for key, value in (over or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


def _defaults(schema):
    out = {}
    for path, spec in schema.items():
        node = out
        for key in path[:-1]:
            node = node.setdefault(key, {})
        default = spec.get('default')
        node[path[-1]] = list(default) if isinstance(default, list) else default
    return out


def make_reader(jobs=('THF', 'RDM'), *, stale=(), legacy=False):
    """A reader(profile_dir, expected) answering like the bundled v1.4 reader for this Settings.lua."""
    shared_rows = SHARED_SCHEMA
    shared_schema = _schema(shared_rows)

    def reader(profile_dir, expected=None):
        files = {}
        for name in ('Profile.lua', 'Equipment.lua', 'Settings.lua', 'Hotkeys.lua', 'Controls.lua',
                     *(f'Sets/{j}.lua' for j in jobs)):
            path = os.path.join(profile_dir, *name.split('/'))
            if os.path.isfile(path):
                with open(path, 'rb') as handle:
                    files[name] = hashlib.sha256(handle.read()).hexdigest()
        with open(os.path.join(profile_dir, 'Settings.lua'), 'rb') as handle:
            raw = handle.read()
        try:
            doc = _parser()[b'parse'](raw, b'Settings.lua')
        except lupa.LuaError as error:
            return {'response': {'response_version': 2, 'ok': False,
                                 'diagnostics': [{'message': str(error).splitlines()[0]}]}, 'files': files}
        root = _node(doc[b'root'])
        body = root['children']
        shared = body.get('shared') or {'children': {}}
        features_node = shared['children'].get('features')
        shared_features = _plain(features_node) if features_node else {}
        problem = _check(shared_features, shared_schema, 'shared.features')
        jobs_node = body.get('jobs')
        settings_jobs = (jobs_node or {}).get('children', {})
        response_jobs, target_jobs = {}, {}
        effective = _merge(_defaults(shared_schema), shared_features)
        for job in jobs:
            job_schema = _schema(JOB_SCHEMA.get(job, []))
            merged_schema = dict(shared_schema)
            merged_schema.update(job_schema)
            node = settings_jobs.get(job)
            values = _plain(node) if node else {}
            own = values.get('features') or {}
            problem = problem or _check(own, merged_schema, f'jobs.{job}.features')
            modes = values.get('default_modes') or {}
            for mode, value in modes.items():
                if value not in MODE_ORDER.get(job, {}).get(mode, ()):
                    problem = problem or f'jobs.{job}.default_modes.{mode} is not a {job} mode value'
            job_effective = _merge(_merge(effective, _defaults(job_schema)), own)
            revision = 'ps-rev-1:' + hashlib.sha256(raw + job.encode()).hexdigest()[:16]
            data = {'revision': revision, 'features': job_effective,
                    'lockstyle': values.get('lockstyle'), 'macros': values.get('macros')}
            if not legacy:
                data.update({'settings_schema': JOB_SCHEMA.get(job, []), 'mode_order': MODE_ORDER.get(job, {}),
                             'mode_defaults': MODE_DEFAULTS.get(job, {}), 'default_modes': dict(modes)})
            response_jobs[job] = data
            dto = {'table': _insertion(node), 'features': {}, 'protections': {}}
            if node:
                children = node['children']
                features = children.get('features')
                dto['features'] = _spans(features, merged_schema) if features else {}
                dto['features_table'] = _insertion(features)
                dto['feature_tables'] = {k: _insertion(v) for k, v in (features or {}).get('children', {}).items()
                                         if v['table'] and v['shape'] != 'array'}
                dto['feature_list_tables'] = _list_targets(features, dto['features'])
                lock = children.get('lockstyle')
                dto['lockstyle_span'] = lock and lock['span']
                dto['lockstyle_entry_span'] = node['entries'].get('lockstyle')
                macros = children.get('macros')
                dto['macros_span'] = macros and macros['span']
                dto['macros_entry_span'] = node['entries'].get('macros')
                default_modes = children.get('default_modes')
                dto['default_modes_table'] = _insertion(default_modes)
                dto['default_modes'] = {mode: {'value_span': entry['span'],
                                               'entry_span': default_modes['entries'][mode]}
                                        for mode, entry in (default_modes or {}).get('children', {}).items()}
                dto = {k: v for k, v in dto.items() if v is not None}
            target_jobs[job] = dto
        if problem:
            return {'response': {'response_version': 2, 'ok': False, 'diagnostics': [{'message': problem}]},
                    'files': files}
        shared_spans = _spans(features_node, shared_schema) if features_node else {}
        list_tables = _list_targets(features_node, shared_spans)
        targets = {
            'shared': {'table': _insertion(shared if shared.get('table') else None),
                       'features': shared_spans,
                       'protections': _spans(shared['children'].get('protections'), {}) if shared.get('table') else {},
                       'features_table': _insertion(features_node),
                       'feature_tables': {k: _insertion(v) for k, v in (features_node or {}).get('children', {}).items()
                                          if v['table'] and v['shape'] != 'array'},
                       'feature_list_tables': list_tables},
            'jobs': target_jobs, 'jobs_table': _insertion(jobs_node), 'root_table': _insertion(root)}
        items = (list_tables.get('no_swap_gear') or {}).get('items')
        if items is not None:
            targets['shared']['no_swap_items_table'] = items          # the legacy name stays
        targets['shared'] = {k: v for k, v in targets['shared'].items() if v is not None}
        protections_node = shared['children'].get('protections')
        protections = dict(PROTECTION_DEFAULTS)
        protections.update(_plain(protections_node) if protections_node else {})
        response = {'response_version': 2, 'ok': True, 'profile': {'jobs': list(jobs)},
                    'features': effective, 'protections': protections, 'jobs': response_jobs,
                    'settings_edit_targets': targets}
        if not legacy:
            response['settings_schema'] = shared_rows
        if stale:
            response['stale_settings_jobs'] = {str(i + 1): j for i, j in enumerate(stale)}
        return {'response': framework_read.normalize_response(response), 'files': files}

    return reader


V14_SETTINGS = b"""-- v1.4 test profile settings
return {
    schema = 1, kind = 'settings',
    shared = {
        features = {
            kiting = {movement_detect = false, engaged = false},
            dw_receiver = {source = 'Off'},
            enchantment = {enabled = true, allowed_items = {28540}},
        },
    },
    jobs = {
        RDM = {
            lockstyle = 3,
            features = {rdm = {enspell_tp_ceiling = 0}},
            default_modes = {SleepMode = 'Normal'},
        },
        THF = {lockstyle = 12},
    },
}
"""
