"""S4 New Weapon Set… (Jason, 2026-12-07): make, rename and delete `weapons.<Name>` in a Nexus profile.

New sets go through `framework_edit.plan_destination_fills` (the Fill from Guide writer) with a
`('weapons', Name)` path; rename and delete are planned here against the same reader, backup and journal
(`framework_edit.commit`). The framework (1.2.18+) already accepts any `weapons.<Name>`, works dual wield out from
the off-hand, and reads an optional `subjobs = {...}`; nothing in gearswap/ changes. Qt-free.
"""
import os
import re
import shutil
from dataclasses import dataclass, field

from . import framework_edit as fe
from . import framework_writer, hotkey_profile, item_res
from .gearswap_reader import render_path
from .set_manager import reachable

NAME_RE = re.compile(r'^[A-Za-z][A-Za-z0-9]*$')
NAME_MAX = 24
RESERVED = ('default', 'next', 'nextdw')     # routing.lua commands: `ps weapon Default/next/nextdw`
TWO_HANDED_SKILLS = frozenset({4, 6, 7, 8, 10, 12})   # GS, GA, Scythe, Polearm, GK, Staff
ONE_HANDED_SKILLS = frozenset({2, 3, 5, 9, 11})       # Dagger, Sword, Axe, Katana, Club
HAND_TO_HAND = 1
DW_SUBJOBS = ('NIN', 'DNC')


def existing_names(job_read) -> list:
    """The job's Weapon Set names, in file order as the page shows them."""
    out = []
    for set_read in getattr(job_read, 'sets', None) or ():
        keys = [str(k) for k in getattr(set_read, 'keys', None) or []]
        if len(keys) == 2 and keys[0] == 'weapons':
            out.append(keys[1])
    return out


def name_problem(name: str, taken=(), current: str = '') -> str:
    """'' when `name` can be a Weapon Set name, else one plain sentence saying why not."""
    name = (name or '').strip()
    if not name:
        return 'Type a name for the set.'
    if not NAME_RE.match(name):
        return 'Use letters and numbers only, starting with a letter (no spaces).'
    if len(name) > NAME_MAX:
        return f'Keep the name to {NAME_MAX} letters or fewer.'
    if name.casefold() == 'default':
        return 'Default is the step that unlocks your weapons, so pick another name.'
    if name.casefold() in RESERVED:
        return f'"{name}" is a Weapon Set command word, so pick another name.'
    if name != current and any(name.casefold() == str(t).casefold() for t in taken if t != current):
        return f'There is already a Weapon Set called {name}.'
    return ''


# ---------------------------------------------------------------- owned weapons for the dialog lists

@dataclass
class WeaponChoice:
    label: str           # what the list shows
    row: dict            # the owned inventory row (written by the writer)
    item: object         # item_res.Item
    kind: str            # 'weapon', 'shield', 'grip', 'ranged'
    usable: bool = True  # False when it sits in a bag GearSwap can't equip from
    note: str = ''


def _item(game, row):
    return game.items.get(row.get('item_id')) if game is not None else None


def offhand_kind(item) -> str:
    if getattr(item, 'shield_size', 0):
        return 'shield'
    if getattr(item, 'category', '') == 'Weapon' and (getattr(item, 'skill', 0) or 0) in ONE_HANDED_SKILLS:
        return 'weapon'
    if getattr(item, 'category', '') == 'Weapon' and 2 <= (getattr(item, 'skill', 0) or 0) <= 12:
        return 'weapon'                      # the framework's own test (routing.lua offhand_is_weapon)
    return 'grip'


def _choices(rows, game, job, slot):
    job_id = game.job_ids.get(job) if game is not None else None
    seen, out = set(), []
    for row in rows or ():
        item = _item(game, row)
        if item is None or not item_res.fits(item, slot):
            continue
        if job_id is not None and not item_res.wearable(item, job_id):
            continue
        key = (row.get('item_id'), row.get('augments') or '', row.get('bag') or '')
        if key in seen:
            continue
        seen.add(key)
        name = row.get('name') or item.en
        aug = f' ({row["augments"]})' if row.get('augments') else ''
        usable = reachable(row.get('bag', ''))
        note = '' if usable else f'in {row.get("bag")}: move it to a wardrobe'
        kind = 'ranged' if slot == 'range' else (offhand_kind(item) if slot == 'sub' else 'weapon')
        label = name + aug + (f'  ({note})' if note else '')
        out.append(WeaponChoice(label, row, item, kind, usable, note))
    out.sort(key=lambda c: (not c.usable, c.label.casefold()))
    return out


