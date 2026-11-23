"""G13 action catalog, Windower res/ parsers, and strict main/subjob eligibility filtering. Qt-free."""
from dataclasses import dataclass, field
import json
import os
import re

from . import item_res, paths

_RULES_CACHE = None
_ADDON_CACHE = None

_FIELD_RE = re.compile(r'([A-Za-z_]\w*)=("(?:[^"\\]|\\.)*"|-?\d+|true|false|\{[^}]*\})')
_LEVEL_PAIR_RE = re.compile(r'\[(\d+)\]\s*=\s*(\d+)')
_ROW_RE = re.compile(r'^\s*\[(\d+)\]\s*=\s*\{(.*)\},?\s*$')

_SPELL_SCHOOL_ORDER = (
    ('WhiteMagic', 'White Magic'),
    ('BlackMagic', 'Black Magic'),
    ('BlueMagic', 'Blue Magic'),
    ('SummonerPact', 'Summoning'),
    ('Ninjutsu', 'Ninjutsu'),
    ('BardSong', 'Songs'),
    ('Geomancy', 'Geomancy'),
    ('Trust', 'Trusts'),
)

_JA_GROUP_ORDER = (
    'Job Abilities',
    'Runes & Wards',
    'Stratagems',
    'Corsair Rolls',
    'Quick Draw',
    'Dancer Steps & Flourishes',
    'Waltzes & Sambas',
    'Pet Commands',
    'Blood Pacts: Rage',
    'Blood Pacts: Ward',
)


@dataclass(frozen=True)
class ActionSpec:
    command: str
    args: tuple[str, ...]
    label: str
    title: str
    description: str
    tag: str
    default_target: str = ''
    supports_target: bool = False
    supports_multibox: bool = True
    addon_status: str = ''
    addon_installed: bool = True
    target_character: str = ''
    search_text: str = field(default='', repr=False)


@dataclass(frozen=True)
class ActionSubgroup:
    id: str
    title: str
    items: tuple[ActionSpec, ...]
    badge: str = ''


@dataclass(frozen=True)
class ActionCategory:
    id: str
    title: str
    subgroups: tuple[ActionSubgroup, ...]


@dataclass(frozen=True)
class SpellEntry:
    id: int
    name: str
    spell_type: str
    targets: int
    prefix: str
    levels: dict[int, int]


@dataclass(frozen=True)
class AbilityEntry:
    id: int
    name: str
    ability_type: str
    targets: int
    prefix: str


@dataclass(frozen=True)
class WeaponSkillEntry:
    id: int
    name: str
    skill: int
    prefix: str
    targets: int


def load_rules() -> dict:
    """Cached FFXI job eligibility rules shipped under resources/job_action_rules.json."""
    global _RULES_CACHE
    if _RULES_CACHE is None:
        with open(paths.resource_path('job_action_rules.json'), 'r', encoding='utf-8') as handle:
            _RULES_CACHE = json.load(handle)
    return _RULES_CACHE


def load_addon_catalog() -> dict:
    """Cached Contract §11 Windower addon operation catalog shipped under resources/addon_commands.json."""
    global _ADDON_CACHE
    if _ADDON_CACHE is None:
        with open(paths.resource_path('addon_commands.json'), 'r', encoding='utf-8') as handle:
            _ADDON_CACHE = json.load(handle)
    return _ADDON_CACHE


def addon_operation_info(op_id: str) -> dict | None:
    """Look up plain-language metadata for one Contract §11 addon operation ID."""
    if not op_id:
        return None
    for addon in load_addon_catalog().get('addons', ()):
        for op in addon.get('operations', ()):
            if op.get('op_id') == op_id:
                return {
                    'addon_name': addon['name'],
                    'folder': addon['folder'],
                    'op_id': op_id,
                    'title': op['title'],
                    'label': op['label'],
                    'desc': op['desc'],
                }
    return None


