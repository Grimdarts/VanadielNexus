"""Plain wording for binds the scanner finds outside Nexus, and turning one into a Nexus hotkey (LC-47 slice H4).

The Hotkeys page's "Already set by" tabs (Game · Windower & addons · Job files) show `core/hotkeys` scanner rows.
This module says, in player words, who sets each key, what it does and how to change it, and works out whether a
bind can move into the profile's Hotkeys.lua ("Move to Nexus hotkeys").
"""
import os
import re
from dataclasses import dataclass

from . import hotkey_profile as hp
from . import hotkeys

SOURCE_TABS = ('Game', 'Windower & addons', 'Job files')


def tab_of(entry: dict) -> str:
    system = (entry.get('system') or '').lower()
    if 'ffxi base game' in system:
        return 'Game'
    if entry.get('gearswap') or 'gearswap' in system:
        return 'Job files'
    return 'Windower & addons'


def entry_id(entry: dict) -> tuple:
    """Stable identity across rescans: the same bind (column) on the same line in the same file."""
    return (entry.get('source_file') or entry.get('system') or '', int(entry.get('line_num') or 0),
            entry.get('raw_key') or entry.get('norm_key') or '', int(entry.get('bind_col') or 0))


def same_bind_moved(entry: dict, fresh: dict) -> bool:
    """True when `fresh` (from a later scan) can be the same bind as `entry` on another line: same file,
    key, action and column, and the whole line reads the same (so two identical binds told apart only by a
    comment stay apart). Spaces at the end of the line don't count: they change neither the bind nor what it does."""
    return all(entry.get(f) == fresh.get(f) for f in ('source_file', 'system', 'raw_key', 'action')) \
        and (entry.get('line_text') or '').rstrip() == (fresh.get('line_text') or '').rstrip() \
        and int(entry.get('bind_col') or 0) == int(fresh.get('bind_col') or 0)


def same_bind_here(entry: dict, fresh: dict) -> bool:
    """True when `fresh` is still `entry`: the same place (entry_id) and the same bind on an unchanged line."""
    return entry_id(entry) == entry_id(fresh) and same_bind_moved(entry, fresh)


# ---- who sets it -------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class SourceInfo:
    group: str          # section title, e.g. "Mote-Globals.lua · GearSwap library"
    explain: str        # one plain sentence under the title
    order: int


def is_library(entry: dict) -> bool:
    """A GearSwap library (e.g. Mote-Globals.lua): loaded only by job files that include it, never by Nexus jobs."""
    path = (entry.get('source_file') or '').replace('\\', '/').lower()
    return '/gearswap/libs/' in path


def source_info(entry: dict) -> SourceInfo:
    system = entry.get('system') or ''
    low = system.lower()
    if 'ffxi base game' in low:
        return SourceInfo('The game', 'FFXI keyboard reference, including Compact movement and Shortcut Commands. '
                          'Check Key Assignment in the game for your own keys.', 0)
    if 'init.txt' in low:
        return SourceInfo("Windower's start-up file (init.txt)", 'Windower sets these keys every time the game '
                          'starts.', 1)
    if 'settings.xml' in low:
        return SourceInfo('Windower settings', 'The key that opens the Windower console. Change it in the Windower '
                          'launcher\'s settings with the game closed.', 2)
    name = os.path.basename(entry.get('source_file') or '') or system
    if entry.get('inactive'):
        return SourceInfo(f'{name} · never loaded', 'This file is in a folder GearSwap never reads, so its keys do '
                          'nothing in game.', 9)
    if is_library(entry):
        return SourceInfo(f'{name} · GearSwap library', 'Only loaded by job files built on this library (for '
                          'example Mote\'s files). Nexus jobs don\'t load it.', 4)
    job = entry.get('job') or ''
    if job:
        return SourceInfo(f'{name} · your {job} job file', f'Loaded only while you\'re on {job}.', 5)
    return SourceInfo(f'{name} · loaded with every job', 'GearSwap loads this file whatever job you\'re on.', 3)


# ---- what it does ------------------------------------------------------------------------------------------------

