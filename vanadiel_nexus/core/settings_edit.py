"""Narrow `Settings.lua` writer (contract v1.3 §5 D5/D10/D11, extended by v1.4 for framework 1.2.0). Qt-free.

What it may change, and nothing else:

- **D5** existing leaves under `shared.features.*` and `shared.protections.*`, and adding a name to
  `features.no_swap_gear.items`. *(v1.4)* A leaf is any `bool`/`int`/`num`/`enum` key, or a closed
  `string_list`/`id_list`, that the reader's `settings_schema` declares (the 1.1.0 schema below when the reader
  returns none). `map` leaves stay read-only;
- **D10** per-job `jobs.<JOB>.lockstyle` (1–200) and `jobs.<JOB>.macros = {book, set, subjobs = {<SUB> = {book,
  set}}}` (book 1–40, set 1–10): set, replace or clear, creating `jobs` / `jobs.<JOB>` only when missing;
- **D11** when a feature value has no bytes in the file (profiles made before 1.1.0): the whole standard `features`
  block (the `examples/Settings.lua` block, current effective values) when `shared.features` is missing, else just
  the missing key in its documented shape inside its existing table;
- *(v1.4)* per-job `jobs.<JOB>.features.<path>` leaves declared by that job's `settings_schema` (or a shared
  leaf the job overrides): replace, or insert the leaf / record / `features` table when missing;
- *(v1.4)* per-job `jobs.<JOB>.default_modes.<Mode>`: set, replace or clear, validated against the job's
  `mode_order` from the reader.
- *(framework 1.2.4 reader, LC-46)* "Controls start on": `shared.controls` and `jobs.<JOB>.controls`, as a boolean
  or a `{enabled = …}` map: replace the value, add `enabled` to a map, add the entry, or clear a job's entry.

Edits are spliced into the original bytes at the reader's `settings_edit_targets` (comments, BOM, line endings and
every unrelated byte kept), the candidate is re-read through the trusted reader in a temp copy of the profile, and
the requested values must come back as the effective values. `commit_settings_edit` writes through
`framework_writer.commit_bytes` (held handles, backup, journal, readback). `map` values (e.g.
`moonshade.tp_bonus` weapon names) stay read-only here.
"""
import copy
import hashlib
import math
import os
import re
import shutil
from dataclasses import dataclass, field

from . import framework_install, framework_read, framework_writer
from .framework_edit import Refusal, _insertion, _lua_string, _profile_copy, _remove_entry

SETTINGS_FILE = 'Settings.lua'
JOB_CODES = ('WAR', 'MNK', 'WHM', 'BLM', 'RDM', 'THF', 'PLD', 'DRK', 'BST', 'BRD', 'RNG', 'SAM', 'NIN', 'DRG',
             'SMN', 'BLU', 'COR', 'PUP', 'DNC', 'SCH', 'GEO', 'RUN')
LOCKSTYLE_RANGE = (1, 200)
BOOK_RANGE = (1, 40)
SET_RANGE = (1, 10)
LIST_MAX = 64                 # entries in one string_list / id_list value
NAME_MAX = 60                 # characters in one string_list entry
ID_RANGE = (1, 65535)         # an item / resource ID in an id_list
MACRO_MAP_PATHS = {
    'BLU': ('blu', 'spellset_macros'),
    'SMN': ('smn', 'avatar_macros'),
}
MACRO_MAP_GATE = 'macro_maps'

# The 1.1.0 §3 schema, in the order of examples/Settings.lua, used when the reader returns no `settings_schema`.
# A leaf is ('bool',), ('int', min, max), ('num', min, positive) or ('list',); a record is a dict. `tp_bonus` is a
# weapon-name map the app never writes.
FEATURE_SCHEMA = {
    'town_idle': ('bool',),
    'kiting': {'movement_detect': ('bool',), 'engaged': ('bool',)},
    'sleep_wakeup': {'enabled': ('bool',), 'hp_floor': ('int', 1, None), 'cancel_stoneskin': ('bool',)},
    'received': {'enabled': ('bool',), 'timeout': ('num', 0, True)},
    'elemental_belt': ('bool',),
    'moonshade': {'enabled': ('bool',), 'threshold': ('int', 0, 3000), 'tp_bonus': ('map',)},
    'lugra': {'enabled': ('bool',), 'engaged': ('bool',)},
    'th': {'enabled': ('bool',)},
    'no_swap_gear': {'enabled': ('bool',), 'items': ('list',)},
    'transport_lock': {'enabled': ('bool',), 'window': ('num', 0, True)},
    'lockstyle': {'enabled': ('bool',), 'delay': ('num', 0, False)},
    'macros': {'enabled': ('bool',)},
}
PROTECTION_KEYS = ('crisis_defense', 'doom_hold', 'ammo_guard', 'buff_cancel')
# The manifest feature ID that gates a feature is its top-level key (contract v1.3 §3), or the schema row's
# `feature` (v1.4). A job's own record (`jobs.PLD.features.pld`) and its default modes are gated by the lowercase
# job ID (`pld`).


@dataclass(frozen=True)
class SettingsEdit:
    """One requested change.

    kind 'feature'      path = ('kiting', 'engaged') or ('town_idle',), value = bool/number/str/list
    kind 'protection'   path = ('doom_hold',) or ('buff_cancel', 'monomi'), value = bool (existing leaves only;
                        any `protections.*` bool the reader's schema declares, always available: no manifest gate)
    kind 'no_swap_add'  value = item name
    kind 'lockstyle'    job, value = int, or None to clear
    kind 'macros'       job, value = {'book', 'set', 'subjobs': {SUB: {'book', 'set'}}}, or None to clear
    kind 'job_feature'  job, path = ('pld', 'max_hp_floor'), value = bool/number/str/list   (v1.4)
    kind 'default_mode' job, path = ('RollMode',), value = one of mode_order, or None to clear   (v1.4)
    kind 'controls_enabled'  job = '' for shared, value = bool: whether Controls starts on (framework 1.2.4
                        reader, LC-46). With a job, value None clears that job's own setting so the shared one
                        applies again (the whole `jobs.<JOB>.controls` entry goes).
    """
    kind: str
    path: tuple = ()
    value: object = None
    job: str = ''


@dataclass
class SettingsChange:
    label: str
    before: str
    after: str


@dataclass
class SettingsEditPlan:
    profile_dir: str
    data_root: str
    destination: str
    preimage: bytes
    candidate: bytes
    changes: list
    dependencies: list
    expected: dict
    revisions_after: dict
    effective_after: dict = field(default_factory=dict)   # {'features', 'jobs': {JOB: {lockstyle, macros}}, ...}
    inserted_block: bool = False
    overridden: dict = field(default_factory=dict)  # {'kiting.engaged': ['THF']}: jobs whose own value still wins


@dataclass
class SettingsView:
    """What the settings dialog needs from one reader response (v1.4, with 1.1.0 fallbacks)."""
    shared_schema: dict                 # {path: spec} for shared.features; built from FEATURE_SCHEMA when legacy
    job_schemas: dict                   # {JOB: {path: spec}} for jobs.<JOB>.features (job-only records)
    job_features: dict                  # {JOB: effective jobs.<JOB>.features}
    mode_order: dict                    # {JOB: {Mode: [values]}}
    mode_defaults: dict                 # {JOB: {Mode: value}} framework defaults
    default_modes: dict                 # {JOB: {Mode: value}} saved in Settings.lua
    overrides: dict                     # {JOB: {path}} shared leaves the job sets itself
    stale_jobs: list                    # Settings.lua jobs the profile doesn't use (skipped by the reader)
    legacy: bool                        # True when the reader returned no settings_schema (framework 1.1.0)
    protection_schema: dict = field(default_factory=dict)   # {path: spec} for shared.protections (v1.4; no gate)
    protections: dict = field(default_factory=dict)         # effective protections
    protection_written: set = field(default_factory=set)    # protection paths with bytes in Settings.lua


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _default_reader(profile_dir: str, expected: dict = None) -> dict:
    return framework_read.read(profile_dir, expected)