def installed_addons(windower_dir: str) -> set[str]:
    """Lowercase directory names under `<windower_dir>/addons/`."""
    addons_dir = os.path.join(windower_dir or '', 'addons')
    if not os.path.isdir(addons_dir):
        return set()
    try:
        return {
            entry.name.lower()
            for entry in os.scandir(addons_dir)
            if entry.is_dir() and not entry.name.startswith('.')
        }
    except OSError:
        return set()


def _unescape(text: str) -> str:
    return item_res._unescape(text)


def _parse_row_fields(body: str) -> dict:
    fields = {}
    for key, raw in _FIELD_RE.findall(body):
        if raw.startswith('"'):
            fields[key] = _unescape(raw[1:-1])
        elif raw.startswith('{'):
            fields[key] = raw
        elif raw in ('true', 'false'):
            fields[key] = (raw == 'true')
        else:
            fields[key] = int(raw)
    return fields


def _parse_res_rows(path: str | None) -> list[tuple[int, dict]]:
    if not path:
        return []
    rows = []
    try:
        with open(path, 'r', encoding='utf-8', errors='replace') as handle:
            for line in handle:
                match = _ROW_RE.match(line)
                if match:
                    rows.append((int(match.group(1)), _parse_row_fields(match.group(2))))
    except OSError:
        return []
    return rows


def load_spells(windower_dir: str) -> tuple[SpellEntry, ...]:
    """Parse Windower `res/spells.lua` into SpellEntry records (cached by file mtime)."""
    def build(path):
        out = []
        for row_id, data in _parse_res_rows(path):
            name = data.get('en')
            if not name:
                continue
            raw_levels = data.get('levels', '')
            levels = {int(jid): int(lvl) for jid, lvl in _LEVEL_PAIR_RE.findall(raw_levels)} if raw_levels else {}
            if not levels:
                continue
            out.append(SpellEntry(
                id=data.get('id', row_id),
                name=name,
                spell_type=data.get('type', ''),
                targets=int(data.get('targets', 1)),
                prefix=data.get('prefix', '/magic'),
                levels=levels,
            ))
        out.sort(key=lambda s: (s.name.casefold(), s.id))
        return tuple(out)

    return item_res.cached('g13_spells', windower_dir or '', 'spells.lua', build)


def load_job_abilities(windower_dir: str) -> tuple[AbilityEntry, ...]:
    """Parse Windower `res/job_abilities.lua` into AbilityEntry records (cached by file mtime)."""
    def build(path):
        out = []
        for row_id, data in _parse_res_rows(path):
            name = data.get('en')
            if not name:
                continue
            out.append(AbilityEntry(
                id=data.get('id', row_id),
                name=name,
                ability_type=data.get('type', ''),
                targets=int(data.get('targets', 1)),
                prefix=data.get('prefix', '/jobability'),
            ))
        out.sort(key=lambda a: (a.name.casefold(), a.id))
        return tuple(out)

    return item_res.cached('g13_job_abilities', windower_dir or '', 'job_abilities.lua', build)


def load_weapon_skills(windower_dir: str) -> tuple[WeaponSkillEntry, ...]:
    """Parse player weapon skills from Windower `res/weapon_skills.lua` (cached by file mtime)."""
    def build(path):
        out = []
        for row_id, data in _parse_res_rows(path):
            name = data.get('en')
            skill = int(data.get('skill', 0))
            if not name or not skill or data.get('prefix') != '/weaponskill':
                continue
            out.append(WeaponSkillEntry(
                id=data.get('id', row_id),
                name=name,
                skill=skill,
                prefix='/weaponskill',
                targets=int(data.get('targets', 32)),
            ))
        out.sort(key=lambda w: (w.name.casefold(), w.id))
        return tuple(out)

    return item_res.cached('g13_weapon_skills', windower_dir or '', 'weapon_skills.lua', build)


def default_target_for_row(command: str, targets: int) -> str:
    """Choose a sensible FFXI macro target from Windower's targets bitmask."""
    if command == 'item' or targets == 1:
        return '<me>'
    if targets == 32:
        return '<t>'
    if targets & 4:
        return '<stpc>'
    if targets & 32:
        return '<t>'
    return '<me>'


