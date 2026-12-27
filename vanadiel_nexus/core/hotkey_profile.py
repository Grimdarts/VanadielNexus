"""Nexus hotkeys: the PlayerSystem profile's `Hotkeys.lua`, for the redesigned Hotkeys page. Qt-free.

What this module does (LC-47 slice H1, docs/HOTKEYS-REDESIGN-PLAN.md):

- **Key rules.** `normalize_chord` mirrors the framework's own chord check (`managed_data.lua` `chord()`), so the app
  never offers a key the framework would refuse. `make_chord` always adds Windower's chat-closed marker `%`
  (owner, CLAUDE-20261129-01 Q8): a Nexus hotkey never fires while the chat line is open.
- **Reading and writing.** `parse_hotkeys` reads the file's literal-data subset (the framework also parses it as
  data, never as code) and refuses anything it doesn't understand. `render_hotkeys` writes the whole file back in a
  stable order, keeping the leading comment lines, a UTF-8 BOM and CRLF line ends.
- **Plain wording.** `BUILTIN_ACTIONS` and `describe` give every action a player-facing name and description
  instead of `ps.cycle idle`.
- **Per job and conflicts.** `resolve` merges `shared` with one job's keys (a job key replacing a shared one is an
  override, not a conflict). `find_conflicts` compares against the scanner's binds (`core/hotkeys.py`).
- **Saving.** `plan_hotkeys_save` validates the candidate bytes with the bundled framework reader on a temp copy of
  the profile; `commit_hotkeys_save` writes through `framework_writer.commit_bytes` (backup, journal, readback);
  `apply_live` sends Apply Now so the framework rebinds right away.
"""
from dataclasses import dataclass, field, replace
import hashlib
import os
from pathlib import Path
import re
import shutil

from . import controls_edit, framework_install, framework_read, framework_writer, g13_actions
from .framework_edit import Refusal, _profile_copy
from .g13_actions import (MANEUVER_TIP, MANEUVER_TITLE, RUNE_APPLY_TIP, RUNE_APPLY_TITLE, RUNE_CYCLE_TIP,
                          RUNE_CYCLE_TITLE, SIPHON_TIP, SIPHON_TITLE,
                          unpack_description, unpack_item_valid)

HOTKEYS_FILE = 'Hotkeys.lua'

# ---- key rules ---------------------------------------------------------------------------------------------------

# Windower modifier markers, in the framework's normalized order: ! Alt, ^ Ctrl, @ Win, # Apps, ~ Shift, % chat-closed.
_MARKER_ORDER = ('!', '^', '@', '#', '~', '%')
MODIFIERS = {'ctrl': '^', 'alt': '!', 'shift': '~', 'win': '@', 'apps': '#'}
_MODIFIER_NAMES = {v: k for k, v in MODIFIERS.items()}
_DISPLAY_MOD_ORDER = ('ctrl', 'alt', 'shift', 'win', 'apps')
_DISPLAY_MOD = {'ctrl': 'Ctrl', 'alt': 'Alt', 'shift': 'Shift', 'win': 'Win', 'apps': 'Apps'}
CHAT_GUARD = '%'

_CHORD_RE = re.compile(r'^([!^@#~%]*)([a-z0-9.+*/=`-]+)$')
NAMED_KEYS = frozenset({'escape', 'tab', 'enter', 'space', 'backspace', 'insert', 'delete', 'home', 'end',
                        'pageup', 'pagedown', 'up', 'down', 'left', 'right'})
NUMPAD_KEYS = frozenset({f'numpad{i}' for i in range(10)} | {'numpadenter', 'numpad.', 'numpad+', 'numpad-',
                                                             'numpad*', 'numpad/'})
_KEY_LABELS = {'escape': 'Esc', 'tab': 'Tab', 'enter': 'Enter', 'space': 'Space', 'backspace': 'Backspace',
               'insert': 'Ins', 'delete': 'Del', 'home': 'Home', 'end': 'End', 'pageup': 'PgUp', 'pagedown': 'PgDn',
               'up': 'Up', 'down': 'Down', 'left': 'Left', 'right': 'Right', 'numpadenter': 'Num Enter'}


def key_supported(name: str) -> bool:
    """True when the framework accepts `name` as a hotkey key (lowercase Windower key name)."""
    if not isinstance(name, str):
        return False
    if re.fullmatch(r'[a-z0-9]', name) or name in ('-', '=', '`') or name in NUMPAD_KEYS or name in NAMED_KEYS:
        return True
    m = re.fullmatch(r'f(\d+)', name)
    return bool(m) and 1 <= int(m.group(1)) <= 12 and name == f'f{int(m.group(1))}'


def normalize_chord(raw) -> str | None:
    """The framework's normalized form of a chord (`'%^e'` -> `'^%e'`), or None when it would refuse it."""
    if not isinstance(raw, str):
        return None
    m = _CHORD_RE.match(raw)
    if not m:
        return None
    markers, name = m.groups()
    if len(set(markers)) != len(markers) or not key_supported(name):
        return None
    return ''.join(c for c in _MARKER_ORDER if c in markers) + name


@dataclass(frozen=True)
class ChordParts:
    modifiers: frozenset      # of 'ctrl', 'alt', 'shift', 'win', 'apps'
    key: str                  # Windower key name, e.g. 'e', 'f12', 'numpad5'
    chat_guard: bool


def chord_parts(chord: str) -> ChordParts:
    norm = normalize_chord(chord)
    if norm is None:
        raise ValueError(f'unsupported key chord {chord!r}')
    markers, name = _CHORD_RE.match(norm).groups()
    return ChordParts(frozenset(_MODIFIER_NAMES[c] for c in markers if c in _MODIFIER_NAMES), name,
                      CHAT_GUARD in markers)


def make_chord(modifiers, key: str) -> str | None:
    """Chord for a key press, always with the chat-closed marker. None when the framework can't bind that key."""
    mods = {str(m).lower() for m in modifiers or ()}
    if not mods <= set(MODIFIERS) or not key_supported(key):
        return None
    return normalize_chord(''.join(MODIFIERS[m] for m in mods) + CHAT_GUARD + key)


def key_label(name: str) -> str:
    if name in _KEY_LABELS:
        return _KEY_LABELS[name]
    if name.startswith('numpad'):
        return 'Num ' + name[6:]
    return name.upper()