# ---- schema -------------------------------------------------------------------------------------------------

def _leaf_schema(path):
    node = FEATURE_SCHEMA
    for key in path:
        if not isinstance(node, dict) or key not in node:
            return None
        node = node[key]
    return node


def _legacy_spec(path, leaf) -> dict:
    kind = {'list': 'string_list'}.get(leaf[0], leaf[0])
    spec = {'path': tuple(path), 'kind': kind, 'feature': path[0], 'legacy': leaf}
    if leaf[0] == 'int':
        spec['min'] = leaf[1]
        if leaf[2] is not None:
            spec['max'] = leaf[2]
    elif leaf[0] == 'num':
        spec['min'] = leaf[1]
    return spec


def legacy_schema() -> dict:
    """FEATURE_SCHEMA as {path: spec}, in examples/Settings.lua order."""
    out = {}
    for key, node in FEATURE_SCHEMA.items():
        if isinstance(node, dict):
            for leaf, spec in node.items():
                out[(key, leaf)] = _legacy_spec((key, leaf), spec)
        else:
            out[(key,)] = _legacy_spec((key,), node)
    return out


def schema_specs(response: dict):
    """(shared {path: spec}, {JOB: {path: spec}}) from a reader response. The 1.1.0 schema fills in any 1.1.0 key
    the reader's schema leaves out, and is the whole shared schema when the reader returns none."""
    response = response or {}
    shared = legacy_schema()
    if 'settings_schema' in response:
        for path, spec in framework_read.normalize_schema(response.get('settings_schema')).items():
            spec = dict(spec, source='reader')
            if path in shared:
                spec['legacy'] = shared[path]['legacy']
            shared[path] = spec
    jobs = {}
    for job, data in (response.get('jobs') or {}).items():
        if isinstance(data, dict) and 'settings_schema' in data:
            jobs[job] = framework_read.normalize_schema(data.get('settings_schema'))
    return shared, jobs


def protection_specs(response: dict) -> dict:
    """{path: spec} for the `protections.*` rows of the reader's top-level `settings_schema` (v1.4). These have no
    manifest `feature`: base protections are always available. Empty for a 1.1.0 reader."""
    response = response or {}
    if 'settings_schema' not in response:
        return {}
    return {path: dict(spec, source='reader')
            for path, spec in framework_read.normalize_schema(response.get('settings_schema'), 'protections').items()
            if spec.get('kind') == 'bool'}


def _span_paths(node, prefix=()) -> set:
    out = set()
    for key, value in (node or {}).items():
        if _is_span(value):
            out.add(prefix + (key,))
        elif isinstance(value, dict):
            out |= _span_paths(value, prefix + (key,))
    return out


def list_table(dto: dict, path: tuple):
    """Insertion metadata for the list at feature `path` (`(record, list)`) in one `settings_edit_targets` group:
    `feature_list_tables.<record>.<list>` (framework 1.2.0), or the legacy shared `no_swap_items_table`."""
    if len(path) != 2:
        return None
    found = ((dto or {}).get('feature_list_tables') or {}).get(path[0]) or {}
    if isinstance(found, dict) and found.get(path[1]) is not None:
        return found[path[1]]
    if tuple(path) == ('no_swap_gear', 'items'):
        return (dto or {}).get('no_swap_items_table')
    return None


def is_macro_map_path(job: str, path: tuple) -> bool:
    """True only for the two declared editable macro maps (BLU spellset_macros, SMN avatar_macros)."""
    return MACRO_MAP_PATHS.get((job or '').upper()) == tuple(path)


def is_plain_macro_entry(value) -> bool:
    """True when `value` is a plain `{book: int, set: int}` macro-map entry the table editor understands."""
    if not isinstance(value, dict) or set(value) != {'book', 'set'}:
        return False
    book, set_no = value.get('book'), value.get('set')
    return (not isinstance(book, bool) and isinstance(book, int)
            and not isinstance(set_no, bool) and isinstance(set_no, int))


def map_table(dto: dict, path: tuple):
    """Edit metadata `{table, entry_span, entries}` for a declared macro map `(record, name)` in one
    `settings_edit_targets` group (framework 1.2.28), or None."""
    if len(path) != 2:
        return None
    found = ((dto or {}).get('feature_map_tables') or {}).get(path[0]) or {}
    entry = found.get(path[1]) if isinstance(found, dict) else None
    return entry if isinstance(entry, dict) else None


def job_overrides(response: dict) -> dict:
    """{JOB: {path}}: shared feature leaves a job's own `jobs.<JOB>.features` sets (its value wins)."""
    out = {}
    targets = (response or {}).get('settings_edit_targets') or {}
    for job, dto in (targets.get('jobs') or {}).items():
        paths = set()

        def walk(node, prefix):
            for key, value in (node or {}).items():
                if isinstance(value, dict) and 'start' in value and 'finish' in value:
                    paths.add(prefix + (key,))
                elif isinstance(value, dict):
                    walk(value, prefix + (key,))
        walk((dto or {}).get('features'), ())
        if paths:
            out[job] = paths
    return out


def settings_view(response: dict) -> SettingsView:
    response = response or {}
    shared, jobs_schema = schema_specs(response)
    jobs = response.get('jobs') or {}
    return SettingsView(
        shared, jobs_schema,
        {j: (d or {}).get('features') or {} for j, d in jobs.items()},
        {j: dict((d or {}).get('mode_order') or {}) for j, d in jobs.items()},
        {j: dict((d or {}).get('mode_defaults') or {}) for j, d in jobs.items()},
        {j: dict((d or {}).get('default_modes') or {}) for j, d in jobs.items()},
        {j: paths & set(shared) for j, paths in job_overrides(response).items() if paths & set(shared)},
        list(response.get('stale_settings_jobs') or []),
        'settings_schema' not in response,
        protection_specs(response),
        dict(response.get('protections') or {}),
        _span_paths(((response.get('settings_edit_targets') or {}).get('shared') or {}).get('protections')))


# ---- values -------------------------------------------------------------------------------------------------

def _check_value(spec, value, label):
    kind = spec[0]
    if kind == 'bool':
        if not isinstance(value, bool):
            return Refusal(f'{label} must be on or off.')
    elif kind == 'int':
        if isinstance(value, bool) or not isinstance(value, int):
            return Refusal(f'{label} must be a whole number.')
        low, high = spec[1], spec[2]
        if value < low or (high is not None and value > high):
            return Refusal(f'{label} must be {low}–{high}.' if high is not None else f'{label} must be at least {low}.')
    elif kind == 'num':
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            return Refusal(f'{label} must be a number.')
        if value < spec[1] or (spec[2] and value <= 0):
            return Refusal(f'{label} must be more than 0.' if spec[2] else f'{label} must be 0 or more.')
    else:
        return Refusal(f'{label} is not something the app edits.')
    return None


def _range_text(low, high) -> str:
    if low is not None and high is not None:
        return f'{low}–{high}'
    return f'at least {low}' if low is not None else f'at most {high}'