def main_choices(rows, game, job) -> list:
    return _choices(rows, game, job, 'main')


def ranged_choices(rows, game, job) -> list:
    return _choices(rows, game, job, 'range')


def offhand_choices(rows, game, job, main_item=None) -> list:
    """Off-hand pieces that go with this main hand: grips for a two-handed weapon, shields and one-handed weapons
    otherwise, nothing for hand-to-hand. With no main hand picked yet, every off-hand piece."""
    skill = getattr(main_item, 'skill', None) if main_item is not None else None
    out = []
    for choice in _choices(rows, game, job, 'sub'):
        if skill == HAND_TO_HAND:
            continue
        if skill in TWO_HANDED_SKILLS and choice.kind != 'grip':
            continue
        if skill is not None and skill not in TWO_HANDED_SKILLS and choice.kind == 'grip':
            continue
        out.append(choice)
    return out


def dual_wield_line(offhand: WeaponChoice | None, subjobs=()) -> str:
    """The dialog's Dual wield line, in player words."""
    if offhand is not None and offhand.kind == 'weapon':
        where = ', '.join('/' + s for s in subjobs) if subjobs else '/NIN, /DNC or a job with Dual Wield'
        return f'Yes: this set dual wields, so Win+Shift+F8 offers it on {where}.'
    what = {'shield': 'the off-hand is a shield', 'grip': 'the off-hand is a grip'}.get(
        getattr(offhand, 'kind', ''), 'there is no off-hand weapon')
    where = ('only on ' + ', '.join('/' + s for s in subjobs)) if subjobs else 'on every subjob'
    return f'No: {what}, so Win+F8 offers this set {where}.'


# ---------------------------------------------------------------- hotkeys that pick a set by name

def hotkeys_for(profile_dir: str, job: str, name: str) -> list:
    """Player-facing keys ('Ctrl+F3') in the profile's Hotkeys.lua that pick this Weapon Set by name."""
    try:
        with open(os.path.join(profile_dir, 'Hotkeys.lua'), 'rb') as handle:
            doc = hotkey_profile.parse_hotkeys(handle.read())
    except Exception:          # no Hotkeys.lua, or one the parser refuses: nothing to warn about
        return []
    resolved = hotkey_profile.resolve(doc, job)
    return [hotkey_profile.chord_display(c) for c in hotkey_profile.keys_for(resolved, 'ps.weapon', [name])]


# ---------------------------------------------------------------- locating a definition in Sets/<JOB>.lua

_LONG_OPEN = re.compile(rb'\[(=*)\[')


def _tokens(raw: bytes, start: int, end: int):
    """(kind, value, start, end) Lua tokens in raw[start:end]: 'name', 'str', or the punctuation itself.
    Comments and whitespace are skipped; anything else is 'other'."""
    i, out = start, []
    while i < end:
        c = raw[i:i + 1]
        if c in b' \t\r\n':
            i += 1
        elif raw.startswith(b'--', i):
            m = _LONG_OPEN.match(raw, i + 2)
            if m:
                close = raw.find(b']' + m.group(1) + b']', m.end())
                i = end if close < 0 else close + len(m.group(1)) + 2
            else:
                nl = raw.find(b'\n', i)
                i = end if nl < 0 else nl + 1
        elif c in (b'"', b"'"):
            j, buf = i + 1, bytearray()
            while j < end and raw[j:j + 1] != c:
                if raw[j:j + 1] == b'\\':
                    buf += raw[j + 1:j + 2]
                    j += 2
                else:
                    buf += raw[j:j + 1]
                    j += 1
            out.append(('str', buf.decode('utf-8', 'replace'), i, j + 1))
            i = j + 1
        elif c == b'[' and _LONG_OPEN.match(raw, i):
            m = _LONG_OPEN.match(raw, i)
            close = raw.find(b']' + m.group(1) + b']', m.end())
            stop = end if close < 0 else close + len(m.group(1)) + 2
            out.append(('str', raw[m.end():max(m.end(), close)].decode('utf-8', 'replace'), i, stop))
            i = stop
        elif c.isalpha() or c == b'_':
            m = re.compile(rb'[A-Za-z0-9_]+').match(raw, i)
            out.append(('name', m.group(0).decode('ascii'), i, m.end()))
            i = m.end()
        elif c in b'{}=,;':
            out.append((c.decode(), c.decode(), i, i + 1))
            i += 1
        else:
            out.append(('other', c.decode('latin-1'), i, i + 1))
            i += 1
    return out


