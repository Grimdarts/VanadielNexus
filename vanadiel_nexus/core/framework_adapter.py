"""B4: a framework reader response (v1) as the JobRead the Sets page already draws, plus provenance. Qt-free.

One SetRead per canonical definition (alias paths attached). Slot states map to what the page knows:

    set_here      → Piece (name, augments, bag, priority)
    inherited     → Piece with inherited_from / origin_path = the defining set's path ("From <set>")
    unequip       → Piece(empty=True)                                                 ("Removes gear")
    omitted       → not in `pieces`; listed in SetRead.omitted                        ("Left empty")
    not_specified → not in `pieces`                                                   ("Not set")

`FrameworkInfo` keeps what editing needs: the profile folder, the definition ID behind every set path, per-slot
provenance and edit targets, layers, and the hashes of the bytes the reader saw (contract §5/§7).
"""
import os
from dataclasses import dataclass, field

from .framework_read import _list_of, check_version
from .gearswap_reader import JobRead, Piece, SetRead, render_path

SLOTS = ('main', 'sub', 'range', 'ammo', 'head', 'neck', 'ear1', 'ear2',
         'body', 'hands', 'ring1', 'ring2', 'back', 'waist', 'legs', 'feet')


@dataclass
class FrameworkInfo:
    profile_dir: str
    profile: dict
    job: str
    definition_by_path: dict                  # set path → definition ID (aliases included)
    path_by_definition: dict                  # definition ID → canonical set path
    provenance: dict                          # (definition ID, slot) → the reader's slot record
    edit_targets: dict                        # definition ID → the reader's edit targets
    layers: list = field(default_factory=list)
    catalog: dict = field(default_factory=dict)
    hashes: dict = field(default_factory=dict)  # relative file → sha256 of the bytes read
    destinations: list = field(default_factory=list)  # v2: declared destination rows (path, family, definition_id)
    sets_table: dict = None                     # v2: insertion target for a new definition in Sets/<JOB>.lua
    mode_order: dict = field(default_factory=dict)
    custom_mode_destinations: list = field(default_factory=list)


class AdapterError(ValueError):
    """The response can't be shown as a framework read (version, failure, missing job); copy and paste only."""


def _piece(slot: str, record: dict, defining_path: str) -> Piece:
    item = record.get('item') or {}
    piece = Piece(slot=slot, original_key=slot, name=item.get('name', ''), augments=list(item.get('augments') or []),
                  bag=item.get('bag') or '', priority=item.get('priority'))
    if record.get('state') == 'unequip':
        piece.name, piece.empty = '', True
    if record.get('origin') == 'inherited' and defining_path:
        piece.inherited_from = piece.origin_path = defining_path
    return piece


def to_job_read(response: dict, character: str, job: str, sub_job: str, profile_dir: str, entry_path: str,
                hashes: dict = None) -> JobRead:
    reason = check_version(response)
    if reason:
        raise AdapterError(reason)
    if not response.get('ok'):
        diagnostic = (response.get('diagnostics') or [{}])[0]
        where = ':'.join(str(diagnostic[k]) for k in ('file', 'line', 'column') if diagnostic.get(k))
        raise AdapterError((f'{where}: ' if where else '') + diagnostic.get('message', 'The profile could not be read'))
    data = (response.get('jobs') or {}).get(job)
    if data is None:
        raise AdapterError(f'The profile has no {job} sets')
    definitions = data.get('definitions') or {}
    paths = {def_id: render_path(d.get('path') or []) for def_id, d in definitions.items()}
    aliases = {}
    for alias in data.get('aliases') or []:
        aliases.setdefault(alias.get('definition_id'), []).append(render_path(alias.get('path') or []))
    sets, provenance = [], {}
    for def_id, definition in definitions.items():
        pieces, omitted = {}, []
        for slot in SLOTS:
            record = (definition.get('slots') or {}).get(slot) or {'state': 'not_specified'}
            provenance[(def_id, slot)] = record
            state = record.get('state')
            if state == 'omitted':
                omitted.append(slot)
            elif state in ('set_here', 'inherited', 'unequip'):
                defining = (record.get('provenance') or {}).get('defining_set', '')
                pieces[slot] = _piece(slot, record, paths.get(defining, ''))
        sets.append(SetRead(paths[def_id], list(definition.get('path') or []), pieces,
                            aliases=aliases.get(def_id, []), omitted=omitted, definition_id=def_id,
                            subjobs=[str(code) for code in _list_of(definition.get('subjobs'))]))
    files = {}
    for name in hashes or {}:
        path = os.path.normpath(os.path.join(profile_dir, *name.split('/')))
        try:
            files[path] = os.stat(path).st_mtime_ns
        except OSError:
            files[path] = None
    if entry_path:
        try:
            files.setdefault(os.path.normpath(entry_path), os.stat(entry_path).st_mtime_ns)
        except OSError:
            pass
    by_path = dict((p, d) for d, p in paths.items())
    for def_id, alias_paths in aliases.items():
        for alias in alias_paths:
            by_path.setdefault(alias, def_id)
    info = FrameworkInfo(profile_dir, response.get('profile') or {}, job, by_path, paths, provenance,
                         data.get('edit_targets') or {}, list(data.get('layers') or []),
                         response.get('catalog') or {}, dict(hashes or {}),
                         list(data.get('destinations') or []), data.get('sets_table'),
                         data.get('mode_order') or {}, list(data.get('custom_mode_destinations') or []))
    return JobRead(character, job, sub_job, entry_path, False, files, sets=sets, framework=info,
                   warnings=warnings_from(response))


def warnings_from(response: dict) -> list[str]:
    """Warning diagnostics on an ok read (framework 1.2.13+: a hotkey the reader skipped), as plain lines."""
    out = []
    for diagnostic in response.get('diagnostics') or []:
        if not isinstance(diagnostic, dict) or diagnostic.get('severity') != 'warning':
            continue
        where = ':'.join(str(diagnostic[k]) for k in ('file', 'line') if diagnostic.get(k))
        out.append((f'{where}: ' if where else '') + str(diagnostic.get('message', '')))
    return out
