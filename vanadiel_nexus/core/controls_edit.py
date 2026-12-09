"""Safe AST-span editor, live-state reader, and Apply Now helper for PlayerSystem Controls.lua. Qt-free."""
from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import time

from . import framework_install, framework_read, framework_writer
from .framework_edit import Refusal, _apply_edits, _insertion, _lua_string, _profile_copy
from .g13_actions import AZURESET_VALUE_RE, PICKED_ADDON_OPS, PICKED_VALUE_RE, load_rules, unpack_item_valid

CONTROLS_FILE = 'Controls.lua'
PAGES = ('M1', 'M2', 'M3')
_CHARACTER_RE = re.compile(r'^[A-Za-z]{3,15}$')
_ADDON_OP_RE = re.compile(r'^[a-z0-9_]+(?:\.[a-z0-9_]+)+$')
_UNSAFE_ARG_RE = re.compile(r'[;"\x00-\x1f\x7f]')
_LINE_END_RE = re.compile(rb'^[ \t]*(?:\r?\n)')

_PS_COMMAND_ARITY = {
    'ps.mode': (1, 2),
    'ps.cycle': (1, 1),
    'ps.toggle': (1, 1),
    'ps.lock': (1, 1),
    'ps.weapon': (1, 1),
    'ps.scholar': (1, 1),
    'ps.enchant': (1, 1),      # contract v1.4 (framework 1.2.0)
    'ps.unpack': (1, 1),
    'ps.siphon': (0, 0),      # framework 1.2.24, SMN main
    'ps.maneuver': (0, 0),    # framework 1.2.26, PUP main
    'ps.step': (1, 1),         # contract v1.4 Step 3: one-shot job commands, one string argument each
    'ps.rune': (1, 1),
    'ps.qd': (1, 1),
    'ps.ready': (1, 1),
    'ps.pact': (1, 1),
    'ps.ninjutsu': (1, 1),
    'run.rune.use': (1, 1),
    'run.rune.select': (1, 1),
    'run.rune.apply': (0, 0),
    'run.rune.cycle': (0, 0),
    'ps.help': (0, 0),
    'ps.status': (0, 0),
}
_GAME_COMMANDS = {'ma', 'ja', 'ws', 'item', 'pet'}
_TARGETS = {'<me>', '<t>', '<bt>', '<st>', '<stpc>', '<stnpc>', '<stpt>', '<stal>'}
_DEFAULT_LIVE_TTL = 8.0


@dataclass(frozen=True)
class ProfileInfo:
    profile_id: str
    character: str
    server: int
    profile_dir: str
    data_root: str
    jobs: tuple[str, ...]
    has_controls: bool
    has_controls_provenance: bool
    framework_version: str


@dataclass(frozen=True)
class ResolvedKey:
    entry: dict | None
    origin: str          # 'subjob' | 'job' | 'shared' | 'empty'
    origin_label: str
    is_tombstone: bool = False


@dataclass(frozen=True)
class OverrideHit:
    scope_label: str
    job: str
    subjob: str
    is_tombstone: bool


@dataclass(frozen=True)
class KeyEdit:
    scope: str           # 'shared' | 'all' | 'sub'
    main_job: str
    sub_job: str
    bank: str            # 'M1' | 'M2' | 'M3'
    key: int             # 1..22
    action: dict | None  # None = clear in scope; {'remove': True} = block inherited; else action dict


@dataclass(frozen=True)
class PageNameEdit:
    """Name for an M-page (framework 1.2.3 `pages` map). scope 'shared' (every job) or 'all' (one main job)."""
    scope: str           # 'shared' | 'all'
    main_job: str        # '' for shared
    bank: str            # 'M1' | 'M2' | 'M3'
    name: str | None     # None = remove the name here (a job then inherits the shared one)


@dataclass(frozen=True)
class ControlsChange:
    scope_label: str
    bank: str
    key: int
    before: str
    after: str


@dataclass
class ControlsEditPlan:
    profile_dir: str
    data_root: str
    destination: str
    preimage: bytes
    candidate: bytes
    changes: list[ControlsChange]
    overrides_warned: list[OverrideHit]
    dependencies: list[framework_writer.Dependency]
    expected: dict
    revisions_after: dict[str, str]
    applied_edits: list[KeyEdit] = field(default_factory=list)
    applied_page_names: list[PageNameEdit] = field(default_factory=list)


@dataclass(frozen=True)
class LiveState:
    session_nonce: str
    profile_id: str
    character: str
    server: int
    main: str
    sub: str
    active_revision: str
    request: dict | None
    controls: dict | None
    seq: int
    heartbeat_at: float
    updated_at: float
    fresh: bool


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _default_reader(profile_dir: str, expected: dict = None) -> dict:
    return framework_read.read(profile_dir, expected)


def discover_profiles(app_data_dir: str, windower_dir: str) -> list[ProfileInfo]:
    """Return Nexus-installed profiles under `windower_dir` with write-provenance metadata."""
    if not windower_dir:
        return []
    root = os.path.normcase(os.path.abspath(framework_install.data_root(windower_dir)))
    out = []
    for record in framework_install.load_records(app_data_dir):
        if os.path.normcase(os.path.abspath(record.get('data_root', ''))) != root:
            continue
        profile_id = record.get('profile_id', '')
        character = record.get('character', '')
        server = record.get('server')
        if not profile_id or not character or type(server) is not int:
            continue
        profile_dir = os.path.join(framework_install.data_root(windower_dir), 'PlayerProfiles', profile_id)
        if not os.path.isdir(profile_dir):
            continue
        controls_path = os.path.join(profile_dir, CONTROLS_FILE)
        has_controls = os.path.isfile(controls_path)
        files = record.get('files') or []
        rel_controls = f'PlayerProfiles/{profile_id}/{CONTROLS_FILE}'.casefold()
        has_prov = any(
            entry.get('kind') == 'profile' and str(entry.get('path', '')).replace('\\', '/').casefold() == rel_controls
            for entry in files
        )
        out.append(ProfileInfo(
            profile_id=profile_id,
            character=character,
            server=server,
            profile_dir=profile_dir,
            data_root=record.get('data_root', ''),
            jobs=tuple(record.get('jobs') or ()),
            has_controls=has_controls,
            has_controls_provenance=has_prov,
            framework_version=str(record.get('framework_version') or ''),
        ))
    out.sort(key=lambda p: (p.character.casefold(), p.profile_id.casefold()))
    return out


