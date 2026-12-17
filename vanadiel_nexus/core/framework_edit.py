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
    fills: list = field(default_factory=list)          # FillResult per destination (plan_destination_fills)
    skipped_slots: list = field(default_factory=list)  # [(set_label, slot, item_name, reason)] skipped in Auto-Build
    destinations_after: dict = None   # {path tuple: definition ID} the readback must show (destination fills)
    slot_writes: dict = field(default_factory=dict)   # {slot: (names a bag, augments written)} per slot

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
            # I30: a record that names a bag binds the slot to it, so the read-back has that bag; report it
            # (it's the staged copy's own bag, checked above) or the applied swap never clears.
            return f'{{ref = {_lua_string(record_id)}}}', bool(record_bag), tuple(item.get('augments') or [])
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
    table, in the table's own layout; Refusal when ambiguous. A key of None adds the bare value (an array item)."""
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
    texts = [v if k is None else f'{k} = {v}' for k, v in fields]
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


@dataclass(frozen=True)
class SlotClear:
    """A pick that takes a piece out of a set instead of putting one in (I27).

    `kind='leave'`: the set stops naming a piece, so the slot keeps whatever is worn. Written by deleting the
    slot's line, or as `{omit = true}` when a base set would otherwise fill the slot through inheritance.
    `kind='unequip'`: the set takes the piece off, written as `{empty = true}`."""
    kind: str
    omit: bool = False   # 'leave' only: write `{omit = true}` instead of deleting the line

    @property
    def value_text(self):
        if self.kind == 'unequip':
            return '{empty = true}'
        return '{omit = true}' if self.omit else None   # None = delete the slot's entry

    @property
    def landed_state(self):
        if self.kind == 'unequip':
            return 'unequip'
        return 'omitted' if self.omit else None


_KEY_BEFORE_VALUE_RE = re.compile(rb'(?:[A-Za-z_][A-Za-z0-9_]*|\[[ \t]*(?:\'[^\'\r\n]*\'|"[^"\r\n]*")[ \t]*\])'
                                  rb'[ \t]*=[ \t]*$')


def _slot_entry_span(raw: bytes, value_span: dict):
    """The 1-based span of `key = value` for a slot whose value is at `value_span`, or None when the key isn't
    on the same line as the value (the app then refuses rather than guess)."""
    start0 = value_span['start'] - 1
    line_start = raw.rfind(b'\n', 0, start0) + 1
    match = _KEY_BEFORE_VALUE_RE.search(raw[line_start:start0])
    if match is None:
        return None
    return {'start': line_start + match.start() + 1, 'finish': value_span['finish']}


def clear_choices(job_read, set_path: str, slot: str) -> list:
    """The SlotClear kinds that would change this slot of a Nexus set, in the order the player sees them."""
    info = getattr(job_read, 'framework', None)
    def_id = info.definition_by_path.get(set_path) if info is not None else None
    if def_id is None:
        return []
    try:
        slot = canonical_slot(slot)
    except ValueError:
        return []
    state = (info.provenance.get((def_id, slot)) or {}).get('state', 'not_specified')
    if state == 'not_specified':
        return []
    choices = []
    if state != 'omitted':
        choices.append('leave')
    if state != 'unequip':
        choices.append('unequip')
    return choices


