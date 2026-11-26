"""Narrow `Settings.lua` writer for framework 1.1.0 (contract v1.3 §5: D5, D10, D11). Qt-free.

What it may change, and nothing else:

- **D5** existing boolean/number leaves under `shared.features.*` and `shared.protections.*`, and adding a name to
  `features.no_swap_gear.items`;
- **D10** per-job `jobs.<JOB>.lockstyle` (1–200) and `jobs.<JOB>.macros = {book, set, subjobs = {<SUB> = {book,
  set}}}` (book 1–40, set 1–10): set, replace or clear, creating `jobs` / `jobs.<JOB>` only when missing;
- **D11** when a feature value has no bytes in the file (profiles made before 1.1.0): the whole standard `features`
  block (the `examples/Settings.lua` block, current effective values) when `shared.features` is missing, else just
  the missing key in its documented shape inside its existing table.

Edits are spliced into the original bytes at the reader's `settings_edit_targets` (comments, BOM, line endings and
every unrelated byte kept), the candidate is re-read through the trusted reader in a temp copy of the profile, and
the requested values must come back as the effective values. `commit_settings_edit` writes through
`framework_writer.commit_bytes` (held handles, backup, journal, readback). Per-job `features` overrides and
`moonshade.tp_bonus` weapon names stay read-only here.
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

# The §3 schema, in the order of examples/Settings.lua. A leaf is ('bool',), ('int', min, max), ('num', min,
# positive) or ('list',); a record is a dict. `tp_bonus` is a weapon-name map the app never writes.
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
# The manifest feature ID that gates a feature is its top-level key (contract v1.3 §3).


@dataclass(frozen=True)
class SettingsEdit:
    """One requested change.

    kind 'feature'     path = ('kiting', 'engaged') or ('town_idle',), value = bool/number
    kind 'protection'  path = ('doom_hold',), value = bool (existing leaves only)
    kind 'no_swap_add' value = item name
    kind 'lockstyle'   job, value = int, or None to clear
    kind 'macros'      job, value = {'book', 'set', 'subjobs': {SUB: {'book', 'set'}}}, or None to clear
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
    effective_after: dict = field(default_factory=dict)   # {'features', 'jobs': {JOB: {lockstyle, macros}}}
    inserted_block: bool = False
    overridden: dict = field(default_factory=dict)  # {'kiting.engaged': ['THF']}: jobs whose own value still wins


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _default_reader(profile_dir: str, expected: dict = None) -> dict:
    return framework_read.read(profile_dir, expected)


# ---- values -------------------------------------------------------------------------------------------------

def _leaf_schema(path):
    node = FEATURE_SCHEMA
    for key in path:
        if not isinstance(node, dict) or key not in node:
            return None
        node = node[key]
    return node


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
    """A small Lua table or scalar on one line (records, tp_bonus maps, macros)."""
    if isinstance(value, dict):
        return '{' + ', '.join(f'{_key_text(k)} = {_inline(v)}' for k, v in value.items()) + '}'
    if isinstance(value, (list, tuple)):
        return '{' + ', '.join(_inline(v) for v in value) + '}'
    return lua_value(value)


def _record_value(record_key, values) -> str:
    """One feature value as written in the standard block (records inline; no_swap items on their own lines are
    handled by `features_block`)."""
    schema = FEATURE_SCHEMA[record_key]
    if not isinstance(schema, dict):
        return lua_value(values)
    parts = []
    for leaf in schema:
        if leaf not in values:
            continue
        parts.append(f'{leaf} = {_inline(values[leaf])}')
    return '{' + ', '.join(parts) + '}'