def _extract_manifest_ops_from_node(ops_node) -> set[str]:
    """Collect valid addon operation IDs from a parsed manifest AST table node."""
    shape = ops_node[b'shape']
    ops_val = ops_node[b'value']
    if ops_val is None or shape not in (b'array', b'map'):
        return set()
    ops: set[str] = set()
    if shape == b'array':
        for idx in range(1, len(ops_val) + 1):
            elem = ops_val[idx]
            if elem is None:
                continue
            raw_op = elem[b'value']
            if isinstance(raw_op, bytes):
                try:
                    op_id = raw_op.decode('utf-8', errors='strict')
                except UnicodeDecodeError:
                    continue
                if _ADDON_OP_RE.match(op_id):
                    ops.add(op_id)
    else:
        for raw_key, val_node in ops_val.items():
            if not isinstance(raw_key, bytes) or val_node is None:
                continue
            if val_node[b'value'] is False:
                continue
            try:
                op_id = raw_key.decode('utf-8', errors='strict')
            except UnicodeDecodeError:
                continue
            if _ADDON_OP_RE.match(op_id):
                ops.add(op_id)
    return ops


def read_installed_manifest_addon_ops(windower_dir: str) -> set[str]:
    """Read addon operation IDs declared in `<data_root>/PlayerSystem/manifest.lua` as literal data."""
    if not windower_dir:
        return set()
    root = framework_install.data_root(windower_dir)
    manifest_path = os.path.join(root, 'PlayerSystem', 'manifest.lua')
    if not os.path.isfile(manifest_path):
        return set()
    try:
        framework_writer._check_no_redirect(root, manifest_path)
        if os.path.getsize(manifest_path) > framework_read.MAX_FILE_BYTES:
            return set()
        with open(manifest_path, 'rb') as handle:
            raw = handle.read(framework_read.MAX_FILE_BYTES + 1)
    except (OSError, framework_writer.WriterRefused):
        return set()
    if len(raw) > framework_read.MAX_FILE_BYTES:
        return set()

    try:
        from lupa import luajit21 as lupa
    except ImportError:
        return set()

    managed_path = os.path.join(framework_read.payload_dir(), 'core', 'managed_data.lua')
    try:
        with open(managed_path, 'rb') as handle:
            managed_bytes = handle.read()
        lua = lupa.LuaRuntime(encoding=None, unpack_returned_tuples=True, register_eval=False, register_builtins=False)
        reader = lua.execute(managed_bytes)
        doc = reader[b'parse'](raw, b'manifest.lua')
    except (OSError, lupa.LuaError):
        return set()

    root_node = doc[b'root'] if doc is not None else None
    if root_node is None or root_node[b'shape'] != b'map':
        return set()
    root_val = root_node[b'value']
    if root_val is None:
        return set()
    schema_node = root_val[b'schema']
    kind_node = root_val[b'kind']
    if schema_node is None or kind_node is None:
        return set()
    schema_val = schema_node[b'value']
    if isinstance(schema_val, bool) or not isinstance(schema_val, (int, float)) or schema_val != 1:
        return set()
    if kind_node[b'value'] != b'framework_manifest':
        return set()

    ops_node = None
    for key in (b'addon_operations', b'addon_ops', b'controls_addon_operations', b'controls_addon_ops'):
        node = root_val[key]
        if node is not None:
            ops_node = node
            break
    if ops_node is None:
        for parent_key in (b'controls', b'capabilities'):
            parent_node = root_val[parent_key]
            if parent_node is not None and parent_node[b'shape'] == b'map':
                parent_val = parent_node[b'value']
                if parent_val is None:
                    continue
                for key in (b'addon_operations', b'addon_ops'):
                    node = parent_val[key]
                    if node is not None:
                        ops_node = node
                        break
                if ops_node is not None:
                    break
    if ops_node is None:
        return set()
    return _extract_manifest_ops_from_node(ops_node)


def installed_addon_ops_support(windower_dir: str, response: dict | None = None) -> set[str]:
    """Symbolic addon operation IDs validated and dispatched by the installed PlayerSystem."""
    declared = read_installed_manifest_addon_ops(windower_dir)
    if not declared:
        return set()
    if isinstance(response, dict):
        controls = response.get('controls')
        for ops in (
            response.get('addon_operations'),
            response.get('supported_addon_ops'),
            controls.get('addon_operations') if isinstance(controls, dict) else None,
        ):
            if isinstance(ops, (list, tuple, set)):
                return declared & {str(op) for op in ops if isinstance(op, str)}
    return declared


def _extract_pages(pages_node: dict | None) -> dict[str, dict[int, dict]]:
    out = {}
    for bank, page_data in (pages_node or {}).items():
        if bank not in PAGES:
            continue
        keys = {}
        for k_str, entry in (page_data.get('keys') or {}).items():
            try:
                k_int = int(k_str)
            except (TypeError, ValueError):
                continue
            action = entry.get('action')
            if isinstance(action, dict):
                keys[k_int] = dict(action)
        if keys:
            out[bank] = keys
    return out


def controls_from_response(response: dict | None) -> dict:
    """Normalize `response['controls']` into `{shared: {...}, jobs: {JOB: {all: {...}, subjobs: {...}}}}`."""
    controls = (response or {}).get('controls') or {}
    shared = _extract_pages((controls.get('shared') or {}).get('pages'))
    jobs = {}
    for job, node in (controls.get('jobs') or {}).items():
        all_pages = _extract_pages((node.get('all') or {}).get('pages'))
        sub_pages = {}
        for sub, subnode in (node.get('subjobs') or {}).items():
            extracted = _extract_pages(subnode.get('pages'))
            if extracted:
                sub_pages[sub] = extracted
        jobs[job] = {'all': all_pages, 'subjobs': sub_pages}
    return {'shared': shared, 'jobs': jobs}


PAGE_NAME_MAX = 12
_PAGE_NAME_RE = re.compile(r'^[\x20-\x7e]+$')


def validate_page_name(name) -> str | Refusal:
    """Clean page name, or a Refusal in plain words (contract 1.2.3: 1-12 printable ASCII, no ; " or \\)."""
    text = str(name or '').strip()
    if not text:
        return Refusal('Give the page a name, or use Reset to go back to the default.')
    if len(text) > PAGE_NAME_MAX:
        return Refusal(f'Page names can be at most {PAGE_NAME_MAX} characters.')
    if not _PAGE_NAME_RE.match(text) or any(c in text for c in ';"\\'):
        return Refusal('Page names can use plain letters, numbers, spaces and punctuation, but not ; " or \\.')
    return text


def page_names_from_response(response: dict | None) -> dict:
    """`{'shared': {bank: name}, 'jobs': {JOB: {bank: name}}}` from reader v2 `page_names` (1.2.3+)."""
    controls = (response or {}).get('controls') or {}

    def names(scope_node) -> dict:
        out = {}
        for bank, entry in ((scope_node or {}).get('page_names') or {}).items():
            if bank in PAGES and isinstance(entry, dict) and isinstance(entry.get('name'), str):
                out[bank] = entry['name']
        return out

    jobs = {}
    for job, node in (controls.get('jobs') or {}).items():
        found = names((node or {}).get('all'))
        if found:
            jobs[job] = found
    return {'shared': names(controls.get('shared')), 'jobs': jobs}


