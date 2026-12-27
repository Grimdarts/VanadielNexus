"""Game actions a player can put on a hotkey (LC-47 redesign, slice H5; S41/S42 parity). Qt-free.

The Hotkeys page searches this list ("From the game") and the Add action… dialog picks from it. It is built from
Windower's res files through the G13 parsers (`core/g13_actions.py`), so names are spelled the way the game spells
them. Every entry becomes an ordinary Hotkeys.lua entry (`ma` / `ja` / `ws` / `pet` / `item` with a target, or a
framework command supported by `Hotkeys.lua`); `hotkey_profile.validate_entry` still has the last word before a save.
"""
from dataclasses import dataclass
import re

from . import action_addons, controls_edit, framework_read, g13_actions, hotkey_profile as hp, item_res

KINDS = (('ma', 'Spell'), ('ja', 'Job ability'), ('ws', 'Weapon skill'), ('pet', 'Pet command'), ('item', 'Item'))
KIND_WORDS = dict(KINDS)
_ORDER = {command: i for i, (command, _word) in enumerate(KINDS)}

# Targets offered in Add action…, in the order a player thinks of them.
TARGET_CHOICES = ('<t>', '<me>', '<bt>', '<st>', '<stpc>', '<stpt>', '<stal>', '<stnpc>')
_CHAR_RE = re.compile(r'^[A-Za-z]{3,15}$')


def target_words(target: str) -> str:
    return hp._TARGET_WORDS.get(target, target)


@dataclass(frozen=True)
class GameAction:
    command: str                      # ma / ja / ws / pet / item / ps.* / run.rune.* / follow / addon
    name: str                         # as the game spells it (or plain action title for framework actions)
    target: str                       # the usual target, e.g. <t> (empty for framework commands)
    jobs: frozenset = frozenset()     # job codes that can use it (empty = any job, e.g. items)
    detail: str = ''                  # plain line: which jobs, at what level
    args: tuple = ()                  # explicit args for framework commands (e.g. ('Ignis',), ('Weapon', 'Sword'))
    kind_label: str = ''              # display kind for non-game commands (e.g. 'Rune shortcut', 'Job mode')

    @property
    def kind(self) -> str:
        return self.kind_label or KIND_WORDS.get(self.command, 'Framework action')

    def entry(self, target: str = '') -> hp.HotkeyEntry:
        if self.command in ('ps.siphon', 'ps.maneuver', 'run.rune.cycle', 'run.rune.apply', 'ps.status', 'ps.help'):
            return hp.HotkeyEntry(self.command)
        if self.args:
            return hp.HotkeyEntry(self.command, tuple(self.args))
        if self.command in ('ps.unpack', 'ps.enchant', 'follow'):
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