def plan_slot_clear(job_read, set_path: str, slot: str, kind: str, *, install_dir: str, windower_dir: str,
                    server, game, reader=None):
    """EditPlan taking the piece in `slot` out of the set at `set_path` (kind 'leave' or 'unequip'), or Refusal.

    'leave' deletes the slot's own line when nothing would be inherited in its place; when a base set fills the
    slot (or the piece itself comes from a base), it writes `{omit = true}` in this set instead."""
    if kind not in ('leave', 'unequip'):
        return Refusal(f'Unknown way to remove a piece: {kind}.')
    info = getattr(job_read, 'framework', None)
    if info is None:
        return Refusal('This set is in your own Lua, so the app won\'t change it.')
    def_id = info.definition_by_path.get(set_path)
    if def_id is None:
        return Refusal(f'{set_path} is not a set in this profile.')
    try:
        slot = canonical_slot(slot)
    except ValueError:
        return Refusal(f'Unknown slot {slot}.')
    if kind not in clear_choices(job_read, set_path, slot):
        return Refusal('This slot is already that way, so there is nothing to apply.')
    def plan(pick):
        return _plan(job_read, set_path, [(slot, pick)], target='override', owned=[], game=game,
                     install_dir=install_dir, windower_dir=windower_dir, server=server, reader=reader)

    if kind == 'unequip':
        return plan(SlotClear('unequip'))
    if (info.provenance.get((def_id, slot)) or {}).get('origin') != 'local':
        return plan(SlotClear('leave', omit=True))   # the piece comes from a base: only an omit stops it
    result = plan(SlotClear('leave'))
    if isinstance(result, _StillInherited):
        return plan(SlotClear('leave', omit=True))   # a base set would fill the slot once the line is gone
    return result


class _StillInherited(Refusal):
    """Deleting the slot's line would let a base set fill it, so plan_slot_clear writes an omit instead."""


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
        if isinstance(new_row, SlotClear):
            try:
                slot = canonical_slot(slot)
            except ValueError:
                return Refusal(f'Unknown slot {slot}.')
            if slot in seen:
                return Refusal(f'{slot} is chosen twice.')
            seen.add(slot)
            normalized.append((slot, new_row))
            continue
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
        if isinstance(new_row, SlotClear):
            values[slot] = (new_row.value_text, False, (), None)
            continue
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
        if value_text is None:   # SlotClear 'leave' on a local slot: delete its `key = value` entry
            if span is None or current.get('origin') != 'local':
                return Refusal('That slot is not written in this set, so there is no line to remove.')
            if span.get('file') != file:
                return Refusal('That slot is defined in another file.')
            entry = _slot_entry_span(preimage, span)
            if entry is None:
                return Refusal('The slot\'s line has a layout the app can\'t remove safely.')
            start0, end0 = _remove_entry(preimage, entry)
            if preimage[end0 - 1:end0] != b'\n':   # mid-line: `{a = 1, b = 2}` loses `a = 1, ` not just `a = 1,`
                end0 += len(re.match(rb'[ \t]*', preimage[end0:]).group(0))
            old_texts[slot] = preimage[span['start'] - 1:span['finish'] - 1].decode('utf-8', errors='replace')
            edits.append(('delete', start0 + 1, end0 + 1, ''))
            continue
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
        if isinstance(new_row, SlotClear):
            want = new_row.landed_state
            if want is None and landed is not None:
                return _StillInherited('A base set would fill this slot once the line is gone.')
            if want is not None and (landed is None or landed[0] != want):
                return Refusal('The edited file did not resolve to the slot being removed.')
            continue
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
                    old_texts[first_slot], value_text or '',
                    'remove' if value_text is None else 'replace' if old_texts[first_slot] else 'add',
                    paths.get(write_def, write_def), first_slot, changes, dependencies, expected, new,
                    names_bag, tuple(augments_written))
    plan.slots = [(slot, old_texts[slot], values[slot][0] or '') for slot, _row in normalized]
    # S26 (Apply all): what each slot's text says, so every staged swap it writes can clear on read-back.
    plan.slot_writes = {slot: (values[slot][1], tuple(values[slot][2])) for slot, _row in normalized}
    if eq_candidate is not None:
        plan.equipment_destination, plan.equipment_preimage = eq_destination, eq_preimage
        plan.equipment_candidate = eq_candidate
        plan.new_records = [(made[0], made[1]) for made in new_records]
        plan.new_record_id, plan.new_record_text = new_records[0][0], new_records[0][1]
    return plan


SLOT_ORDER = ('main', 'sub', 'range', 'ammo', 'head', 'neck', 'ear1', 'ear2',
              'body', 'hands', 'ring1', 'ring2', 'back', 'waist', 'legs', 'feet')