def chord_display(chord: str) -> str:
    """Player-facing text: `'^%e'` -> `'Ctrl+E'` (the chat marker is never shown)."""
    p = chord_parts(chord)
    return '+'.join([_DISPLAY_MOD[m] for m in _DISPLAY_MOD_ORDER if m in p.modifiers] + [key_label(p.key)])


def chord_norm_key(chord: str) -> str:
    """The scanner's comparison form (`core/hotkeys.normalize_hotkey_string`): `'^%e'` -> `'CTRL+E'`."""
    p = chord_parts(chord)
    aliases = {'insert': 'INSERT', 'delete': 'DELETE', 'escape': 'ESCAPE'}
    base = aliases.get(p.key, p.key.upper())
    return '+'.join([m.upper() for m in ('ctrl', 'alt', 'shift', 'win', 'apps') if m in p.modifiers] + [base])


# ---- the file model ----------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class HotkeyEntry:
    command: str = ''
    args: tuple = ()
    target_character: str = ''
    remove: bool = False          # job-only tombstone: "this job doesn't use the shared key"

    def same_action(self, command: str, args) -> bool:
        return (not self.remove and self.command == command
                and tuple(a.casefold() for a in self.args) == tuple(str(a).casefold() for a in args))

    def same_as(self, other: 'HotkeyEntry') -> bool:
        """Same action for the same recipient (same_action ignores target_character)."""
        return (other is not None and self.remove == other.remove
                and (self.remove or self.same_action(other.command, other.args))
                and self.target_character.casefold() == other.target_character.casefold())


@dataclass
class HotkeysDoc:
    shared: dict = field(default_factory=dict)        # chord -> HotkeyEntry
    jobs: dict = field(default_factory=dict)          # 'SCH' -> {chord -> HotkeyEntry}
    header: str = ''                                  # leading comment lines, kept on write

    def copy(self) -> 'HotkeysDoc':
        return HotkeysDoc(dict(self.shared), {j: dict(m) for j, m in self.jobs.items()}, self.header)

    def scope(self, job: str = '') -> dict:
        return self.shared if not job else self.jobs.get(job.upper(), {})

    def same_bindings(self, other: 'HotkeysDoc') -> bool:
        def jobs(doc):
            return {j: m for j, m in doc.jobs.items() if m}
        return self.shared == other.shared and jobs(self) == jobs(other)


class HotkeysFileError(ValueError):
    """Hotkeys.lua holds something this editor won't rewrite (the message is player-facing)."""


# ---- reading -----------------------------------------------------------------------------------------------------

_TOKEN_RE = re.compile(r"""
    (?P<ws>\s+)
  | (?P<lcomment>--\[(?P<eq>=*)\[.*?\](?P=eq)\])
  | (?P<comment>--[^\n]*)
  | (?P<str>'(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*")
  | (?P<num>-?\d+(?:\.\d+)?)
  | (?P<name>[A-Za-z_][A-Za-z0-9_]*)
  | (?P<punct>[{}\[\]=,;])
""", re.VERBOSE | re.DOTALL)
_ESCAPES = {'n': '\n', 't': '\t', 'r': '\r', '\\': '\\', "'": "'", '"': '"'}
_MAX_BYTES = framework_read.MAX_FILE_BYTES


def _tokens(text: str):
    pos, out = 0, []
    while pos < len(text):
        m = _TOKEN_RE.match(text, pos)
        if not m:
            raise HotkeysFileError(f'Hotkeys.lua has something the app can\'t read near "{text[pos:pos + 20]}".')
        pos = m.end()
        kind = m.lastgroup if m.lastgroup != 'eq' else 'lcomment'
        if kind in ('ws', 'comment', 'lcomment'):
            continue
        value = m.group(kind)
        if kind == 'str':
            body = value[1:-1]
            value = re.sub(r'\\(.)', lambda e: _unescape(e.group(1)), body)
        elif kind == 'num':
            value = float(value) if '.' in value else int(value)
        out.append((kind, value))
    return out


def _unescape(ch: str) -> str:
    if ch not in _ESCAPES:
        raise HotkeysFileError('Hotkeys.lua uses a text escape the app can\'t read.')
    return _ESCAPES[ch]


class _Parser:
    def __init__(self, tokens):
        self.t, self.i = tokens, 0

    def peek(self, offset=0):
        j = self.i + offset
        return self.t[j] if j < len(self.t) else (None, None)

    def take(self, kind=None, value=None):
        tok = self.peek()
        if tok[0] is None or (kind and tok[0] != kind) or (value is not None and tok[1] != value):
            raise HotkeysFileError('Hotkeys.lua isn\'t laid out the way the app expects.')
        self.i += 1
        return tok

    def value(self):
        kind, val = self.peek()
        if kind == 'punct' and val == '{':
            return self.table()
        if kind in ('str', 'num'):
            self.i += 1
            return val
        if kind == 'name' and val in ('true', 'false'):
            self.i += 1
            return val == 'true'
        raise HotkeysFileError('Hotkeys.lua has a value the app can\'t read.')

    def table(self):
        self.take('punct', '{')
        keyed, items = {}, []
        while self.peek() != ('punct', '}'):
            kind, val = self.peek()
            if kind == 'punct' and val == '[':
                self.i += 1
                key = self.value()
                if isinstance(key, (dict, list, bool)):
                    raise HotkeysFileError('Hotkeys.lua has a table key the app can\'t read.')
                self.take('punct', ']')
                self.take('punct', '=')
                self._put(keyed, key, self.value())
            elif kind == 'name' and self.peek(1) == ('punct', '='):
                self.i += 2
                self._put(keyed, val, self.value())
            else:
                items.append(self.value())
            if self.peek() in (('punct', ','), ('punct', ';')):
                self.i += 1
            elif self.peek() != ('punct', '}'):
                raise HotkeysFileError('Hotkeys.lua is missing a comma between entries.')
        self.take('punct', '}')
        if keyed and items:
            raise HotkeysFileError('Hotkeys.lua mixes list and named entries in one table.')
        return items if items else keyed

    @staticmethod
    def _put(table, key, value):
        if key in table:
            raise HotkeysFileError(f'Hotkeys.lua lists {key!r} twice.')
        table[key] = value