def _check_spec(spec, value, label):
    """Refusal or None for `value` against a v1.4 schema spec (dict). A 1.1.0 key is also held to its old rule."""
    legacy = spec.get('legacy')
    if legacy is not None and legacy[0] in ('bool', 'int', 'num'):
        problem = _check_value(legacy, value, label)
        if problem:
            return problem
    kind = spec.get('kind')
    low, high = spec.get('min'), spec.get('max')
    if kind == 'bool':
        if not isinstance(value, bool):
            return Refusal(f'{label} must be on or off.')
    elif kind in ('int', 'num'):
        if kind == 'int' and (isinstance(value, bool) or not isinstance(value, int)):
            return Refusal(f'{label} must be a whole number.')
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            return Refusal(f'{label} must be a number.')
        if (low is not None and value < low) or (high is not None and value > high):
            return Refusal(f'{label} must be {_range_text(low, high)}.')
    elif kind == 'enum':
        values = [str(v) for v in spec.get('values') or ()]
        if not values:
            return Refusal(f'{label} is not something the app edits.')
        if not isinstance(value, str) or value not in values:
            return Refusal(f'{label} must be one of {", ".join(values)}.')
    elif kind in ('string_list', 'id_list'):
        if not isinstance(value, (list, tuple)):
            return Refusal(f'{label} must be a list.')
        if len(value) > LIST_MAX:
            return Refusal(f'{label} can hold at most {LIST_MAX} entries.')
        allowed = spec.get('values')
        seen = set()
        for entry in value:
            if kind == 'id_list':
                if isinstance(entry, bool) or not isinstance(entry, int) or not ID_RANGE[0] <= entry <= ID_RANGE[1]:
                    return Refusal(f'{label} takes item IDs (whole numbers {ID_RANGE[0]}–{ID_RANGE[1]}).')
                key = entry
            else:
                if (not isinstance(entry, str) or not entry.strip() or len(entry) > NAME_MAX
                        or re.search(r'[\x00-\x1f\x7f]', entry)):
                    return Refusal(f'{label} takes plain names of up to {NAME_MAX} characters.')
                key = entry.casefold()
            if allowed is not None and entry not in allowed:
                return Refusal(f'{entry} is not one of the choices for {label}.')
            if key in seen:
                return Refusal(f'{label} lists {entry} twice.')
            seen.add(key)
    else:
        return Refusal(f'{label} is not something the app edits.')
    return None


def lua_value(value) -> str:
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() else repr(value)
    if isinstance(value, str):
        return _lua_string(value)
    raise TypeError(value)


_IDENT = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')


def _key_text(key) -> str:
    return key if _IDENT.match(str(key)) else f'[{_lua_string(str(key))}]'


def _inline(value) -> str:
    """A small Lua table or scalar on one line (records, tp_bonus maps, macros, lists)."""
    if isinstance(value, dict):
        return '{' + ', '.join(f'{_key_text(k)} = {_inline(v)}' for k, v in value.items()) + '}'
    if isinstance(value, (list, tuple)):
        return '{' + ', '.join(_inline(v) for v in value) + '}'
    return lua_value(value)


def _ordered(record_key, values, specs=None):
    """`values` (a record dict) with its keys in schema order, then any others by name."""
    order = [p[1] for p in (specs or {}) if len(p) == 2 and p[0] == record_key]
    rank = {k: i for i, k in enumerate(order)}
    return {k: values[k] for k in sorted(values, key=lambda k: (rank.get(k, len(rank)), str(k)))}


def _record_value(record_key, values, specs=None) -> str:
    """One feature value as written in the standard block (records inline; no_swap items on their own lines are
    handled by `features_block`)."""
    schema = FEATURE_SCHEMA.get(record_key)
    if not isinstance(values, dict):
        return _inline(values)
    ordered = _ordered(record_key, values, specs)
    if not isinstance(schema, dict):
        return _inline(ordered)
    keys = [leaf for leaf in schema if leaf in ordered] + [leaf for leaf in ordered if leaf not in schema]
    return '{' + ', '.join(f'{_key_text(leaf)} = {_inline(ordered[leaf])}' for leaf in keys) + '}'


def features_block(effective: dict, indent: str, eol: str, extra=(), specs=None) -> str:
    """The standard `features = {...}` value (examples/Settings.lua layout) for `effective` values. `indent` is the
    indentation of the `features` key; the result's first line has no indentation. `extra` names v1.4 records
    beyond the 1.1.0 block to write too (only the ones a save asks for)."""
    inner = indent + '    '
    lines = ['{']
    for key in FEATURE_SCHEMA:
        if key not in effective:
            continue
        value = effective[key]
        if key == 'no_swap_gear':
            items = list(value.get('items') or [])
            head = f'{inner}no_swap_gear = {{enabled = {lua_value(bool(value.get("enabled", True)))}, items = {{'
            if items:
                lines.append(head)
                row = []
                for item in items:
                    text = _lua_string(item)
                    if row and len(inner) + 4 + len(', '.join(row + [text])) > 100:
                        lines.append(inner + '    ' + ', '.join(row) + ',')
                        row = []
                    row.append(text)
                lines.append(inner + '    ' + ', '.join(row) + ',')
                lines.append(f'{inner}}}}},')
            else:
                lines.append(head + '}},')
            continue
        lines.append(f'{inner}{key} = {_record_value(key, value, specs)},')
    for key in extra:
        if key not in FEATURE_SCHEMA and key in effective:
            lines.append(f'{inner}{_key_text(key)} = {_record_value(key, effective[key], specs)},')
    lines.append(f'{indent}}}')
    return eol.join(lines)


# ---- planning -----------------------------------------------------------------------------------------------

def _eol(raw: bytes) -> str:
    return '\r\n' if b'\r\n' in raw else '\n'


def _line_indent(raw: bytes, offset0: int) -> str:
    start = raw.rfind(b'\n', 0, offset0) + 1
    return re.match(rb'[ \t]*', raw[start:]).group(0).decode('ascii', errors='replace')


def _replace_span(span):
    return span['start'] - 1, span['finish'] - 1


def _is_span(value) -> bool:
    return isinstance(value, dict) and 'start' in value and 'finish' in value


def _get(tree, path):
    node = tree
    for key in path:
        if not isinstance(node, dict) or key not in node:
            return None
        node = node[key]
    return node


def _set(tree, path, value):
    node = tree
    for key in path[:-1]:
        node = node.setdefault(key, {})
    node[path[-1]] = value


def _describe(value) -> str:
    if value is None:
        return 'Not set'
    if isinstance(value, bool):
        return 'On' if value else 'Off'
    if isinstance(value, (list, tuple)):
        return ', '.join(str(v) for v in value) if value else 'None'
    if isinstance(value, dict):
        text = f'book {value.get("book")}, set {value.get("set")}'
        subs = value.get('subjobs') or {}
        if subs:
            text += '; ' + ', '.join(f'/{s} book {v.get("book")} set {v.get("set")}' for s, v in sorted(subs.items()))
        return text
    return str(value)


def _check_macros(job, value):
    if not isinstance(value, dict):
        return Refusal(f'{job} macros need a book and a set.')
    for key, (low, high) in (('book', BOOK_RANGE), ('set', SET_RANGE)):
        number = value.get(key)
        if isinstance(number, bool) or not isinstance(number, int) or not low <= number <= high:
            return Refusal(f'{job} macro {key} must be {low}–{high}.')
    for sub, pair in (value.get('subjobs') or {}).items():
        if sub not in JOB_CODES:
            return Refusal(f'{sub} is not a job code.')
        for key, (low, high) in (('book', BOOK_RANGE), ('set', SET_RANGE)):
            number = (pair or {}).get(key)
            if isinstance(number, bool) or not isinstance(number, int) or not low <= number <= high:
                return Refusal(f'{job} /{sub} macro {key} must be {low}–{high}.')
    return None


def _macros_text(value) -> str:
    out = {'book': value['book'], 'set': value['set']}
    subs = value.get('subjobs') or {}
    if subs:
        out['subjobs'] = {sub: {'book': subs[sub]['book'], 'set': subs[sub]['set']} for sub in sorted(subs)}
    return _inline(out)


def _check_macro_map(job: str, path: tuple, value):
    label = f'{job} {".".join(path)}'
    if not isinstance(value, dict):
        return Refusal(f'{label} must be a table of macro book and set entries.')
    if len(value) > LIST_MAX:
        return Refusal(f'{label} can hold at most {LIST_MAX} entries.')
    seen = set()
    for raw_name, pair in value.items():
        if (not isinstance(raw_name, str) or not raw_name.strip() or len(raw_name) > NAME_MAX
                or re.search(r'[\x00-\x1f\x7f]', raw_name)):
            return Refusal(f'{label} names must be plain text of up to {NAME_MAX} characters.')
        name = raw_name.strip()
        key = name.casefold()
        if key in seen:
            return Refusal(f'{label} lists {name} twice.')
        seen.add(key)
        if not isinstance(pair, dict):
            return Refusal(f'{name}: macro book and set are required.')
        for field_name, (low, high) in (('book', BOOK_RANGE), ('set', SET_RANGE)):
            number = pair.get(field_name)
            if isinstance(number, bool) or not isinstance(number, int) or not low <= number <= high:
                return Refusal(f'{name}: macro {field_name} must be {low}–{high}.')
    return None