_BASE_GAME_WORDS = {
    'Target Party Member 1 (Self)': 'Targets yourself (party member 1).',
    'Target Party Member 2': 'Targets party member 2.',
    'Target Party Member 3': 'Targets party member 3.',
    'Target Party Member 4': 'Targets party member 4.',
    'Target Party Member 5': 'Targets party member 5.',
    'Target Party Member 6': 'Targets party member 6.',
    'Target Self': 'Targets yourself.',
    'Target Nearest NPC / Monster': 'Targets the nearest monster or NPC.',
    'Target Nearest PC (Player)': 'Targets the nearest player.',
    'Target Alliance / Window Shortcut': 'Targets alliance members and opens window shortcuts.',
    'Macro Palette Bar (Ctrl Row)': 'Uses the macros on your Ctrl macro bar.',
    'Macro Palette Bar (Alt Row)': 'Uses the macros on your Alt macro bar.',
}

_MOTE_WORDS = {'offensemode': 'engaged mode', 'idlemode': 'idle mode', 'weaponskillmode': 'weapon skill mode',
               'castingmode': 'casting mode', 'hybridmode': 'hybrid mode', 'rangedmode': 'ranged mode',
               'physicaldefensemode': 'physical defense mode', 'magicaldefensemode': 'magic defense mode',
               'defensemode': 'defense mode', 'kiting': 'movement speed gear',
               'selectnpctargets': 'picking monsters as targets'}

_GAME_VERBS = {'ma': 'ma', 'magic': 'ma', 'ja': 'ja', 'jobability': 'ja', 'ws': 'ws', 'weaponskill': 'ws',
               'item': 'item', 'pet': 'pet'}
_INPUT_RE = re.compile(r'^(?:input\s+)?/(?P<verb>[a-z]+)\s+(?:"(?P<q>[^"]+)"|(?P<w>[^\s"<]+))'
                       r'(?:\s+(?P<target><\w+>|[A-Za-z]{3,15}))?\s*$', re.IGNORECASE)
_TA_RE = re.compile(r'^(?:input\s+)?/ta\s+<a(\d)(\d)>\s*$', re.IGNORECASE)
_LUA_RE = re.compile(r'^lua\s+(l|load|r|reload|u|unload)\s+(\S+)\s*$', re.IGNORECASE)


def _mode(word: str) -> str:
    return _MOTE_WORDS.get(word.casefold(), word)


def plain_action(entry: dict) -> str:
    """One plain sentence for what the bind does."""
    action = (entry.get('action') or '').strip()
    if tab_of(entry) == 'Game':
        return _BASE_GAME_WORDS.get(action, action)
    if 'settings.xml' in (entry.get('system') or '').lower():
        return 'Opens and closes the Windower console.'
    converted, _why = nexus_entry_for(action)
    if converted is not None:
        return hp.describe(converted).description
    m = _TA_RE.match(action)
    if m:
        return f'Targets member {int(m.group(2)) + 1} of alliance party {m.group(1)}.'
    words = action.split()
    low = [w.casefold() for w in words]
    if low[:2] == ['gs', 'c'] and len(words) >= 3:
        verb, rest = low[2], words[3:]
        if verb == 'cycle' and rest:
            return f'GearSwap: switches your {_mode(rest[0])}.'
        if verb == 'toggle' and rest:
            return f'GearSwap: turns {_mode(rest[0])} on or off.'
        if verb == 'set' and len(rest) >= 2:
            return f'GearSwap: sets your {_mode(rest[0])} to {" ".join(rest[1:])}.'
        if verb == 'reset' and rest:
            return f'GearSwap: turns your {_mode(rest[0])} off.'
        if verb == 'update':
            return 'GearSwap: puts on the right gear again and shows your modes.'
        return f'GearSwap command: {" ".join(words[2:])}.'
    if low[:2] in (['gs', 'r'], ['gs', 'reload']):
        return 'Reloads GearSwap.'
    m = _LUA_RE.match(action)
    if m:
        verb = {'l': 'Loads', 'load': 'Loads', 'r': 'Reloads', 'reload': 'Reloads'}.get(m.group(1).lower(), 'Unloads')
        return f'{verb} the {m.group(2)} addon.'
    if low[:1] == ['paste']:
        return 'Pastes text into the chat box.'
    if low[:1] == ['screenshot']:
        return 'Takes a screenshot.'
    return f'Runs the Windower command "{action}".' if action else 'Does nothing (empty bind).'


# ---- moving it to Nexus ------------------------------------------------------------------------------------------