def framework_hotkey_actions(
    windower_dir: str,
    *,
    features=(),
    mode_order: dict | None = None,
    enchant_items=(),
    unpack_items=(),
    character_name: str = '',
    main_job: str = '',
) -> tuple[GameAction, ...]:
    """G13 framework actions that Hotkeys.lua can validate and dispatch."""
    feats = frozenset(features or ())
    out: list[GameAction] = []
    seen_ids: set[str] = set()

    def add(action: GameAction) -> None:
        entry = action.entry()
        if hp.validate_entry(entry):
            return
        ident = hp.describe(entry).id
        if ident not in seen_ids:
            seen_ids.add(ident)
            out.append(action)

    # 1. Runes (RUN main & /RUN subjob) — S41: offered whenever the framework supports runes, without guessing Job
    if g13_actions.rune_hotkey_available(windower_dir, main_job):
        add(GameAction('run.rune.cycle', g13_actions.RUNE_CYCLE_TITLE, '', frozenset(),
                       'RUN or /RUN · steps to the next rune element', (), 'Rune shortcut'))
        add(GameAction('run.rune.apply', g13_actions.RUNE_APPLY_TITLE, '', frozenset(),
                       'RUN or /RUN · uses the rune selected by Next rune', (), 'Rune shortcut'))
        for rune in g13_actions._RUNES:
            elem = g13_actions._RUNE_ELEMENTS[rune]
            add(GameAction('run.rune.use', f'Use {rune} rune', '', frozenset(),
                           f'RUN or /RUN · {elem} rune', (rune,), 'Rune shortcut'))
            add(GameAction('run.rune.select', f'Select {rune} rune', '', frozenset(),
                           f'RUN or /RUN · pick {elem} rune without casting', (rune,), 'Rune shortcut'))

    for group in g13_actions.gearswap_common_groups(feats):
        for spec in group.items:
            add(GameAction(spec.command, spec.title, '', detail=spec.description, args=spec.args,
                           kind_label=group.title))
    for spec in g13_actions.scholar_specs('SCH or /SCH'):
        add(GameAction(spec.command, spec.title, '', detail=spec.description, args=spec.args,
                       kind_label='Scholar Arts'))

    # 2. Job modes from the profile's mode_order (`ps.mode <Mode>` / `ps.mode <Mode> <Value>`)
    for spec in g13_actions._job_mode_specs(mode_order):
        add(GameAction(spec.command, spec.title, '', frozenset({main_job.upper()}) if main_job else frozenset(),
                       spec.description, spec.args, 'Job mode'))

    # 3. Enchanted items (`ps.enchant <item>`)
    if 'enchantment' in feats:
        for spec in g13_actions._enchant_specs(enchant_items):
            add(GameAction(spec.command, spec.args[0], '', frozenset(),
                           spec.description, spec.args, 'Enchanted item'))

    # 4. Unpack containers (`ps.unpack <item>`)
    if 'unpack' in feats:
        for name in unpack_items or ():
            if g13_actions.unpack_item_valid(name):
                add(GameAction('ps.unpack', name, '', frozenset(),
                               g13_actions.unpack_description(name), (name,), 'Unpack'))

    # 5. One-shot job shortcuts (DNC, COR, BST, SMN, NIN)
    if 'dnc' in feats:
        add(GameAction('ps.step', 'Main Step (DNC)', '', frozenset(),
                       'DNC or /DNC · uses your Main Step on your target', ('main',), 'Dancer step'))
        add(GameAction('ps.step', 'Alt Step (DNC)', '', frozenset(),
                       'DNC or /DNC · uses your Alt Step on your target', ('alt',), 'Dancer step'))
        for step in g13_actions._STEPS:
            add(GameAction('ps.step', f'{step} (DNC)', '', frozenset(),
                           f'DNC or /DNC · uses {step} on your target', (step,), 'Dancer step'))
    if 'cor' in feats:
        add(GameAction('ps.qd', 'Main Quick Draw (COR)', '', frozenset({'COR'}),
                       'COR · uses your Main Quick Draw element', ('main',), 'Quick Draw'))
        add(GameAction('ps.qd', 'Alt Quick Draw (COR)', '', frozenset({'COR'}),
                       'COR · uses your Alternate Quick Draw element', ('alt',), 'Quick Draw'))
        for shot in g13_actions._QD_SHOTS:
            add(GameAction('ps.qd', f'{shot} Shot (COR)', '', frozenset({'COR'}),
                           f'COR · uses {shot} Shot on your target', (shot,), 'Quick Draw'))
    if 'bst' in feats:
        for arg, label, words in g13_actions._READY_FAMILIES:
            add(GameAction('ps.ready', f'Ready: {label} (BST)', '', frozenset({'BST'}),
                           f"BST · first ready {words} move", (arg,), 'Ready move'))
        for n in range(1, 6):
            add(GameAction('ps.ready', f'Ready move {n} (BST)', '', frozenset({'BST'}),
                           f"BST · pet Ready menu slot {n}", (str(n),), 'Ready move'))
    if 'smn' in feats:
        rules = g13_actions.load_rules()
        smn_id = (rules.get('job_ids') or {}).get('SMN')
        if smn_id:
            for pact in g13_actions._blood_pacts(windower_dir, [('SMN', smn_id, 99, True)], rules):
                if g13_actions._PACT_NAME_RE.match(str(pact)):
                    add(GameAction('ps.pact', f'{pact} (SMN)', '', frozenset({'SMN'}),
                                   'SMN · Blood Pact shortcut', (pact,), 'Blood Pact'))
        if 'smn' in framework_read.installed_features(windower_dir, min_version=(1, 2, 24)):
            add(GameAction('ps.siphon', g13_actions.SIPHON_TITLE, '', frozenset({'SMN'}),
                           'SMN · summon spirit, siphon, release', (), 'Job shortcut'))
    if 'nin' in feats:
        add(GameAction('ps.ninjutsu', 'Selected Elemental Ninjutsu (NIN)', '', frozenset({'NIN'}),
                       'NIN · best ready tier of your Elemental mode', ('selected',), 'Ninjutsu shortcut'))
        add(GameAction('ps.ninjutsu', 'Utsusemi (NIN)', '', frozenset({'NIN'}),
                       'NIN · best ready Utsusemi', ('shadows',), 'Ninjutsu shortcut'))
        for elem in g13_actions._NINJUTSU:
            add(GameAction('ps.ninjutsu', f'{elem} (NIN)', '', frozenset({'NIN'}),
                           f'NIN · best ready {elem}', (elem,), 'Ninjutsu shortcut'))
    if 'pup' in framework_read.installed_features(windower_dir, min_version=(1, 2, 26)):
        add(GameAction('ps.maneuver', g13_actions.MANEUVER_TITLE, '', frozenset({'PUP'}),
                       'PUP · refreshes the shortest active Maneuver', (), 'Job shortcut'))

    # 6. Follow character (`follow <Name>`)
    follow_target = character_name if _CHAR_RE.match(character_name or '') else ''
    if follow_target:
        add(GameAction('follow', f'Follow {follow_target}', '', frozenset(),
                       f'Makes this character follow {follow_target}', (follow_target,), 'Party'))

    if hp.addon_hotkeys_available(windower_dir):
        supported_ops = controls_edit.installed_addon_ops_support(windower_dir)
        for addon in g13_actions.load_addon_catalog()['addons']:
            for op in addon['operations']:
                op_id = op['op_id']
                if op_id not in supported_ops:
                    continue
                if op.get('requires_value'):
                    values = g13_actions.list_picked_addon_values(op_id, windower_dir, character_name=character_name)
                    choices = [(f"{op['title']}: {value}", (op_id, value)) for value in values]
                else:
                    choices = [(op['title'], (op_id,))]
                for name, args in choices:
                    add(GameAction('addon', name, '', detail=op['desc'], args=args, kind_label=addon['name']))

    return tuple(out)