def _clean_macro_map(value: dict) -> dict:
    return {str(k).strip(): {'book': int(v['book']), 'set': int(v['set'])} for k, v in value.items()}


def _describe_macro_map(value) -> str:
    if not isinstance(value, dict) or not value:
        return 'None'
    parts = []
    for k, v in sorted(value.items()):
        if is_plain_macro_entry(v):
            parts.append(f'{k}: book {v["book"]}, set {v["set"]}')
        else:
            parts.append(str(k))
    return '; '.join(parts)


def _splice(raw: bytes, splices) -> bytes:
    """Apply (start0, end0, text) splices; insertions have start0 == end0. Overlaps are refused by the caller."""
    out = raw
    for start, end, text in sorted(splices, key=lambda s: (s[0], s[1]), reverse=True):
        out = out[:start] + text.encode('utf-8') + out[end:]
    return out


def _overlapping(splices) -> bool:
    ordered = sorted(splices, key=lambda s: (s[0], s[1]))
    for (a0, a1, _), (b0, b1, _) in zip(ordered, ordered[1:]):
        if b0 < a1 or (a0 == a1 == b0 == b1):
            return True
    return False


def _insert(raw, target, fields, what):
    edits = _insertion(raw, target or {}, fields)
    if isinstance(edits, Refusal):
        return Refusal(f'Settings.lua has a layout around {what} the app can\'t extend safely.')
    return [(offset, offset, text) for offset, text in edits]


_REMOVE_MARKER = re.compile(rb'\bremove\s*=')


def _controls_splices(raw, scope, value, what):
    """Splices that make an existing `controls` entry in `scope` start Controls on/off (1.2.4 reader spans), or
    None when the scope has no `controls` entry (the caller inserts one). A boolean is replaced; a map gets its
    `enabled` value replaced or added; a `{remove = true}` marker can't hold `enabled`, so it becomes a map."""
    span = scope.get('controls_span')
    if not _is_span(span):
        return None
    text = lua_value(value)
    start, end = _replace_span(span)
    if scope.get('controls_table') is None:
        return [(start, end, text)]
    if _is_span(scope.get('enabled_span')):
        e_start, e_end = _replace_span(scope['enabled_span'])
        return [(e_start, e_end, text)]
    if _REMOVE_MARKER.search(raw[start:end]):
        return [(start, end, f'{{enabled = {text}}}')]
    return _insert(raw, scope['controls_table'], [('enabled', text)], what)


def _appended(spec, before, after):
    """The entries `after` adds at the end of the list `before`, or None when it is not a pure append."""
    if spec.get('kind') not in framework_read.LIST_KINDS or not isinstance(before, list):
        return None
    after = list(after)
    if len(after) <= len(before) or after[:len(before)] != before:
        return None
    return after[len(before):]


def _clean(spec, value):
    """The value as written and compared: lists as lists (tuples from the UI), everything else unchanged."""
    if spec.get('kind') in framework_read.LIST_KINDS:
        return list(value)
    return value


def plan_settings_edits(profile, edits, *, install_dir: str, windower_dir: str, server, features: set = None,
                        reader=None):
    """See `_plan`; an unexpected file or value problem comes back as a Refusal, never an exception."""
    try:
        return _plan(profile, edits, install_dir=install_dir, windower_dir=windower_dir, server=server,
                     features=features, reader=reader)
    except OSError as error:
        return Refusal(f'Settings.lua could not be planned ({error.strerror or error}). Try again.')
    except (TypeError, ValueError) as error:
        return Refusal(f"That setting has a value the app can't write ({error}).")


CUSTOM_MODES_FEATURE = 'custom_modes'


def plan_add_custom_mode(profile, job, family, name, **kwargs):
    return plan_settings_edits(profile, [SettingsEdit('custom_mode_add', (family,), name, job)], **kwargs)


def plan_remove_custom_mode(profile, job, family, name, **kwargs):
    return plan_settings_edits(profile, [SettingsEdit('custom_mode_remove', (family,), name, job)], **kwargs)


def plan_restore_custom_mode(profile, job, family, name, **kwargs):
    return plan_settings_edits(profile, [SettingsEdit('custom_mode_restore', (family,), name, job)], **kwargs)


def _plan_custom_mode(edit, job_data, features):
    if CUSTOM_MODES_FEATURE not in (features or ()):
        return Refusal('Update the installed GearSwap framework to use custom modes.')
    if 'custom_modes' not in job_data:
        return Refusal('Update the app to edit custom modes.')
    path = tuple(edit.path)
    order = job_data.get('mode_order') or {}
    if len(path) != 1 or path[0] not in order:
        return Refusal('Choose an existing mode family.')
    family = path[0]
    name = edit.value
    if not isinstance(name, str) or not re.fullmatch('[A-Za-z][A-Za-z0-9]{0,15}', name):
        return Refusal('Use 1–16 letters or digits and start with a letter.')
    active = list((job_data['custom_modes'] or {}).get(family, []))
    removed = list((job_data.get('removed_custom_modes') or {}).get(family, []))
    action = edit.kind.removeprefix('custom_mode_')
    if action == 'remove':
        if name not in active:
            return Refusal('Choose an active custom mode.')
        return family, active, removed, [value for value in active if value != name], [*removed, name]
    if any(name.casefold() == value.casefold() for value in order[family]):
        return Refusal('That name is already in this mode family.')
    if len(active) >= 8:
        return Refusal('This family already has 8 custom modes.')
    if action == 'restore':
        if name not in removed:
            return Refusal('Choose a removed custom mode.')
        return family, active, removed, [*active, name], [value for value in removed if value != name]
    if any(name.casefold() == value.casefold() for value in removed):
        return Refusal('That mode was removed. Use Restore to put it back in the cycle.')
    return family, active, removed, [*active, name], removed