def resolve_page_name(page_names: dict, main_job: str, bank: str) -> str:
    """The name the game shows for `bank` on `main_job`: the job's own name first, then the shared one, else ''."""
    job_names = ((page_names or {}).get('jobs') or {}).get((main_job or '').upper()) or {}
    return job_names.get(bank) or ((page_names or {}).get('shared') or {}).get(bank) or ''


def _page_scope_label(edit: PageNameEdit) -> str:
    return 'Shared' if edit.scope == 'shared' else edit.main_job


def _locate_page_name_target(controls: dict, edit: PageNameEdit) -> tuple[str, dict | None, tuple[str, ...]]:
    """`(status, entry_or_table, chain)`; an insert puts `bank = "name"` at the end of `chain` inside the table."""
    job_node = None
    if edit.scope == 'shared':
        scope_node = controls.get('shared') or {}
    else:
        job_node = (controls.get('jobs') or {}).get(edit.main_job)
        scope_node = (job_node or {}).get('all') or {}
    entry = (scope_node.get('page_names') or {}).get(edit.bank)
    if isinstance(entry, dict) and entry.get('value_span'):
        return 'exists', entry, ()
    if scope_node.get('page_names_table') is not None:
        return 'insert', scope_node['page_names_table'], ()
    if scope_node.get('table') is not None:
        return 'insert', scope_node['table'], ('pages',)
    if edit.scope == 'shared':
        return 'insert', controls.get('root_table'), ('shared', 'pages')
    if job_node is not None and job_node.get('table') is not None:
        return 'insert', job_node['table'], ('all', 'pages')
    if controls.get('jobs_table') is not None:
        return 'insert', controls['jobs_table'], (edit.main_job, 'all', 'pages')
    return 'insert', controls.get('root_table'), ('jobs', edit.main_job, 'all', 'pages')


def _scoped_page_name(page_names: dict, edit: PageNameEdit) -> str | None:
    if edit.scope == 'shared':
        return (page_names.get('shared') or {}).get(edit.bank)
    return ((page_names.get('jobs') or {}).get(edit.main_job) or {}).get(edit.bank)


def resolve_controls_key(controls_map: dict, main_job: str, sub_job: str, bank: str, key: int) -> ResolvedKey:
    """Resolve one G-key using Contract §11 precedence: Sub → Main → Shared; tombstones stop lookup."""
    main = (main_job or '').strip().upper()
    sub = (sub_job or '').strip().upper()
    job_node = (controls_map.get('jobs') or {}).get(main) or {}

    if sub:
        sub_entry = ((job_node.get('subjobs') or {}).get(sub) or {}).get(bank, {}).get(key)
        if sub_entry is not None:
            return ResolvedKey(
                entry=sub_entry,
                origin='subjob',
                origin_label=f'{main}/{sub}',
                is_tombstone=bool(sub_entry.get('remove')),
            )

    all_entry = (job_node.get('all') or {}).get(bank, {}).get(key)
    if all_entry is not None:
        return ResolvedKey(
            entry=all_entry,
            origin='job',
            origin_label=main,
            is_tombstone=bool(all_entry.get('remove')),
        )

    shared_entry = (controls_map.get('shared') or {}).get(bank, {}).get(key)
    if shared_entry is not None:
        return ResolvedKey(
            entry=shared_entry,
            origin='shared',
            origin_label='Shared',
            is_tombstone=bool(shared_entry.get('remove')),
        )

    return ResolvedKey(entry=None, origin='empty', origin_label='Empty', is_tombstone=False)


def find_higher_scope_overrides(controls_map: dict, scope: str, main_job: str, bank: str, key: int) -> list[OverrideHit]:
    """List higher-precedence Main/Subjob overrides (including tombstones) that continue to win over `scope`."""
    hits: list[OverrideHit] = []
    jobs = controls_map.get('jobs') or {}
    if scope == 'shared':
        for job_name in sorted(jobs):
            job_node = jobs[job_name] or {}
            all_entry = (job_node.get('all') or {}).get(bank, {}).get(key)
            if all_entry is not None:
                hits.append(OverrideHit(
                    scope_label=f'{job_name} (disabled)' if all_entry.get('remove') else job_name,
                    job=job_name,
                    subjob='',
                    is_tombstone=bool(all_entry.get('remove')),
                ))
            for sub_name in sorted(job_node.get('subjobs') or {}):
                sub_entry = (job_node['subjobs'][sub_name] or {}).get(bank, {}).get(key)
                if sub_entry is not None:
                    hits.append(OverrideHit(
                        scope_label=(
                            f'{job_name}/{sub_name} (disabled)' if sub_entry.get('remove')
                            else f'{job_name}/{sub_name}'
                        ),
                        job=job_name,
                        subjob=sub_name,
                        is_tombstone=bool(sub_entry.get('remove')),
                    ))
    elif scope == 'all':
        main = (main_job or '').strip().upper()
        job_node = jobs.get(main) or {}
        for sub_name in sorted(job_node.get('subjobs') or {}):
            sub_entry = (job_node['subjobs'][sub_name] or {}).get(bank, {}).get(key)
            if sub_entry is not None:
                hits.append(OverrideHit(
                    scope_label=(
                        f'{main}/{sub_name} (disabled)' if sub_entry.get('remove')
                        else f'{main}/{sub_name}'
                    ),
                    job=main,
                    subjob=sub_name,
                    is_tombstone=bool(sub_entry.get('remove')),
                ))
    return hits