@dataclass
class DefinitionEntry:
    key: str
    path: tuple
    start: int                  # 0-based, the entry's first byte (its key)
    end: int                    # 0-based exclusive, the entry's closing '}'
    name_token: tuple = None    # (start, end) of the path's second string, for a rename


def definition_entries(raw: bytes, sets_table: dict) -> list:
    """Every `key = { path = {...}, ... }` entry in the definitions table (the reader's sets_table span)."""
    span = (sets_table or {}).get('table_span') or {}
    open_at, close_at = span.get('start', 0) - 1, span.get('finish', 0) - 2
    if open_at < 0 or raw[open_at:open_at + 1] != b'{' or raw[close_at:close_at + 1] != b'}':
        return []
    toks = _tokens(raw, open_at + 1, close_at)
    out, i = [], 0
    while i < len(toks):
        if not (toks[i][0] == 'name' and i + 2 < len(toks) and toks[i + 1][0] == '=' and toks[i + 2][0] == '{'):
            i += 1
            continue
        key, start = toks[i][1], toks[i][2]
        depth, j = 0, i + 2
        path, name_token = None, None
        while j < len(toks):
            kind = toks[j][0]
            if kind == '{':
                depth += 1
            elif kind == '}':
                depth -= 1
                if depth == 0:
                    break
            elif (depth == 1 and kind == 'name' and toks[j][1] == 'path' and j + 2 < len(toks)
                  and toks[j + 1][0] == '=' and toks[j + 2][0] == '{'):
                parts, k = [], j + 3
                while k < len(toks) and toks[k][0] != '}':
                    if toks[k][0] == 'str':
                        parts.append(toks[k])
                    k += 1
                path = tuple(p[1] for p in parts)
                if len(parts) == 2:
                    name_token = (parts[1][2], parts[1][3])
            j += 1
        if j >= len(toks):
            return []
        out.append(DefinitionEntry(key, path or (), start, toks[j][3], name_token))
        i = j + 1
    return out


# ---------------------------------------------------------------- rename / delete plans

@dataclass
class WeaponSetEdit:
    """What the confirm screen shows for a rename or delete, plus the plan to commit."""
    plan: fe.EditPlan
    name: str
    new_name: str = ''
    hotkeys: list = field(default_factory=list)