def _entry(raw, where: str) -> HotkeyEntry:
    if not isinstance(raw, dict):
        raise HotkeysFileError(f'{where} isn\'t a hotkey entry.')
    unknown = set(raw) - {'command', 'args', 'target_character', 'remove'}
    if unknown:
        raise HotkeysFileError(f'{where} has fields the app doesn\'t know ({", ".join(sorted(map(str, unknown)))}).')
    if raw.get('remove') is not None:
        if raw['remove'] is not True or len(raw) != 1:
            raise HotkeysFileError(f'{where}: a "remove" entry must only say remove = true.')
        return HotkeyEntry(remove=True)
    command, args = raw.get('command'), raw.get('args', [])
    if not isinstance(command, str) or not command:
        raise HotkeysFileError(f'{where} has no command.')
    if args == {}:
        args = []
    if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
        raise HotkeysFileError(f'{where} has arguments the app can\'t read.')
    target = raw.get('target_character', '')
    if not isinstance(target, str):
        raise HotkeysFileError(f'{where} has an unreadable target character.')
    return HotkeyEntry(command, tuple(args), target)


def _chord_map(raw, where: str) -> dict:
    if raw == []:
        raw = {}
    if not isinstance(raw, dict):
        raise HotkeysFileError(f'{where} isn\'t a list of hotkeys.')
    out = {}
    for key, value in raw.items():
        chord = normalize_chord(key)
        if chord is None:
            raise HotkeysFileError(f'{where} uses a key the framework can\'t bind ({key!r}).')
        if chord in out:
            raise HotkeysFileError(f'{where} sets {chord_display(chord)} twice.')
        out[chord] = _entry(value, f'{where} {chord_display(chord)}')
    return out


def _strip_bom(raw: bytes) -> tuple[bytes, bytes]:
    return (b'\xef\xbb\xbf', raw[3:]) if raw.startswith(b'\xef\xbb\xbf') else (b'', raw)


def parse_hotkeys(raw: bytes | str) -> HotkeysDoc:
    """Read Hotkeys.lua bytes. Raises `HotkeysFileError` with a plain message for anything unexpected."""
    if isinstance(raw, bytes):
        if len(raw) > _MAX_BYTES:
            raise HotkeysFileError('Hotkeys.lua is too large.')
        try:
            text = _strip_bom(raw)[1].decode('utf-8')
        except UnicodeDecodeError:
            raise HotkeysFileError('Hotkeys.lua isn\'t UTF-8 text.') from None
    else:
        text = raw.lstrip('﻿')
    header = []
    for line in text.splitlines(keepends=True):
        if line.strip().startswith('--') or (header and not line.strip()):
            header.append(line)
        else:
            break
    while header and not header[-1].strip():
        header.pop()
    toks = _tokens(text)
    p = _Parser(toks)
    p.take('name', 'return')
    top = p.table()
    if p.i != len(toks):
        raise HotkeysFileError('Hotkeys.lua has extra text after its table.')
    if not isinstance(top, dict) or top.get('schema') != 1 or top.get('kind') != 'hotkeys':
        raise HotkeysFileError('This isn\'t a Nexus hotkeys file (schema 1, kind "hotkeys").')
    unknown = set(top) - {'schema', 'kind', 'shared', 'jobs'}
    if unknown:
        raise HotkeysFileError(f'Hotkeys.lua has sections the app doesn\'t know ({", ".join(sorted(unknown))}).')
    shared = _chord_map(top.get('shared', {}), 'Shared hotkeys')
    jobs_raw = top.get('jobs', {})
    if jobs_raw == []:
        jobs_raw = {}
    if not isinstance(jobs_raw, dict):
        raise HotkeysFileError('Hotkeys.lua "jobs" isn\'t a list of jobs.')
    jobs = {}
    for job, value in jobs_raw.items():
        if not isinstance(job, str) or not re.fullmatch(r'[A-Z]{3}', job):
            raise HotkeysFileError(f'Hotkeys.lua has an unknown job {job!r}.')
        jobs[job] = _chord_map(value, f'{job} hotkeys')
    return HotkeysDoc(shared, jobs, ''.join(header))


# ---- writing -----------------------------------------------------------------------------------------------------

def _q(text: str) -> str:
    return "'" + text.replace('\\', '\\\\').replace("'", "\\'") + "'"


def _entry_text(e: HotkeyEntry) -> str:
    if e.remove:
        return '{remove = true}'
    parts = [f'command = {_q(e.command)}']
    if e.args:
        parts.append('args = {' + ', '.join(_q(a) for a in e.args) + '}')
    if e.target_character:
        parts.append(f'target_character = {_q(e.target_character)}')
    return '{' + ', '.join(parts) + '}'


def _sorted_chords(entries: dict) -> list:
    def key(chord):
        e = entries[chord]
        info = describe(e)
        return (CATEGORIES.index(info.category) if info.category in CATEGORIES else len(CATEGORIES),
                info.order, info.name.casefold(), chord_display(chord))
    return sorted(entries, key=key)


def _map_lines(entries: dict, indent: str) -> list:
    return [f'{indent}[{_q(c)}] = {_entry_text(entries[c])},' for c in _sorted_chords(entries)]


def render_hotkeys(doc: HotkeysDoc, like: bytes = b'') -> bytes:
    """The whole file for `doc`. `like` (the current file) donates its BOM and line ends."""
    bom, body = _strip_bom(like or b'')
    eol = '\r\n' if b'\r\n' in body else '\n'
    lines = []
    if doc.header:
        lines.extend(doc.header.rstrip('\r\n').splitlines())
    lines.append('return {')
    lines.append("    schema = 1, kind = 'hotkeys',")
    lines.append('    shared = {' if doc.shared else '    shared = {},')
    if doc.shared:
        lines.extend(_map_lines(doc.shared, '        '))
        lines.append('    },')
    jobs = {j: m for j, m in sorted(doc.jobs.items()) if m}
    lines.append('    jobs = {' if jobs else '    jobs = {},')
    if jobs:
        for job, entries in jobs.items():
            lines.append(f'        {job} = {{')
            lines.extend(_map_lines(entries, '            '))
            lines.append('        },')
        lines.append('    },')
    lines.append('}')
    return bom + (eol.join(lines) + eol).encode('utf-8')


# ---- plain wording -----------------------------------------------------------------------------------------------