def validate_and_render_action(
    action: dict,
    *,
    scope: str,
    supported_addon_ops: set[str] | None = None,
) -> str | Refusal:
    """Validate an action dictionary under Contract §11 + Nova `78c3ca5` and serialize as a Lua literal."""
    if not isinstance(action, dict):
        return Refusal('Invalid action entry.')
    if action.get('remove') is True:
        if scope == 'shared':
            return Refusal('Shared keys cannot block a lower scope; clear the Shared key instead.')
        # Strict Nova 78c3ca5 rule: tombstone has no args, label, or target_character.
        return '{remove = true}'
    if 'remove' in action and action['remove'] not in (False, None):
        return Refusal('Remove marker must be true.')

    cmd = action.get('command')
    if not isinstance(cmd, str) or not cmd:
        return Refusal('Action command is missing.')
    raw_args = [str(a) for a in (action.get('args') or ())]
    for arg in raw_args:
        if _UNSAFE_ARG_RE.search(arg):
            return Refusal('Action arguments cannot contain semicolons, quotes, or control characters.')

    target_char = action.get('target_character') or ''
    if target_char:
        if not isinstance(target_char, str) or (
            target_char not in ('@all', '@others') and not _CHARACTER_RE.match(target_char)
        ):
            return Refusal(f"Invalid target character '{target_char}'.")

    label = action.get('label') or ''
    if label:
        if not isinstance(label, str) or _UNSAFE_ARG_RE.search(label):
            return Refusal('Key label cannot contain quotes, semicolons, or control characters.')

    if cmd == 'addon':
        if target_char:
            return Refusal('Addon keys run on this character only and cannot target another character.')
        if not raw_args or not _ADDON_OP_RE.match(raw_args[0]):
            return Refusal('Please choose a valid addon operation.')
        op_id = raw_args[0]
        if not supported_addon_ops or op_id not in supported_addon_ops:
            return Refusal(
                f"The installed GearSwap framework does not declare addon operation '{op_id}' in its manifest."
            )
        if op_id in PICKED_ADDON_OPS:
            if len(raw_args) != 2:
                return Refusal(f'{op_id} requires selecting one saved value.')
            val = raw_args[1]
            rx = AZURESET_VALUE_RE if op_id == 'azuresets.load' else PICKED_VALUE_RE
            if not rx.match(val):
                return Refusal(f"Invalid saved value '{val}' for {op_id}.")
        elif len(raw_args) != 1:
            return Refusal('Please choose a valid addon operation.')
    elif cmd in _PS_COMMAND_ARITY:
        lo, hi = _PS_COMMAND_ARITY[cmd]
        if not lo <= len(raw_args) <= hi:
            return Refusal(f'{cmd} expects {lo}..{hi} arguments.')
        if cmd == 'ps.unpack' and not unpack_item_valid(raw_args[0]):
            return Refusal('Enter a valid pouch, quiver, or toolbag name.')
    elif cmd == 'follow':
        if len(raw_args) != 1 or not _CHARACTER_RE.match(raw_args[0]):
            return Refusal('Follow requires a valid character name (3 to 15 letters).')
    elif cmd in _GAME_COMMANDS:
        if not 1 <= len(raw_args) <= 2 or not raw_args[0].strip():
            return Refusal(f'{cmd} requires an action name (and optional target).')
        if len(raw_args) == 2 and raw_args[1] not in _TARGETS and not _CHARACTER_RE.match(raw_args[1]):
            return Refusal(f"Invalid in-game target '{raw_args[1]}'.")
    else:
        return Refusal(f"Unsupported controls command '{cmd}'.")

    parts = [f'command = {_lua_string(cmd)}']
    if raw_args:
        parts.append('args = {' + ', '.join(_lua_string(a) for a in raw_args) + '}')
    if target_char:
        parts.append(f'target_character = {_lua_string(target_char)}')
    if label:
        parts.append(f'label = {_lua_string(label)}')
    return '{' + ', '.join(parts) + '}'


def _action_summary(action: dict | None) -> str:
    if action is None:
        return 'Empty'
    if action.get('remove'):
        return 'Disabled here'
    label = action.get('label') or ''
    cmd = action.get('command') or ''
    args = action.get('args') or []
    if label:
        base = label
    elif cmd == 'addon' and len(args) >= 2:
        base = f'{args[0]}: {args[1]}'
    else:
        base = args[0] if args else cmd
    target = action.get('target_character') or ''
    return f'{base} → {target}' if target else base


def _scope_label(edit: KeyEdit) -> str:
    if edit.scope == 'shared':
        return 'Shared'
    if edit.scope == 'all':
        return edit.main_job
    return f'{edit.main_job}/{edit.sub_job}'


def enable_controls_file(
    windower_dir: str,
    app_data_dir: str,
    profile_dir: str,
    *,
    reader=None,
) -> str | Refusal:
    """Create starter `Controls.lua` for a Nexus-installed profile and record write provenance."""
    controls_path = os.path.join(profile_dir, CONTROLS_FILE)
    if os.path.lexists(controls_path):
        return Refusal('Controls.lua already exists in this profile.')
    profile_lua = os.path.join(profile_dir, 'Profile.lua')
    record, entry = framework_install.find_record(app_data_dir, windower_dir, profile_lua)
    if record is None or entry.get('kind') != 'profile':
        return Refusal('Nexus did not create this profile, so it will not create Controls.lua here.')

    root = framework_install.data_root(windower_dir)
    try:
        framework_writer._check_no_redirect(root, controls_path)
    except framework_writer.WriterRefused as error:
        return Refusal(str(error))

    starter = b"return {\n    kind = 'controls',\n    schema = 1,\n    shared = {},\n    jobs = {},\n}\n"
    try:
        with open(controls_path, 'xb') as handle:
            handle.write(starter)
    except OSError as error:
        return Refusal(f'Could not create Controls.lua ({error}).')

    reader = reader or _default_reader
    expected = {
        'profile_id': record.get('profile_id'),
        'character': record.get('character'),
        'server': record.get('server'),
    }
    readback = reader(profile_dir, expected)
    response = readback.get('response') or {}
    if not response.get('ok') or 'controls' not in response:
        try:
            os.unlink(controls_path)
        except OSError:
            pass
        diag = (response.get('diagnostics') or [{}])[0]
        return Refusal(f"Created Controls.lua did not validate cleanly ({diag.get('message', 'unknown error')}).")

    rel = os.path.relpath(controls_path, root).replace(os.sep, '/')
    records = framework_install.load_records(app_data_dir)
    for rec in records:
        if rec.get('data_root') == record.get('data_root') and rec.get('profile_id') == record.get('profile_id'):
            files = rec.setdefault('files', [])
            if not any(f.get('path') == rel for f in files):
                files.append({'path': rel, 'sha256': _sha(starter), 'kind': 'profile'})
            break
    framework_install._save_records(app_data_dir, records)
    return controls_path


def _delete_entry_span(raw: bytes, entry_span: dict) -> tuple[int, int] | None:
    """Compute half-open [start0, finish0) byte span to delete an entry cleanly along with its solo line."""
    start0 = entry_span['start'] - 1
    finish0 = entry_span['finish'] - 1
    if start0 < 0 or finish0 > len(raw) or start0 >= finish0:
        return None
    line_start = raw.rfind(b'\n', 0, start0) + 1
    prefix = raw[line_start:start0]
    tail_nl = _LINE_END_RE.match(raw[finish0:])
    if not prefix.strip(b' \t') and tail_nl:
        return line_start, finish0 + tail_nl.end()
    # Inline entry on a shared line: keep exact span so adjacent deletions never overlap.
    return start0, finish0


