"""B8: plan and commit one slot edit in a Nexus framework profile (contract §5; interface note "AST edit targets").

Slice 1 scope: one staged owned swap → one slot of one set in `PlayerProfiles/<profile>/Sets/<JOB>.lua`, written as

- `{ref = '<record>'}` when an `Equipment.lua` record names this item with the pinned copy's exact augments
  (plus a per-use `bag = '…'` only when that alone makes the owned match unambiguous), or
- a bare `'<name>'` when the copy has no augments and it is the only owned copy GearSwap could pick.

Anything else (a new record, an augmented item with no record, an ambiguous copy, a planned piece, server unknown) is
a `Refusal` with a plain reason; the player copies and pastes instead. Edits patch the original bytes at the reader's
spans (BOM, line endings, comments and every unrelated byte kept), then the patched profile is re-resolved through the
trusted reader in a temp folder. The impact must be exactly the target slot in the target set and the sets that
inherit that slot from it, in this job, with no change in any other job; anything else is refused.

`commit()` hands the previewed bytes to `framework_writer.commit_bytes` (held handles, backup, journal) and verifies
the readback by re-resolving the real profile to the same result. Qt-free.
"""
import hashlib
import os
import re
import shutil
import tempfile
from dataclasses import dataclass, field

from . import framework_install, framework_writer, item_res
from .equipment_matching import canonical_slot, identity, split_augments
from .gearswap_reader import render_path
from .set_manager import _copy_matches, reachable
from .item_res import bag_key

_IDENT_RE = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')
_TAIL_LINE_RE = re.compile(r'^[ \t]*(--(?!\[=*\[)[^\n]*)?\r?$')


@dataclass
class Refusal:
    reason: str


@dataclass
class Change:
    path: str                 # set path (canonical), aliases listed separately
    slot: str
    before: str
    after: str
    aliases: list = field(default_factory=list)


@dataclass
class EditPlan:
    profile_dir: str
    data_root: str
    file: str                 # profile-relative, e.g. 'Sets/RDM.lua'
    destination: str
    preimage: bytes
    candidate: bytes
    old_text: str             # the replaced value ('' for an insertion)
    new_text: str             # what was written
    mode: str                 # 'replace' or 'add'
    target_path: str          # the set whose text changes
    slot: str
    changes: list             # Change per affected (set, slot)
    dependencies: list        # framework_writer.Dependency for every other profile file the preview used
    expected: dict            # identity passed to the reader
    resolved_after: dict      # (job, definition, slot) -> resolved tuple, for readback
    names_bag: bool = False         # the text adds a per-use bag (SwapSession.record_copy gets the pin's bag ID)
    written_augments: tuple = ()
    # Two-file edit (contract v1.2 §5): a new Equipment.lua record, written first, that the set references.
    equipment_destination: str = ''
    equipment_preimage: bytes = b''
    equipment_candidate: bytes = None
    new_record_id: str = ''
    new_record_text: str = ''
    new_records: list = field(default_factory=list)   # [(record ID, record text)] for every new record
    slots: list = field(default_factory=list)          # [(slot, old text, new text)] for every slot written

    @property
    def two_file(self) -> bool:
        return self.equipment_candidate is not None

    @property
    def summary(self) -> str:
        text = f'{self.file}: {self.target_path} {self.slot} → {self.new_text}'
        return f'Equipment.lua: new record {self.new_record_id}; {text}' if self.two_file else text


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _lua_string(text: str) -> str:
    return "'" + text.replace('\\', '\\\\').replace("'", "\\'").replace('\n', '\\n').replace('\r', '\\r') + "'"


def _resolved(response: dict) -> dict:
    """(job, definition, slot) -> (state, name, sorted augments, bag) for every specified slot in every job."""
    out = {}
    for job, data in (response.get('jobs') or {}).items():
        for def_id, definition in (data.get('definitions') or {}).items():
            for slot, record in (definition.get('slots') or {}).items():
                state = record.get('state')
                if state in (None, 'not_specified'):
                    continue
                item = record.get('item') or {}
                out[(job, def_id, slot)] = (state, identity(item.get('name')),
                                            tuple(sorted(identity(a) for a in item.get('augments') or [])),
                                            bag_key(item.get('bag') or ''))
    return out


