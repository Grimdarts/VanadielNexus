"""G13 action catalog, Windower res/ parsers, and strict main/subjob eligibility filtering. Qt-free."""
from dataclasses import dataclass, field
import json
import os
import re
import xml.etree.ElementTree as ET

from . import framework_read, item_res, paths

_RULES_CACHE = None
_ADDON_CACHE = None
_MAX_ADDON_LIST_BYTES = 512 * 1024

PICKED_ADDON_OPS = frozenset({'azuresets.load', 'homepoint.warp'})
PICKED_VALUE_RE = re.compile(r"^[A-Za-z0-9 #'_\[\]-]{1,40}$")
AZURESET_VALUE_RE = re.compile(r"^[A-Za-z0-9#'_-]{1,40}$")
FINDALL_TYPED_TEXT = '//findall '

_FIELD_RE = re.compile(r'([A-Za-z_]\w*)=("(?:[^"\\]|\\.)*"|-?\d+|true|false|\{[^}]*\})')
_LEVEL_PAIR_RE = re.compile(r'\[(\d+)\]\s*=\s*(\d+)')
_ROW_RE = re.compile(r'^\s*\[(\d+)\]\s*=\s*\{(.*)\},?\s*$')
_HOMEPOINT_KEY_RE = re.compile(r'\[\s*(?:"((?:[^"\\]|\\.)*)"|\'((?:[^\'\\]|\\.)*)\')\s*\]\s*=\s*\{')
_XML_DECL_11_RE = re.compile(r'<\?xml([^>]*?)version\s*=\s*(["\'])1\.1\2', re.IGNORECASE)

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
    requires_value: bool = False
    value_source: str = ''
    kind: str = 'controls'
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
                    'requires_value': bool(op.get('requires_value', False)),
                    'value_source': str(op.get('value_source', '')),
                    'value_label': str(op.get('value_label', '')),
                    'label_prefix': str(op.get('label_prefix', '')),
                }
    return None


def _find_addon_dir(windower_dir: str, *names: str) -> str | None:
    addons_dir = os.path.join(windower_dir or '', 'addons')
    if not os.path.isdir(addons_dir):
        return None
    wanted = {n.casefold() for n in names if n}
    try:
        for entry in os.scandir(addons_dir):
            if entry.is_dir() and entry.name.casefold() in wanted:
                return entry.path
    except OSError:
        return None
    return None


def _unescape_lua_literal(raw: str) -> str:
    return (
        raw.replace('\\\\', '\x00')
        .replace("\\'", "'")
        .replace('\\"', '"')
        .replace('\\#', '#')
        .replace('\\[', '[')
        .replace('\\]', ']')
        .replace('\x00', '\\')
    )


def read_azuresets_spellsets(windower_dir: str, *, character_name: str = '') -> list[str]:
    """Read saved AzureSets `<spellsets>` names live from `azuresets/data/settings.xml` (no cache)."""
    addon_dir = _find_addon_dir(windower_dir, 'azuresets')
    if not addon_dir:
        return []
    xml_path = os.path.join(addon_dir, 'data', 'settings.xml')
    try:
        if not os.path.isfile(xml_path) or os.path.getsize(xml_path) > _MAX_ADDON_LIST_BYTES:
            return []
        with open(xml_path, 'r', encoding='utf-8', errors='replace') as handle:
            raw = handle.read()
    except OSError:
        return []

    if '<!DOCTYPE' in raw.upper() or '<!ENTITY' in raw.upper():
        return []
    # Windower config.lua emits XML 1.1 headers, which Python's ElementTree rejects unless normalized.
    normalized = _XML_DECL_11_RE.sub(r'<?xml\1version=\g<2>1.0\g<2>', raw, count=1)
    try:
        root = ET.fromstring(normalized)
    except ET.ParseError:
        return []

    sections = []
    for child in root:
        if child.tag.casefold() == 'global':
            sections.append(child)
        elif character_name and child.tag.casefold() == character_name.casefold():
            sections.append(child)

    seen: set[str] = set()
    names: list[str] = []
    for section in sections:
        spellsets = next((c for c in section if c.tag.casefold() == 'spellsets'), None)
        if spellsets is None:
            continue
        for entry in spellsets:
            name = (entry.tag or '').strip()
            if not name or not AZURESET_VALUE_RE.match(name):
                continue
            key = name.casefold()
            if key not in seen:
                seen.add(key)
                names.append(name)
    names.sort(key=str.casefold)
    return names


def read_homepoint_destinations(windower_dir: str) -> list[str]:
    """Read Homepoints destinations live from `Homepoints/map.lua` as literal data (no cache, no Lua exec)."""
    addon_dir = _find_addon_dir(windower_dir, 'Homepoints', 'homepoint')
    if not addon_dir:
        return []
    map_path = os.path.join(addon_dir, 'map.lua')
    try:
        if not os.path.isfile(map_path) or os.path.getsize(map_path) > _MAX_ADDON_LIST_BYTES:
            return []
        with open(map_path, 'r', encoding='utf-8', errors='replace') as handle:
            raw_text = handle.read()
    except OSError:
        return []

    seen: set[str] = set()
    names: list[str] = []
    for match in _HOMEPOINT_KEY_RE.finditer(raw_text):
        raw_key = match.group(1) if match.group(1) is not None else match.group(2)
        name = _unescape_lua_literal(raw_key).strip()
        if not name or not PICKED_VALUE_RE.match(name):
            continue
        key = name.casefold()
        if key not in seen:
            seen.add(key)
            names.append(name)
    names.sort(key=str.casefold)
    return names