_MOTE_TO_NEXUS = {
    ('cycle', 'offensemode'): ('ps.cycle', ('engaged',)),
    ('cycle', 'idlemode'): ('ps.cycle', ('idle',)),
    ('cycle', 'weaponskillmode'): ('ps.cycle', ('ws',)),
    ('cycle', 'castingmode'): ('ps.cycle', ('casting',)),
    ('toggle', 'kiting'): ('ps.toggle', ('kiting',)),
}

_CANT_MOVE = ('Nexus hotkeys can cast spells, use abilities, weapon skills and items, and run gear framework '
              'commands. This key does something else, so it stays where it is.')


def nexus_entry_for(action: str) -> tuple:
    """(HotkeyEntry, '') when Hotkeys.lua can do what `action` does, else (None, plain reason)."""
    action = (action or '').strip()
    # Hotkeys.lua is written as plain UTF-8 on one line: no raw bytes, no line breaks or NULs.
    if any(ch in '\r\n\0' or '\udc80' <= ch <= '\udcff' for ch in action):
        return None, _CANT_MOVE
    m = _INPUT_RE.match(action)
    if m and m.group('verb').lower() in _GAME_VERBS:
        command = _GAME_VERBS[m.group('verb').lower()]
        args = [m.group('q') or m.group('w')]
        if m.group('target'):
            args.append(m.group('target').lower() if m.group('target').startswith('<') else m.group('target'))
        entry = hp.HotkeyEntry(command, tuple(args))
    else:
        words = action.split()
        low = [w.casefold() for w in words]
        if low[:3] == ['gs', 'c', 'ps'] and len(words) >= 4:
            entry = hp.HotkeyEntry('ps.' + low[3], tuple(words[4:]))
        elif low[:2] == ['gs', 'c'] and len(low) == 4 and (low[2], low[3]) in _MOTE_TO_NEXUS:
            entry = hp.HotkeyEntry(*_MOTE_TO_NEXUS[(low[2], low[3])])
        else:
            return None, _CANT_MOVE
    problem = hp.validate_entry(entry)
    if problem:
        return None, f'Nexus hotkeys can\'t do exactly this one: {problem}'
    return entry, ''


_CANT_TURN_OFF = ("Nexus can't turn off this key in its file on its own (it's written over more than one line, "
                  "or it's part of other code), so moving it would leave the old key set too. Use More ▾ "
                  "→ Open file to change it by hand.")


@dataclass(frozen=True)
class MovePlan:
    chord: str                  # Nexus chord (always chat-guarded)
    entry: hp.HotkeyEntry
    job: str                    # '' = all jobs
    scope_words: str            # "all jobs" / "RDM"


def plan_move(entry: dict, nexus_jobs=()) -> tuple:
    """(MovePlan, '') when this scanned bind can become a Nexus hotkey, else (None, plain reason)."""
    if tab_of(entry) == 'Game' or not entry.get('editable_file'):
        return None, 'This key isn\'t set by a file Nexus can change.'
    if entry.get('inactive'):
        return None, 'This file is never loaded, so there\'s nothing to move. You can leave it alone.'
    chord = _chord_from_raw(entry.get('raw_key') or '')
    if chord is None:
        return None, 'Nexus hotkeys can\'t use this key. Try a letter, number, F-key or numpad key.'
    converted, why = nexus_entry_for(entry.get('action') or '')
    if converted is None:
        return None, why
    job = (entry.get('job') or '').upper()
    if job and job not in {j.upper() for j in nexus_jobs}:
        return None, (f'{job} doesn\'t use the Nexus gear framework yet, so a Nexus hotkey wouldn\'t work while '
                      f'you\'re on {job}.')
    path = entry.get('source_file') or ''
    # Check before anything is staged: saving the Nexus key and then finding the old line can't be turned off
    # would leave both keys set.
    if not hotkeys.can_disable_bind(entry):
        return None, _CANT_TURN_OFF
    return MovePlan(chord, converted, job, job or 'all jobs'), ''


def _chord_from_raw(raw: str) -> str | None:
    norm = hp.normalize_chord(raw.strip().lower().replace('$', ''))
    if norm is None:
        return None
    parts = hp.chord_parts(norm)
    return hp.make_chord(parts.modifiers, parts.key)