CATEGORIES = ('Gear & modes', 'Items & rings', 'Spells & abilities', 'Overlay & tools')
TELEPORT_RINGS = ('Warp Ring', 'Dim. Ring (Holla)', 'Dim. Ring (Dem)', 'Dim. Ring (Mea)')


@dataclass(frozen=True)
class HotkeyAction:
    id: str
    category: str
    command: str
    args: tuple
    name: str
    description: str
    jobs: frozenset = frozenset()     # empty = every job; else main or sub job must be one of these
    needs: str = ''                   # plain note shown when the action depends on a set or feature
    order: int = 0


def _a(category, order, command, args, name, description, *, jobs=(), needs=''):
    ident = command + ':' + '/'.join(a.casefold() for a in args)
    return HotkeyAction(ident, category, command, tuple(args), name, description, frozenset(jobs), needs, order)


_RING_TEXT = ('Puts the ring on, waits until it can be used, uses it, then puts your normal ring back. '
              'Press again to cancel.')

BUILTIN_ACTIONS = (
    _a('Gear & modes', 1, 'ps.cycle', ('idle',), 'Switch idle gear',
       'Steps to your next idle set: the gear you wear when you\'re not fighting.'),
    _a('Gear & modes', 2, 'ps.cycle', ('engaged',), 'Switch engaged gear',
       'Steps to your next set for fighting with your weapon out.'),
    _a('Gear & modes', 3, 'ps.cycle', ('ws',), 'Switch weapon skill gear',
       'Steps to your next weapon skill set.'),
    _a('Gear & modes', 4, 'ps.cycle', ('casting',), 'Switch casting gear',
       'Steps to your next spellcasting set.'),
    _a('Gear & modes', 5, 'ps.cycle', ('weapon',), 'Switch weapons',
       'Steps through Default and the single-weapon sets (shield, grip or nothing in the off-hand) that fit '
       'your subjob. The set you land on stays locked on; Default lets your other sets choose weapons again.',
       needs='Needs at least one weapon set.'),
    _a('Gear & modes', 5, 'ps.cycle', ('weapondw',), 'Switch dual-wield weapons',
       'Steps through Default and the dual-wield weapon sets (a weapon in the off-hand). Works on /NIN, /DNC '
       'or a job with Dual Wield. The set you land on stays locked on.',
       needs='Needs a dual-wield weapon set.'),
    _a('Gear & modes', 6, 'ps.lock', ('weapon',), 'Lock your weapons',
       'With a weapon set picked: unlocks it and goes back to Default. Otherwise: freezes the weapons you are '
       'holding so swaps keep your TP. Press again to unlock.'),
    _a('Gear & modes', 7, 'ps.lock', ('defense',), 'Lock defensive gear',
       'Keeps your defensive gear on until you press it again.', needs='Needs a defensive set.'),
    _a('Gear & modes', 8, 'ps.toggle', ('kiting',), 'Movement speed gear on/off',
       'Keeps your movement-speed gear on while you run.', needs='Needs a Kiting set.'),
    _a('Gear & modes', 9, 'ps.toggle', ('cp',), 'Capacity Point gear on/off',
       'Wears your Capacity Point gear (like a CP cape) while you farm.',
       needs='Needs CP turned on in Settings and a CP set.'),
    _a('Gear & modes', 10, 'ps.toggle', ('reactions',), 'Automatic cures on/off',
       'Turns automatic Holy Water, Remedy and Echo Drops use on or off until you log out.'),
    _a('Gear & modes', 11, 'ps.mode', ('TH',), 'Switch Treasure Hunter gear',
       'Cycles Treasure Hunter gear: off, on until the monster is tagged, or always on.',
       needs='Needs a Treasure Hunter set.'),
    _a('Items & rings', 1, 'ps.ring', ('Warp Ring',), 'Use Warp Ring', _RING_TEXT),
    _a('Items & rings', 2, 'ps.ring', ('Dim. Ring (Holla)',), 'Use Dimensional Ring (Holla)', _RING_TEXT),
    _a('Items & rings', 3, 'ps.ring', ('Dim. Ring (Dem)',), 'Use Dimensional Ring (Dem)', _RING_TEXT),
    _a('Items & rings', 4, 'ps.ring', ('Dim. Ring (Mea)',), 'Use Dimensional Ring (Mea)', _RING_TEXT),
    _a('Items & rings', 5, 'item', ('Echo Drops', '<me>'), 'Use Echo Drops', 'Cures silence on yourself.'),
    _a('Items & rings', 6, 'item', ('Remedy', '<me>'), 'Use Remedy',
       'Cures poison, paralysis, blindness and silence on yourself.'),
    _a('Items & rings', 7, 'item', ('Panacea', '<me>'), 'Use Panacea',
       'Removes stat-lowering effects like Slow and Weight from yourself.'),
    _a('Items & rings', 8, 'item', ('Holy Water', '<me>'), 'Use Holy Water',
       'Tries to remove Doom or Curse from yourself.'),
    _a('Spells & abilities', 1, 'ps.scholar', ('light',), 'Switch to Light Arts',
       'Scholar: switches to Light Arts for white magic and healing.', jobs=('SCH',)),
    _a('Spells & abilities', 2, 'ps.scholar', ('dark',), 'Switch to Dark Arts',
       'Scholar: switches to Dark Arts for black magic and enfeebling.', jobs=('SCH',)),
    _a('Overlay & tools', 1, 'ps.overlay', (), 'Show or hide the gear overlay',
       'Shows or hides the in-game Nexus overlay (in pop-up mode it pins it in place).'),
    _a('Overlay & tools', 2, 'ps.status', (), 'Show my current modes',
       'Prints your current gear modes and locks in the chat log.'),
    _a('Overlay & tools', 3, 'ps.help', (), 'Show framework help',
       'Prints a short list of the gear framework\'s commands in the chat log.'),
)

_TARGET_WORDS = {'<me>': 'yourself', '<t>': 'your target', '<bt>': 'the monster your party is fighting',
                 '<st>': 'a target you pick', '<stpc>': 'a player you pick', '<stnpc>': 'a monster or NPC you pick',
                 '<stpt>': 'a party member you pick', '<stal>': 'an alliance member you pick'}
_MODE_WORDS = {'idle': 'idle', 'engaged': 'engaged', 'offense': 'engaged', 'ws': 'weapon skill',
               'casting': 'casting', 'weapon': 'weapon', 'defense': 'defensive'}