def _plan(profile, edits, *, install_dir: str, windower_dir: str, server, features: set = None, reader=None):
    """SettingsEditPlan, or Refusal with the player-facing reason.

    `profile` is a `controls_edit.ProfileInfo`-like object (profile_id, character, profile_dir, jobs). `features`
    is the installed manifest's feature set: an edit for a feature the installed framework doesn't run is refused.
    """
    edits = list(edits or [])
    if not edits:
        return Refusal('There are no settings changes to save.')
    if server is None:
        return Refusal('Server unknown: scan your inventory in game first (//vn scan).')
    destination = os.path.join(profile.profile_dir, SETTINGS_FILE)
    if not os.path.isfile(destination):
        return Refusal('This profile has no Settings.lua.')
    record, entry = framework_install.find_record(install_dir, windower_dir, destination)
    if record is None or entry.get('kind') != 'profile':
        return Refusal('Nexus did not create Settings.lua in this profile, so it won\'t change it.')
    if (record.get('profile_id') != profile.profile_id or record.get('server') != server
            or str(record.get('character', '')).casefold() != str(profile.character).casefold()):
        return Refusal('This profile belongs to another character or server than the one selected.')

    reader = reader or _default_reader
    expected = {'profile_id': profile.profile_id, 'character': profile.character, 'server': server}
    before = reader(profile.profile_dir, expected)
    response = before.get('response') or {}
    if not response.get('ok'):
        diagnostic = (response.get('diagnostics') or [{}])[0]
        return Refusal(f'The profile does not read cleanly now ({diagnostic.get("message", "unknown problem")}).')
    targets = response.get('settings_edit_targets')
    if not isinstance(targets, dict) or not isinstance(response.get('features'), dict):
        return Refusal('The bundled framework reader did not return Settings edit targets. Update the app.')
    files = before.get('files') or {}
    try:
        with open(destination, 'rb') as handle:
            preimage = handle.read()
    except OSError as error:
        return Refusal(f'{SETTINGS_FILE} could not be read ({error}).')
    if files.get(SETTINGS_FILE) != _sha(preimage):
        return Refusal(f'{SETTINGS_FILE} changed while planning. Try again.')

    v14 = 'settings_schema' in response
    shared_specs, job_specs = schema_specs(response)
    protection_schema = protection_specs(response)
    profile_jobs = list((response.get('profile') or {}).get('jobs') or [])
    effective = framework_read.normalize_features(copy.deepcopy(response.get('features') or {}))
    jobs_before = response.get('jobs') or {}
    shared = targets.get('shared') or {}
    raw = preimage
    eol = _eol(raw)

    def gated(spec, path) -> bool:
        return features is None or (spec.get('feature') or path[0]) in features

    # 1. Validate and collect what is wanted.
    feature_wants, protection_wants, no_swap_adds = {}, {}, []
    job_wants, job_feature_wants, job_macro_map_wants, mode_wants = {}, {}, {}, {}
    custom_wants = {}
    controls_wants = {}          # {'' (shared) or JOB: True/False, or None to clear a job's own value}
    for edit in edits:
        if edit.kind == 'controls_enabled':
            job = (edit.job or '').upper()
            if 'controls_enabled' not in response:
                return Refusal('The bundled framework reader cannot save Controls start on. Update the app.')
            if job and job not in profile_jobs:
                return Refusal(f'{job} is not in this profile\'s jobs.')
            if not (isinstance(edit.value, bool) or (job and edit.value is None)):
                return Refusal('Controls start on is either on or off.')
            controls_wants[job] = edit.value
            continue
        if edit.kind == 'feature':
            path = tuple(edit.path)
            spec = shared_specs.get(path)
            if not path or spec is None or spec.get('kind') == 'map' or (
                    spec.get('legacy') or ('',))[0] in ('map', 'list'):
                return Refusal(f'features.{".".join(path)} is not a setting the app edits.')
            if not gated(spec, path):
                return Refusal(f'The installed GearSwap framework does not run {spec.get("feature") or path[0]}. '
                               'Update it first.')
            problem = _check_spec(spec, edit.value, '.'.join(path))
            if problem:
                return problem
            feature_wants[path] = _clean(spec, edit.value)
        elif edit.kind == 'protection':
            key = tuple(edit.path)
            declared = key in protection_schema or (len(key) == 1 and key[0] in PROTECTION_KEYS)
            if not key or not declared or not isinstance(edit.value, bool):
                return Refusal('Only the on/off protection switches can be edited.')
            protection_wants[key] = edit.value
        elif edit.kind == 'no_swap_add':
            name = str(edit.value or '').strip()
            if not name or len(name) > NAME_MAX or re.search(r'[\x00-\x1f\x7f]', name):
                return Refusal('Give a plain item name to keep in its slot.')
            if features is not None and 'no_swap_gear' not in features:
                return Refusal('The installed GearSwap framework does not run the no-swap hold. Update it first.')
            current = [str(i).casefold() for i in ((effective.get('no_swap_gear') or {}).get('items') or [])]
            if name.casefold() not in current and name.casefold() not in [n.casefold() for n in no_swap_adds]:
                no_swap_adds.append(name)
        elif edit.kind in ('custom_mode_add', 'custom_mode_remove', 'custom_mode_restore'):
            if len(edits) != 1:
                return Refusal('Save one custom mode change at a time.')
            job = (edit.job or '').upper()
            if job not in profile_jobs:
                return Refusal(f'{job or "That job"} is not in this profile\'s jobs.')
            job_data = jobs_before.get(job) or {}
            result = _plan_custom_mode(edit, job_data, features)
            if isinstance(result, Refusal):
                return result
            family, active, removed, next_active, next_removed = result
            custom_wants[job] = {field: (family, after) for field, before, after in (
                ('custom_modes', active, next_active), ('removed_custom_modes', removed, next_removed))
                if before != after}
            if edit.kind == 'custom_mode_remove' and (job_data.get('default_modes') or {}).get(family) == edit.value:
                mode_wants[job] = {family: None}
        elif edit.kind in ('lockstyle', 'macros', 'job_feature', 'default_mode'):
            job = (edit.job or '').upper()
            if job not in profile_jobs:
                return Refusal(f'{job or "That job"} is not in this profile\'s jobs.')
            if edit.kind == 'job_feature':
                path = tuple(edit.path)
                spec = (job_specs.get(job) or {}).get(path) or shared_specs.get(path)
                if is_macro_map_path(job, path) and spec is not None and spec.get('kind') == 'map':
                    if features is not None and (MACRO_MAP_GATE not in features or not gated(spec, path)):
                        return Refusal('The installed GearSwap framework does not support editing macro maps yet. '
                                       'Update it first.')
                    problem = _check_macro_map(job, path, edit.value)
                    if problem:
                        return problem
                    job_macro_map_wants.setdefault(job, {})[path] = _clean_macro_map(edit.value)
                    continue
                if not path or spec is None or spec.get('kind') == 'map' or (
                        spec.get('legacy') or ('',))[0] in ('map', 'list'):
                    return Refusal(f'{job} features.{".".join(path)} is not a setting the app edits.')
                if not gated(spec, path):
                    return Refusal(f'The installed GearSwap framework does not run {spec.get("feature") or path[0]}'
                                   '. Update it first.')
                problem = _check_spec(spec, edit.value, f'{job} {".".join(path)}')
                if problem:
                    return problem
                job_feature_wants.setdefault(job, {})[path] = _clean(spec, edit.value)
                continue
            if edit.kind == 'default_mode':
                path = tuple(edit.path)
                order = ((jobs_before.get(job) or {}).get('mode_order') or {})
                if not v14:
                    return Refusal('The bundled framework reader cannot save default modes. Update the app.')
                if features is not None and job.lower() not in features:
                    return Refusal(f'The installed GearSwap framework does not save {job} default modes. '
                                   'Update it first.')
                if len(path) != 1 or path[0] not in order:
                    return Refusal(f'{".".join(path) or "That mode"} is not a {job} mode.')
                if edit.value is not None and edit.value not in order[path[0]]:
                    return Refusal(f'{job} {path[0]} must be one of {", ".join(order[path[0]])}.')
                mode_wants.setdefault(job, {})[path[0]] = edit.value
                continue
            if features is not None and edit.kind not in features:
                return Refusal(f'The installed GearSwap framework does not run {edit.kind}. Update it first.')
            if edit.kind == 'lockstyle' and edit.value is not None:
                value = edit.value
                if isinstance(value, bool) or not isinstance(value, int) or not (
                        LOCKSTYLE_RANGE[0] <= value <= LOCKSTYLE_RANGE[1]):
                    return Refusal(f'{job} lockstyle must be {LOCKSTYLE_RANGE[0]}–{LOCKSTYLE_RANGE[1]}.')
            if edit.kind == 'macros' and edit.value is not None:
                problem = _check_macros(job, edit.value)
                if problem:
                    return problem
            job_wants.setdefault(job, {})[edit.kind] = edit.value
        else:
            return Refusal(f'Unknown settings change {edit.kind!r}.')

    splices, inserted_block = [], False

    def leaf_text(specs, path, value) -> str:
        spec = specs.get(path) or {}
        return _lua_string(value) if spec.get('kind') == 'enum' else _inline(value)

    # 2. Features (shared). Replace existing leaves; insert what has no bytes (D11).
    feature_spans = shared.get('features') or {}
    if feature_wants or no_swap_adds:
        if not feature_spans and shared.get('features_table') is None:
            # No features block at all: insert the standard block with the requested values.
            wanted = copy.deepcopy(effective)
            for path, value in feature_wants.items():
                _set(wanted, path, value)
            if no_swap_adds:
                wanted.setdefault('no_swap_gear', {}).setdefault('items', [])
                wanted['no_swap_gear']['items'] = list(wanted['no_swap_gear']['items']) + no_swap_adds
            table = shared.get('table') or {}
            span = table.get('table_span') or {}
            if not span:
                return Refusal('Settings.lua has no shared table the app can add features to.')
            indent = _line_indent(raw, span['start'] - 1) + '    '
            extra = list(dict.fromkeys(p[0] for p in feature_wants))
            made = _insert(raw, table, [('features', features_block(wanted, indent, eol, extra, shared_specs))],
                           'shared')
            if isinstance(made, Refusal):
                return made
            splices.extend(made)
            inserted_block = True
        else:
            top_inserts, leaf_inserts = {}, {}
            for path, value in feature_wants.items():
                span = _get(feature_spans, path)
                added = _appended(shared_specs.get(path) or {}, _get(effective, path), value)
                table = list_table(shared, path)
                if _is_span(span) and added and table is not None:
                    # Adding to the end of a list: insert the new entries, keeping the list's own layout.
                    made = _insert(raw, table, [(None, _inline(v)) for v in added], f'features.{".".join(path)}')
                    if isinstance(made, Refusal):
                        return made
                    splices.extend(made)
                    continue
                if _is_span(span):
                    start, end = _replace_span(span)
                    splices.append((start, end, leaf_text(shared_specs, path, value)))
                    continue
                record_key = path[0]
                if len(path) == 1:
                    top_inserts[record_key] = leaf_text(shared_specs, path, value)
                elif len(path) > 2:
                    return Refusal(f'features.{".".join(path)} has no value in Settings.lua the app can change.')
                elif (shared.get('feature_tables') or {}).get(record_key) is not None:
                    leaf_inserts.setdefault(record_key, []).append((path[1], leaf_text(shared_specs, path, value)))
                else:
                    # The record_key is missing: add it whole, documented shape, with the effective values.
                    values = dict(_get(effective, (record_key,)) or {})
                    values.update({p[1]: v for p, v in feature_wants.items() if p[0] == record_key and len(p) == 2})
                    top_inserts[record_key] = _record_value(record_key, values, shared_specs)
            if no_swap_adds:
                items_table = list_table(shared, ('no_swap_gear', 'items'))
                if items_table is not None:
                    made = _insert(raw, items_table, [(None, _lua_string(n)) for n in no_swap_adds],
                                   'no_swap_gear.items')
                    if isinstance(made, Refusal):
                        return made
                    splices.extend(made)
                elif (shared.get('feature_tables') or {}).get('no_swap_gear') is not None:
                    items = list((effective.get('no_swap_gear') or {}).get('items') or []) + no_swap_adds
                    leaf_inserts.setdefault('no_swap_gear', []).append(('items', _inline(items)))
                else:
                    values = dict(effective.get('no_swap_gear') or {})
                    values.update({p[1]: v for p, v in feature_wants.items() if p[0] == 'no_swap_gear' and len(p) == 2})
                    values['items'] = list(values.get('items') or []) + no_swap_adds
                    top_inserts['no_swap_gear'] = _record_value('no_swap_gear', values)
            if top_inserts:
                ordered = [(k, top_inserts[k]) for k in FEATURE_SCHEMA if k in top_inserts]
                ordered += [(_key_text(k), v) for k, v in top_inserts.items() if k not in FEATURE_SCHEMA]
                made = _insert(raw, shared.get('features_table'), ordered, 'features')
                if isinstance(made, Refusal):
                    return made
                splices.extend(made)
            for record_key, fields in leaf_inserts.items():
                made = _insert(raw, (shared.get('feature_tables') or {}).get(record_key), fields,
                               f'features.{record_key}')
                if isinstance(made, Refusal):
                    return made
                splices.extend(made)

    # 3. Protections: existing leaves only (D5).
    for path, value in protection_wants.items():
        span = _get(shared.get('protections') or {}, path)
        if not _is_span(span):
            return Refusal(f'protections.{".".join(path)} is not written in Settings.lua, so the app leaves it '
                           'to you.')
        start, end = _replace_span(span)
        splices.append((start, end, lua_value(value)))

    # 3b. Controls start on (shared): replace or extend `shared.controls`, else add `controls = {enabled = …}`.
    if '' in controls_wants:
        made = _controls_splices(raw, shared, controls_wants[''], 'shared.controls')
        if made is None:
            made = _insert(raw, shared.get('table'), [('controls', f'{{enabled = {lua_value(controls_wants[""])}}}')],
                           'shared')
        if isinstance(made, Refusal):
            return made
        splices.extend(made)

    # 4. Per-job lockstyle and macros (D10), features and default modes (v1.4).
    jobs_targets = targets.get('jobs') or {}
    new_jobs = {}
    job_controls = {job: value for job, value in controls_wants.items() if job}
    for job in sorted(set(job_wants) | set(job_feature_wants) | set(job_macro_map_wants)
                      | set(mode_wants) | set(job_controls) | set(custom_wants)):
        wants = job_wants.get(job) or {}
        dto = jobs_targets.get(job) or {}
        job_fields, cleared = [], []
        if job in job_controls:
            value = job_controls[job]
            if value is None:
                if dto.get('controls_entry_span'):
                    cleared.append(dto['controls_entry_span'])
            else:
                made = _controls_splices(raw, dto, value, f'jobs.{job}.controls')
                if made is None:
                    job_fields.append(('controls', f'{{enabled = {lua_value(value)}}}'))
                elif isinstance(made, Refusal):
                    return made
                else:
                    splices.extend(made)
        for kind in ('lockstyle', 'macros'):
            if kind not in wants:
                continue
            value = wants[kind]
            if value is None:
                entry_span = dto.get(f'{kind}_entry_span')
                if entry_span:
                    cleared.append(entry_span)
                continue
            text = str(value) if kind == 'lockstyle' else _macros_text(value)
            span = dto.get(f'{kind}_span')
            if span:
                start, end = _replace_span(span)
                splices.append((start, end, text))
            else:
                job_fields.append((kind, text))

        # Per-job features: replace a leaf with bytes; else insert into its record, the features table, or a new
        # `features` table in the job's table. Only a v1.4 reader says where those tables are.
        specs = dict(shared_specs)
        specs.update(job_specs.get(job) or {})
        record_inserts, table_inserts = {}, {}
        own_before = (jobs_before.get(job) or {}).get('features') or {}
        for path, value in (job_feature_wants.get(job) or {}).items():
            span = _get(dto.get('features') or {}, path)
            text = leaf_text(specs, path, value)
            added = _appended(specs.get(path) or {}, _get(own_before, path), value)
            table = list_table(dto, path)
            if _is_span(span) and added and table is not None:
                made = _insert(raw, table, [(None, _inline(v)) for v in added], f'jobs.{job}.features.{path[0]}')
                if isinstance(made, Refusal):
                    return made
                splices.extend(made)
                continue
            if _is_span(span):
                start, end = _replace_span(span)
                splices.append((start, end, text))
                continue
            if not v14 or len(path) > 2:
                return Refusal(f'{job} features.{".".join(path)} has no value in Settings.lua the app can change.')
            if len(path) == 2 and (dto.get('feature_tables') or {}).get(path[0]) is not None:
                record_inserts.setdefault(path[0], []).append((path[1], text))
            elif len(path) == 1:
                table_inserts[path[0]] = text
            else:
                table_inserts.setdefault(path[0], {})[path[1]] = text
        # Declared macro maps (BLU spellset_macros, SMN avatar_macros; framework 1.2.28):
        # surgical per-entry splices so untouched and unrecognized entries stay byte-identical.
        for path, wanted_map in (job_macro_map_wants.get(job) or {}).items():
            rec_key, map_key = path
            was_map = _get(own_before, path)
            if not isinstance(was_map, dict):
                was_map = {}
            shared_map = _get(effective, path)
            if not isinstance(shared_map, dict):
                shared_map = {}
            meta = map_table(dto, path)
            entries = (meta or {}).get('entries') or {}
            map_inserts, map_cleared = [], []
            for key, pair in sorted(wanted_map.items()):
                if key in was_map and was_map[key] == pair:
                    continue
                val_text = _inline({'book': pair['book'], 'set': pair['set']})
                entry_meta = entries.get(key)
                if entry_meta and _is_span(entry_meta.get('value_span')):
                    start, end = _replace_span(entry_meta['value_span'])
                    splices.append((start, end, val_text))
                else:
                    map_inserts.append((_key_text(key), val_text))
            for key, old_val in sorted(was_map.items()):
                if key in wanted_map or not is_plain_macro_entry(old_val):
                    continue
                if key in shared_map:
                    entry_meta = entries.get(key)
                    if entry_meta and _is_span(entry_meta.get('value_span')):
                        start, end = _replace_span(entry_meta['value_span'])
                        splices.append((start, end, '{remove = true}'))
                    else:
                        map_inserts.append((_key_text(key), '{remove = true}'))
                else:
                    entry_meta = entries.get(key)
                    if entry_meta and _is_span(entry_meta.get('entry_span')):
                        map_cleared.append(entry_meta['entry_span'])
                    else:
                        return Refusal(f'{job} features.{".".join(path)}.{key} cannot be removed safely.')
            while map_cleared and map_inserts:
                entry_span, (key_text, val_text) = map_cleared.pop(0), map_inserts.pop(0)
                start, end = _replace_span(entry_span)
                splices.append((start, end, f'{key_text} = {val_text}'))
            for entry_span in map_cleared:
                start, end = _remove_entry(raw, entry_span)
                splices.append((start, end, ''))
            if map_inserts:
                if meta is not None and meta.get('table') is not None:
                    made = _insert(raw, meta['table'], map_inserts, f'jobs.{job}.features.{rec_key}.{map_key}')
                    if isinstance(made, Refusal):
                        return made
                    splices.extend(made)
                else:
                    map_text = '{' + ', '.join(f'{k} = {v}' for k, v in map_inserts) + '}'
                    if (dto.get('feature_tables') or {}).get(rec_key) is not None:
                        record_inserts.setdefault(rec_key, []).append((map_key, map_text))
                    else:
                        table_inserts.setdefault(rec_key, {})[map_key] = map_text
        for record_key, fields in record_inserts.items():
            made = _insert(raw, dto['feature_tables'][record_key], fields, f'jobs.{job}.features.{record_key}')
            if isinstance(made, Refusal):
                return made
            splices.extend(made)
        if table_inserts:
            fields = [(_key_text(k), v if isinstance(v, str) else
                       '{' + ', '.join(f'{_key_text(leaf)} = {t}' for leaf, t in v.items()) + '}')
                      for k, v in table_inserts.items()]
            if dto.get('features_table') is not None:
                made = _insert(raw, dto['features_table'], fields, f'jobs.{job}.features')
                if isinstance(made, Refusal):
                    return made
                splices.extend(made)
            elif dto.get('features'):
                return Refusal(f'{job} has a features table the app can\'t extend safely.')
            else:
                job_fields.append(('features', '{' + ', '.join(f'{k} = {t}' for k, t in fields) + '}'))

        for field, (family, values) in (custom_wants.get(job) or {}).items():
            value_text = _inline(values)
            leaf = (dto.get(field) or {}).get(family) or {}
            if leaf.get('value_span'):
                start, end = _replace_span(leaf['value_span'])
                splices.append((start, end, value_text))
            elif dto.get(field + '_table') is not None:
                made = _insert(raw, dto[field + '_table'], [(_key_text(family), value_text)], f'jobs.{job}.{field}')
                if isinstance(made, Refusal):
                    return made
                splices.extend(made)
            else:
                job_fields.append((field, '{' + _key_text(family) + ' = ' + value_text + '}'))

        # Default modes: replace, clear or insert `Mode = 'Value'`.
        modes = mode_wants.get(job) or {}
        mode_spans = dto.get('default_modes') or {}
        mode_inserts, mode_cleared = [], []
        for mode, value in modes.items():
            spans = mode_spans.get(mode) or {}
            if value is None:
                if spans.get('entry_span'):
                    mode_cleared.append(spans['entry_span'])
                continue
            if spans.get('value_span'):
                start, end = _replace_span(spans['value_span'])
                splices.append((start, end, _lua_string(value)))
            else:
                mode_inserts.append((_key_text(mode), _lua_string(value)))
        while mode_cleared and mode_inserts:   # same rule as lockstyle/macros: never meet at one offset
            entry_span, (key, text) = mode_cleared.pop(0), mode_inserts.pop(0)
            start, end = _replace_span(entry_span)
            splices.append((start, end, f'{key} = {text}'))
        for entry_span in mode_cleared:
            start, end = _remove_entry(raw, entry_span)
            splices.append((start, end, ''))
        if mode_inserts:
            if dto.get('default_modes_table') is not None:
                made = _insert(raw, dto['default_modes_table'], mode_inserts, f'jobs.{job}.default_modes')
                if isinstance(made, Refusal):
                    return made
                splices.extend(made)
            elif mode_spans:
                return Refusal(f'{job} has default modes the app can\'t extend safely.')
            else:
                job_fields.append(('default_modes', '{' + ', '.join(f'{k} = {t}' for k, t in mode_inserts) + '}'))

        # A cleared entry and a new one in the same table: write the new entry where the cleared one was, so the
        # removal and the insertion never meet at one offset (that splice would leave `{, macros = ...}`).
        while cleared and job_fields:
            entry_span, (kind, text) = cleared.pop(0), job_fields.pop(0)
            start, end = _replace_span(entry_span)
            splices.append((start, end, f'{kind} = {text}'))
        for entry_span in cleared:
            start, end = _remove_entry(raw, entry_span)
            splices.append((start, end, ''))
        if not job_fields:
            continue
        if dto.get('table') is not None and dto.get('table', {}).get('table_span'):
            made = _insert(raw, dto['table'], job_fields, f'jobs.{job}')
            if isinstance(made, Refusal):
                return made
            splices.extend(made)
        else:
            new_jobs[job] = '{' + ', '.join(f'{k} = {v}' for k, v in job_fields) + '}'
    if new_jobs:
        fields = [(job, new_jobs[job]) for job in sorted(new_jobs)]
        jobs_table = targets.get('jobs_table')
        if jobs_table is not None and (jobs_table or {}).get('table_span'):
            made = _insert(raw, jobs_table, fields, 'jobs')
        else:
            made = _insert(raw, targets.get('root_table'), [('jobs', '{' + ', '.join(
                f'{job} = {text}' for job, text in fields) + '}')], 'the file')
        if isinstance(made, Refusal):
            return made
        splices.extend(made)

    if not splices:
        return Refusal('These settings already have those values, so there is nothing to save.')
    if _overlapping(splices):
        return Refusal('Those changes touch the same part of Settings.lua. Save them one at a time.')
    candidate = _splice(raw, splices)
    if candidate == raw:
        return Refusal('These settings already have those values, so there is nothing to save.')

    # 5. Re-read the candidate profile and check every requested value landed.
    folder = _profile_copy(profile.profile_dir, files, SETTINGS_FILE, candidate)
    try:
        after = reader(folder, expected)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    after_resp = after.get('response') or {}
    if not after_resp.get('ok'):
        diagnostic = (after_resp.get('diagnostics') or [{}])[0]
        return Refusal(f'The edited Settings.lua did not validate ({diagnostic.get("message", "unknown problem")}).')
    features_after = framework_read.normalize_features(after_resp.get('features') or {}, shared_specs)
    changes = []
    for path, value in feature_wants.items():
        if _get(features_after, path) != value:
            return Refusal(f'Could not verify features.{".".join(path)}.')
        changes.append(SettingsChange('features.' + '.'.join(path), _describe(_get(effective, path)), _describe(value)))
    items_after = [str(i).casefold() for i in ((features_after.get('no_swap_gear') or {}).get('items') or [])]
    for name in no_swap_adds:
        if name.casefold() not in items_after:
            return Refusal(f'Could not verify {name} in the no-swap list.')
        changes.append(SettingsChange('features.no_swap_gear.items', '', f'adds {name}'))
    protections_after = after_resp.get('protections') or {}
    protections_before = response.get('protections') or {}
    for path, value in protection_wants.items():
        landed = _get(protections_after, path)
        if (landed if isinstance(landed, bool) else bool(landed)) != value:
            return Refusal(f'Could not verify protections.{".".join(path)}.')
        was = _get(protections_before, path)
        changes.append(SettingsChange('protections.' + '.'.join(path),
                                      _describe(was if not isinstance(was, dict) else True), _describe(value)))
    jobs_after = after_resp.get('jobs') or {}
    for job, wants in job_wants.items():
        for kind, value in wants.items():
            landed = (jobs_after.get(job) or {}).get(kind)
            if kind == 'macros' and isinstance(landed, dict):
                landed = _normal_macros(landed)
            wanted = _normal_macros(value) if kind == 'macros' and value is not None else value
            if landed != wanted:
                return Refusal(f'Could not verify {job} {kind}.')
            changes.append(SettingsChange(f'{job} {kind}', _describe((jobs_before.get(job) or {}).get(kind)),
                                          _describe(value)))
    for job, wants in job_feature_wants.items():
        landed_features = (jobs_after.get(job) or {}).get('features') or {}
        was_features = (jobs_before.get(job) or {}).get('features') or {}
        for path, value in wants.items():
            if _get(landed_features, path) != value:
                return Refusal(f'Could not verify {job} features.{".".join(path)}.')
            changes.append(SettingsChange(f'{job} features.{".".join(path)}', _describe(_get(was_features, path)),
                                          _describe(value)))
    for job, wants in job_macro_map_wants.items():
        landed_features = (jobs_after.get(job) or {}).get('features') or {}
        was_features = (jobs_before.get(job) or {}).get('features') or {}
        for path, wanted_map in wants.items():
            landed = _get(landed_features, path)
            was_map = _get(was_features, path)
            if not isinstance(was_map, dict):
                was_map = {}
            if not isinstance(landed, dict):
                return Refusal(f'Could not verify {job} features.{".".join(path)}.')
            expected_map = {k: v for k, v in was_map.items() if not is_plain_macro_entry(v)}
            expected_map.update(wanted_map)
            if landed != expected_map:
                return Refusal(f'Could not verify {job} features.{".".join(path)}.')
            changes.append(SettingsChange(f'{job} features.{".".join(path)}',
                                          _describe_macro_map(was_map), _describe_macro_map(expected_map)))
    for job, wants in custom_wants.items():
        for field, (family, values) in wants.items():
            before_modes = (jobs_before[job].get(field) or {}).get(family, [])
            landed = ((jobs_after.get(job) or {}).get(field) or {}).get(family, [])
            if landed != values:
                return Refusal(f'Could not verify {job} {family} {field}.')
            changes.append(SettingsChange(f'{job} {family} {field}', _describe(before_modes), _describe(values)))
    for job, wants in mode_wants.items():
        landed_modes = (jobs_after.get(job) or {}).get('default_modes') or {}
        was_modes = (jobs_before.get(job) or {}).get('default_modes') or {}
        for mode, value in wants.items():
            if landed_modes.get(mode) != value:
                return Refusal(f'Could not verify the {job} {mode} default.')
            changes.append(SettingsChange(f'{job} default {mode}', _describe(was_modes.get(mode)), _describe(value)))
    shared_controls_after = after_resp.get('controls_enabled')
    for job, value in sorted(controls_wants.items()):
        if not job:
            if shared_controls_after is not value:
                return Refusal('Could not verify Controls start on.')
            changes.append(SettingsChange('Controls start on', _describe(response.get('controls_enabled')),
                                          _describe(value)))
            continue
        landed = (jobs_after.get(job) or {}).get('controls_enabled')
        wanted = shared_controls_after if value is None else value
        if landed is not wanted:
            return Refusal(f'Could not verify {job} Controls start on.')
        after_text = (f'same as every job ({_describe(shared_controls_after)})' if value is None
                      else _describe(value))
        changes.append(SettingsChange(f'{job} Controls start on',
                                      _describe((jobs_before.get(job) or {}).get('controls_enabled')), after_text))
    # A job's own `jobs.<JOB>.features` value beats the shared one, so the shared change doesn't reach that job.
    overridden = {}
    owners_by_path = job_overrides(response)
    for path in feature_wants:
        owners = sorted(job for job, paths in owners_by_path.items() if path in paths
                        and path not in (job_feature_wants.get(job) or {}))
        if owners:
            overridden['.'.join(path)] = owners
    revisions_after = {job: str(d.get('revision') or '') for job, d in jobs_after.items()}
    dependencies = [framework_writer.Dependency(os.path.join(profile.profile_dir, *name.split('/')), digest)
                    for name, digest in sorted(files.items()) if name != SETTINGS_FILE]
    return SettingsEditPlan(profile.profile_dir, record['data_root'], destination, preimage, candidate, changes,
                            dependencies, expected, revisions_after,
                            _effective(after_resp, features_after), inserted_block, overridden)