def _locate_edit_target(controls: dict, edit: KeyEdit) -> tuple[str, dict | None, dict | None, tuple[str, ...]]:
    """Return `(status, span_or_table, key_entry, missing_chain)` for `edit` inside reader `controls`."""
    if edit.scope == 'shared':
        shared = controls.get('shared') or {}
        page = (shared.get('pages') or {}).get(edit.bank)
        if page is not None:
            entry = (page.get('keys') or {}).get(str(edit.key))
            if entry is not None:
                return 'exists', entry, page.get('table'), ()
            return 'insert', page.get('table'), None, ()
        if shared.get('table') is not None:
            return 'insert', shared['table'], None, (edit.bank,)
        return 'insert', controls.get('root_table'), None, ('shared', edit.bank)

    jobs = controls.get('jobs') or {}
    job_node = jobs.get(edit.main_job)
    if job_node is None:
        if controls.get('jobs_table') is not None:
            if edit.scope == 'all':
                return 'insert', controls['jobs_table'], None, (edit.main_job, 'all', edit.bank)
            return 'insert', controls['jobs_table'], None, (edit.main_job, 'subjobs', edit.sub_job, edit.bank)
        if edit.scope == 'all':
            return 'insert', controls.get('root_table'), None, ('jobs', edit.main_job, 'all', edit.bank)
        return 'insert', controls.get('root_table'), None, ('jobs', edit.main_job, 'subjobs', edit.sub_job, edit.bank)

    if edit.scope == 'all':
        all_node = job_node.get('all') or {}
        page = (all_node.get('pages') or {}).get(edit.bank)
        if page is not None:
            entry = (page.get('keys') or {}).get(str(edit.key))
            if entry is not None:
                return 'exists', entry, page.get('table'), ()
            return 'insert', page.get('table'), None, ()
        if all_node.get('table') is not None:
            return 'insert', all_node['table'], None, (edit.bank,)
        return 'insert', job_node.get('table'), None, ('all', edit.bank)

    sub_node = (job_node.get('subjobs') or {}).get(edit.sub_job)
    if sub_node is None:
        if job_node.get('subjobs_table') is not None:
            return 'insert', job_node['subjobs_table'], None, (edit.sub_job, edit.bank)
        return 'insert', job_node.get('table'), None, ('subjobs', edit.sub_job, edit.bank)
    page = (sub_node.get('pages') or {}).get(edit.bank)
    if page is not None:
        entry = (page.get('keys') or {}).get(str(edit.key))
        if entry is not None:
            return 'exists', entry, page.get('table'), ()
        return 'insert', page.get('table'), None, ()
    if sub_node.get('table') is not None:
        return 'insert', sub_node['table'], None, (edit.bank,)
    return 'insert', job_node.get('subjobs_table') or job_node.get('table'), None, (edit.sub_job, edit.bank)


def _format_nested_tree(tree: dict, indent: str, eol: str) -> str:
    """Format a nested map of table-keys / numeric key bindings into aligned Lua literal syntax."""
    items = []
    # Keep deterministic key ordering: M1..M3, subjobs/jobs alphabetically, numeric G-keys ascending.
    def _sort_key(k):
        if isinstance(k, int):
            return (0, k, '')
        if k in PAGES:
            return (1, PAGES.index(k), k)
        return (2, 0, str(k))

    for k in sorted(tree, key=_sort_key):
        val = tree[k]
        key_text = f'[{k}]' if isinstance(k, int) else str(k)
        if isinstance(val, dict):
            inner = _format_nested_tree(val, indent + '    ', eol)
            items.append(f'{key_text} = {{{eol}{inner}{indent}}}')
        else:
            items.append(f'{key_text} = {val}')
    return ''.join(f'{indent}{item},{eol}' for item in items)


def _table_indent(raw: bytes, table: dict) -> tuple[str, str]:
    span = table.get('table_span') or {}
    close = max(0, span.get('finish', 1) - 2)
    tail = raw[max(0, table.get('after', 1) - 1):close]
    if b'\n' in tail:
        eol = '\r\n' if b'\r\n' in raw else '\n'
        close_line = raw.rfind(b'\n', 0, close) + 1
        base = re.match(rb'[ \t]*', raw[close_line:close]).group(0).decode('ascii', errors='ignore')
        return base + '    ', eol
    eol = '\r\n' if b'\r\n' in raw else '\n'
    return '    ', eol


def _nested_value_text(subtree: dict, raw: bytes, table: dict) -> str:
    indent, eol = _table_indent(raw, table)
    # If the target table is single-line, keep its own single-line style for small subtrees, else multiline.
    close = max(0, (table.get('table_span') or {}).get('finish', 1) - 2)
    tail = raw[max(0, table.get('after', 1) - 1):close]
    if b'\n' not in tail and not table.get('empty'):
        parts = []
        for k in sorted(subtree, key=lambda x: (0, x) if isinstance(x, int) else (1, str(x))):
            v = subtree[k]
            kt = f'[{k}]' if isinstance(k, int) else str(k)
            if isinstance(v, dict):
                parts.append(f'{kt} = ' + _nested_inline(v))
            else:
                parts.append(f'{kt} = {v}')
        return '{ ' + ', '.join(parts) + ' }'
    inner = _format_nested_tree(subtree, indent + '    ', eol)
    return f'{{{eol}{inner}{indent}}}'


def _nested_inline(subtree: dict) -> str:
    parts = []
    for k in sorted(subtree, key=lambda x: (0, x) if isinstance(x, int) else (1, str(x))):
        v = subtree[k]
        kt = f'[{k}]' if isinstance(k, int) else str(k)
        parts.append(f'{kt} = {_nested_inline(v)}' if isinstance(v, dict) else f'{kt} = {v}')
    return '{ ' + ', '.join(parts) + ' }'