def _active_jobs(rules: dict, *, main_job: str, sub_job: str, main_level: int, sub_level: int | None,
                 scope: str) -> list[tuple[str, int, int, bool]]:
    """[(job_code, job_id, effective_level, is_main)] for the selected scope."""
    if scope == 'shared':
        return []
    job_ids = rules.get('job_ids', {})
    jobs = []
    main = (main_job or '').strip().upper()
    if main in job_ids:
        jobs.append((main, job_ids[main], max(1, int(main_level or 99)), True))
    if scope == 'sub':
        sub = (sub_job or '').strip().upper()
        if sub and sub != main and sub in job_ids:
            eff_sub = max(1, int(sub_level if sub_level is not None else max(1, (main_level or 99) // 2)))
            jobs.append((sub, job_ids[sub], eff_sub, False))
    return jobs


def _spell_level_match(required: int, level: int, is_main: bool) -> bool:
    if required <= 99:
        return level >= required
    # Windower encodes Job Point gift spells (e.g. 100 JP, 550 JP, 1200 JP) as levels > 99.
    return is_main and level >= 99


def _spell_requirement_text(spell: SpellEntry, active: list[tuple[str, int, int, bool]]) -> str:
    parts = []
    for code, jid, lvl, is_main in active:
        req = spell.levels.get(jid)
        if req is not None and _spell_level_match(req, lvl, is_main):
            if req > 99:
                parts.append(f'{code} 99 ({req} JP)')
            else:
                parts.append(f'{code} Lv {req}' + ('' if is_main else ' (Sub)'))
    return ' / '.join(parts)


def _ability_rule(entry: AbilityEntry, rules: dict) -> tuple[str, int, bool, str] | None:
    if entry.id in set(rules.get('excluded_ja_ids', ())):
        return None
    if entry.ability_type in ('JobAbility', 'PetCommand'):
        rule = rules.get('ja_rules', {}).get(entry.name)
        if not rule:
            return None
        return rule['job'], int(rule['lvl']), bool(rule.get('main_only', False)), rule.get('group', 'Job Abilities')
    tdef = rules.get('ja_type_defaults', {}).get(entry.ability_type)
    if not tdef:
        return None
    override = (tdef.get('overrides') or {}).get(entry.name, {})
    lvl = int(override.get('lvl', tdef.get('lvl', 1)))
    main_only = bool(override.get('main_only', tdef.get('main_only', False)))
    return tdef['job'], lvl, main_only, tdef['group']


def _ability_eligible(rule: tuple[str, int, bool, str], active: list[tuple[str, int, int, bool]]) -> str | None:
    job, min_lvl, main_only, _group = rule
    for code, _jid, lvl, is_main in active:
        if code == job and lvl >= min_lvl and (not main_only or is_main):
            scope_note = 'Main only' if main_only else ('Main' if is_main else 'Sub-eligible')
            return f'{code} Lv {min_lvl} ({scope_note})'
    return None


def _ws_eligible(ws: WeaponSkillEntry, active: list[tuple[str, int, int, bool]], rules: dict) -> bool:
    if not active:
        return False
    job_weapons = rules.get('job_weapons', {})
    usable_skills = {skill for code, _jid, _lvl, _m in active for skill in job_weapons.get(code, ())}
    if ws.skill not in usable_skills:
        return False
    exclusive = rules.get('ws_exclusive_jobs', {}).get(ws.name)
    if exclusive is not None:
        return any(code in exclusive for code, _jid, _lvl, _m in active)
    return True


def _spec(command: str, args: tuple[str, ...], label: str, title: str, description: str, tag: str, *,
          default_target: str = '', supports_target: bool = False, supports_multibox: bool = True,
          addon_status: str = '', addon_installed: bool = True, target_character: str = '',
          extra_search: str = '') -> ActionSpec:
    search = ' '.join(p for p in (title, label, description, command, *args, tag, extra_search) if p).casefold()
    return ActionSpec(
        command=command,
        args=args,
        label=label,
        title=title,
        description=description,
        tag=tag,
        default_target=default_target,
        supports_target=supports_target,
        supports_multibox=supports_multibox,
        addon_status=addon_status,
        addon_installed=addon_installed,
        target_character=target_character,
        search_text=search,
    )


def _build_gearswap_controls(active: list[tuple[str, int, int, bool]]) -> ActionCategory:
    modes = ActionSubgroup(
        id='gs:modes',
        title='Modes',
        items=(
            _spec('ps.cycle', ('Idle',), 'Cycle Idle', 'Cycle Idle Mode',
                  'Switches to your next Idle gear set.', 'ps.cycle'),
            _spec('ps.cycle', ('Offense',), 'Cycle TP', 'Cycle Engaged Mode',
                  'Switches to your next engaged melee gear set.', 'ps.cycle'),
            _spec('ps.cycle', ('WS',), 'Cycle WS', 'Cycle Weapon Skill Mode',
                  'Switches to your next Weapon Skill gear set.', 'ps.cycle'),
            _spec('ps.cycle', ('Casting',), 'Cycle Cast', 'Cycle Casting Mode',
                  'Switches to your next spellcasting gear set.', 'ps.cycle'),
        ),
    )
    locks = ActionSubgroup(
        id='gs:locks',
        title='Locks & Weapons',
        items=(
            _spec('ps.lock', ('Defense',), 'Defense Lock', 'Toggle Defense Lock',
                  'Turns Defense Lock on or off to keep your defensive gear equipped.', 'ps.lock'),
            _spec('ps.lock', ('Weapon',), 'Weapon Lock', 'Toggle Weapon Lock',
                  'Turns Weapon Lock on or off so actions do not swap weapons.', 'ps.lock'),
            _spec('ps.weapon', ('next',), 'Weapon Set', 'Next Weapon Set',
                  'Switches to the next Weapon Set in your profile.', 'ps.weapon'),
        ),
    )
    protections = ActionSubgroup(
        id='gs:protections',
        title='Protections & Reactions',
        items=(
            _spec('ps.toggle', ('reactions',), 'Item React', 'Toggle Item Reactions',
                  'Turns automatic debuff remedies (Holy Water, Remedy, Echo Drops) on or off for this session.',
                  'ps.toggle'),
            _spec('ps.status', (), 'PS Status', 'Show PlayerSystem Status',
                  'Prints your current modes, locks, and profile status in chat.', 'ps.status'),
            _spec('ps.help', (), 'PS Help', 'Show PlayerSystem Help',
                  'Prints a summary of GearSwap framework commands in chat.', 'ps.help'),
        ),
    )
    subgroups = [modes, locks, protections]
    active_codes = {code for code, _jid, _lvl, _m in active}
    special_items = []
    if 'RUN' in active_codes:
        special_items.extend([
            _spec('run.rune.apply', (), 'Use Rune', 'Use Selected Rune (RUN)',
                  'Applies the elemental rune you currently have queued.', 'run.rune.apply'),
            _spec('run.rune.select', ('next',), 'Next Rune', 'Cycle Rune Element (RUN)',
                  'Cycles through the eight elemental runes (Ignis to Tenebrae).', 'run.rune.select'),
            *(
                _spec('run.rune.use', (rune,), rune, f'{rune} Rune (RUN)',
                      f'Uses the {rune} elemental rune directly.', 'run.rune.use')
                for rune in ('Ignis', 'Gelus', 'Flabra', 'Tellus', 'Sulpor', 'Unda', 'Lux', 'Tenebrae')
            ),
        ])
    if 'SCH' in active_codes:
        special_items.extend([
            _spec('ps.scholar', ('light',), 'Light Arts', 'Switch to Light Arts (SCH)',
                  'Switches to Light Arts for white magic and healing.', 'ps.scholar'),
            _spec('ps.scholar', ('dark',), 'Dark Arts', 'Switch to Dark Arts (SCH)',
                  'Switches to Dark Arts for black magic and enfeebling.', 'ps.scholar'),
        ])
    if special_items:
        subgroups.append(ActionSubgroup(id='gs:specials', title='Job Specials', items=tuple(special_items)))
    return ActionCategory(id='cat:gs', title='GearSwap Controls', subgroups=tuple(subgroups))


def build_action_tree(
    windower_dir: str,
    *,
    main_job: str,
    sub_job: str = '',
    main_level: int = 99,
    sub_level: int | None = None,
    scope: str = 'all',
    installed_addons_only: bool = False,
    supported_addon_ops: set[str] | None = None,
    character_name: str = '',
) -> list[ActionCategory]:
    """Build the collapsed-by-default nested action tree filtered strictly to the active job & scope."""
    rules = load_rules()
    active = _active_jobs(
        rules,
        main_job=main_job,
        sub_job=sub_job,
        main_level=main_level,
        sub_level=sub_level,
        scope=scope,
    )
    categories: list[ActionCategory] = [_build_gearswap_controls(active)]

    if scope != 'shared' and active:
        # 2. Spells
        spells = load_spells(windower_dir)
        by_school: dict[str, list[ActionSpec]] = {}
        for spell in spells:
            req_text = _spell_requirement_text(spell, active)
            if not req_text:
                continue
            tgt = default_target_for_row('ma', spell.targets)
            by_school.setdefault(spell.spell_type, []).append(
                _spec(
                    'ma',
                    (spell.name,),
                    spell.name,
                    spell.name,
                    f'{req_text} · Default {tgt}',
                    '/ma',
                    default_target=tgt,
                    supports_target=True,
                    extra_search=spell.spell_type,
                )
            )
        spell_subs = tuple(
            ActionSubgroup(id=f'sp:{raw_type}', title=label, items=tuple(by_school[raw_type]))
            for raw_type, label in _SPELL_SCHOOL_ORDER
            if by_school.get(raw_type)
        )
        if spell_subs:
            categories.append(ActionCategory(id='cat:spells', title='Spells', subgroups=spell_subs))

        # 3. Job Abilities
        abilities = load_job_abilities(windower_dir)
        by_ja_group: dict[str, list[ActionSpec]] = {}
        for ab in abilities:
            rule = _ability_rule(ab, rules)
            if not rule:
                continue
            elig_text = _ability_eligible(rule, active)
            if not elig_text:
                continue
            cmd = 'pet' if ab.prefix == '/pet' else 'ja'
            tgt = default_target_for_row(cmd, ab.targets)
            group = rule[3]
            by_ja_group.setdefault(group, []).append(
                _spec(
                    cmd,
                    (ab.name,),
                    ab.name,
                    ab.name,
                    f'{elig_text} · Default {tgt}',
                    f'/{cmd}',
                    default_target=tgt,
                    supports_target=True,
                    extra_search=group,
                )
            )
        ja_subs = tuple(
            ActionSubgroup(id=f'ja:{group}', title=group, items=tuple(by_ja_group[group]))
            for group in _JA_GROUP_ORDER
            if by_ja_group.get(group)
        )
        if ja_subs:
            categories.append(ActionCategory(id='cat:ja', title='Job Abilities', subgroups=ja_subs))

        # 4. Weapon Skills
        skill_names = rules.get('skill_names', {})
        by_ws_skill: dict[str, list[ActionSpec]] = {}
        for ws in load_weapon_skills(windower_dir):
            if not _ws_eligible(ws, active, rules):
                continue
            sname = skill_names.get(str(ws.skill), f'Skill {ws.skill}')
            excl = rules.get('ws_exclusive_jobs', {}).get(ws.name)
            excl_note = f' ({",".join(excl)} exclusive)' if excl else ''
            by_ws_skill.setdefault(sname, []).append(
                _spec(
                    'ws',
                    (ws.name,),
                    ws.name,
                    ws.name,
                    f'{sname} Weapon Skill{excl_note} · Default <t>',
                    '/ws',
                    default_target='<t>',
                    supports_target=True,
                    extra_search=sname,
                )
            )
        ws_subs = tuple(
            ActionSubgroup(id=f'ws:{sname}', title=sname, items=tuple(by_ws_skill[sname]))
            for sname in skill_names.values()
            if by_ws_skill.get(sname)
        )
        if ws_subs:
            categories.append(ActionCategory(id='cat:ws', title='Weapon Skills', subgroups=ws_subs))

    # 5. Items
    by_item_grp: dict[str, list[ActionSpec]] = {}
    for item in rules.get('curated_items', ()):
        grp = item['group']
        by_item_grp.setdefault(grp, []).append(
            _spec(
                'item',
                (item['name'],),
                item.get('label', item['name']),
                item['name'],
                item.get('desc', ''),
                '/item',
                default_target=item.get('target', '<me>'),
                supports_target=True,
                extra_search=grp,
            )
        )
    item_subs = tuple(
        ActionSubgroup(id=f'item:{grp}', title=grp, items=tuple(items))
        for grp, items in by_item_grp.items()
        if items
    )
    if item_subs:
        categories.append(ActionCategory(id='cat:items', title='Items', subgroups=item_subs))

    # 6. Party & Multibox
    follow_target = character_name if re.match(r'^[A-Za-z]{3,15}$', character_name or '') else 'Mainchar'
    categories.append(
        ActionCategory(
            id='cat:party',
            title='Party & Multibox',
            subgroups=(
                ActionSubgroup(
                    id='party:follow',
                    title='Follow Commands',
                    items=(
                        _spec(
                            'follow',
                            (follow_target,),
                            f'Alts Follow {follow_target}',
                            f'Alts Follow {follow_target}',
                            f'Tells all of your other online characters to follow {follow_target}.',
                            'send @others',
                            target_character='@others',
                        ),
                        _spec(
                            'follow',
                            (follow_target,),
                            f'Follow {follow_target}',
                            f'Follow {follow_target}',
                            f'Makes this character follow {follow_target}.',
                            '/follow',
                        ),
                    ),
                ),
            ),
        )
    )

    # 7. Addons -> <Addon Name> -> <Manifest-Declared Contract §11 Operation>
    installed = installed_addons(windower_dir)
    supported_ops = {str(op) for op in (supported_addon_ops or ()) if isinstance(op, str) and op}
    addon_subs = []
    if supported_ops:
        catalog = load_addon_catalog().get('addons', ())
        catalog_by_folder = {addon['folder'].lower(): addon for addon in catalog}
        grouped_ops: dict[str, tuple[str, list[ActionSpec]]] = {}
        seen_ids: set[str] = set()

        for addon in catalog:
            folder = addon['folder'].lower()
            is_inst = folder in installed
            if installed_addons_only and not is_inst:
                continue
            ops: list[ActionSpec] = []
            for op in addon.get('operations', ()):
                op_id = op['op_id']
                if op_id not in supported_ops:
                    continue
                seen_ids.add(op_id)
                ops.append(
                    _spec(
                        'addon',
                        (op_id,),
                        op['label'],
                        op['title'],
                        op['desc'],
                        'addon' if is_inst else 'not installed',
                        supports_target=False,
                        supports_multibox=False,
                        addon_status='supported',
                        addon_installed=is_inst,
                        extra_search=f"{addon['name']} {op_id}",
                    )
                )
            if ops:
                grouped_ops[folder] = (addon['name'], ops)

        for op_id in sorted(supported_ops - seen_ids):
            folder = op_id.split('.', 1)[0].lower()
            is_inst = folder in installed
            if installed_addons_only and not is_inst:
                continue
            catalog_entry = catalog_by_folder.get(folder)
            addon_name = catalog_entry['name'] if catalog_entry else folder.title()
            parts = [part.replace('_', ' ').title() for part in op_id.split('.')[1:]]
            readable = ' '.join(parts) or addon_name
            label = readable[:18].strip() or addon_name[:18]
            spec = _spec(
                'addon',
                (op_id,),
                label,
                readable,
                f'Runs the {addon_name} addon action declared by your GearSwap framework.',
                'addon' if is_inst else 'not installed',
                supports_target=False,
                supports_multibox=False,
                addon_status='supported',
                addon_installed=is_inst,
                extra_search=f'{addon_name} {op_id}',
            )
            grouped_ops.setdefault(folder, (addon_name, []))[1].append(spec)

        for folder in sorted(grouped_ops, key=lambda f: grouped_ops[f][0].casefold()):
            addon_name, ops = grouped_ops[folder]
            is_inst = folder in installed
            addon_subs.append(
                ActionSubgroup(
                    id=f'addon:{addon_name}',
                    title=addon_name,
                    badge='' if is_inst else 'not installed',
                    items=tuple(ops),
                )
            )
    if addon_subs:
        categories.append(ActionCategory(id='cat:addons', title='Addons', subgroups=tuple(addon_subs)))

    return categories


def filter_action_tree(categories: list[ActionCategory], query: str) -> list[ActionCategory]:
    """Filter categories/subgroups/items case-insensitively across all search tokens."""
    needle = (query or '').strip().casefold()
    if not needle:
        return categories
    terms = needle.split()
    out = []
    for cat in categories:
        cat_match = all(t in cat.title.casefold() for t in terms)
        filtered_subs = []
        for sub in cat.subgroups:
            sub_hay = f'{cat.title} {sub.title}'.casefold()
            if cat_match or all(t in sub_hay for t in terms):
                filtered_subs.append(sub)
                continue
            matched = tuple(
                item for item in sub.items
                if all(t in f'{sub_hay} {item.search_text}' for t in terms)
            )
            if matched:
                filtered_subs.append(ActionSubgroup(id=sub.id, title=sub.title, items=matched, badge=sub.badge))
        if filtered_subs:
            out.append(ActionCategory(id=cat.id, title=cat.title, subgroups=tuple(filtered_subs)))
    return out


def check_action_eligibility(
    action: dict | None,
    windower_dir: str,
    *,
    main_job: str,
    sub_job: str = '',
    main_level: int = 99,
    sub_level: int | None = None,
    supported_addon_ops: set[str] | None = None,
) -> tuple[bool, str]:
    """Check whether a Controls.lua action entry is valid on the active main/subjob combo."""
    if not action or action.get('remove'):
        return True, ''
    cmd = action.get('command', '')
    target_char = action.get('target_character')
    if target_char and target_char != '@all' and cmd != 'addon':
        return True, ''
    args = action.get('args') or ()
    rules = load_rules()
    active = _active_jobs(
        rules,
        main_job=main_job,
        sub_job=sub_job,
        main_level=main_level,
        sub_level=sub_level,
        scope='sub',
    )
    active_codes = {code for code, _jid, _lvl, _m in active}
    main = (main_job or '').strip().upper()
    combo = f'{main}/{sub_job.upper()}' if sub_job else main

    if cmd == 'ma' and args:
        target = args[0].casefold()
        spell = next((s for s in load_spells(windower_dir) if s.name.casefold() == target), None)
        if spell is None:
            return True, ''
        if not _spell_requirement_text(spell, active):
            return False, f'{spell.name} is not usable on {combo}.'
        return True, ''

    if cmd in ('ja', 'pet') and args:
        target = args[0].casefold()
        ab = next((a for a in load_job_abilities(windower_dir) if a.name.casefold() == target), None)
        if ab is None:
            return True, ''
        rule = _ability_rule(ab, rules)
        if rule and not _ability_eligible(rule, active):
            return False, f'{ab.name} is not usable on {combo}.'
        return True, ''

    if cmd == 'ws' and args:
        target = args[0].casefold()
        ws = next((w for w in load_weapon_skills(windower_dir) if w.name.casefold() == target), None)
        if ws is None:
            return True, ''
        if not _ws_eligible(ws, active, rules):
            return False, f'{ws.name} is not usable on {combo}.'
        return True, ''

    if cmd.startswith('run.') and 'RUN' not in active_codes:
        return False, 'Rune controls require RUN.'
    if cmd == 'ps.scholar' and 'SCH' not in active_codes:
        return False, 'Scholar controls require SCH.'
    if cmd == 'addon':
        if target_char:
            return False, 'Addon keys run on this character only.'
        op_id = args[0] if args else ''
        if not supported_addon_ops or op_id not in supported_addon_ops:
            return False, 'Not supported by the installed GearSwap framework.'
    return True, ''