def builtin_for(command: str, args) -> HotkeyAction | None:
    for action in BUILTIN_ACTIONS:
        if action.command == command and tuple(a.casefold() for a in action.args) == tuple(
                str(a).casefold() for a in args):
            return action
    if command == 'ps.cycle' and len(args) == 1 and str(args[0]).casefold() == 'offense':
        return builtin_for('ps.cycle', ('engaged',))
    return None


def _target(args, default: str) -> str:
    return _TARGET_WORDS.get(args[1], args[1]) if len(args) > 1 else default


def describe(entry: HotkeyEntry) -> HotkeyAction:
    """Player-facing wording for any entry: the built-in text when there is one, else a generic sentence."""
    if entry.remove:
        return HotkeyAction('remove', 'Overlay & tools', '', (), 'Turned off for this job',
                            'This job doesn\'t use the key that every other job uses.', order=99)
    command, args = entry.command, entry.args
    found = builtin_for(command, args)
    if found:
        return found
    first = args[0] if args else ''
    ident = command + ':' + '/'.join(a.casefold() for a in args)
    if command == 'addon' and (op := g13_actions.addon_operation_info(first)):
        name = f"{op['title']}: {args[1]}" if len(args) == 2 else op['title']
        return HotkeyAction(ident, 'Overlay & tools', command, args, name, op['desc'],
                            needs=f"Needs {op['addon_name']}", order=50)
    if command == 'item':
        return HotkeyAction(ident, 'Items & rings', command, args, f'Use {first}',
                            f'Uses {first} on {_target(args, "yourself")}.', order=50)
    if command == 'ma':
        return HotkeyAction(ident, 'Spells & abilities', command, args, f'Cast {first}',
                            f'Casts {first} on {_target(args, "your target")}.', order=50)
    if command == 'ja':
        return HotkeyAction(ident, 'Spells & abilities', command, args, f'Use {first}',
                            f'Uses the job ability {first}' + (f' on {_target(args, "")}.' if len(args) > 1
                                                                 else '.'), order=50)
    if command == 'ws':
        return HotkeyAction(ident, 'Spells & abilities', command, args, f'Weapon skill: {first}',
                            f'Uses {first} on {_target(args, "your target")}.', order=50)
    if command == 'pet':
        return HotkeyAction(ident, 'Spells & abilities', command, args, f'Pet: {first}',
                            f'Tells your pet to use {first}.', order=50)
    if command == 'ps.cycle':
        word = _MODE_WORDS.get(first.casefold(), first)
        return HotkeyAction(ident, 'Gear & modes', command, args, f'Switch {word} gear',
                            f'Steps to your next {word} set.', order=40)
    if command == 'ps.mode':
        if first.casefold() == 'weapon':
            if len(args) > 1:
                return HotkeyAction(ident, 'Gear & modes', command, args, f'Weapon style: {args[1]}',
                                    f'Sets your weapon style to {args[1]}.', order=40)
            return HotkeyAction(ident, 'Gear & modes', command, args, 'Switch weapon style',
                                'Cycles your weapon style. Your weapon sets cycle separately.', order=40)
        if len(args) > 1:
            return HotkeyAction(ident, 'Gear & modes', command, args, f'{first} mode: {args[1]}',
                                f'Sets your {first} mode to {args[1]}.', order=40)
        return HotkeyAction(ident, 'Gear & modes', command, args, f'Switch {first} mode',
                            f'Steps to your next {first} mode.', order=40)
    if command == 'ps.weapon':
        return HotkeyAction(ident, 'Gear & modes', command, args, f'Weapon set: {first}',
                            f'Switches to your {first} weapon set.', order=40)
    if command == 'ps.ring':
        return HotkeyAction(ident, 'Items & rings', command, args, f'Use {first}', _RING_TEXT, order=40)
    if command == 'ps.enchant':
        return HotkeyAction(ident, 'Items & rings', command, args, f'Use {first}',
                            f'Equips {first}, waits until it can be used, uses it once and puts your gear back.',
                            order=40)
    if command == 'ps.unpack':
        return HotkeyAction(ident, 'Items & rings', command, args, f'Unpack {first}',
                            unpack_description(first), order=40)
    if command == 'ps.siphon':
        return HotkeyAction(ident, 'Spells & abilities', command, args, SIPHON_TITLE, SIPHON_TIP, order=40)
    if command == 'ps.maneuver':
        return HotkeyAction(ident, 'Spells & abilities', command, args, MANEUVER_TITLE, MANEUVER_TIP, order=40)
    if command == 'run.rune.cycle':
        return HotkeyAction(ident, 'Spells & abilities', command, args, RUNE_CYCLE_TITLE, RUNE_CYCLE_TIP, order=40)
    if command == 'run.rune.apply':
        return HotkeyAction(ident, 'Spells & abilities', command, args, RUNE_APPLY_TITLE, RUNE_APPLY_TIP, order=41)
    if command == 'run.rune.use':
        return HotkeyAction(ident, 'Spells & abilities', command, args, f'Use {first} rune',
                            f'Uses the {first} elemental rune directly.', order=42)
    if command == 'run.rune.select':
        return HotkeyAction(ident, 'Spells & abilities', command, args, f'Select {first} rune',
                            f'Selects the {first} rune for "Use selected rune" without using it.', order=43)
    if command == 'ps.rune':
        low = first.casefold()
        if low == 'apply':
            return HotkeyAction(ident, 'Spells & abilities', command, args, RUNE_APPLY_TITLE, RUNE_APPLY_TIP, order=41)
        if low.startswith('use '):
            rune = first[4:].strip()
            return HotkeyAction(ident, 'Spells & abilities', command, args, f'Use {rune} rune',
                                f'Uses the {rune} elemental rune directly.', order=42)
        if low.startswith('select '):
            rune = first[7:].strip()
            return HotkeyAction(ident, 'Spells & abilities', command, args, f'Select {rune} rune',
                                f'Selects the {rune} rune without using it.', order=43)
        return HotkeyAction(ident, 'Spells & abilities', command, args, f'Rune: {first}',
                            f'Runs the rune shortcut ({first}).', order=42)
    if command == 'ps.step':
        low = first.casefold()
        if low == 'main':
            return HotkeyAction(ident, 'Spells & abilities', command, args, 'Main Step (DNC)',
                                'Uses your Main Step (MainStep mode) on your target.', order=42)
        if low == 'alt':
            return HotkeyAction(ident, 'Spells & abilities', command, args, 'Alt Step (DNC)',
                                'Uses your Alt Step (AltStep mode) on your target.', order=42)
        return HotkeyAction(ident, 'Spells & abilities', command, args, f'{first} (DNC)',
                            f'Uses {first} on your target.', order=42)
    if command == 'ps.qd':
        low = first.casefold()
        if low == 'main':
            return HotkeyAction(ident, 'Spells & abilities', command, args, 'Main Quick Draw (COR)',
                                'Uses your main Quick Draw element (MainQD mode) on your target.', order=42)
        if low == 'alt':
            return HotkeyAction(ident, 'Spells & abilities', command, args, 'Alt Quick Draw (COR)',
                                'Uses your alternate Quick Draw element (AltQD mode) on your target.', order=42)
        return HotkeyAction(ident, 'Spells & abilities', command, args, f'{first} Shot (COR)',
                            f'Uses {first} Shot on your target.', order=42)
    if command == 'ps.ready':
        ready_labels = {
            'physical': ('Physical', 'physical'), 'multihit': ('Multi-hit', 'multi-hit'),
            'magic': ('Magic', 'magic damage'), 'debuff': ('Magic Acc.', 'magic accuracy (debuff)'),
            'physicaldebuff': ('Phys Debuff', 'physical debuff'), 'support': ('Support', 'support'),
        }
        if first.casefold() in ready_labels:
            label, words = ready_labels[first.casefold()]
            return HotkeyAction(ident, 'Spells & abilities', command, args, f'Ready: {label} (BST)',
                                f"Uses your pet's first ready {words} move.", order=42)
        return HotkeyAction(ident, 'Spells & abilities', command, args, f'Ready move {first} (BST)',
                            f"Uses the move in place {first} of your pet's Ready menu.", order=42)
    if command == 'ps.pact':
        return HotkeyAction(ident, 'Spells & abilities', command, args, f'{first} (SMN)',
                            f'Uses {first} if your avatar can, once its recast and your MP allow.', order=42)
    if command == 'ps.ninjutsu':
        low = first.casefold()
        if low == 'selected':
            return HotkeyAction(ident, 'Spells & abilities', command, args, 'Selected Elemental Ninjutsu (NIN)',
                                'Casts the best ready tier of the element in your Elemental mode.', order=42)
        if low == 'shadows':
            return HotkeyAction(ident, 'Spells & abilities', command, args, 'Utsusemi (NIN)',
                                'Casts the best ready Utsusemi you know.', order=42)
        return HotkeyAction(ident, 'Spells & abilities', command, args, f'{first} (NIN)',
                            f'Casts the best ready {first} you know.', order=42)
    if command == 'follow':
        return HotkeyAction(ident, 'Overlay & tools', command, args, f'Follow {first}',
                            f'Makes this character follow {first}.', order=40)
    if command in ('ps.toggle', 'ps.help', 'ps.status'):
        for group in g13_actions.gearswap_common_groups({'kiting'}):
            for spec in group.items:
                if command == spec.command and tuple(a.casefold() for a in args) == spec.args:
                    return HotkeyAction(ident, 'Gear & modes', command, args, spec.title, spec.description, order=40)
    text = ' '.join((command, *args)).strip()
    return HotkeyAction(ident, 'Spells & abilities', command, args, text, 'A gear framework command.', order=90)