def _read_candidate(profile_dir: str, files: dict, candidate: bytes, expected: dict, reader) -> dict:
    folder = _profile_copy(profile_dir, files, CONTROLS_FILE, candidate)
    try:
        return reader(folder, expected)
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def plan_controls_edits(
    profile: ProfileInfo,
    edits: list[KeyEdit],
    *,
    install_dir: str,
    windower_dir: str,
    server: int,
    clear_subjob_overrides: bool = False,
    supported_addon_ops: set[str] | None = None,
    reader=None,
    page_names: list[PageNameEdit] | None = None,
) -> ControlsEditPlan | Refusal:
    """Plan, validate, and preview G13 key edits and M-page names (1.2.3) for a Nexus-installed `Controls.lua`."""
    edits = list(edits or [])
    page_names = list(page_names or [])
    if not edits and not page_names:
        return Refusal('There are no G13 changes to save.')
    if server is None:
        return Refusal('Server unknown: scan your inventory in game first (//vn scan).')
    destination = os.path.join(profile.profile_dir, CONTROLS_FILE)
    if not os.path.isfile(destination):
        return Refusal('Controls.lua has not been created for this profile yet.')

    record, entry = framework_install.find_record(install_dir, windower_dir, destination)
    if record is None or entry.get('kind') != 'profile':
        return Refusal('Nexus did not create Controls.lua in this profile, so it won\'t edit it automatically.')
    if (record.get('profile_id') != profile.profile_id or record.get('server') != server
            or record.get('character', '').casefold() != profile.character.casefold()):
        return Refusal('This profile belongs to another character or server than the one selected.')

    reader = reader or _default_reader
    expected = {'profile_id': profile.profile_id, 'character': profile.character, 'server': server}
    before = reader(profile.profile_dir, expected)
    before_resp = before.get('response') or {}
    if not before_resp.get('ok'):
        diag = (before_resp.get('diagnostics') or [{}])[0]
        return Refusal(f"The profile does not read cleanly now ({diag.get('message', 'unknown error')}).")
    if 'controls' not in before_resp:
        return Refusal('Controls.lua was not included in the profile read.')

    files = before.get('files') or {}
    try:
        with open(destination, 'rb') as handle:
            preimage = handle.read()
    except OSError as error:
        return Refusal(f'{CONTROLS_FILE} could not be read ({error}).')
    if files.get(CONTROLS_FILE) != _sha(preimage):
        return Refusal(f'{CONTROLS_FILE} changed while planning. Try again.')

    cap_ops = supported_addon_ops
    if cap_ops is None:
        cap_ops = installed_addon_ops_support(windower_dir, before_resp)

    # Collapse multiple staged edits to the exact same (scope, main, sub, bank, key).
    deduped: dict[tuple[str, str, str, str, int], KeyEdit] = {}
    for edit in edits:
        if edit.scope not in ('shared', 'all', 'sub'):
            return Refusal(f"Invalid scope '{edit.scope}'.")
        if edit.bank not in PAGES or not 1 <= int(edit.key) <= 22:
            return Refusal(f'Invalid G-key {edit.bank} G{edit.key}.')
        norm_edit = KeyEdit(
            scope=edit.scope,
            main_job=(edit.main_job or '').strip().upper(),
            sub_job=(edit.sub_job or '').strip().upper(),
            bank=edit.bank,
            key=int(edit.key),
            action=dict(edit.action) if edit.action is not None else None,
        )
        deduped[(norm_edit.scope, norm_edit.main_job, norm_edit.sub_job, norm_edit.bank, norm_edit.key)] = norm_edit

    page_deduped: dict[tuple[str, str, str], PageNameEdit] = {}
    for pedit in page_names:
        if pedit.scope not in ('shared', 'all') or pedit.bank not in PAGES:
            return Refusal(f'Invalid page name target {pedit.scope} {pedit.bank}.')
        main = '' if pedit.scope == 'shared' else (pedit.main_job or '').strip().upper()
        if pedit.scope == 'all' and not main:
            return Refusal('Pick a main job for a job page name.')
        name = None
        if pedit.name is not None:
            name = validate_page_name(pedit.name)
            if isinstance(name, Refusal):
                return name
        page_deduped[(pedit.scope, main, pedit.bank)] = PageNameEdit(pedit.scope, main, pedit.bank, name)
    page_edits = list(page_deduped.values())
    names_before = page_names_from_response(before_resp)

    controls_before = controls_from_response(before_resp)
    expanded_edits = list(deduped.values())
    overrides_warned: list[OverrideHit] = []
    for edit in list(expanded_edits):
        if edit.action is not None:
            hits = find_higher_scope_overrides(controls_before, edit.scope, edit.main_job, edit.bank, edit.key)
            overrides_warned.extend(hits)
            if clear_subjob_overrides and edit.scope == 'all':
                for hit in hits:
                    if hit.subjob:
                        key_tuple = ('sub', hit.job, hit.subjob, edit.bank, edit.key)
                        if key_tuple not in deduped:
                            clear_edit = KeyEdit('sub', hit.job, hit.subjob, edit.bank, edit.key, None)
                            deduped[key_tuple] = clear_edit
                            expanded_edits.append(clear_edit)

    rendered_values: dict[tuple[str, str, str, str, int], str | None] = {}
    for edit in expanded_edits:
        k = (edit.scope, edit.main_job, edit.sub_job, edit.bank, edit.key)
        if edit.action is None:
            rendered_values[k] = None
        else:
            rendered = validate_and_render_action(edit.action, scope=edit.scope, supported_addon_ops=cap_ops)
            if isinstance(rendered, Refusal):
                return rendered
            rendered_values[k] = rendered

    # Pass 1: apply all replacements and deletions against original AST spans.
    candidate = preimage
    current_resp = before_resp
    replaces: list[tuple[int, int, str]] = []
    deletes: list[tuple[int, int]] = []
    insert_edits: list[KeyEdit] = []

    for edit in expanded_edits:
        k = (edit.scope, edit.main_job, edit.sub_job, edit.bank, edit.key)
        status, entry_node, _table, _chain = _locate_edit_target(current_resp['controls'], edit)
        val_text = rendered_values[k]
        if status == 'exists':
            if val_text is None:
                del_span = _delete_entry_span(candidate, entry_node['entry_span'])
                if del_span is None:
                    return Refusal('Controls.lua entry layout could not be removed safely.')
                deletes.append(del_span)
            else:
                vspan = entry_node['value_span']
                replaces.append((vspan['start'] - 1, vspan['finish'] - 1, val_text))
        elif val_text is not None:
            insert_edits.append(edit)

    page_inserts: list[PageNameEdit] = []
    for pedit in page_edits:
        status, node, _chain = _locate_page_name_target(current_resp['controls'], pedit)
        if status == 'exists':
            if pedit.name is None:
                del_span = _delete_entry_span(candidate, node['entry_span'])
                if del_span is None:
                    return Refusal('Controls.lua page name could not be removed safely.')
                deletes.append(del_span)
            else:
                vspan = node['value_span']
                replaces.append((vspan['start'] - 1, vspan['finish'] - 1, f'"{pedit.name}"'))
        elif pedit.name is not None:
            page_inserts.append(pedit)

    pass1_ops: list[tuple[int, int, bytes]] = [
        (s, f, text.encode('utf-8')) for s, f, text in replaces
    ] + [
        (s, f, b'') for s, f in deletes
    ]
    if pass1_ops:
        pass1_ops.sort(key=lambda op: op[0], reverse=True)
        for s, f, payload in pass1_ops:
            candidate = candidate[:s] + payload + candidate[f:]

    # Refresh AST spans if Pass 1 altered the file and insertions remain.
    if (insert_edits or page_inserts) and pass1_ops:
        mid = _read_candidate(profile.profile_dir, files, candidate, expected, reader)
        current_resp = mid.get('response') or {}
        if not current_resp.get('ok') or 'controls' not in current_resp:
            diag = (current_resp.get('diagnostics') or [{}])[0]
            return Refusal(f"Controls.lua edit could not be staged cleanly ({diag.get('message', 'invalid layout')}).")

    # Pass 2: group all insertions by their nearest existing AST table target.
    if insert_edits or page_inserts:
        grouped_inserts: dict[int, tuple[dict, dict]] = {}
        for edit in insert_edits:
            k = (edit.scope, edit.main_job, edit.sub_job, edit.bank, edit.key)
            val_text = rendered_values[k]
            assert val_text is not None
            status, node, table, chain = _locate_edit_target(current_resp['controls'], edit)
            if status == 'exists':
                # In case an edit appeared via refresh, replace instead.
                vspan = node['value_span']
                candidate = (
                    candidate[:vspan['start'] - 1] + val_text.encode('utf-8') + candidate[vspan['finish'] - 1:]
                )
                continue
            target_table = node
            if target_table is None:
                return Refusal(f'Controls.lua has no table target for {_scope_label(edit)} {edit.bank}.')
            tid = target_table['table_span']['start']
            if tid not in grouped_inserts:
                grouped_inserts[tid] = (target_table, {})
            cursor = grouped_inserts[tid][1]
            for seg in chain:
                cursor = cursor.setdefault(seg, {})
            cursor[edit.key] = val_text

        for pedit in page_inserts:
            status, node, chain = _locate_page_name_target(current_resp['controls'], pedit)
            if status == 'exists':
                vspan = node['value_span']
                candidate = (
                    candidate[:vspan['start'] - 1] + f'"{pedit.name}"'.encode('utf-8') + candidate[vspan['finish'] - 1:]
                )
                continue
            if node is None:
                return Refusal(f'Controls.lua has no table target for the {_page_scope_label(pedit)} {pedit.bank} name.')
            tid = node['table_span']['start']
            if tid not in grouped_inserts:
                grouped_inserts[tid] = (node, {})
            cursor = grouped_inserts[tid][1]
            for seg in chain:
                cursor = cursor.setdefault(seg, {})
            cursor[pedit.bank] = f'"{pedit.name}"'

        all_byte_edits = []
        for target_table, subtree in grouped_inserts.values():
            fields_to_insert = []
            for top_key in sorted(subtree, key=lambda x: (0, x) if isinstance(x, int) else (1, str(x))):
                val = subtree[top_key]
                key_name = f'[{top_key}]' if isinstance(top_key, int) else str(top_key)
                lua_val = _nested_value_text(val, candidate, target_table) if isinstance(val, dict) else val
                fields_to_insert.append((key_name, lua_val))
            ins = _insertion(candidate, target_table, fields_to_insert)
            if isinstance(ins, Refusal):
                return Refusal('Controls.lua has a table layout the app cannot extend safely.')
            all_byte_edits.extend(ins)
        candidate = _apply_edits(candidate, all_byte_edits)

    # Pass 3: full re-resolve of the entire profile with candidate Controls.lua bytes.
    after = _read_candidate(profile.profile_dir, files, candidate, expected, reader)
    after_resp = after.get('response') or {}
    if not after_resp.get('ok') or 'controls' not in after_resp:
        diag = (after_resp.get('diagnostics') or [{}])[0]
        return Refusal(f"Edited Controls.lua failed validation ({diag.get('message', 'unknown error')}).")

    controls_after = controls_from_response(after_resp)
    changes: list[ControlsChange] = []
    for edit in expanded_edits:
        before_val = _get_scoped_action(controls_before, edit)
        after_val = _get_scoped_action(controls_after, edit)
        if edit.action is None and after_val is not None:
            return Refusal(f'Could not verify removal of {_scope_label(edit)} {edit.bank} G{edit.key}.')
        if edit.action is not None and after_val is None:
            return Refusal(f'Could not verify save of {_scope_label(edit)} {edit.bank} G{edit.key}.')
        changes.append(ControlsChange(
            scope_label=_scope_label(edit),
            bank=edit.bank,
            key=edit.key,
            before=_action_summary(before_val),
            after=_action_summary(after_val),
        ))

    names_after = page_names_from_response(after_resp)
    for pedit in page_edits:
        if _scoped_page_name(names_after, pedit) != pedit.name:
            return Refusal(f'Could not verify the {_page_scope_label(pedit)} {pedit.bank} page name.')
        changes.append(ControlsChange(
            scope_label=_page_scope_label(pedit),
            bank=pedit.bank,
            key=0,
            before=_scoped_page_name(names_before, pedit) or '(no name)',
            after=pedit.name or '(no name)',
        ))

    revisions_after = {
        job: str(dto.get('revision') or '')
        for job, dto in (after_resp.get('jobs') or {}).items()
    }
    dependencies = [
        framework_writer.Dependency(Path(os.path.join(profile.profile_dir, *name.split('/'))), digest)
        for name, digest in sorted(files.items())
        if name != CONTROLS_FILE
    ]
    return ControlsEditPlan(
        profile_dir=profile.profile_dir,
        data_root=record['data_root'],
        destination=destination,
        preimage=preimage,
        candidate=candidate,
        changes=changes,
        overrides_warned=overrides_warned,
        dependencies=dependencies,
        expected=expected,
        revisions_after=revisions_after,
        applied_edits=expanded_edits,
        applied_page_names=page_edits,
    )