def _display(response: dict, key) -> str:
    """The slot as the player reads it: the item's own spelling, "Unequip", "Left empty" or "Not set"."""
    job, def_id, slot = key
    record = ((((response.get('jobs') or {}).get(job) or {}).get('definitions') or {}).get(def_id) or {}).get(
        'slots', {}).get(slot) or {}
    state = record.get('state')
    if state in (None, 'not_specified'):
        return 'Not set'
    return {'unequip': 'Unequip', 'omitted': 'Left empty'}.get(state, (record.get('item') or {}).get('name', ''))


def _value_text(new_row: dict, owned: list, game, catalog: dict):
    """(Lua value text, names a per-use bag, augments written) or Refusal for the pinned copy `new_row`."""
    name = str(new_row.get('name') or '')
    augments = split_augments(new_row.get('augments', ''))
    rare = bool(getattr(game.items.get(new_row.get('item_id')), 'rare', False))
    pinned_aug = sorted(identity(a) for a in augments)
    for record_id, record in sorted((catalog.get('records') or {}).items()):
        item = record.get('item') or {}
        if identity(item.get('name')) != identity(name):
            continue
        if sorted(identity(a) for a in item.get('augments') or []) != pinned_aug:
            continue
        if not _IDENT_RE.match(record_id):
            continue
        record_bag = item.get('bag') or ''
        if record_bag and bag_key(record_bag) != bag_key(new_row.get('bag', '')):
            continue   # the record pins another bag than the staged copy's
        goal = dict(new_row, augments=item.get('augments') or [])
        if len(_copy_matches(goal, owned, game, record_bag)) == 1:
            return f'{{ref = {_lua_string(record_id)}}}', False, tuple(item.get('augments') or [])
        if not record_bag and len(_copy_matches(goal, owned, game, new_row.get('bag', ''))) == 1:
            bag_name = game.bag_names.get(bag_key(new_row.get('bag', '')), '')
            if bag_name:
                return (f'{{ref = {_lua_string(record_id)}, bag = {_lua_string(bag_name)}}}', True,
                        tuple(item.get('augments') or []))
        return Refusal(f'GearSwap could equip another owned copy of {name}, even through the {record_id} record.')
    if augments and not rare:
        return Refusal(f'{name} has augments and no record in Equipment.lua names them. Add a record with its '
                       "augments to the profile's Equipment.lua first; then Apply can use it.")
    if len(_copy_matches(dict(new_row, augments=''), owned, game)) == 1:
        return _lua_string(name), False, ()
    return Refusal(f'You own more than one copy of {name} that GearSwap could equip, and a plain name can\'t say '
                   'which. Add a record for it in Equipment.lua (with its bag) first; then Apply can use it.')


EQUIPMENT_FILE = 'Equipment.lua'
NEW_RECORD_LABEL = "Added by Vana'diel Nexus"


def _record_id(name: str, records) -> str:
    """A new record ID from the item name (camelCase), unique against every record ID in Equipment.lua."""
    words = re.findall(r'[A-Za-z0-9]+', name)
    base = (words[0].lower() + ''.join(w[:1].upper() + w[1:].lower() for w in words[1:])) if words else 'item'
    if not base[0].isalpha():
        base = 'item' + base
    taken = {str(r).casefold() for r in records}
    candidate, number = base, 2
    while candidate.casefold() in taken:
        candidate, number = f'{base}{number}', number + 1
    return candidate


def _new_record(new_row: dict, owned: list, game, catalog: dict):
    """(record ID, record Lua text, augments) for a new Equipment.lua record naming exactly the pinned copy, or
    Refusal. The record carries a bag only when that alone makes the owned match unambiguous (eligibility 5)."""
    name = str(new_row.get('name') or '')
    augments = split_augments(new_row.get('augments', ''))
    goal = dict(new_row, augments=list(augments))
    bag_name = ''
    if len(_copy_matches(goal, owned, game)) != 1:
        bag_name = game.bag_names.get(bag_key(new_row.get('bag', '')), '')
        if not bag_name or len(_copy_matches(goal, owned, game, new_row.get('bag', ''))) != 1:
            return Refusal(f'GearSwap could equip another owned copy of {name}, even with its augments and bag '
                           'named, so the app won\'t pick one for you.')
    record_id = _record_id(name, (catalog.get('records') or {}).keys())
    parts = [f'label = {_lua_string(NEW_RECORD_LABEL)}', f'name = {_lua_string(name)}',
             'augments = {' + ', '.join(_lua_string(a) for a in augments) + '}']
    if bag_name:
        parts.append(f'bag = {_lua_string(bag_name)}')
    return record_id, '{' + ', '.join(parts) + '}', tuple(augments)