def builtin_actions_for(job: str = '', sub_job: str = '') -> list[HotkeyAction]:
    """Built-in actions offered for this job pick ('' = all jobs: job-only actions are left out)."""
    jobs = {j.upper() for j in (job, sub_job) if j}
    return [a for a in BUILTIN_ACTIONS if not a.jobs or (jobs and a.jobs & jobs)]


# ---- validation --------------------------------------------------------------------------------------------------

_UNSAFE_ARG_RE = re.compile(r'[;"\x00-\x1f\x7f]')
_GAME_COMMANDS = {'ma', 'ja', 'ws', 'item', 'pet'}
_PS_ARITY = dict(controls_edit._PS_COMMAND_ARITY)
_PS_ARITY.update({'ps.ring': (1, 1), 'ps.overlay': (0, 0), 'follow': (1, 1)})
_CHARACTER_RE = re.compile(r'^[A-Za-z]{3,15}$')


def addon_hotkeys_available(windower_dir: str) -> bool:
    return 'hotkey_addon_ops' in framework_read.installed_features(windower_dir, min_version=(1, 2, 40))


def validate_entry(entry: HotkeyEntry) -> str:
    """'' when the framework will accept `entry`, else a plain reason."""
    if entry.remove:
        return ''
    command, args = entry.command, entry.args
    if any(_UNSAFE_ARG_RE.search(a) for a in args):
        return 'Names can\'t contain ; or " or control characters.'
    if any(not a.strip() for a in args):
        return 'A name is empty.'
    if command == 'addon':
        if entry.target_character:
            return 'Addon hotkeys run on this character only.'
        op = g13_actions.addon_operation_info(args[0]) if args else None
        if not op:
            return 'Choose a supported Windower addon action.'
        if not op['requires_value']:
            return '' if len(args) == 1 else 'This addon action takes no extra settings.'
        pattern = (g13_actions.AZURESET_VALUE_RE if args[0] == 'azuresets.load'
                   else g13_actions.PICKED_VALUE_RE)
        if len(args) != 2 or not pattern.fullmatch(args[1]):
            return f"Choose a valid saved {op['value_label']}."
        return ''
    if entry.target_character and not _CHARACTER_RE.match(entry.target_character):
        return 'The character name isn\'t valid.'
    if command in _GAME_COMMANDS:
        if not 1 <= len(args) <= 2:
            return 'Pick what to use and who to use it on.'
        if len(args) == 2 and args[1] not in _TARGET_WORDS and not _CHARACTER_RE.match(args[1]):
            return 'That target isn\'t one the framework knows.'
        return ''
    if command in _PS_ARITY:
        low, high = _PS_ARITY[command]
        if not low <= len(args) <= high:
            return 'That action has the wrong number of settings.'
        if command == 'ps.ring' and args[0] not in TELEPORT_RINGS:
            return 'Only Warp Ring and the three Dimensional Rings can go on a ring hotkey.'
        if command == 'ps.unpack' and not unpack_item_valid(args[0]):
            return 'Enter a valid pouch, quiver, or toolbag name.'
        if command == 'follow' and not _CHARACTER_RE.match(args[0]):
            return 'Enter a valid character name (3 to 15 letters).'
        return ''
    return 'The gear framework doesn\'t know that action.'