@dataclass
class DestinationFill:
    """One declared destination to fill (contract v1.2 §5 Guide seeding).

    `picks` are (slot, owned row) pairs to write. `keep` lists slots whose current value stays (only meaningful
    when replacing an occupied destination; it is copied flattened). Every other slot is left unset (no key).
    `replace` must be True to write over an occupied destination (the D10 replace).
    `slots` names the only slots this fill may write (the guide row's list). Sparse destinations (contract v1.3
    §7: overlays, Received sets, TH) require it; a replace there keeps every other slot the set already has.
    `empty=True` (contract v1.4 "New set…") writes `{path = …, slots = {}}` at a free destination: no picks.
    `subjobs` (S4 New Weapon Set, 2026-12-07) goes only on a new Weapon Set: `subjobs = {'NIN', 'DNC'}`."""
    path: tuple
    picks: list = field(default_factory=list)
    keep: tuple = ()
    replace: bool = False
    slots: tuple = None
    empty: bool = False
    subjobs: tuple = ()


def is_weapon_set_path(path) -> bool:
    """`('weapons', '<Name>')`: a Weapon Set (framework 1.2.18). The framework accepts any name, so the app may add
    one the framework has not declared yet (S4, the owner 2026-12-07)."""
    keys = list(path or ())
    return len(keys) == 2 and keys[0] == 'weapons' and isinstance(keys[1], str) and bool(_IDENT_RE.match(keys[1]))


# Contract v1.3 §7: effect sets laid over another route. Fills write only listed slots, never a full flatten.
# v1.4: the reader marks these itself (`sparse = true` on the destinations[] row); this list stays the fallback
# for a 1.1.0 response.
SPARSE_UTILITY = frozenset({'PhalanxReceived', 'RefreshReceived', 'CursnaReceived', 'CureReceived', 'Sheltered',
                            'TH'})


def sparse_destination(path, family: str = '', sparse=None) -> bool:
    """True for an overlay, Received or TH destination (contract v1.3 §7), or any row the reader marks
    `sparse = true` (v1.4)."""
    if sparse is True:
        return True
    keys = [str(p) for p in (path or [])]
    return family == 'overlay' or (keys[:1] == ['overlay']) or (
        len(keys) == 2 and keys[0] == 'utility' and keys[1] in SPARSE_UTILITY)


def free_destinations(info) -> list:
    """Declared destinations[] rows with no set yet (canonical or alias), in registry order (v1.4 "New set…")."""
    return [row for row in (getattr(info, 'destinations', None) or ())
            if isinstance(row, dict) and row.get('definition_id') is None and row.get('path')]


@dataclass
class FillResult:
    path: str                     # destination path as the player reads it
    kind: str                     # 'new' (free destination) or 'replace' (occupied, D10)
    definition_id: str
    stops_inheriting: list = field(default_factory=list)   # base set paths no longer inherited (D10)
    slots: list = field(default_factory=list)              # [(slot, written Lua text)] in slot order
    new_records: list = field(default_factory=list)        # record IDs this destination adds to Equipment.lua
    shared_records: list = field(default_factory=list)     # existing record IDs it references (D8 "shares record X")


def _path_key(path) -> tuple:
    return tuple(str(p) for p in (path or []))


def _lua_path(path) -> str:
    return '{' + ', '.join(str(p) if isinstance(p, int) else _lua_string(str(p)) for p in path) + '}'


def _definition_id(path, taken) -> str:
    """Stable-ID rule (contract §7): generated from the path, a Lua identifier, unique against every ID taken."""
    words = []
    for part in path:
        words.extend(re.findall(r'[A-Za-z0-9]+', str(part)))
    base = (words[0][:1].lower() + words[0][1:] + ''.join(w[:1].upper() + w[1:] for w in words[1:])) if words else 'set'
    if not base[0].isalpha():
        base = 'set' + base
    used = {str(t).casefold() for t in taken}
    candidate, number = base, 2
    while candidate.casefold() in used:
        candidate, number = f'{base}{number}', number + 1
    return candidate