def _insertion(raw: bytes, target: dict, key, value: str = None):
    """(offset, text) edits adding `key = value` (or every (key, value) in the list `key`) to a slots or items
    table, in the table's own layout; Refusal when ambiguous."""
    fields = list(key) if isinstance(key, (list, tuple)) else [(key, value)]
    span = target.get('table_span') or {}
    after = target.get('after')
    close = span.get('finish', 0) - 2           # 0-based index of '}'
    if not isinstance(after, int) or close < 0 or raw[close:close + 1] != b'}' or not 1 <= after <= close + 1:
        return Refusal('The set\'s slots table could not be located safely.')
    # Offsets are bytes; the tail between the insertion point and '}' must be ASCII trivia to be safe.
    tail = raw[after - 1:close]
    try:
        tail_text = tail.decode('ascii')
    except UnicodeDecodeError:
        return Refusal('The set\'s slots table has text the app can\'t place a new slot around.')
    needs_sep = not target.get('empty') and not target.get('trailing_separator')
    separator = target.get('separator') or ','
    texts = [f'{k} = {v}' for k, v in fields]
    field_text = f'{separator} '.join(texts)
    if '\n' in tail_text:
        first, _newline, _rest = tail_text.partition('\n')
        if not _TAIL_LINE_RE.match(first) or any(not _TAIL_LINE_RE.match(line) for line in _rest.split('\n')[:-1]):
            return Refusal('The set\'s slots table has a layout the app can\'t extend safely.')
        eol = '\r\n' if first.endswith('\r') else '\n'
        line_start = raw.rfind(b'\n', 0, after - 1) + 1
        if target.get('empty'):
            close_line = raw.rfind(b'\n', 0, close) + 1
            indent = re.match(rb'[ \t]*', raw[close_line:close]).group(0).decode('ascii') + '    '
        else:
            indent = re.match(rb'[ \t]*', raw[line_start:]).group(0).decode('ascii')
        new_line = ''.join(f'{indent}{text}{separator}{eol}' for text in texts)
        insert_at = after - 1 + len(first) + 1      # just past the newline ending the last field's line
        edits = [(insert_at, new_line)]
        if needs_sep:
            edits.insert(0, (after - 1, separator))
        return edits
    if tail_text.strip():
        return Refusal('The set\'s slots table has a layout the app can\'t extend safely.')
    if target.get('empty'):
        return [(after - 1, f' {field_text} ')] if not tail_text else [(after - 1, f' {field_text}')]
    lead = (separator + ' ') if needs_sep else ' '
    return [(after - 1, f'{lead}{field_text}')]


def _apply_edits(raw: bytes, edits) -> bytes:
    out = raw
    for offset, text in sorted(edits, key=lambda e: e[0], reverse=True):
        out = out[:offset] + text.encode('utf-8') + out[offset:]
    return out


def _descendants(definitions: dict, def_id: str) -> set:
    found, frontier = {def_id}, [def_id]
    while frontier:
        current = frontier.pop()
        for other, definition in definitions.items():
            if other not in found and current in (definition.get('bases') or []):
                found.add(other)
                frontier.append(other)
    return found


def _profile_copy(profile_dir: str, files: dict, file: str, candidate: bytes, extra: dict = None) -> str:
    """A temp copy of the profile files the reader read, with `file` (and any `extra` files) replaced."""
    replace = dict(extra or {})
    replace[file] = candidate
    folder = tempfile.mkdtemp(prefix='vn-edit-')
    for name in files:
        source = os.path.join(profile_dir, *name.split('/'))
        target = os.path.join(folder, *name.split('/'))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        if name in replace:
            with open(target, 'wb') as handle:
                handle.write(replace[name])
        else:
            shutil.copyfile(source, target)
    return folder


def plan_slot_edit(job_read, set_path: str, slot: str, new_row: dict, *, target: str = 'override', owned,
                   game, install_dir: str, windower_dir: str, server, reader=None):
    """EditPlan, or Refusal with the player-facing reason (the player then edits the profile by hand)."""
    return _plan(job_read, set_path, [(slot, new_row)], target=target, owned=owned, game=game,
                 install_dir=install_dir, windower_dir=windower_dir, server=server, reader=reader)