def features_block(effective: dict, indent: str, eol: str) -> str:
    """The standard `features = {...}` value (examples/Settings.lua layout) for `effective` values. `indent` is the
    indentation of the `features` key; the result's first line has no indentation."""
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
        lines.append(f'{inner}{key} = {_record_value(key, value)},')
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

    profile_jobs = list((response.get('profile') or {}).get('jobs') or [])
    effective = framework_read.normalize_features(copy.deepcopy(response.get('features') or {}))
    shared = targets.get('shared') or {}
    raw = preimage
    eol = _eol(raw)

    # 1. Validate and collect what is wanted.
    feature_wants, protection_wants, no_swap_adds = {}, {}, []
    job_wants = {}
    for edit in edits:
        if edit.kind == 'feature':
            path = tuple(edit.path)
            spec = _leaf_schema(path)
            if not path or spec is None or isinstance(spec, dict) or spec[0] in ('map', 'list'):
                return Refusal(f'features.{".".join(path)} is not a setting the app edits.')
            if features is not None and path[0] not in features:
                return Refusal(f'The installed GearSwap framework does not run {path[0]}. Update it first.')
            problem = _check_value(spec, edit.value, '.'.join(path))
            if problem:
                return problem
            feature_wants[path] = edit.value
        elif edit.kind == 'protection':
            key = tuple(edit.path)
            if len(key) != 1 or key[0] not in PROTECTION_KEYS or not isinstance(edit.value, bool):
                return Refusal('Only the on/off protection switches can be edited.')
            protection_wants[key] = edit.value
        elif edit.kind == 'no_swap_add':
            name = str(edit.value or '').strip()
            if not name or len(name) > 60 or re.search(r'[\x00-\x1f\x7f]', name):
                return Refusal('Give a plain item name to keep in its slot.')
            if features is not None and 'no_swap_gear' not in features:
                return Refusal('The installed GearSwap framework does not run the no-swap hold. Update it first.')
            current = [str(i).casefold() for i in ((effective.get('no_swap_gear') or {}).get('items') or [])]
            if name.casefold() not in current and name.casefold() not in [n.casefold() for n in no_swap_adds]:
                no_swap_adds.append(name)
        elif edit.kind in ('lockstyle', 'macros'):
            job = (edit.job or '').upper()
            if job not in profile_jobs:
                return Refusal(f'{job or "That job"} is not in this profile\'s jobs.')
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
            made = _insert(raw, table, [('features', features_block(wanted, indent, eol))], 'shared')
            if isinstance(made, Refusal):
                return made
            splices.extend(made)
            inserted_block = True
        else:
            top_inserts, leaf_inserts = {}, {}
            for path, value in feature_wants.items():
                span = _get(feature_spans, path)
                if isinstance(span, dict) and 'start' in span:
                    start, end = _replace_span(span)
                    splices.append((start, end, lua_value(value)))
                    continue
                record_key = path[0]
                if len(path) == 1:
                    top_inserts[record_key] = lua_value(value)
                elif (shared.get('feature_tables') or {}).get(record_key) is not None:
                    leaf_inserts.setdefault(record_key, []).append((path[1], lua_value(value)))
                else:
                    # The record_key is missing: add it whole, documented shape, with the effective values.
                    values = dict(_get(effective, (record_key,)) or {})
                    values.update({p[1]: v for p, v in feature_wants.items() if p[0] == record_key and len(p) == 2})
                    top_inserts[record_key] = _record_value(record_key, values)
            if no_swap_adds:
                items_table = shared.get('no_swap_items_table')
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
        if not (isinstance(span, dict) and 'start' in span):
            return Refusal(f'protections.{path[0]} is not written in Settings.lua, so the app leaves it to you.')
        start, end = _replace_span(span)
        splices.append((start, end, lua_value(value)))

    # 4. Per-job lockstyle and macros (D10).
    jobs_targets = targets.get('jobs') or {}
    new_jobs = {}
    for job, wants in job_wants.items():
        dto = jobs_targets.get(job) or {}
        job_fields, cleared = [], []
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
    features_after = framework_read.normalize_features(after_resp.get('features') or {})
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
        landed = protections_after.get(path[0])
        if (landed if isinstance(landed, bool) else bool(landed)) != value:
            return Refusal(f'Could not verify protections.{path[0]}.')
        changes.append(SettingsChange(f'protections.{path[0]}', _describe(protections_before.get(path[0])),
                                      _describe(value)))
    jobs_after = after_resp.get('jobs') or {}
    jobs_before = response.get('jobs') or {}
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
    # A job's own `jobs.<JOB>.features` value beats the shared one, so the shared change doesn't reach that job.
    overridden = {}
    for path in feature_wants:
        owners = sorted(job for job, dto in (targets.get('jobs') or {}).items()
                        if isinstance(_get((dto or {}).get('features') or {}, path), dict))
        if owners:
            overridden['.'.join(path)] = owners
    revisions_after = {job: str(d.get('revision') or '') for job, d in jobs_after.items()}
    dependencies = [framework_writer.Dependency(os.path.join(profile.profile_dir, *name.split('/')), digest)
                    for name, digest in sorted(files.items()) if name != SETTINGS_FILE]
    return SettingsEditPlan(profile.profile_dir, record['data_root'], destination, preimage, candidate, changes,
                            dependencies, expected, revisions_after,
                            {'features': features_after, 'protections': after_resp.get('protections') or {},
                             'jobs': {j: {'lockstyle': (d or {}).get('lockstyle'),
                                          'macros': (d or {}).get('macros')} for j, d in jobs_after.items()}},
                            inserted_block, overridden)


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
        features = framework_read.normalize_features(response.get('features') or {})
        per_job = {j: {'lockstyle': (d or {}).get('lockstyle'), 'macros': (d or {}).get('macros')}
                   for j, d in jobs.items()}
        return (revisions == plan.revisions_after and features == plan.effective_after.get('features')
                and per_job == plan.effective_after.get('jobs')
                and (response.get('protections') or {}) == plan.effective_after.get('protections'))

    return framework_writer.commit_bytes(
        root=plan.data_root, destination=plan.destination, expected_preimage=plan.preimage,
        new_bytes=plan.candidate, dependencies=plan.dependencies,
        backup_dir=os.path.join(plan.profile_dir, '.backups'), journal_dir=journal_dir, verify=verify)