def _get_scoped_action(controls_map: dict, edit: KeyEdit) -> dict | None:
    if edit.scope == 'shared':
        return (controls_map.get('shared') or {}).get(edit.bank, {}).get(edit.key)
    job_node = (controls_map.get('jobs') or {}).get(edit.main_job) or {}
    if edit.scope == 'all':
        return (job_node.get('all') or {}).get(edit.bank, {}).get(edit.key)
    return ((job_node.get('subjobs') or {}).get(edit.sub_job) or {}).get(edit.bank, {}).get(edit.key)


def commit_controls_edit(
    plan: ControlsEditPlan,
    journal_dir: str,
    *,
    reader=None,
) -> framework_writer.CommitResult:
    """Commit `plan.candidate` to `Controls.lua` via held handles, backup, journal, and readback verify."""
    reader = reader or _default_reader

    def verify_readback(_readback_bytes: bytes) -> bool:
        result = reader(plan.profile_dir, plan.expected)
        resp = result.get('response') or {}
        if not resp.get('ok') or 'controls' not in resp:
            return False
        actual = controls_from_response(resp)
        for edit in plan.applied_edits:
            landed = _get_scoped_action(actual, edit)
            if edit.action is None and landed is not None:
                return False
            if edit.action is not None and landed is None:
                return False
        names = page_names_from_response(resp)
        for pedit in plan.applied_page_names:
            if _scoped_page_name(names, pedit) != pedit.name:
                return False
        revs = {j: str(d.get('revision') or '') for j, d in (resp.get('jobs') or {}).items()}
        return revs == plan.revisions_after

    return framework_writer.commit_bytes(
        root=plan.data_root,
        destination=plan.destination,
        expected_preimage=plan.preimage,
        new_bytes=plan.candidate,
        dependencies=plan.dependencies,
        backup_dir=os.path.join(plan.profile_dir, '.backups'),
        journal_dir=journal_dir,
        verify=verify_readback,
    )