def list_picked_addon_values(op_id: str, windower_dir: str, *, character_name: str = '') -> list[str]:
    """Re-read the live saved list for a Contract §11 picked addon operation."""
    if op_id == 'azuresets.load':
        return read_azuresets_spellsets(windower_dir, character_name=character_name)
    if op_id == 'homepoint.warp':
        return read_homepoint_destinations(windower_dir)
    return []


def picked_addon_value_status(
    op_id: str,
    value: str,
    windower_dir: str,
    *,
    character_name: str = '',
) -> tuple[bool, list[str], str]:
    """Check whether `value` exists in the live list for `op_id`; returns `(found, live_values, reason)`."""
    values = list_picked_addon_values(op_id, windower_dir, character_name=character_name)
    needle = (value or '').strip().casefold()
    if needle and any(v.casefold() == needle for v in values):
        return True, values, ''
    if op_id == 'azuresets.load':
        return False, values, f"Saved BLU spell set '{value}' was not found in AzureSets."
    if op_id == 'homepoint.warp':
        return False, values, f"Saved Home Point '{value}' was not found in Homepoints."
    return False, values, f"Saved value '{value}' was not found."


def default_picked_label(op_id: str, value: str) -> str:
    """Default keycap label for a Contract §11 picked addon operation."""
    info = addon_operation_info(op_id)
    prefix = info['label_prefix'] if info else ''
    return f'{prefix}{value}'.strip()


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
          requires_value: bool = False, value_source: str = '', kind: str = 'controls',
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
        requires_value=requires_value,
        value_source=value_source,
        kind=kind,
        search_text=search,
    )


# Modes the fixed Modes / Protections rows already cover; a job's other mode axes come from the reader (v1.4).
_FIXED_MODES = frozenset({'Idle', 'Offense', 'WS', 'Casting', 'TH'})
_MODE_LABEL_MAX = 12
_ITEM_NAME_RE = re.compile(r"^[A-Za-z0-9 #'.()+:_-]{1,40}$")     # e.g. "Dim. Ring (Holla)"; never ; or "
_UNPACK_EXAMPLE_IDS = (5363, 6271, 6269, 6137, 5314, 5867)  # bullet pouches, quivers, toolbags


def unpack_item_valid(name: str) -> bool:
    return bool(name.strip() and _ITEM_NAME_RE.fullmatch(name))


def unpack_item_names(windower_dir: str, inventory=()) -> tuple[str, ...]:
    """Offer containers from the character's scan first, then familiar examples."""
    if not windower_dir:
        return ()
    items = item_res.all_items(windower_dir)
    owned = set()
    for row in inventory:
        item = items.get(row.get('item_id'))
        if not item or item.category != 'Usable' or not unpack_item_valid(item.en):
            continue
        name = item.en.casefold()
        if (item.id in _UNPACK_EXAMPLE_IDS or name.startswith('toolbag (')
                or name.endswith((' pouch', ' quiver', ' bolt case', ' card case'))):
            owned.add(item.en)
    examples = (item.en for item_id in _UNPACK_EXAMPLE_IDS
                if (item := items.get(item_id)) and item.category == 'Usable' and unpack_item_valid(item.en))
    return (*sorted(owned, key=str.casefold), *(name for name in examples if name not in owned))


def unpack_description(name: str) -> str:
    return f'Opens one {name} into your inventory. Needs Unpack turned on in GearSwap settings.'


def unpack_spec(name: str = '') -> ActionSpec:
    return _spec('ps.unpack', (name,) if name else (), (name or 'Unpack')[:_MODE_LABEL_MAX],
                 f'Unpack {name}' if name else 'Unpack another item…',
                 unpack_description(name or 'pouch, quiver, or toolbag'), 'ps.unpack',
                 kind='controls' if name else 'unpack_input', extra_search='ammo pouch quiver toolbag')


SIPHON_TITLE = 'Elemental Siphon (summon, siphon, release)'
SIPHON_TIP = ("Summons the spirit for today's weather or day, uses Elemental Siphon, then releases it. "
              "Needs the Elemental Siphon shortcut turned on in GearSwap settings.")


def siphon_available(windower_dir: str, main_job: str | None) -> bool:
    return (main_job or '').strip().upper() == 'SMN' and 'smn' in framework_read.installed_features(
        windower_dir, min_version=(1, 2, 24))


MANEUVER_TITLE = 'Refresh Maneuver (shortest one left)'
MANEUVER_TIP = ("Uses again the active Maneuver that has the least time left. Needs the Maneuver refresh "
                "shortcut turned on in GearSwap settings.")


def maneuver_available(windower_dir: str, main_job: str | None) -> bool:
    return (main_job or '').strip().upper() == 'PUP' and 'pup' in framework_read.installed_features(
        windower_dir, min_version=(1, 2, 26))