def _check_owner(job_read, install_dir, windower_dir, server, owned):
    """(info, file, destination path, install record) or Refusal: the profile-level eligibility rules."""
    info = getattr(job_read, 'framework', None)
    if info is None:
        return Refusal('This set is in your own Lua, so the app won\'t change it.')
    if server is None or owned is None:
        return Refusal('Server unknown: scan your inventory in game first (//vn scan).')
    file = f'Sets/{job_read.job}.lua'
    profile = info.profile or {}
    destination = os.path.join(info.profile_dir, *file.split('/'))
    record, entry = framework_install.find_record(install_dir, windower_dir, destination)
    if record is None or entry.get('kind') != 'profile':
        return Refusal(f'Nexus did not create {file} in this profile, so it won\'t change it.')
    if (record.get('profile_id') != profile.get('profile_id') or record.get('server') != server
            or identity(record.get('character')) != identity(job_read.character)
            or profile.get('server') != server):
        return Refusal('This profile belongs to another character or server than the one selected.')
    return info, file, destination, record


def _check_pick(slot, new_row, owned, game, job, prefix=''):
    """(canonical slot, row) or Refusal for one owned piece going into one slot."""
    if not any(row is new_row or row == new_row for row in owned):
        return Refusal(f'{prefix}{new_row.get("name", "This piece")} is not an owned copy in the current '
                       'inventory scan.')
    if not reachable(new_row.get('bag', '')):
        return Refusal(f'{prefix}{new_row.get("name")} is in {new_row.get("bag")}, which GearSwap can\'t '
                       'equip from.')
    try:
        slot = canonical_slot(slot)
    except ValueError:
        return Refusal(f'{prefix}Unknown slot {slot}.')
    job_id = game.job_ids.get(job)
    item = game.items.get(new_row.get('item_id'))
    if item is None or not item_res.fits(item, slot) or (job_id is not None and not item_res.wearable(item, job_id)):
        return Refusal(f'{prefix}{new_row.get("name")} is not usable in {slot} on {job}.')
    return slot, new_row


def _remove_entry(raw: bytes, span: dict):
    """(start0, end0) to delete a table entry at `span` plus its trailing separator, and the whole line when
    nothing else is left on it. The reader re-read afterwards proves the result still parses."""
    start, end = span['start'] - 1, span['finish'] - 1
    match = re.match(rb'[ \t]*[,;]', raw[end:])
    if match:
        end += match.end()
    line_start = raw.rfind(b'\n', 0, start) + 1
    rest = re.match(rb'[ \t]*(--[^\r\n]*)?\r?\n', raw[end:])
    if not raw[line_start:start].strip() and rest and not rest.group(1):
        return line_start, end + rest.end()
    return start, end