# ---- per-job view and conflicts ----------------------------------------------------------------------------------

@dataclass(frozen=True)
class ResolvedHotkey:
    chord: str
    entry: HotkeyEntry
    source: str                  # 'shared' or 'job'
    overrides_shared: bool = False


def resolve(doc: HotkeysDoc, job: str = '') -> dict:
    """chord -> ResolvedHotkey for one job ('' = shared only). A job `remove` drops the shared key."""
    out = {c: ResolvedHotkey(c, e, 'shared') for c, e in doc.shared.items()}
    for chord, entry in doc.scope(job).items() if job else ():
        if entry.remove:
            out.pop(chord, None)
        else:
            out[chord] = ResolvedHotkey(chord, entry, 'job', chord in doc.shared)
    return out


def keys_for(resolved: dict, command: str, args) -> list[str]:
    return sorted((c for c, r in resolved.items() if r.entry.same_action(command, args)), key=chord_display)


@dataclass(frozen=True)
class Conflict:
    chord: str
    clashes: tuple               # plain strings: "Windower init.txt: //lua r gearswap"


def find_conflicts(resolved: dict, scanned=()) -> dict:
    """chord -> Conflict, against the scanner's active binds and against other Nexus keys on the same physical key
    (`^e` and `^%e` are different chords but the same key press)."""
    by_key = {}
    for chord in resolved:
        by_key.setdefault(chord_norm_key(chord), []).append(chord)
    out = {}
    for chord, r in resolved.items():
        norm = chord_norm_key(chord)
        clashes = [f'Nexus: {describe(resolved[o].entry).name}' for o in by_key[norm] if o != chord]
        for e in scanned or ():
            if e.get('inactive') or e.get('base_game') or (e.get('norm_key') or '').upper() != norm:
                continue
            clashes.append(f"{e.get('system', 'Another file')}: {e.get('action', '')}".rstrip(': '))
        if clashes:
            out[chord] = Conflict(chord, tuple(clashes))
    return out


def find_game_overrides(resolved: dict, scanned=()) -> dict:
    """chord -> FFXI built-in actions it replaces (Vesper, 2026-12-06: binding over a hardcoded FFXI key such as F9
    is a deliberate override, not a conflict)."""
    out = {}
    for chord in resolved:
        norm = chord_norm_key(chord)
        names = tuple(e.get('action', '') for e in scanned or ()
                      if e.get('base_game') and not e.get('inactive') and (e.get('norm_key') or '').upper() == norm)
        if names:
            out[chord] = names
    return out


def scanned_by_key(scanned=()) -> dict:
    """norm_key -> list of active scanned binds: what the keyboard dims as 'used by the game or Windower'."""
    out = {}
    for e in scanned or ():
        if not e.get('inactive') and e.get('norm_key'):
            out.setdefault(e['norm_key'].upper(), []).append(e)
    return out


# ---- editing (pure: each returns a new doc) ----------------------------------------------------------------------

def set_key(doc: HotkeysDoc, chord: str, entry: HotkeyEntry, job: str = '') -> HotkeysDoc:
    norm = normalize_chord(chord)
    if norm is None:
        raise ValueError(f'unsupported key chord {chord!r}')
    new = doc.copy()
    scope = new.shared if not job else new.jobs.setdefault(job.upper(), {})
    scope[norm] = entry
    return new


def clear_key(doc: HotkeysDoc, chord: str, job: str = '') -> HotkeysDoc:
    norm = normalize_chord(chord) or chord
    new = doc.copy()
    scope = new.shared if not job else new.jobs.get(job.upper(), {})
    scope.pop(norm, None)
    if job and job.upper() in new.jobs and not new.jobs[job.upper()]:
        del new.jobs[job.upper()]
    return new


@dataclass(frozen=True)
class HotkeyChange:
    scope: str                   # 'All jobs' or a job code
    key: str                     # display, e.g. 'Ctrl+E'
    before: str                  # action name or '' (none)
    after: str


def diff(before: HotkeysDoc, after: HotkeysDoc) -> list[HotkeyChange]:
    out = []
    scopes = [('', 'All jobs')] + [(j, j) for j in sorted(set(before.jobs) | set(after.jobs))]
    for job, label in scopes:
        b, a = before.scope(job), after.scope(job)
        for chord in sorted(set(b) | set(a), key=chord_display):
            if b.get(chord) != a.get(chord):
                out.append(HotkeyChange(label, chord_display(chord),
                                        describe(b[chord]).name if chord in b else '',
                                        describe(a[chord]).name if chord in a else ''))
    return out


# ---- saving ------------------------------------------------------------------------------------------------------

def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _hotkey_warnings(response: dict) -> set:
    """Messages of warning diagnostics (keys the reader skipped), without line numbers so edits don't shift them."""
    return {str(d.get('message', '')) for d in response.get('diagnostics') or []
            if isinstance(d, dict) and d.get('severity') == 'warning'}


def _default_reader(profile_dir: str, expected: dict = None) -> dict:
    return framework_read.read(profile_dir, expected)


def read_profile_hotkeys(profile_dir: str) -> HotkeysDoc:
    """The profile's current hotkeys (an empty doc when the file doesn't exist yet)."""
    path = os.path.join(profile_dir, HOTKEYS_FILE)
    if not os.path.isfile(path):
        return HotkeysDoc()
    with open(path, 'rb') as handle:
        return parse_hotkeys(handle.read())


@dataclass
class HotkeysSavePlan:
    profile_dir: str
    data_root: str
    destination: str
    preimage: bytes
    candidate: bytes
    doc: HotkeysDoc
    changes: list
    dependencies: list
    expected: dict
    revisions_after: dict