RUNE_CYCLE_TITLE ="Next rune (select, don't cast)"
RUNE_CYCLE_TIP = 'Steps to the next rune element. Press your Use selected rune key to use it.'
RUNE_APPLY_TITLE = 'Use selected rune'
RUNE_APPLY_TIP = 'Uses the rune you picked with Next rune.'


def rune_cycle_available(windower_dir: str, main_job: str | None, sub_job: str = '') -> bool:
    main = (main_job or '').strip().upper()
    if main == 'RUN':
        min_version = (1, 2, 25)
    elif main and sub_job.strip().upper() == 'RUN':
        min_version = (1, 2, 33)
    else:
        return False
    return 'run' in framework_read.installed_features(windower_dir, min_version=min_version)


def rune_hotkey_available(windower_dir: str, main_job: str | None = '', _sub_job: str = '') -> bool:
    """S41: Hotkeys only picks a main job (or All jobs), so /RUN players need rune actions without guessing the filter."""
    main = (main_job or '').strip().upper()
    min_version = (1, 2, 25) if main == 'RUN' else (1, 2, 33)
    return 'run' in framework_read.installed_features(windower_dir, min_version=min_version)


def _mode_words(mode: str) -> str:
    return re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', str(mode))


def _job_mode_specs(mode_order) -> tuple:
    """Contract v1.4: a cycle key per mode in the job's `mode_order`, plus a key per value (`ps mode <Mode> <Value>`)."""
    items = []
    for mode, values in (mode_order or {}).items():
        mode = str(mode)
        if mode in _FIXED_MODES or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,31}', mode):
            continue
        values = [str(v) for v in values or () if PICKED_VALUE_RE.match(str(v))]
        words = _mode_words(mode)
        if mode == 'Weapon':
            # Framework 1.2.0: one-argument `ps.mode Weapon` cycles the weapon style (`ps cycle WeaponStyle`);
            # Weapon Sets keep their own "Next Weapon Set" key.
            words = 'Weapon Style'
            items.append(_spec('ps.mode', (mode,), 'Weapon Style', 'Cycle Weapon Style',
                               f'Cycles your weapon style: {", ".join(values)}. Your Weapon Sets cycle separately.'
                               if values else 'Cycles your weapon style.', 'ps.mode', extra_search='weapon'))
            for value in values:
                items.append(_spec('ps.mode', (mode, value), value[:_MODE_LABEL_MAX], f'Weapon Style: {value}',
                                   f'Sets your weapon style to {value}.', 'ps.mode', extra_search='weapon style'))
            continue
        items.append(_spec('ps.mode', (mode,), f'{mode}'[:_MODE_LABEL_MAX], f'Cycle {words}',
                           f'Cycles {words}: {", ".join(values)}.' if values else f'Cycles {words}.', 'ps.mode'))
        for value in values:
            items.append(_spec('ps.mode', (mode, value), value[:_MODE_LABEL_MAX], f'{words}: {value}',
                               f'Sets {words} to {value}.', 'ps.mode', extra_search=words))
    return tuple(items)


def _enchant_specs(items) -> tuple:
    """Contract v1.4: one `ps enchant <item>` key per item in the closed `enchantment.allowed_items` list."""
    out = []
    for name in items or ():
        name = str(name)
        if not _ITEM_NAME_RE.match(name):
            continue
        out.append(_spec('ps.enchant', (name,), name[:_MODE_LABEL_MAX], f'Use {name}',
                         f'Equips {name}, waits until it can be used, uses it once and puts your ring back.',
                         'ps.enchant', extra_search='enchant ring warp'))
    return tuple(out)


# Contract v1.4 (Step 3): framework 1.2.0's one-shot job commands, arity {1,1}. Each is offered only when the
# installed manifest declares the job's lowercase ID and the job is active the way the runtime allows it
# (routing.lua: DNC main or sub for steps, main job for the rest).
ONE_SHOT_COMMANDS = {
    'ps.step': ('DNC', True), 'ps.rune': ('RUN', False), 'ps.qd': ('COR', False),
    'ps.ready': ('BST', False), 'ps.pact': ('SMN', False), 'ps.ninjutsu': ('NIN', False),
}   # command -> (job, also as subjob)
_RUNES = ('Ignis', 'Gelus', 'Flabra', 'Tellus', 'Sulpor', 'Unda', 'Lux', 'Tenebrae')
_RUNE_ELEMENTS = dict(zip(_RUNES, ('fire', 'ice', 'wind', 'earth', 'thunder', 'water', 'light', 'dark')))
_STEPS = ('Quickstep', 'Box Step', 'Stutter Step', 'Feather Step')
_QD_SHOTS = ('Fire', 'Ice', 'Wind', 'Earth', 'Thunder', 'Water', 'Light', 'Dark')
# (argument, key label, plain name). The runtime reads the magic accuracy family as `Debuff` (tier2.lua
# `ready_families`), so that key sends `Debuff`.
_READY_FAMILIES = (('Physical', 'Physical', 'physical'), ('MultiHit', 'Multi-hit', 'multi-hit'),
                   ('Magic', 'Magic', 'magic damage'), ('Debuff', 'Magic Acc.', 'magic accuracy (debuff)'),
                   ('PhysicalDebuff', 'Phys Debuff', 'physical debuff'), ('Support', 'Support', 'support'))