def _effective(response, features) -> dict:
    """What the readback must show: shared features and protections, and per job lockstyle/macros, features and
    default modes."""
    jobs = response.get('jobs') or {}
    return {'features': features, 'protections': response.get('protections') or {},
            'jobs': {j: {'lockstyle': (d or {}).get('lockstyle'), 'macros': (d or {}).get('macros')}
                     for j, d in jobs.items()},
            'job_features': {j: (d or {}).get('features') for j, d in jobs.items()},
            'default_modes': {j: (d or {}).get('default_modes') for j, d in jobs.items()},
            'custom_modes': {j: (d or {}).get('custom_modes') for j, d in jobs.items()},
            'removed_custom_modes': {j: (d or {}).get('removed_custom_modes') for j, d in jobs.items()},
            'controls_enabled': {'shared': response.get('controls_enabled'),
                                 'jobs': {j: (d or {}).get('controls_enabled') for j, d in jobs.items()}}}


def _normal_macros(value):
    if not isinstance(value, dict):
        return value
    out = {'book': value.get('book'), 'set': value.get('set')}
    subs = value.get('subjobs') or {}
    if subs:
        out['subjobs'] = {s: {'book': v.get('book'), 'set': v.get('set')} for s, v in subs.items()}
    return out


def commit_settings_edit(plan: SettingsEditPlan, journal_dir: str, *, reader=None) -> framework_writer.CommitResult:
    """Write the previewed Settings.lua through held handles, backup, journal and a readback re-resolve."""
    reader = reader or _default_reader

    def verify(_readback: bytes) -> bool:
        result = reader(plan.profile_dir, plan.expected)
        response = result.get('response') or {}
        if not response.get('ok'):
            return False
        jobs = response.get('jobs') or {}
        revisions = {job: str(d.get('revision') or '') for job, d in jobs.items()}
        shared_specs, _jobs = schema_specs(response)
        features = framework_read.normalize_features(response.get('features') or {}, shared_specs)
        now = _effective(response, features)
        wanted = plan.effective_after
        return (revisions == plan.revisions_after and features == wanted.get('features')
                and now['jobs'] == wanted.get('jobs') and now['protections'] == wanted.get('protections')
                and all(now[key] == wanted[key] for key in ('job_features', 'default_modes', 'controls_enabled',
                                                          'custom_modes', 'removed_custom_modes')
                        if key in wanted))

    return framework_writer.commit_bytes(
        root=plan.data_root, destination=plan.destination, expected_preimage=plan.preimage,
        new_bytes=plan.candidate, dependencies=plan.dependencies,
        backup_dir=os.path.join(plan.profile_dir, '.backups'), journal_dir=journal_dir, verify=verify)