def hp_safe(name: str) -> bool:
    return bool(name) and not hp._UNSAFE_ARG_RE.search(name)


def usable_by(action: GameAction, job: str) -> bool:
    return not job or not action.jobs or job.upper() in action.jobs


def search(actions, query: str, job: str = '', limit: int = 30) -> list:
    """Actions whose name (or framework detail) holds every word of `query`. With a job picked, what that job can
    use comes first; the rest still show (a sub job may use them). Names that start with the query come first."""
    words = [w for w in (query or '').casefold().split() if w]
    if not words:
        return []
    first = words[0]

    def matches(a: GameAction) -> bool:
        hay = a.name.casefold()
        if a.kind_label:
            hay = f'{hay} {a.kind_label.casefold()} {a.detail.casefold()}'
        return all(w in hay for w in words)

    found = [a for a in actions if matches(a)]
    found.sort(key=lambda a: (not usable_by(a, job), not a.name.casefold().startswith(first),
                              a.command == 'item', a.name.casefold(), _ORDER.get(a.command, 9)))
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
    if addon := action_addons.addon_needed(action):
        parts = [f'Needs {addon}']
    if action.detail:
        parts.append(action.detail)
    if action.target:
        parts.append('on ' + target_words(action.target))
    if job and not usable_by(action, job):
        parts.append(f"{job.upper()} doesn't get this (your sub job might)")
    return ' · '.join(parts)