def plan_destination_fills(job_read, fills, *, owned, game, install_dir: str, windower_dir: str, server,
                           reader=None, skip_ambiguous: bool = False):
    """One EditPlan writing every DestinationFill in `fills` (contract v1.2 §5: "Fill GearSwap Set from Guide…"
    is one fill, "Auto-Build Job Sets" is several), all in one two-file transaction when new records are needed.

    Free declared destination → a new definition in `jobs.<JOB>.sets_table` (flattened, no `bases`).
    Occupied destination with `replace=True` → its `slots` table replaced and its `bases` removed (D10).
    All or nothing: anything unsafe refuses the whole plan with the destination and slot named."""
    checked = _check_owner(job_read, install_dir, windower_dir, server, owned)
    if isinstance(checked, Refusal):
        return checked
    info, file, destination, record = checked
    job = job_read.job
    fills = list(fills or [])
    if not fills:
        return Refusal('Nothing to fill: no destination was chosen.')
    declared = {_path_key(row.get('path')): row for row in info.destinations or []}
    if not declared:
        return Refusal('This profile\'s framework does not list destinations for new sets. Update the Nexus '
                       'framework first.')

    # 1. Destinations and picks.
    plans, seen_paths = [], set()
    for fill in fills:
        key = _path_key(fill.path)
        label = render_path(list(fill.path))
        row = declared.get(key)
        if row is None and is_weapon_set_path(key):
            row = {'path': list(key), 'family': 'weapon_set', 'definition_id': None}   # a new Weapon Set
        if row is None:
            return Refusal(f'{label} is not a destination this job\'s framework declares.')
        canonical = row.get('definition_id')
        if fill.subjobs and (not is_weapon_set_path(key) or canonical is not None or fill.empty
                             or any(not re.fullmatch(r'[A-Z]{3}', str(code)) for code in fill.subjobs)):
            return Refusal(f'{label}: a subjob list only goes on a new Weapon Set, as job codes like NIN.')
        if canonical is not None and info.path_by_definition.get(canonical) is None:
            return Refusal('The profile changed since it was read. Reload and try again.')
        target_key = ('definition', canonical) if canonical else ('path', key)
        if target_key in seen_paths:
            return Refusal(f'{label} is chosen twice.')
        seen_paths.add(target_key)
        if fill.empty:
            if canonical is not None:
                return Refusal(f'{label} already has a set, so there is no empty set to make.')
            if fill.picks or fill.keep or fill.replace:
                return Refusal(f'{label}: an empty set has no pieces.')
            plans.append({'fill': fill, 'label': label, 'path': list(fill.path), 'def_id': None,
                          'picks': [], 'keep': []})
            continue
        if canonical is not None and not fill.replace:
            return Refusal(f'{label} already has a set. Tick it to replace that set, or leave it alone.')
        sparse = sparse_destination(fill.path, row.get('family', ''), row.get('sparse'))
        allowed = None
        if fill.slots is not None:
            try:
                allowed = {canonical_slot(s) for s in fill.slots}
            except ValueError:
                return Refusal(f'{label}: unknown slot in {list(fill.slots)}.')
        if sparse and allowed is None:
            return Refusal(f'{label} is an effect set laid over other gear, so the app only writes the slots its '
                           'guide row names, and this fill names none.')
        slots_done, picks = set(), []
        for slot, new_row in fill.picks:
            result = _check_pick(slot, new_row, owned, game, job, f'{label} {slot}: ')
            if isinstance(result, Refusal):
                return result
            if result[0] in slots_done:
                return Refusal(f'{label}: {result[0]} is chosen twice.')
            if allowed is not None and result[0] not in allowed:
                return Refusal(f'{label}: {result[0]} is not one of the slots this set may fill.')
            slots_done.add(result[0])
            picks.append(result)
        keep = []
        for slot in fill.keep:
            try:
                slot = canonical_slot(slot)
            except ValueError:
                return Refusal(f'{label}: unknown slot {slot}.')
            if slot in slots_done:
                return Refusal(f'{label}: {slot} is both kept and filled.')
            if canonical is None:
                return Refusal(f'{label} has no set yet, so there is nothing to keep in {slot}.')
            slots_done.add(slot)
            keep.append(slot)
        if sparse and canonical is not None:
            # An effect set's other slots are the player's: a replace keeps every slot it already specifies.
            for slot in SLOT_ORDER:
                state = (info.provenance.get((canonical, slot)) or {}).get('state')
                if slot not in slots_done and slot not in (allowed or ()) and state not in (None, 'not_specified'):
                    slots_done.add(slot)
                    keep.append(slot)
        if not picks and not keep:
            return Refusal(f'{label}: nothing to write. Choose at least one owned piece.')
        plans.append({'fill': fill, 'label': label, 'path': list(fill.path), 'def_id': canonical,
                      'picks': picks, 'keep': keep})

    # 2. Values: existing record or bare name when safe, else one new Equipment.lua record per distinct copy.
    eq_destination = os.path.join(info.profile_dir, EQUIPMENT_FILE)
    eq_allowed = None
    record_ids = set((info.catalog.get('records') or {}).keys())
    new_records, made_by_copy, skipped_slots = [], {}, []
    kept_plans = []
    for plan in plans:
        plan['values'] = {}
        kept_picks = []
        for slot, new_row in plan['picks']:
            value = _value_text(new_row, owned, game, info.catalog)
            if isinstance(value, Refusal):
                copy_key = (identity(new_row.get('name')), tuple(sorted(identity(a) for a in split_augments(
                    new_row.get('augments', '')))), bag_key(new_row.get('bag', '')))
                made = made_by_copy.get(copy_key)
                if made is None:
                    if eq_allowed is None:
                        eq_record, eq_entry = framework_install.find_record(install_dir, windower_dir, eq_destination)
                        eq_allowed = (eq_record is not None and eq_entry.get('kind') == 'profile'
                                      and eq_record.get('profile_id') == (info.profile or {}).get('profile_id'))
                    if not eq_allowed:
                        if skip_ambiguous:
                            skipped_slots.append((plan['label'], slot, new_row.get('name', ''), value.reason))
                            continue
                        return Refusal(f'{plan["label"]} {slot}: {value.reason}')
                    made = _new_record(new_row, owned, game, {'records': dict.fromkeys(record_ids)})
                    if isinstance(made, Refusal):
                        if skip_ambiguous:
                            skipped_slots.append((plan['label'], slot, new_row.get('name', ''), made.reason))
                            continue
                        return Refusal(f'{plan["label"]} {slot}: {made.reason}')
                    record_ids.add(made[0])
                    new_records.append(made)
                    made_by_copy[copy_key] = made
                plan['values'][slot] = (f'{{ref = {_lua_string(made[0])}}}', made)
            else:
                plan['values'][slot] = (value[0], None)
            kept_picks.append((slot, new_row))
        plan['picks'] = kept_picks
        if plan['fill'].empty or plan['picks'] or plan['keep']:
            kept_plans.append(plan)
    plans = kept_plans
    if not plans:
        if skipped_slots:
            label, slot, _name, reason = skipped_slots[0]
            return Refusal(f'{label} {slot}: {reason}')
        return Refusal('Nothing to write. Choose at least one owned piece.')

    # 3. Fresh read: the profile must still match what the page showed.
    reader = reader or _default_reader
    profile = info.profile or {}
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
    if fresh.get('sets_table') != info.sets_table or {
            _path_key(r.get('path')): r.get('definition_id') for r in fresh.get('destinations') or []} != {
            k: r.get('definition_id') for k, r in declared.items()}:
        return Refusal('The profile changed since it was read. Reload and try again.')
    definitions = fresh.get('definitions') or {}
    fresh_targets = fresh.get('edit_targets') or {}

    # 4. Splices against the original bytes: (start0, end0, text).
    splices, new_definitions = [], []
    taken = set(definitions)
    for plan in plans:
        texts = {slot: text for slot, (text, _made) in plan['values'].items()}
        def_id = plan['def_id']
        if def_id is not None:
            if fresh_targets.get(def_id) != info.edit_targets.get(def_id):
                return Refusal('The profile changed since it was read. Reload and try again.')
            for slot in plan['keep']:
                current = info.provenance.get((def_id, slot)) or {'state': 'not_specified'}
                state = current.get('state')
                span = (current.get('provenance') or {}).get('span')
                if state in (None, 'not_specified'):
                    continue            # nothing to keep: stays unset
                if span and span.get('file') == file:
                    texts[slot] = preimage[span['start'] - 1:span['finish'] - 1].decode('utf-8')
                elif state == 'unequip':
                    texts[slot] = '{empty = true}'
                elif state == 'omitted':
                    texts[slot] = '{omit = true}'
                else:
                    return Refusal(f'{plan["label"]} {slot}: its current value is defined in another file, so '
                                   'it can\'t be kept in a replaced set. Fill it or leave it unset.')
        ordered = [(slot, texts[slot]) for slot in SLOT_ORDER if slot in texts]
        plan['written'] = ordered
        table_text = '{' + ', '.join(f'{slot} = {text}' for slot, text in ordered) + '}'
        if def_id is None:
            def_id = _definition_id(plan['path'], taken)
            taken.add(def_id)
            plan['def_id'] = def_id
            subjobs = plan['fill'].subjobs
            extra = (', subjobs = {' + ', '.join(_lua_string(str(c)) for c in subjobs) + '}') if subjobs else ''
            new_definitions.append((def_id, f'{{ path = {_lua_path(plan["path"])}, slots = {table_text}{extra} }}'))
            continue
        targets = info.edit_targets.get(def_id) or {}
        slots_table = targets.get('slots_table')
        bases_span = targets.get('bases_span')
        for span in (slots_table or {}).get('table_span'), bases_span:
            if span is not None and span.get('file') != file:
                return Refusal(f'{plan["label"]}: that set is defined in another file.')
        if slots_table:
            span = slots_table['table_span']
            splices.append((span['start'] - 1, span['finish'] - 1, table_text))
            if bases_span:
                start, end = _remove_entry(preimage, bases_span)
                splices.append((start, end, ''))
        elif bases_span:
            # Bases-only definition: the bases entry becomes the new slots entry (no separator to juggle).
            splices.append((bases_span['start'] - 1, bases_span['finish'] - 1, f'slots = {table_text}'))
        else:
            create = targets.get('slots_table_create')
            if not create or (create.get('table_span') or {}).get('file') != file:
                return Refusal(f'{plan["label"]}: the set has no slots table the app can write.')
            insertion = _insertion(preimage, create, 'slots', table_text)
            if isinstance(insertion, Refusal):
                return Refusal(f'{plan["label"]}: {insertion.reason}')
            splices.extend((offset, offset, text) for offset, text in insertion)
    if new_definitions:
        table = info.sets_table
        if not table or (table.get('table_span') or {}).get('file') != file:
            return Refusal(f'The sets table in {file} could not be located safely.')
        insertion = _insertion(preimage, table, new_definitions)
        if isinstance(insertion, Refusal):
            return Refusal(f'{file} has a layout the app can\'t add a set to safely.')
        splices.extend((offset, offset, text) for offset, text in insertion)
    splices.sort(key=lambda s: (s[0], s[1]))
    for (s1, e1, _t1), (s2, e2, _t2) in zip(splices, splices[1:]):
        if e1 > s2 or (s1 == s2 and e1 != s1 and e2 != s2):
            return Refusal('Two of these sets overlap in the file, so the app won\'t write them together. Fill them '
                           'one at a time.')
    candidate = preimage
    for start, end, text in sorted(splices, key=lambda s: (s[0], s[1]), reverse=True):
        candidate = candidate[:start] + text.encode('utf-8') + candidate[end:]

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

    # 5. Re-resolve the edited copy: exactly the intended slots, in exactly these sets and their heirs.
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
    after_job = (after_response.get('jobs') or {}).get(job) or {}
    after_defs = after_job.get('definitions') or {}
    after_dest = {_path_key(r.get('path')): r.get('definition_id') for r in after_job.get('destinations') or []}
    old, new = _resolved(response), _resolved(after_response)
    changed = sorted(k for k in set(old) | set(new) if old.get(k) != new.get(k))
    allowed, results = set(), []
    for plan in plans:
        def_id, label = plan['def_id'], plan['label']
        if after_dest.get(_path_key(plan['path'])) != def_id or def_id not in after_defs:
            return Refusal(f'{label}: the edited file did not put the set at this destination.')
        heirs = _descendants(after_defs, def_id) | (_descendants(definitions, def_id) if def_id in definitions
                                                     else set())
        allowed |= {(job, d, slot) for d in heirs for slot in SLOT_ORDER}
        written = dict(plan['written'])
        for slot in SLOT_ORDER:
            landed = new.get((job, def_id, slot))
            if slot not in written:
                if landed is not None:
                    return Refusal(f'{label} {slot}: the edited set still has a value there.')
                continue
            if slot in plan['values']:
                row = dict(plan['picks'])[slot]
                made = plan['values'][slot][1]
                if landed is None or landed[0] != 'set_here' or landed[1] != identity(row.get('name')):
                    return Refusal(f'{label} {slot}: the edited file did not resolve to {row.get("name")}.')
                if made is not None and landed[2] != tuple(sorted(identity(a) for a in made[2])):
                    return Refusal(f'{label} {slot}: the new record did not resolve to the pinned copy\'s augments.')
            else:
                was = old.get((job, def_id, slot))
                if landed is None or was is None or landed[1:] != was[1:] or (
                        (was[0] in ('unequip', 'omitted') or landed[0] in ('unequip', 'omitted'))
                        and was[0] != landed[0]):
                    return Refusal(f'{label} {slot}: the kept value did not survive the replace.')
        bases = (definitions.get(def_id) or {}).get('bases') or []
        results.append(FillResult(
            label, 'replace' if plan['fill'].replace and def_id in definitions else 'new', def_id,
            [info.path_by_definition.get(b, b) for b in bases], list(plan['written']),
            [m[0] for _s, (_t, m) in plan['values'].items() if m is not None],
            sorted({m.group(1) for _s, t in plan['written'] for m in [re.search(r"ref = '([^']+)'", t)] if m}
                   - {m[0] for _s, (_t, m) in plan['values'].items() if m is not None})))
    if any(k not in allowed for k in changed):
        return Refusal('The edit would change sets other than these destinations and the sets that inherit from '
                       'them, so the app won\'t apply it.')
    if not changed and not any(plan['fill'].empty for plan in plans):
        return Refusal('These sets already hold these pieces, so there is nothing to apply.')

    paths = {d: render_path(after_defs[d].get('path') or [d]) if d in after_defs else d
             for d in set(after_defs) | set(definitions)}
    changes = [Change(paths.get(d, d), s, _display(response, (j, d, s)), _display(after_response, (j, d, s)))
               for j, d, s in changed]
    written = {file} | ({EQUIPMENT_FILE} if eq_candidate is not None else set())
    dependencies = [framework_writer.Dependency(os.path.join(info.profile_dir, *name.split('/')), digest)
                    for name, digest in sorted(files.items()) if name not in written]
    plan_out = EditPlan(info.profile_dir, record['data_root'], file, destination, preimage, candidate, '',
                        ', '.join(r.path for r in results), 'fill', results[0].path, '', changes, dependencies,
                        expected, new)
    plan_out.fills = results
    plan_out.skipped_slots = skipped_slots
    plan_out.destinations_after = after_dest
    if eq_candidate is not None:
        plan_out.equipment_destination, plan_out.equipment_preimage = eq_destination, eq_preimage
        plan_out.equipment_candidate = eq_candidate
        plan_out.new_records = [(made[0], made[1]) for made in new_records]
        plan_out.new_record_id, plan_out.new_record_text = new_records[0][0], new_records[0][1]
    return plan_out


def _default_reader(profile_dir, expected):
    from .framework_read import read
    return read(profile_dir, expected)


def commit(plan: EditPlan, journal_dir: str, recheck=None, reader=None, now=None):
    """Write the previewed edit (framework_writer). Raises WriterRefused / WriteFailed with player-facing text."""
    reader = reader or _default_reader

    def verify(_readback) -> bool:
        result = reader(plan.profile_dir, plan.expected)
        response = result.get('response') or {}
        if not response.get('ok') or _resolved(response) != plan.resolved_after:
            return False
        if plan.destinations_after is None:
            return True
        job = ((response.get('jobs') or {}).get((plan.expected or {}).get('job')) or {})
        return {_path_key(r.get('path')): r.get('definition_id')
                for r in job.get('destinations') or []} == plan.destinations_after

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