def plan_set_fill(job_read, set_path: str, picks, *, owned, game, install_dir: str, windower_dir: str, server,
                  reader=None):
    """One EditPlan writing every (slot, owned row) in `picks` into the set at `set_path` (Guide seeding,
    contract v1.2 §5), with any new Equipment.lua records in the same two-file transaction. All or nothing:
    one slot that can't be written safely refuses the whole fill, naming the slot."""
    if not picks:
        return Refusal('Nothing to fill: no owned guide pieces were chosen.')
    return _plan(job_read, set_path, list(picks), target='override', owned=owned, game=game,
                 install_dir=install_dir, windower_dir=windower_dir, server=server, reader=reader)


def _plan(job_read, set_path, picks, *, target, owned, game, install_dir, windower_dir, server, reader):
    info = getattr(job_read, 'framework', None)
    if info is None:
        return Refusal('This set is in your own Lua, so the app won\'t change it.')
    if server is None or owned is None:
        return Refusal('Server unknown: scan your inventory in game first (//vn scan).')
    job = job_read.job
    file = f'Sets/{job}.lua'
    profile = info.profile or {}
    destination = os.path.join(info.profile_dir, *file.split('/'))
    record, entry = framework_install.find_record(install_dir, windower_dir, destination)
    if record is None or entry.get('kind') != 'profile':
        return Refusal(f'Nexus did not create {file} in this profile, so it won\'t change it.')
    if (record.get('profile_id') != profile.get('profile_id') or record.get('server') != server
            or identity(record.get('character')) != identity(job_read.character)
            or profile.get('server') != server):
        return Refusal('This profile belongs to another character or server than the one selected.')
    def_id = info.definition_by_path.get(set_path)
    if def_id is None:
        return Refusal(f'{set_path} is not a set in this profile.')
    many = len(picks) > 1
    job_id = game.job_ids.get(job)
    normalized, seen = [], set()
    for slot, new_row in picks:
        prefix = f'{slot}: ' if many else ''
        if not any(row is new_row or row == new_row for row in owned):
            return Refusal(f'{prefix}{new_row.get("name", "This piece")} is not an owned copy in the current '
                           'inventory scan.')
        if not reachable(new_row.get('bag', '')):
            return Refusal(f'{prefix}{new_row.get("name")} is in {new_row.get("bag")}, which GearSwap can\'t '
                           'equip from.')
        try:
            slot = canonical_slot(slot)
        except ValueError:
            return Refusal(f'Unknown slot {slot}.')
        if slot in seen:
            return Refusal(f'{slot} is chosen twice.')
        seen.add(slot)
        item = game.items.get(new_row.get('item_id'))
        if item is None or not item_res.fits(item, slot) or (job_id is not None and not item_res.wearable(item, job_id)):
            return Refusal(f'{new_row.get("name")} can\'t be worn in {slot} on {job}.')
        normalized.append((slot, new_row))

    write_def = def_id
    if not many and target == 'base':
        current = info.provenance.get((def_id, normalized[0][0])) or {'state': 'not_specified'}
        if current.get('origin') == 'inherited':
            write_def = (current.get('provenance') or {}).get('defining_set') or def_id
    targets = (info.edit_targets.get(write_def) or {})

    # Values: an existing record or bare name when that is safe, else a new Equipment.lua record (v1.2 §5).
    eq_destination = os.path.join(info.profile_dir, EQUIPMENT_FILE)
    eq_allowed = None
    record_ids = set((info.catalog.get('records') or {}).keys())
    values, new_records = {}, []
    for slot, new_row in normalized:
        value = _value_text(new_row, owned, game, info.catalog)
        if isinstance(value, Refusal):
            if eq_allowed is None:
                eq_record, eq_entry = framework_install.find_record(install_dir, windower_dir, eq_destination)
                eq_allowed = (eq_record is not None and eq_entry.get('kind') == 'profile'
                              and eq_record.get('profile_id') == profile.get('profile_id'))
            if not eq_allowed:
                return Refusal(f'{slot}: {value.reason}') if many else value
            made = _new_record(new_row, owned, game, {'records': dict.fromkeys(record_ids)})
            if isinstance(made, Refusal):
                return Refusal(f'{slot}: {made.reason}') if many else made
            record_ids.add(made[0])
            new_records.append(made)
            value = (f'{{ref = {_lua_string(made[0])}}}', False, made[2], made)
        else:
            value = value + (None,)
        values[slot] = value

    reader = reader or _default_reader
    expected = {'profile_id': profile.get('profile_id'), 'character': profile.get('character'), 'server': server,
                'job': job}
    before = reader(info.profile_dir, expected)
    response = before.get('response') or {}
    if not response.get('ok'):
        diagnostic = (response.get('diagnostics') or [{}])[0]
        return Refusal(f'The profile does not read cleanly now ({diagnostic.get("message", "unknown problem")}).')
    files = before.get('files') or {}
    try:
        with open(destination, 'rb') as handle:
            preimage = handle.read()
    except OSError as error:
        return Refusal(f'{file} could not be read ({error}).')
    if files.get(file) != _sha(preimage):
        return Refusal(f'{file} changed while planning. Try again.')
    fresh = (response.get('jobs') or {}).get(job) or {}
    if fresh.get('edit_targets', {}).get(write_def) != targets:
        return Refusal('The profile changed since it was read. Reload and try again.')

    # Sets/<JOB>.lua: replace local values in place; add every other slot in one insertion.
    edits, inserts, old_texts = [], [], {}
    for slot, _new_row in normalized:
        value_text = values[slot][0]
        current = info.provenance.get((def_id, slot)) or {'state': 'not_specified'}
        span = ((targets.get('slots') or {}).get(slot) or {}).get('value_span')
        if span is not None and (current.get('origin') == 'local' or write_def != def_id):
            if span.get('file') != file:
                return Refusal(f'{slot}: that slot is defined in another file.' if many
                               else 'That slot is defined in another file.')
            start, finish = span['start'], span['finish']
            old_texts[slot] = preimage[start - 1:finish - 1].decode('utf-8', errors='replace')
            edits.append(('replace', start, finish, value_text))
        else:
            old_texts[slot] = ''
            inserts.append((slot, value_text))
    candidate = preimage
    for _kind, start, finish, text in sorted(edits, key=lambda e: e[1], reverse=True):
        candidate = candidate[:start - 1] + text.encode('utf-8') + candidate[finish - 1:]
    if inserts:
        table = targets.get('slots_table')
        if not table or (table.get('table_span') or {}).get('file') != file:
            return Refusal('The set has no slots table to add the slot to.')
        if edits and any(e[1] > table.get('after', 0) for e in edits):
            return Refusal('The set\'s slots table has a layout the app can\'t extend safely.')
        insertion = _insertion(preimage, table, inserts)
        if isinstance(insertion, Refusal):
            return insertion
        if edits:
            # Replacements all end before the insertion point; shift the insertion by their size change.
            delta = len(candidate) - len(preimage)
            insertion = [(offset + delta, text) for offset, text in insertion]
        candidate = _apply_edits(candidate, insertion)

    eq_preimage, eq_candidate = b'', None
    if new_records:
        try:
            with open(eq_destination, 'rb') as handle:
                eq_preimage = handle.read()
        except OSError as error:
            return Refusal(f'{EQUIPMENT_FILE} could not be read ({error}).')
        if files.get(EQUIPMENT_FILE) != _sha(eq_preimage):
            return Refusal(f'{EQUIPMENT_FILE} changed while planning. Try again.')
        items_table = (info.catalog or {}).get('items_table')
        if ((response.get('catalog') or {}).get('items_table') != items_table or not items_table
                or (items_table.get('table_span') or {}).get('file') != EQUIPMENT_FILE):
            return Refusal(f'The items table in {EQUIPMENT_FILE} could not be located safely.')
        eq_edits = _insertion(eq_preimage, items_table, [(made[0], made[1]) for made in new_records])
        if isinstance(eq_edits, Refusal):
            return Refusal(f'{EQUIPMENT_FILE} has a layout the app can\'t add a record to safely.')
        eq_candidate = _apply_edits(eq_preimage, eq_edits)

    folder = _profile_copy(info.profile_dir, files, file, candidate,
                           {EQUIPMENT_FILE: eq_candidate} if eq_candidate is not None else None)
    try:
        after = reader(folder, expected)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    after_response = after.get('response') or {}
    if not after_response.get('ok'):
        diagnostic = (after_response.get('diagnostics') or [{}])[0]
        return Refusal(f'The edited file would not read cleanly ({diagnostic.get("message", "unknown problem")}).')
    old, new = _resolved(response), _resolved(after_response)
    changed = sorted(k for k in set(old) | set(new) if old.get(k) != new.get(k))
    definitions = fresh.get('definitions') or {}
    heirs = _descendants(definitions, write_def)
    allowed = {(job, d, slot) for d in heirs for slot, _row in normalized}
    if not changed:
        return Refusal('The set already resolves to this piece, so there is nothing to apply.' if not many
                       else 'The set already holds these pieces, so there is nothing to apply.')
    if any(k not in allowed for k in changed):
        return Refusal('The edit would change more than this slot and the sets that inherit it, so the app won\'t '
                       'apply it.')
    for slot, new_row in normalized:
        landed = new.get((job, write_def, slot))
        if landed is None or landed[0] != 'set_here' or landed[1] != identity(new_row.get('name')):
            return Refusal('The edited file did not resolve to the new piece.' if not many
                           else f'{slot}: the edited file did not resolve to {new_row.get("name")}.')
        made = values[slot][3]
        if made is not None and landed[2] != tuple(sorted(identity(a) for a in made[2])):
            return Refusal('The new record did not resolve to the pinned copy\'s augments.')
    paths = {d: info.path_by_definition.get(d, d) for d in definitions}
    aliases = {}
    for alias in fresh.get('aliases') or []:
        aliases.setdefault(alias.get('definition_id'), []).append(render_path(alias.get('path') or []))
    changes = [Change(paths.get(d, d), s, _display(response, (j, d, s)), _display(after_response, (j, d, s)),
                      aliases.get(d, [])) for j, d, s in changed]
    written = {file} | ({EQUIPMENT_FILE} if eq_candidate is not None else set())
    dependencies = [framework_writer.Dependency(os.path.join(info.profile_dir, *name.split('/')), digest)
                    for name, digest in sorted(files.items()) if name not in written]
    first_slot = normalized[0][0]
    value_text, names_bag, augments_written, _made = values[first_slot]
    plan = EditPlan(info.profile_dir, record['data_root'], file, destination, preimage, candidate,
                    old_texts[first_slot], value_text, 'replace' if old_texts[first_slot] else 'add',
                    paths.get(write_def, write_def), first_slot, changes, dependencies, expected, new,
                    names_bag, tuple(augments_written))
    plan.slots = [(slot, old_texts[slot], values[slot][0]) for slot, _row in normalized]
    if eq_candidate is not None:
        plan.equipment_destination, plan.equipment_preimage = eq_destination, eq_preimage
        plan.equipment_candidate = eq_candidate
        plan.new_records = [(made[0], made[1]) for made in new_records]
        plan.new_record_id, plan.new_record_text = new_records[0][0], new_records[0][1]
    return plan