_NINJUTSU = ('Katon', 'Hyoton', 'Huton', 'Doton', 'Raiton', 'Suiton')
_PACT_NAME_RE = re.compile(r"^[A-Za-z0-9 .()?'_-]{1,40}$")     # the runtime's own pact/ready name rule


def _blood_pacts(windower_dir: str, active, rules) -> tuple:
    """Blood pact names (Rage, then Ward) the active SMN can use, from Windower's job ability resources."""
    try:
        abilities = load_job_abilities(windower_dir)
    except (OSError, ValueError):
        return ()
    out = {'BloodPactRage': [], 'BloodPactWard': []}
    for ab in abilities:
        if ab.ability_type not in out:
            continue
        rule = _ability_rule(ab, rules)
        if rule and _ability_eligible(rule, active):
            out[ab.ability_type].append(ab.name)
    return tuple(out['BloodPactRage'] + out['BloodPactWard'])


def one_shot_available(command: str, active, features) -> bool:
    """True when the installed framework runs this one-shot command for the active main/subjob."""
    job, as_sub = ONE_SHOT_COMMANDS[command]
    if job.lower() not in (features or ()):
        return False
    return any(code == job and (is_main or as_sub) for code, _jid, _lvl, is_main in active or ())


def _one_shot_subgroups(active, features, pacts=()) -> list:
    """G13 choices for the six one-shot job commands (framework 1.2.0)."""
    out = []
    if one_shot_available('ps.step', active, features):
        out.append(ActionSubgroup(id='gs:step', title='Steps (DNC)', items=(
            _spec('ps.step', ('main',), 'Main Step', 'Main Step (DNC)',
                  'Uses your Main Step (the MainStep mode) on your target.', 'ps.step', extra_search='step dnc'),
            _spec('ps.step', ('alt',), 'Alt Step', 'Alt Step (DNC)',
                  'Uses your Alt Step (the AltStep mode) on your target.', 'ps.step', extra_search='step dnc'),
            *(_spec('ps.step', (step,), step[:_MODE_LABEL_MAX], f'{step} (DNC)', f'Uses {step} on your target.',
                    'ps.step', extra_search='step dnc') for step in _STEPS),
        )))
    if one_shot_available('ps.rune', active, features):
        out.append(ActionSubgroup(id='gs:rune', title='Runes (RUN)', items=(
            _spec('ps.rune', ('apply',), 'Use Rune', 'Use Selected Rune (RUN)',
                  'Uses the rune you have selected.', 'ps.rune', extra_search='rune run'),
            *(_spec('ps.rune', (f'use {rune}',), rune, f'{rune} Rune (RUN)',
                    f'Uses the {rune} rune ({_RUNE_ELEMENTS[rune]}) now.', 'ps.rune', extra_search='rune run')
              for rune in _RUNES),
            *(_spec('ps.rune', (f'select {rune}',), f'Pick {rune}'[:_MODE_LABEL_MAX], f'Select {rune} (RUN)',
                    f'Selects the {rune} rune ({_RUNE_ELEMENTS[rune]}) for "Use Rune" without using it.',
                    'ps.rune', extra_search='rune run select') for rune in _RUNES),
        )))
    if one_shot_available('ps.qd', active, features):
        out.append(ActionSubgroup(id='gs:qd', title='Quick Draw (COR)', items=(
            _spec('ps.qd', ('main',), 'Main Shot', 'Main Quick Draw (COR)',
                  'Uses your main Quick Draw element (the MainQD mode) on your target.', 'ps.qd',
                  extra_search='quick draw shot cor'),
            _spec('ps.qd', ('alt',), 'Alt Shot', 'Alt Quick Draw (COR)',
                  'Uses your alternate Quick Draw element (the AltQD mode) on your target.', 'ps.qd',
                  extra_search='quick draw shot cor'),
            *(_spec('ps.qd', (shot,), f'{shot} Shot'[:_MODE_LABEL_MAX], f'{shot} Shot (COR)',
                    f'Uses {shot} Shot on your target.', 'ps.qd', extra_search='quick draw shot cor')
              for shot in _QD_SHOTS),
        )))
    if one_shot_available('ps.ready', active, features):
        out.append(ActionSubgroup(id='gs:ready', title='Ready (BST)', items=(
            *(_spec('ps.ready', (arg,), label, f'Ready: {label} (BST)',
                    f'Uses your pet\'s first ready {words} move.', 'ps.ready', extra_search='ready pet bst')
              for arg, label, words in _READY_FAMILIES),
            *(_spec('ps.ready', (str(n),), f'Ready {n}', f'Ready move {n} (BST)',
                    f'Uses the move in place {n} of your pet\'s Ready menu.', 'ps.ready', extra_search='ready pet bst')
              for n in range(1, 6)),
        )))
    if one_shot_available('ps.pact', active, features):
        names = [str(p) for p in pacts if _PACT_NAME_RE.match(str(p))]
        if names:
            out.append(ActionSubgroup(id='gs:pact', title='Blood Pacts (SMN)', items=tuple(
                _spec('ps.pact', (name,), name[:_MODE_LABEL_MAX], f'{name} (SMN)',
                      f'Uses {name} if your avatar can, once its recast and your MP allow.', 'ps.pact',
                      extra_search='blood pact smn avatar') for name in dict.fromkeys(names))))
    if one_shot_available('ps.ninjutsu', active, features):
        out.append(ActionSubgroup(id='gs:ninjutsu', title='Ninjutsu (NIN)', items=(
            _spec('ps.ninjutsu', ('selected',), 'Elemental', 'Selected Elemental Ninjutsu (NIN)',
                  'Casts the best ready tier of the element in your Elemental mode.', 'ps.ninjutsu',
                  extra_search='ninjutsu nin nuke'),
            _spec('ps.ninjutsu', ('shadows',), 'Shadows', 'Utsusemi (NIN)',
                  'Casts the best ready Utsusemi you know.', 'ps.ninjutsu', extra_search='ninjutsu nin utsusemi'),
            *(_spec('ps.ninjutsu', (name,), name, f'{name} (NIN)', f'Casts the best ready {name} you know.',
                    'ps.ninjutsu', extra_search='ninjutsu nin nuke') for name in _NINJUTSU),
        )))
    return out


