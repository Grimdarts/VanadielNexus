"""Game actions a player can put on a hotkey (LC-47 redesign, slice H5). Qt-free.

The Hotkeys page searches this list ("From the game") and the Add action… dialog picks from it. It is built from
Windower's res files through the G13 parsers (`core/g13_actions.py`), so names are spelled the way the game spells
them. Every entry becomes an ordinary Hotkeys.lua entry (`ma` / `ja` / `ws` / `pet` / `item` with a target), which
framework 1.2.2+ already dispatches; `hotkey_profile.validate_entry` still has the last word before a save.
"""
from dataclasses import dataclass

from . import g13_actions, hotkey_profile as hp, item_res

KINDS = (('ma', 'Spell'), ('ja', 'Job ability'), ('ws', 'Weapon skill'), ('pet', 'Pet command'), ('item', 'Item'))
KIND_WORDS = dict(KINDS)
_ORDER = {command: i for i, (command, _word) in enumerate(KINDS)}

# Targets offered in Add action…, in the order a player thinks of them.
TARGET_CHOICES = ('<t>', '<me>', '<bt>', '<st>', '<stpc>', '<stpt>', '<stal>', '<stnpc>')


def target_words(target: str) -> str:
    return hp._TARGET_WORDS.get(target, target)


@dataclass(frozen=True)
class GameAction:
    command: str                      # ma / ja / ws / pet / item
    name: str                         # as the game spells it
    target: str                       # the usual target, e.g. <t>
    jobs: frozenset = frozenset()     # job codes that can use it (empty = any job, e.g. items)
    detail: str = ''                  # plain line: which jobs, at what level

    @property
    def kind(self) -> str:
        return KIND_WORDS[self.command]

    def entry(self, target: str = '') -> hp.HotkeyEntry:
        if self.command in ('ps.siphon', 'ps.maneuver', 'run.rune.cycle', 'run.rune.apply'):
            return hp.HotkeyEntry(self.command)
        if self.command == 'ps.unpack':
            return hp.HotkeyEntry(self.command, (self.name,))
        return hp.HotkeyEntry(self.command, (self.name, target or self.target))


_CACHE = {}


def _job_codes(rules) -> dict:
    return {jid: code for code, jid in rules.get('job_ids', {}).items()}


def _spell_detail(levels: dict, codes: dict) -> tuple[frozenset, str]:
    pairs = sorted(((lvl, codes[jid]) for jid, lvl in levels.items() if jid in codes), key=lambda p: (p[0], p[1]))
    jobs = frozenset(code for _lvl, code in pairs)
    words = [f'{code} {lvl}' if lvl <= 99 else f'{code} (job points)' for lvl, code in pairs[:5]]
    if len(pairs) > 5:
        words.append(f'+{len(pairs) - 5} more')
    return jobs, ', '.join(words)


def game_actions(windower_dir: str) -> tuple:
    """Every spell, job ability, pet command, weapon skill and usable item in this Windower's res files."""
    spells = g13_actions.load_spells(windower_dir)
    abilities = g13_actions.load_job_abilities(windower_dir)
    skills = g13_actions.load_weapon_skills(windower_dir)
    items = item_res.all_items(windower_dir) if windower_dir else {}
    key = (windower_dir, id(spells), id(abilities), id(skills), id(items))
    if key in _CACHE:
        return _CACHE[key]
    rules = g13_actions.load_rules()
    codes = _job_codes(rules)
    out = []
    for s in spells:
        jobs, detail = _spell_detail(s.levels, codes)
        if jobs:
            out.append(GameAction('ma', s.name, g13_actions.default_target_for_row('ma', s.targets), jobs, detail))
    for a in abilities:
        rule = g13_actions._ability_rule(a, rules)
        if not rule:
            continue
        job, lvl, main_only, _group = rule
        command = 'pet' if a.prefix == '/pet' else 'ja'
        detail = f'{job} {lvl}' + (' (main job only)' if main_only else '')
        out.append(GameAction(command, a.name, g13_actions.default_target_for_row(command, a.targets),
                              frozenset({job}), detail))
    skill_names = rules.get('skill_names', {})
    job_weapons = rules.get('job_weapons', {})
    exclusive = rules.get('ws_exclusive_jobs', {})
    for w in skills:
        jobs = frozenset(code for code, weapon_skills in job_weapons.items() if w.skill in weapon_skills)
        if w.name in exclusive:
            jobs &= frozenset(exclusive[w.name])
        if not jobs:
            continue
        out.append(GameAction('ws', w.name, g13_actions.default_target_for_row('ws', w.targets), jobs,
                              skill_names.get(str(w.skill), 'Weapon skill')))
    seen = set()
    for _item_id, item in sorted(items.items()):
        if item.category != 'Usable' or item.en.casefold() in seen or not hp_safe(item.en):
            continue
        if item.enl.casefold().startswith(('scroll of ', 'scroll of ')):
            continue          # spell scrolls share the spell's name; using one learns the spell, not a hotkey job
        seen.add(item.en.casefold())
        out.append(GameAction('item', item.en, '<me>'))
    result = tuple(out)
    _CACHE.clear()
    _CACHE[key] = result
    return result


def hp_safe(name: str) -> bool:
    return bool(name) and not hp._UNSAFE_ARG_RE.search(name)


def usable_by(action: GameAction, job: str) -> bool:
    return not job or not action.jobs or job.upper() in action.jobs


def search(actions, query: str, job: str = '', limit: int = 30) -> list:
    """Actions whose name holds every word of `query`. With a job picked, what that job can use comes first;
    the rest still show (a sub job may use them). Names that start with the query come before the others."""
    words = [w for w in (query or '').casefold().split() if w]
    if not words:
        return []
    first = words[0]
    found = [a for a in actions if all(w in a.name.casefold() for w in words)]
    found.sort(key=lambda a: (not usable_by(a, job), not a.name.casefold().startswith(first),
                              a.command == 'item', a.name.casefold(), _ORDER[a.command]))
    return found[:limit]


def find(actions, command: str, name: str) -> GameAction | None:
    """The game action of this kind with this name (any case), or None."""
    want = (name or '').strip().casefold()
    return next((a for a in actions if a.command == command and a.name.casefold() == want), None)


def names_for(actions, command: str) -> list:
    return sorted({a.name for a in actions if a.command == command}, key=str.casefold)


def as_hotkey_action(action: GameAction, target: str = '') -> hp.HotkeyAction:
    """Plain wording for this game action, the same wording the page gives a key already in the file."""
    return hp.describe(action.entry(target))


def plain_line(action: GameAction, job: str = '') -> str:
    """'Spell · WHM 1, RDM 3 · on your target' for a search row."""
    parts = [action.kind]
    if action.detail:
        parts.append(action.detail)
    parts.append('on ' + target_words(action.target))
    if job and not usable_by(action, job):
        parts.append(f"{job.upper()} doesn't get this (your sub job might)")
    return ' · '.join(parts)