def plan_hotkeys_save(profile, doc: HotkeysDoc, *, install_dir: str, windower_dir: str, server,
                      reader=None, base: HotkeysDoc | None = None) -> HotkeysSavePlan | Refusal:
    """Render `doc`, prove the framework reads the whole profile with it, and return what to write.

    `profile` is a `controls_edit.ProfileInfo` (from `controls_edit.discover_profiles`). `base` is the file as the
    caller last read it: when the file on disk no longer matches it, nothing is written (an edit made outside the
    app would otherwise be undone without a word)."""
    if server is None:
        return Refusal('Server unknown: scan your inventory in game first (//vn scan).')
    destination = os.path.join(profile.profile_dir, HOTKEYS_FILE)
    if not os.path.isfile(destination):
        return Refusal('This profile has no Hotkeys.lua yet. Reinstall or update the gear framework first.')
    record, entry = framework_install.find_record(install_dir, windower_dir, destination)
    if record is None or entry.get('kind') != 'profile':
        return Refusal('Nexus didn\'t create this Hotkeys.lua, so it won\'t change it automatically.')
    if (record.get('profile_id') != profile.profile_id or record.get('server') != server
            or record.get('character', '').casefold() != profile.character.casefold()):
        return Refusal('This profile belongs to another character or server than the one selected.')
    for scope in [doc.shared, *doc.jobs.values()]:
        for chord, e in scope.items():
            problem = validate_entry(e)
            if problem:
                return Refusal(f'{chord_display(chord)}: {problem}')

    reader = reader or _default_reader
    expected = {'profile_id': profile.profile_id, 'character': profile.character, 'server': server}
    before = reader(profile.profile_dir, expected)
    before_resp = before.get('response') or {}
    if not before_resp.get('ok'):
        diag = (before_resp.get('diagnostics') or [{}])[0]
        return Refusal(f"Your gear profile doesn't read cleanly right now ({diag.get('message', 'unknown error')}).")
    files = before.get('files') or {}
    try:
        with open(destination, 'rb') as handle:
            preimage = handle.read()
    except OSError as error:
        return Refusal(f'Hotkeys.lua could not be read ({error}).')
    if files.get(HOTKEYS_FILE) != _sha(preimage):
        return Refusal('Hotkeys.lua changed while saving. Try again.')
    try:
        current = parse_hotkeys(preimage)
    except HotkeysFileError as error:
        return Refusal(str(error))
    if base is not None and not current.same_bindings(base):
        return Refusal('Hotkeys.lua was changed outside the app after this page read it, so nothing was saved. '
                       'Your changes are still here. Press Revert to load the new file, then make them again.')

    final = replace(doc.copy(), header=doc.header or current.header)
    adds_addon = any(e.command == 'addon' and e != current.scope(job).get(chord)
                     for job in ('', *final.jobs) for chord, e in final.scope(job).items())
    if adds_addon and not addon_hotkeys_available(windower_dir):
        return Refusal('Update the GearSwap framework to 1.2.40 or later to save addon hotkeys.')
    candidate = render_hotkeys(final, like=preimage)
    if final.same_bindings(current):
        return Refusal('There are no hotkey changes to save.')
    if not parse_hotkeys(candidate).same_bindings(final):
        return Refusal('The app couldn\'t write these hotkeys back exactly. Nothing was saved.')

    folder = _profile_copy(profile.profile_dir, files, HOTKEYS_FILE, candidate)
    try:
        after = reader(folder, expected)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    after_resp = after.get('response') or {}
    if not after_resp.get('ok'):
        diag = (after_resp.get('diagnostics') or [{}])[0]
        return Refusal(f"The gear framework wouldn't accept these hotkeys ({diag.get('message', 'unknown error')}).")
    # Framework 1.2.13+ skips a hotkey it doesn't accept with a warning instead of failing the read. Reading an
    # older file that way is fine; saving must still never add a key the framework would skip.
    added = _hotkey_warnings(after_resp) - _hotkey_warnings(before_resp)
    if added:
        return Refusal(f"The gear framework wouldn't accept these hotkeys ({sorted(added)[0]}).")
    revisions_after = {job: str(d.get('revision') or '') for job, d in (after_resp.get('jobs') or {}).items()}
    dependencies = [framework_writer.Dependency(Path(os.path.join(profile.profile_dir, *name.split('/'))), digest)
                    for name, digest in sorted(files.items()) if name != HOTKEYS_FILE]
    return HotkeysSavePlan(profile.profile_dir, record['data_root'], destination, preimage, candidate, final,
                           diff(current, final), dependencies, expected, revisions_after)


def commit_hotkeys_save(plan: HotkeysSavePlan, journal_dir: str, *, reader=None) -> framework_writer.CommitResult:
    """Write the plan (backup in `<profile>/.backups`, journal, held-handle readback check)."""
    reader = reader or _default_reader

    def verify(readback: bytes) -> bool:
        try:
            if not parse_hotkeys(readback).same_bindings(plan.doc):
                return False
        except HotkeysFileError:
            return False
        resp = reader(plan.profile_dir, plan.expected).get('response') or {}
        revs = {j: str(d.get('revision') or '') for j, d in (resp.get('jobs') or {}).items()}
        return bool(resp.get('ok')) and revs == plan.revisions_after

    return framework_writer.commit_bytes(
        root=plan.data_root, destination=plan.destination, expected_preimage=plan.preimage,
        new_bytes=plan.candidate, dependencies=plan.dependencies,
        backup_dir=os.path.join(plan.profile_dir, '.backups'), journal_dir=journal_dir, verify=verify)


def apply_live(bridge, profile, revisions_after: dict) -> str:
    """Ask the running game to load the saved hotkeys now. Returns a plain status line for the page."""
    live = controls_edit.read_live_state(profile.profile_dir)
    if (live is None or not live.fresh or live.profile_id != profile.profile_id
            or live.character.casefold() != profile.character.casefold() or live.server != profile.server):
        return 'Saved. Your new hotkeys load when you next log in.'
    revision = revisions_after.get(live.main.upper(), '')
    if not revision:
        return f'Saved. {live.main} isn\'t in this gear profile, so nothing changes in game yet.'
    sent = controls_edit.send_apply_now(bridge, live, request_no=controls_edit.next_request_no(),
                                        sub_id=controls_edit.sub_job_id(live.sub), revision=revision)
    if not sent:
        return 'Saved. The game didn\'t answer, so your new hotkeys load when you next change job or log in.'
    return 'Saved and sent to the game: your new hotkeys work now.'