def _build_gearswap_controls(active: list[tuple[str, int, int, bool]], features=frozenset(), mode_order=None,
                             enchant_items=(), pacts=(), unpack_items=(), *, siphon=False, rune_cycle=False,
                             maneuver=False) -> ActionCategory:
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
                  'With a Weapon Set picked, unlocks it and goes back to Default; otherwise freezes the '
                  'weapons you hold until you press it again.', 'ps.lock'),
            _spec('ps.weapon', ('next',), 'Weapon Set', 'Next Weapon Set',
                  'Steps to the next single-weapon Weapon Set that fits your subjob and locks it on, then Default, where '
                  'your sets choose weapons again.', 'ps.weapon'),
            _spec('ps.weapon', ('nextdw',), 'DW Weapon Set', 'Next DW Weapon Set',
                  'Steps to the next dual-wield Weapon Set (a weapon in the off-hand) and locks it on, then '
                  'Default. Works on /NIN, /DNC or a job with Dual Wield.', 'ps.weapon'),
        ),
    )
    protections = ActionSubgroup(
        id='gs:protections',
        title='Protections & Reactions',
        items=(
            _spec('ps.toggle', ('reactions',), 'Item React', 'Toggle Item Reactions',
                  'Turns automatic debuff remedies (Holy Water, Remedy, Echo Drops) on or off for this session.',
                  'ps.toggle'),
            # Contract v1.3 Tier 1, offered only when the installed framework's manifest declares the feature.
            *((_spec('ps.toggle', ('kiting',), 'Kite', 'Toggle Kiting',
                     'Turns your movement-speed Kiting set on or off for this session (utility.Kiting).',
                     'ps.toggle'),) if 'kiting' in features else ()),
            *((_spec('ps.mode', ('TH',), 'TH Mode', 'Cycle Treasure Hunter Mode',
                     'Cycles Treasure Hunter gear: None, Tag (until the target is tagged) or Fulltime '
                     '(utility.TH).', 'ps.mode'),) if 'th' in features else ()),
            _spec('ps.status', (), 'PS Status', 'Show PlayerSystem Status',
                  'Prints your current modes, locks, and profile status in chat.', 'ps.status'),
            _spec('ps.help', (), 'PS Help', 'Show PlayerSystem Help',
                  'Prints a summary of GearSwap framework commands in chat.', 'ps.help'),
        ),
    )
    subgroups = [modes, locks, protections]
    job_modes = _job_mode_specs(mode_order)
    if job_modes:
        subgroups.append(ActionSubgroup(id='gs:job_modes', title='Job Modes', items=job_modes))
    enchant = _enchant_specs(enchant_items) if 'enchantment' in features else ()
    if enchant:
        subgroups.append(ActionSubgroup(id='gs:enchant', title='Enchanted Items', items=enchant))
    if 'unpack' in features:
        subgroups.append(ActionSubgroup(id='gs:unpack', title='Unpack',
                                       items=tuple(unpack_spec(name) for name in unpack_items) + (unpack_spec(),)))
    active_codes = {code for code, _jid, _lvl, _m in active}
    one_shots = _one_shot_subgroups(active, features, pacts)
    if rune_cycle:
        # Owner 2026-12-18 (A15): Next rune sat alone under Job Specials; keep every rune pick in one group.
        cycle = _spec('run.rune.cycle', (), 'Next Rune', RUNE_CYCLE_TITLE, RUNE_CYCLE_TIP,
                      'run.rune.cycle', extra_search='rune run select')
        one_shots = [ActionSubgroup(sg.id, sg.title, sg.items[:1] + (cycle,) + sg.items[1:], sg.badge)
                     if sg.id == 'gs:rune' else sg for sg in one_shots]
    subgroups.extend(one_shots)
    if siphon:
        subgroups.append(ActionSubgroup(id='gs:siphon', title='Elemental Siphon (SMN)', items=(
            _spec('ps.siphon', (), 'Siphon', SIPHON_TITLE, SIPHON_TIP, 'ps.siphon', extra_search='smn spirit mp'),
        )))
    if maneuver:
        subgroups.append(ActionSubgroup(id='gs:maneuver', title='Maneuver refresh (PUP)', items=(
            _spec('ps.maneuver', (), 'Maneuver', MANEUVER_TITLE, MANEUVER_TIP, 'ps.maneuver',
                  extra_search='pup puppetmaster automaton maneuver'),
        )))
    special_items = []
    if 'RUN' in active_codes:
        # Framework 1.2.25 adds `ps rune cycle` as a zero-argument action.
        has_ps_rune = any(sub.id == 'gs:rune' for sub in one_shots)
        special_items.extend([
            *(() if has_ps_rune else (_spec('run.rune.apply', (), 'Use Rune', 'Use Selected Rune (RUN)',
                                            'Applies the elemental rune you currently have queued.',
                                            'run.rune.apply'),)),
            *((_spec('run.rune.cycle', (), 'Next Rune', RUNE_CYCLE_TITLE, RUNE_CYCLE_TIP,
                     'run.rune.cycle', extra_search='rune run select'),) if rune_cycle and not has_ps_rune else ()),
            *(() if has_ps_rune else (
                _spec('run.rune.use', (rune,), rune, f'{rune} Rune (RUN)',
                      f'Uses the {rune} elemental rune directly.', 'run.rune.use')
                for rune in _RUNES
            )),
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


def _build_subjob_category(
    windower_dir: str,
    *,
    main_job: str,
    sub_job: str,
    main_level: int,
    sub_level: int | None,
    main_active: list[tuple[str, int, int, bool]],
    rules: dict,
    features: frozenset,
) -> ActionCategory | None:
    """S48/S41: Under `<MAIN> (all subjobs)` scope, group subjob-only actions cleanly so they stand apart from main job."""
    job_ids = rules.get('job_ids', {})
    main = (main_job or '').strip().upper()
    sub = (sub_job or '').strip().upper()
    if not sub or sub == main or sub not in job_ids:
        return None
    eff_sub = max(1, int(sub_level if sub_level is not None else max(1, (main_level or 99) // 2)))
    sub_active = [(sub, job_ids[sub], eff_sub, False)]
    badge = f'/{sub}'
    subgroups: list[ActionSubgroup] = []

    # 1. Subjob GearSwap specials (e.g. /RUN Next Rune & Runes, /SCH Arts, /DNC Steps)
    if sub == 'DNC' and one_shot_available('ps.step', sub_active, features):
        for sg in _one_shot_subgroups(sub_active, features):
            subgroups.append(ActionSubgroup(id=f'sub:{sg.id}', title=f'Steps (/{sub})', items=sg.items, badge=badge))
    if sub == 'RUN':
        rune_items = [
            _spec('run.rune.apply', (), 'Use Rune', 'Use Selected Rune (/RUN)',
                  'Applies the elemental rune you currently have queued.', 'run.rune.apply',
                  extra_search='rune run subjob'),
        ]
        if rune_cycle_available(windower_dir, main, sub):
            rune_items.append(
                _spec('run.rune.cycle', (), 'Next Rune', RUNE_CYCLE_TITLE, RUNE_CYCLE_TIP,
                      'run.rune.cycle', extra_search='rune run select next subjob')
            )
        rune_items.extend(
            _spec('run.rune.use', (rune,), rune, f'{rune} Rune (/RUN)',
                  f'Uses the {rune} elemental rune ({_RUNE_ELEMENTS[rune]}) directly.', 'run.rune.use',
                  extra_search='rune run subjob')
            for rune in _RUNES
        )
        rune_items.extend(
            _spec('run.rune.select', (rune,), f'Pick {rune}'[:_MODE_LABEL_MAX], f'Select {rune} (/RUN)',
                  f'Selects the {rune} rune ({_RUNE_ELEMENTS[rune]}) for "Use Rune" without using it.',
                  'run.rune.select', extra_search='rune run select subjob')
            for rune in _RUNES
        )
        subgroups.append(ActionSubgroup(id='sub:gs:rune', title='Runes (/RUN)', items=tuple(rune_items), badge=badge))
    if sub == 'SCH':
        subgroups.append(ActionSubgroup(
            id='sub:gs:scholar',
            title='Scholar Arts (/SCH)',
            badge=badge,
            items=(
                _spec('ps.scholar', ('light',), 'Light Arts', 'Switch to Light Arts (/SCH)',
                      'Switches to Light Arts for white magic and healing.', 'ps.scholar',
                      extra_search='sch subjob'),
                _spec('ps.scholar', ('dark',), 'Dark Arts', 'Switch to Dark Arts (/SCH)',
                      'Switches to Dark Arts for black magic and enfeebling.', 'ps.scholar',
                      extra_search='sch subjob'),
            ),
        ))

    # 2. Subjob-only Spells
    by_school: dict[str, list[ActionSpec]] = {}
    for spell in load_spells(windower_dir):
        req_sub = _spell_requirement_text(spell, sub_active)
        if not req_sub or _spell_requirement_text(spell, main_active):
            continue
        tgt = default_target_for_row('ma', spell.targets)
        by_school.setdefault(spell.spell_type, []).append(
            _spec('ma', (spell.name,), spell.name, spell.name, f'{req_sub} · Default {tgt}', '/ma',
                  default_target=tgt, supports_target=True, extra_search=f'{spell.spell_type} {sub} subjob')
        )
    for raw_type, label in _SPELL_SCHOOL_ORDER:
        if by_school.get(raw_type):
            subgroups.append(ActionSubgroup(
                id=f'sub:sp:{raw_type}', title=f'Spells · {label}', items=tuple(by_school[raw_type]), badge=badge,
            ))

    # 3. Subjob-only Job Abilities
    by_ja_group: dict[str, list[ActionSpec]] = {}
    for ab in load_job_abilities(windower_dir):
        rule = _ability_rule(ab, rules)
        if not rule:
            continue
        elig_sub = _ability_eligible(rule, sub_active)
        if not elig_sub or _ability_eligible(rule, main_active):
            continue
        cmd = 'pet' if ab.prefix == '/pet' else 'ja'
        tgt = default_target_for_row(cmd, ab.targets)
        group = rule[3]
        by_ja_group.setdefault(group, []).append(
            _spec(cmd, (ab.name,), ab.name, ab.name, f'{elig_sub} · Default {tgt}', f'/{cmd}',
                  default_target=tgt, supports_target=True, extra_search=f'{group} {sub} subjob')
        )
    for group in _JA_GROUP_ORDER:
        if by_ja_group.get(group):
            subgroups.append(ActionSubgroup(
                id=f'sub:ja:{group}', title=f'Job Abilities · {group}', items=tuple(by_ja_group[group]), badge=badge,
            ))

    # 4. Subjob-only Weapon Skills
    skill_names = rules.get('skill_names', {})
    by_ws_skill: dict[str, list[ActionSpec]] = {}
    for ws in load_weapon_skills(windower_dir):
        if not _ws_eligible(ws, sub_active, rules) or _ws_eligible(ws, main_active, rules):
            continue
        sname = skill_names.get(str(ws.skill), f'Skill {ws.skill}')
        excl = rules.get('ws_exclusive_jobs', {}).get(ws.name)
        excl_note = f' ({",".join(excl)} exclusive)' if excl else ''
        by_ws_skill.setdefault(sname, []).append(
            _spec('ws', (ws.name,), ws.name, ws.name, f'{sname} Weapon Skill ({sub} subjob){excl_note} · Default <t>',
                  '/ws', default_target='<t>', supports_target=True, extra_search=f'{sname} {sub} subjob')
        )
    for sname in skill_names.values():
        if by_ws_skill.get(sname):
            subgroups.append(ActionSubgroup(
                id=f'sub:ws:{sname}', title=f'Weapon Skills · {sname}', items=tuple(by_ws_skill[sname]), badge=badge,
            ))

    if not subgroups:
        return None
    return ActionCategory(id='cat:subjob', title=f'Subjob (/{sub})', subgroups=tuple(subgroups))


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
    include_multibox: bool = True,
    supported_features: set[str] | None = None,
    mode_order: dict | None = None,
    enchant_items: tuple = (),
    inventory=(),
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
    features = frozenset(supported_features or ())
    pacts = _blood_pacts(windower_dir, active, rules) if one_shot_available('ps.pact', active, features) else ()
    unpack_items = unpack_item_names(windower_dir, inventory) if 'unpack' in features else ()
    siphon = scope != 'shared' and siphon_available(windower_dir, main_job)
    rune_cycle = scope != 'shared' and rune_cycle_available(
        windower_dir, main_job, sub_job if scope == 'sub' else '')
    maneuver = scope != 'shared' and maneuver_available(windower_dir, main_job)
    categories: list[ActionCategory] = [_build_gearswap_controls(active, features, mode_order, enchant_items,
                                                                 pacts, unpack_items, siphon=siphon,
                                                                 rune_cycle=rune_cycle, maneuver=maneuver)]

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
        if by_ja_group.get('Runes & Wards'):
            # Owner 2026-12-18 (A15): players look for rune picking under Runes & Wards, so it leads that group
            # too: Use Selected Rune, Next rune and the Select entries (the GearSwap "use now" ones stay put).
            picks = [spec for sub in categories[0].subgroups if sub.id in ('gs:rune', 'gs:specials')
                     for spec in sub.items
                     if spec.command in ('run.rune.cycle', 'run.rune.apply')
                     or (spec.command == 'ps.rune' and spec.args and not spec.args[0].startswith('use '))]
            by_ja_group['Runes & Wards'] = picks + by_ja_group['Runes & Wards']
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

        if scope == 'all' and sub_job:
            sub_cat = _build_subjob_category(
                windower_dir,
                main_job=main_job,
                sub_job=sub_job,
                main_level=main_level,
                sub_level=sub_level,
                main_active=active,
                rules=rules,
                features=features,
            )
            if sub_cat is not None:
                categories.append(sub_cat)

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
    follow_items = []
    if include_multibox:
        follow_items.append(
            _spec(
                'follow',
                (follow_target,),
                f'Alts Follow {follow_target}',
                f'Alts Follow {follow_target}',
                f'Tells all of your other online characters to follow {follow_target}.',
                'send @others',
                target_character='@others',
            )
        )
    follow_items.append(
        _spec(
            'follow',
            (follow_target,),
            f'Follow {follow_target}',
            f'Follow {follow_target}',
            f'Makes this character follow {follow_target}.',
            '/follow',
        )
    )
    categories.append(
        ActionCategory(
            id='cat:party',
            title='Party & Multibox' if include_multibox else 'Party',
            subgroups=(
                ActionSubgroup(
                    id='party:follow',
                    title='Follow Commands',
                    items=tuple(follow_items),
                ),
            ),
        )
    )

    # 7. Logitech G13 Typed-Text Key (not stored in GearSwap Controls.lua)
    categories.append(
        ActionCategory(
            id='cat:lgs',
            title='Typed Text (Logitech G13)',
            subgroups=(
                ActionSubgroup(
                    id='lgs:chat_prefix',
                    title='Chat Prefixes',
                    items=(
                        _spec(
                            'lgs.typed_text',
                            (FINDALL_TYPED_TEXT,),
                            'FindAll…',
                            'FindAll — Type "//findall "',
                            'Sets this G-key in your Logitech Gaming Software profile to type "//findall " and stop (never presses Enter), so you can finish typing the item name in FFXI chat.',
                            'Logitech G13',
                            supports_target=False,
                            supports_multibox=False,
                            kind='lgs_typed_text',
                            extra_search='findall search item bag logitech macro',
                        ),
                    ),
                ),
            ),
        )
    )

    # 8. Addons -> <Addon Name> -> <Manifest-Declared Contract §11 Operation>
    installed = installed_addons(windower_dir)
    supported_ops = {str(op) for op in (supported_addon_ops or ()) if isinstance(op, str) and op}
    addon_subs = []
    if supported_ops:
        catalog = load_addon_catalog().get('addons', ())
        catalog_by_folder = {addon['folder'].lower(): addon for addon in catalog}
        grouped_ops: dict[str, tuple[str, bool, list[ActionSpec]]] = {}
        seen_ids: set[str] = set()

        for addon in catalog:
            folder = addon['folder'].lower()
            is_inst = folder in installed or (folder == 'homepoints' and 'homepoint' in installed)
            if installed_addons_only and not is_inst:
                continue
            ops: list[ActionSpec] = []
            for op in addon.get('operations', ()):
                op_id = op['op_id']
                if op_id not in supported_ops:
                    continue
                seen_ids.add(op_id)
                if op.get('requires_value'):
                    source = str(op.get('value_source') or '')
                    values = list_picked_addon_values(op_id, windower_dir, character_name=character_name)
                    if values:
                        for val in values:
                            ops.append(
                                _spec(
                                    'addon',
                                    (op_id, val),
                                    default_picked_label(op_id, val),
                                    f"{op['title']}: {val}",
                                    f"{op['desc']} Selected: {val}.",
                                    'addon' if is_inst else 'not installed',
                                    supports_target=False,
                                    supports_multibox=False,
                                    addon_status='supported',
                                    addon_installed=is_inst,
                                    requires_value=True,
                                    value_source=source,
                                    extra_search=f"{addon['name']} {op_id} {op['title']} {val}",
                                )
                            )
                    else:
                        ops.append(
                            _spec(
                                'addon',
                                (op_id,),
                                op['label'],
                                op['title'],
                                f"{op['desc']} No saved {op.get('value_label', 'entries')} were found on disk.",
                                'no entries found' if is_inst else 'not installed',
                                supports_target=False,
                                supports_multibox=False,
                                addon_status='supported',
                                addon_installed=is_inst,
                                requires_value=True,
                                value_source=source,
                                extra_search=f"{addon['name']} {op_id}",
                            )
                        )
                    continue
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
                grouped_ops[folder] = (addon['name'], is_inst, ops)

        for op_id in sorted(supported_ops - seen_ids):
            folder = op_id.split('.', 1)[0].lower()
            is_inst = folder in installed or (folder == 'homepoint' and 'homepoints' in installed)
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
            if folder not in grouped_ops:
                grouped_ops[folder] = (addon_name, is_inst, [])
            grouped_ops[folder][2].append(spec)

        for folder in sorted(grouped_ops, key=lambda f: grouped_ops[f][0].casefold()):
            addon_name, is_inst, ops = grouped_ops[folder]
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
    character_name: str = '',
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
    if cmd in ONE_SHOT_COMMANDS:
        job, as_sub = ONE_SHOT_COMMANDS[cmd]
        if not any(code == job and (is_main or as_sub) for code, _jid, _lvl, is_main in active):
            return False, f'This key needs {job} or /{job}.' if as_sub else f'This key needs {job} as your main job.'
    if cmd == 'addon':
        if target_char:
            return False, 'Addon keys run on this character only.'
        op_id = args[0] if args else ''
        if not supported_addon_ops or op_id not in supported_addon_ops:
            return False, 'Not supported by the installed GearSwap framework.'
        if op_id in PICKED_ADDON_OPS:
            if len(args) != 2 or not str(args[1]).strip():
                return False, f'Choose a saved value for {op_id}.'
            val = str(args[1])
            rx = AZURESET_VALUE_RE if op_id == 'azuresets.load' else PICKED_VALUE_RE
            if not rx.match(val):
                return False, f"Saved value '{val}' is not valid for {op_id}."
            found, _values, reason = picked_addon_value_status(
                op_id, val, windower_dir, character_name=character_name,
            )
            if not found:
                return False, reason
    return True, ''