def read_live_state(profile_dir: str, *, now: float | None = None, ttl: float = _DEFAULT_LIVE_TTL) -> LiveState | None:
    """Read `<profile_dir>/.live/state.json`, returning None if absent, partial, or unparsable."""
    if not profile_dir:
        return None
    path = os.path.join(profile_dir, '.live', 'state.json')
    try:
        if os.path.getsize(path) > 65536:
            return None
        with open(path, 'r', encoding='utf-8') as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get('kind') != 'live_state':
        return None
    try:
        heartbeat = float(data.get('heartbeat_at') or 0)
        updated = float(data.get('updated_at') or heartbeat or 0)
        server = int(data['server'])
        seq = int(data.get('seq') or 0)
    except (KeyError, TypeError, ValueError):
        return None
    ref_now = time.time() if now is None else now
    age = ref_now - heartbeat
    fresh = heartbeat > 0 and (-5.0 <= age <= ttl)
    return LiveState(
        session_nonce=str(data.get('session_nonce') or ''),
        profile_id=str(data.get('profile_id') or ''),
        character=str(data.get('character') or ''),
        server=server,
        main=str(data.get('main') or ''),
        sub=str(data.get('sub') or ''),
        active_revision=str(data.get('active_revision') or ''),
        request=data.get('request') if isinstance(data.get('request'), dict) else None,
        controls=data.get('controls') if isinstance(data.get('controls'), dict) else None,
        seq=seq,
        heartbeat_at=heartbeat,
        updated_at=updated,
        fresh=fresh,
    )


_last_request_no = 0


def next_request_no() -> int:
    """Apply Now request number shared by every page in this app run (contract §10: the runtime drops a request
    whose number isn't above the last one it saw for the session). Clock seconds, bumped when needed, so a restarted
    app never reuses a number an earlier run already sent to the same game session."""
    global _last_request_no
    _last_request_no = max(_last_request_no + 1, int(time.time()))
    return _last_request_no


def send_apply_now(bridge, live: LiveState, *, request_no: int, sub_id: int, revision: str) -> bool:
    """Send Contract §10 `GS|ps apply` strictly to the matching character/server session."""
    if bridge is None or live is None or not live.session_nonce or not revision:
        return False
    msg = f'GS|ps apply {live.session_nonce} {int(request_no)} {int(sub_id)} {revision}'
    sessions = bridge.sessions() if hasattr(bridge, 'sessions') else []
    if sessions:
        return bool(bridge.send_to(live.character, live.server, msg))
    # Legacy single-session fallback (addon < 1.7.0) when connected to the exact character.
    state = getattr(bridge, 'state', {}) or {}
    if getattr(bridge, 'connected', False) and (state.get('player_name') or '').casefold() == live.character.casefold():
        srv = state.get('server')
        if srv in (None, live.server):
            bridge.send(msg)
            return True
    return False


PAGE_NAMES_MIN_FRAMEWORK = '1.2.3'


def page_names_supported(windower_dir: str) -> bool:
    """True when the framework installed in Windower reads `pages` in Controls.lua (1.2.3+). An older framework
    rejects the whole file, so the app never writes page names for it."""
    if not windower_dir:
        return False
    try:
        with open(os.path.join(framework_install.data_root(windower_dir), 'PlayerSystem', 'manifest.lua'), 'rb') as handle:
            version = framework_install._parse_manifest(handle.read())['framework_version']
    except (OSError, framework_install.InstallError, KeyError, TypeError):
        return False
    have = framework_install._version_key(version)
    return bool(have) and have >= framework_install._version_key(PAGE_NAMES_MIN_FRAMEWORK)


def send_controls_switch(bridge, live: LiveState, on: bool) -> bool:
    """`gs c ps controls on|off` for the live session (lasts until a reload or a main-job change, 1.2.3)."""
    if bridge is None or live is None or not live.character:
        return False
    msg = f'GS|ps controls {"on" if on else "off"}'
    sessions = bridge.sessions() if hasattr(bridge, 'sessions') else []
    if sessions:
        return bool(bridge.send_to(live.character, live.server, msg))
    state = getattr(bridge, 'state', {}) or {}
    if getattr(bridge, 'connected', False) and (state.get('player_name') or '').casefold() == live.character.casefold():
        bridge.send(msg)
        return True
    return False


def sub_job_id(sub_job: str) -> int:
    """Numeric Windower job ID for `sub_job` (0 when none/NON)."""
    rules = load_rules()
    return int(rules.get('job_ids', {}).get((sub_job or '').strip().upper(), 0))


def evaluate_apply_status(
    live: LiveState | None,
    *,
    profile_id: str,
    character: str,
    server: int,
    main_job: str,
    sub_job: str,
    saved_revision: str = '',
    pending_nonce: str = '',
    pending_req_no: int = 0,
) -> tuple[str, str]:
    """Return `(state_code, player_message)` per Contract §10."""
    if (
        live is None
        or not live.fresh
        or live.profile_id != profile_id
        or live.character.casefold() != character.casefold()
        or live.server != server
    ):
        return 'offline', 'Saved · game not running'

    if live.main.upper() != (main_job or '').upper():
        return 'other_job', f'Saved · loads when you next switch to {main_job}'

    sub_match = (live.sub or '').upper() == (sub_job or '').upper()
    if saved_revision and sub_match and live.active_revision == saved_revision:
        return 'live', 'Live'

    req = live.request or {}
    if (
        pending_nonce
        and pending_req_no
        and live.session_nonce == pending_nonce
        and req.get('request_no') == pending_req_no
        and req.get('revision') == saved_revision
    ):
        req_state = req.get('state')
        if req_state == 'pending':
            return 'pending', 'Saved · waiting for the action to finish'
        if req_state == 'rejected':
            reason = req.get('reason') or 'rejected'
            return 'rejected', f'Saved · not live: {reason} (saved on disk; next load uses it)'

    if saved_revision and live.active_revision != saved_revision:
        return 'pending', 'Saved · waiting for the action to finish'

    if live.controls is None:
        return 'live_off', 'Game running · Controls off (enable in Settings or //gs c ps controls on)'
    return 'live', 'Live'