def _plan_edit(job_read, name, new_name, *, owned, install_dir, windower_dir, server, reader=None):
    checked = fe._check_owner(job_read, install_dir, windower_dir, server, owned)
    if isinstance(checked, fe.Refusal):
        return checked
    info, file, destination, record = checked
    job = job_read.job
    label = f'Weapon Set {name}'
    reader = reader or fe._default_reader
    profile = info.profile or {}
    expected = {'profile_id': profile.get('profile_id'), 'character': profile.get('character'), 'server': server,
                'job': job}
    before = reader(info.profile_dir, expected)
    response = before.get('response') or {}
    if not response.get('ok'):
        diagnostic = (response.get('diagnostics') or [{}])[0]
        return fe.Refusal(f'The profile does not read cleanly now ({diagnostic.get("message", "unknown problem")}).')
    files = before.get('files') or {}
    try:
        with open(destination, 'rb') as handle:
            preimage = handle.read()
    except OSError as error:
        return fe.Refusal(f'{file} could not be read ({error}).')
    if files.get(file) != fe._sha(preimage):
        return fe.Refusal(f'{file} changed while planning. Try again.')
    fresh = (response.get('jobs') or {}).get(job) or {}
    if fresh.get('sets_table') != info.sets_table:
        return fe.Refusal('The profile changed since it was read. Reload and try again.')
    definitions = fresh.get('definitions') or {}
    path = ('weapons', name)
    def_id = next((d for d, v in definitions.items() if tuple(v.get('path') or ()) == path), None)
    if def_id is None:
        return fe.Refusal(f'There is no {label} in {file} any more. Reload and try again.')
    if any(def_id in (v.get('bases') or []) for v in definitions.values()):
        return fe.Refusal(f'Another set in {file} builds on {label}, so the app won\'t change it. Edit {file} '
                          'by hand instead.')
    if any(a.get('definition_id') == def_id for a in fresh.get('aliases') or []):
        return fe.Refusal(f'{label} has a second name in {file}, so the app won\'t change it. Edit {file} by hand '
                          'instead.')
    entry = next((e for e in definition_entries(preimage, info.sets_table) if e.key == def_id), None)
    if entry is None or entry.path != path:
        return fe.Refusal(f'{label} is written in a way the app can\'t change safely. Edit {file} by hand instead.')
    if new_name:
        if entry.name_token is None:
            return fe.Refusal(f'{label} is written in a way the app can\'t rename safely.')
        start, end = entry.name_token
        candidate = preimage[:start] + fe._lua_string(new_name).encode('utf-8') + preimage[end:]
    else:
        start, end = fe._remove_entry(preimage, {'start': entry.start + 1, 'finish': entry.end + 1})
        candidate = preimage[:start] + preimage[end:]

    folder = fe._profile_copy(info.profile_dir, files, file, candidate)
    try:
        after = reader(folder, expected)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    after_response = after.get('response') or {}
    if not after_response.get('ok'):
        diagnostic = (after_response.get('diagnostics') or [{}])[0]
        return fe.Refusal(f'The edited file would not read cleanly ({diagnostic.get("message", "unknown problem")}).')
    after_job = (after_response.get('jobs') or {}).get(job) or {}
    after_defs = after_job.get('definitions') or {}
    old, new = fe._resolved(response), fe._resolved(after_response)
    if new_name:
        if tuple((after_defs.get(def_id) or {}).get('path') or ()) != ('weapons', new_name) or old != new:
            return fe.Refusal(f'The renamed file did not read back as {label} renamed. Nothing was changed.')
    else:
        if def_id in after_defs or set(after_defs) != set(definitions) - {def_id}:
            return fe.Refusal(f'The edited file did not read back with only {label} removed. Nothing was changed.')
        if {k: v for k, v in old.items() if not (k[0] == job and k[1] == def_id)} != new:
            return fe.Refusal(f'Removing {label} would change other sets, so the app won\'t do it.')
    dependencies = [framework_writer.Dependency(os.path.join(info.profile_dir, *n.split('/')), digest)
                    for n, digest in sorted(files.items()) if n != file]
    plan = fe.EditPlan(info.profile_dir, record['data_root'], file, destination, preimage, candidate,
                       name, new_name, 'rename' if new_name else 'delete', render_path(list(path)), '', [],
                       dependencies, expected, new)
    plan.destinations_after = {fe._path_key(r.get('path')): r.get('definition_id')
                               for r in after_job.get('destinations') or []}
    return WeaponSetEdit(plan, name, new_name, hotkeys_for(info.profile_dir, job, name))


def plan_rename(job_read, name: str, new_name: str, *, owned, install_dir: str, windower_dir: str, server,
                reader=None):
    """WeaponSetEdit or Refusal: change the set's path name only (its weapons and its key in the file stay)."""
    problem = name_problem(new_name, existing_names(job_read), current=name)
    if problem:
        return fe.Refusal(problem)
    if new_name == name:
        return fe.Refusal('The new name is the same as the old one.')
    return _plan_edit(job_read, name, new_name, owned=owned, install_dir=install_dir, windower_dir=windower_dir,
                      server=server, reader=reader)


def plan_delete(job_read, name: str, *, owned, install_dir: str, windower_dir: str, server, reader=None):
    """WeaponSetEdit or Refusal: remove the set's whole entry from Sets/<JOB>.lua."""
    return _plan_edit(job_read, name, '', owned=owned, install_dir=install_dir, windower_dir=windower_dir,
                      server=server, reader=reader)


def plan_new(job_read, name: str, main, sub=None, ranged=None, subjobs=(), *, owned, game, install_dir: str,
             windower_dir: str, server, reader=None):
    """EditPlan or Refusal for a new Weapon Set (the Fill from Guide writer, one new definition)."""
    problem = name_problem(name, existing_names(job_read))
    if problem:
        return fe.Refusal(problem)
    if main is None:
        return fe.Refusal('Pick a main hand weapon.')
    picks = [('main', main)] + ([('sub', sub)] if sub is not None else []) + (
        [('range', ranged)] if ranged is not None else [])
    fill = fe.DestinationFill(('weapons', name), picks, subjobs=tuple(subjobs or ()))
    return fe.plan_destination_fills(job_read, [fill], owned=owned, game=game, install_dir=install_dir,
                                     windower_dir=windower_dir, server=server, reader=reader)