def _default_reader(profile_dir, expected):
    from .framework_read import read
    return read(profile_dir, expected)


def commit(plan: EditPlan, journal_dir: str, recheck=None, reader=None, now=None):
    """Write the previewed edit (framework_writer). Raises WriterRefused / WriteFailed with player-facing text."""
    reader = reader or _default_reader

    def verify(_readback) -> bool:
        result = reader(plan.profile_dir, plan.expected)
        response = result.get('response') or {}
        return bool(response.get('ok')) and _resolved(response) == plan.resolved_after

    if plan.two_file:
        # Contract v1.2 §5: Equipment.lua (additions only) first, then Sets/<JOB>.lua, as one transaction.
        return framework_writer.commit_pair(
            root=plan.data_root,
            first=framework_writer.PairFile(plan.equipment_destination, plan.equipment_preimage,
                                            plan.equipment_candidate),
            second=framework_writer.PairFile(plan.destination, plan.preimage, plan.candidate),
            dependencies=plan.dependencies, backup_dir=os.path.join(plan.profile_dir, '.backups'),
            journal_dir=journal_dir, recheck=recheck, verify=verify, now=now)
    return framework_writer.commit_bytes(
        root=plan.data_root, destination=plan.destination, expected_preimage=plan.preimage,
        new_bytes=plan.candidate, dependencies=plan.dependencies,
        backup_dir=os.path.join(plan.profile_dir, '.backups'), journal_dir=journal_dir,
        recheck=recheck, verify=verify, now=now)
