"""Read-only details helpers for the G13 picked-key card (S59 option 1). Qt-free.

Everything here derives from files the G13 page already loads (Windower res/ mtime cache,
the effective Controls map, and the profile's Hotkeys.lua). Never guesses missing fields.
"""
from collections.abc import Iterable, Mapping, Set
from dataclasses import dataclass
import re

from . import controls_edit, g13_actions, hotkey_profile, item_res, skillchains

_ROW_RE = re.compile(r'^\s*\[(\d+)\]\s*=\s*\{(.*)\},?\s*$')
_FIELD_RE = re.compile(r'([A-Za-z_]\w*)=("(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?|true|false)')

# In Windower's res/job_abilities.lua, mp_cost is true MP only for Blood Pacts;
# for Runes, Corsair Shots, Stratagems, and Ready moves Windower stores charge count in mp_cost.
_JA_TRUE_MP_TYPES = frozenset({'BloodPactRage', 'BloodPactWard'})

_GAME_PREFIX = {
    'ws': '/ws',
    'ma': '/ma',
    'ja': '/ja',
    'pet': '/pet',
    'item': '/item',
}


@dataclass(frozen=True)
class SkillchainDetails:
    properties: tuple[str, ...]
    closes: tuple[tuple[str, str], ...]   # (opener_property, resulting_skillchain)

    @property
    def properties_text(self) -> str:
        return ' / '.join(self.properties)

    def closes_text(self, max_items: int = 3) -> str:
        return ' · '.join(f'{opener} → {result}' for opener, result in self.closes[:max_items])


@dataclass(frozen=True)
class BindingRef:
    kind: str       # 'g13' | 'hotkey'
    label: str      # e.g. 'M2 G5' or 'Ctrl+F3'
    bank: str = ''
    key: int = 0
    chord: str = ''


def _parse_scalar(raw: str):
    if raw.startswith('"'):
        return item_res._unescape(raw[1:-1])
    if raw == 'true':
        return True
    if raw == 'false':
        return False
    return float(raw) if '.' in raw else int(raw)


def _parse_res_by_name(path: str | None) -> dict[str, dict]:
    if not path:
        return {}
    by_name: dict[str, dict] = {}
    try:
        with open(path, 'r', encoding='utf-8', errors='replace') as handle:
            for line in handle:
                match = _ROW_RE.match(line)
                if not match:
                    continue
                row = {k: _parse_scalar(v) for k, v in _FIELD_RE.findall(match.group(2))}
                name = row.get('en')
                if isinstance(name, str) and name:
                    by_name.setdefault(name.casefold(), row)
    except OSError:
        return {}
    return by_name


def _spells_by_name(windower_dir: str) -> dict[str, dict]:
    return item_res.cached('g13_details_spells', windower_dir or '', 'spells.lua', _parse_res_by_name)


def _abilities_by_name(windower_dir: str) -> dict[str, dict]:
    return item_res.cached('g13_details_abilities', windower_dir or '', 'job_abilities.lua', _parse_res_by_name)


def format_seconds(value: float | int) -> str:
    """Format a Windower duration/recast value cleanly (e.g. 2.5 -> '2.5s', 90 -> '1m 30s')."""
    val = round(float(value), 2)
    if val >= 60:
        minutes = int(val // 60)
        rem = round(val - minutes * 60, 2)
        if rem == 0:
            return f'{minutes}m'
        rem_txt = f'{int(rem)}s' if rem == int(rem) else f'{rem:g}s'
        return f'{minutes}m {rem_txt}'
    return f'{int(val)}s' if val == int(val) else f'{val:g}s'


def cost_recast_text(entry: Mapping | None, windower_dir: str) -> str:
    """Known MP/TP cost and cast/recast time from Windower res/, or '' when unknown."""
    if not entry or entry.get('remove'):
        return ''
    cmd = str(entry.get('command') or '').strip().lower()
    args = entry.get('args') or ()
    if not args or not windower_dir:
        return ''
    name = str(args[0]).strip().casefold()
    if not name:
        return ''

    parts: list[str] = []
    if cmd == 'ma':
        row = _spells_by_name(windower_dir).get(name)
        if not row:
            return ''
        mp = row.get('mp_cost')
        if isinstance(mp, (int, float)) and mp > 0:
            parts.append(f'{int(mp)} MP')
        cast = row.get('cast_time')
        if isinstance(cast, (int, float)) and cast > 0:
            parts.append(f'{format_seconds(cast)} cast')
        recast = row.get('recast')
        if isinstance(recast, (int, float)) and recast > 0:
            parts.append(f'{format_seconds(recast)} recast')
        return ' · '.join(parts)

    if cmd in ('ja', 'pet'):
        row = _abilities_by_name(windower_dir).get(name)
        if not row:
            return ''
        atype = str(row.get('type') or '')
        mp = row.get('mp_cost')
        if atype in _JA_TRUE_MP_TYPES and isinstance(mp, (int, float)) and mp > 0:
            parts.append(f'{int(mp)} MP')
        tp = row.get('tp_cost')
        if isinstance(tp, (int, float)) and tp > 0:
            parts.append(f'{int(tp)} TP')
        recast = row.get('recast')
        if isinstance(recast, (int, float)) and recast > 0:
            parts.append(f'{format_seconds(recast)} recast')
        return ' · '.join(parts)

    return ''


def skillchain_details(entry: Mapping | None, windower_dir: str) -> SkillchainDetails | None:
    """Skillchain properties and what opener properties this WS can close, or None when unknown."""
    if not entry or entry.get('remove') or not windower_dir:
        return None
    if str(entry.get('command') or '').strip().lower() != 'ws':
        return None
    args = entry.get('args') or ()
    if not args:
        return None
    needle = str(args[0]).strip().casefold()
    if not needle:
        return None

    ws = next((w for w in skillchains.weapon_skills(windower_dir) if w.name.casefold() == needle), None)
    if ws is None or not ws.properties:
        return None

    closes: list[tuple[str, str]] = []
    for opener, transitions in skillchains._TRANSITIONS.items():
        result = next((transitions[prop] for prop in ws.properties if prop in transitions), None)
        if result:
            closes.append((opener, result))
    closes.sort(key=lambda pair: (-skillchains.skillchain_level(pair[1]),
                                 -skillchains.skillchain_level(pair[0]), pair[0]))
    return SkillchainDetails(ws.properties, tuple(closes))


def action_identity(entry) -> tuple | None:
    """Canonical identity for matching the same action across G13 keys and Hotkeys.lua."""
    if entry is None:
        return None
    if isinstance(entry, Mapping):
        if entry.get('remove'):
            return None
        command = entry.get('command')
        args = entry.get('args') or ()
        target_char = entry.get('target_character') or ''
    else:
        if getattr(entry, 'remove', False):
            return None
        command = getattr(entry, 'command', '')
        args = getattr(entry, 'args', ()) or ()
        target_char = getattr(entry, 'target_character', '') or ''

    cmd = str(command or '').strip().lower()
    if not cmd:
        return None
    norm_args = tuple(str(a).strip().casefold() for a in args if str(a).strip())
    norm_char = str(target_char).strip().casefold()

    if cmd in _GAME_PREFIX:
        if not norm_args:
            return None
        return (cmd, (norm_args[0],), norm_char)
    if cmd == 'ps.cycle' and norm_args == ('offense',):
        return ('ps.cycle', ('engaged',), norm_char)
    return (cmd, norm_args, norm_char)


@dataclass(frozen=True)
class SkillchainPartner:
    name: str
    opens: str | None
    closes: str | None


def skillchain_partners(
    entry: Mapping | None, windower_dir: str, controls_map: dict, *,
    main_job: str, sub_job: str = '', hotkeys_doc: hotkey_profile.HotkeysDoc | None = None,
    character: str = '', planned_actions: Iterable[skillchains.PartyAction] = (),
) -> tuple[SkillchainPartner, ...]:
    """Look up the effective Controls and Hotkeys for one character and job."""
    selected = action_identity(entry)
    if not selected or selected[0] != 'ws' or selected[2] not in ('', character.casefold()):
        return ()
    skills = {ws.name.casefold(): skillchains.PartyAction('', ws.name, ws.properties)
              for ws in skillchains.weapon_skills(windower_dir)}
    for action in planned_actions:
        name = action.name.casefold()
        if action.kind == 'Weapon skill' and name in skills:
            skills[name] = action
    picked = skills.get(selected[1][0])
    if not picked:
        return ()

    bound = set()
    for bank in controls_edit.PAGES:
        for key in range(1, 23):
            resolved = controls_edit.resolve_controls_key(controls_map, main_job, sub_job, bank, key)
            if not resolved.is_tombstone:
                bound.add(action_identity(resolved.entry))
    if hotkeys_doc is not None:
        bound.update(action_identity(resolved.entry)
                     for resolved in hotkey_profile.resolve(hotkeys_doc, main_job).values())
    names = {args[0] for cmd, args, target in bound - {None}
             if cmd == 'ws' and target in ('', character.casefold()) and args[0] != selected[1][0]}
    partners = []
    for name in names:
        if partner := skills.get(name):
            opens = skillchains.chain_result(picked.properties, partner)
            closes = skillchains.chain_result(partner.properties, picked)
            if opens or closes:
                partners.append(SkillchainPartner(partner.name, opens, closes))
    return tuple(sorted(partners, key=lambda p: (
        -max(skillchains.skillchain_level(p.opens), skillchains.skillchain_level(p.closes)),
        p.name.casefold(),
    )))


@dataclass(frozen=True)
class ActionAvailability:
    status: str  # yes | no | unknown
    reason: str = ''


def _level_availability(requirements, active) -> ActionAvailability:
    possible = []
    failures = []
    for job, minimum, main_only in requirements:
        for active_job, level, is_main in active:
            if active_job != job or (main_only and not is_main):
                continue
            label = job if is_main else f'{job} as your subjob'
            if not level:
                possible.append(f'Your {label} level is unknown.')
            elif level < min(minimum, 99):
                failures.append(f'Requires {label} at level {min(minimum, 99)}.')
            elif minimum > 99:
                possible.append(f'Requires the {job} {minimum} job point gift.')
            else:
                return ActionAvailability('yes')
    if possible:
        return ActionAvailability('unknown', possible[0])
    if failures:
        return ActionAvailability('no', ' Or '.join(failures))
    jobs = ' or '.join(job + (' as your main job' if main_only else '')
                       for job, _, main_only in requirements)
    return ActionAvailability('no', f'Requires {jobs}.')


def can_use_action(
    entry: Mapping | None, windower_dir: str, *, main_job: str, main_level: int | None,
    sub_job: str = '', sub_level: int | None = None, character: str = '',
    learned_spell_ids: Set[int] = frozenset(), available_ability_ids: Set[int] = frozenset(),
    available_weapon_skill_ids: Set[int] = frozenset(), combat_skills: Mapping[int, int] | None = None,
) -> ActionAvailability:
    """Check static eligibility using the effective levels and any confirmed in-game lists."""
    action = action_identity(entry)
    if not action or action[0] not in ('ma', 'ja', 'ws') or not windower_dir:
        return ActionAvailability('unknown')
    command, (name,), target = action
    if target and target != character.casefold():
        return ActionAvailability('unknown', 'Uses another character.')
    rules = g13_actions.load_rules()
    main, sub = main_job.strip().upper(), sub_job.strip().upper()
    jobs = rules['job_ids']
    if main not in jobs or (sub and sub not in jobs):
        return ActionAvailability('unknown', 'The current jobs are unknown.')
    active = [(main, main_level, True)]
    if sub and sub != main:
        active.append((sub, sub_level, False))

    if command == 'ma':
        spell = next((s for s in g13_actions.load_spells(windower_dir) if s.name.casefold() == name), None)
        if spell:
            requirements = [(job, spell.levels[jid], spell.levels[jid] > 99)
                            for job, jid in jobs.items() if jid in spell.levels]
            if requirements:
                result = _level_availability(requirements, active)
                if result.status == 'yes' and spell.id not in learned_spell_ids:
                    return ActionAvailability('unknown', 'Whether you have learned this spell is unknown.')
                if result.status == 'unknown' and spell.id in learned_spell_ids and 'job point gift' in result.reason:
                    return ActionAvailability('yes')
                return result
    elif command == 'ja':
        ability = next((a for a in g13_actions.load_job_abilities(windower_dir)
                        if a.name.casefold() == name and a.prefix == '/jobability'), None)
        if ability and (rule := g13_actions._ability_rule(ability, rules)):
            job, minimum, main_only, _ = rule
            # The picker rules don't distinguish merit abilities from other high-level abilities.
            if minimum >= 75 and ability.id not in available_ability_ids:
                return ActionAvailability('unknown', 'Whether this ability is unlocked is unknown.')
            return _level_availability([(job, minimum, main_only)], active)
    else:
        ws = next((w for w in g13_actions.load_weapon_skills(windower_dir) if w.name.casefold() == name), None)
        if ws:
            skill = rules['skill_names'].get(str(ws.skill), 'Weapon')
            if not any(ws.skill in rules['job_weapons'].get(job, ()) for job, _, _ in active):
                return ActionAvailability('no', f'Requires a job with {skill} skill.')
            if ws.id in available_weapon_skill_ids:
                return ActionAvailability('yes')
            current = (combat_skills or {}).get(ws.skill)
            # This threshold is already documented in the SAM gear guide. The Windower
            # resource has no threshold or unlock fields for the rest of the catalog.
            if ws.name == 'Tachi: Jinpu' and ws.skill == 10:
                if current is not None:
                    if current < 150:
                        return ActionAvailability('no', f'Requires {skill} skill 150.')
                    return ActionAvailability('yes')
                return ActionAvailability('unknown', f'Requires {skill} skill 150.')
            return ActionAvailability('unknown', f'{skill} skill and weapon skill unlock requirements may apply.')
    return ActionAvailability('unknown', 'Requirements are unavailable.')


def other_bindings(
    controls_map: dict,
    *,
    main_job: str,
    sub_job: str,
    current_bank: str,
    current_key: int,
    current_entry: Mapping | None,
    hotkeys_doc: hotkey_profile.HotkeysDoc | None = None,
    lgs_keys: Mapping[tuple[str, int], str] | None = None,
    current_lgs_text: str | None = None,
) -> tuple[BindingRef, ...]:
    """Other G13 keys (same job/subjob across M1-M3) and Hotkeys.lua binds for this job."""
    found: list[BindingRef] = []

    if current_entry is not None and not current_entry.get('remove'):
        target_id = action_identity(current_entry)
        if target_id is None:
            return ()
        for bank in controls_edit.PAGES:
            for key_num in range(1, 23):
                if bank == current_bank and key_num == current_key:
                    continue
                res = controls_edit.resolve_controls_key(controls_map, main_job, sub_job, bank, key_num)
                if res.entry is not None and not res.is_tombstone and action_identity(res.entry) == target_id:
                    found.append(BindingRef('g13', f'{bank} G{key_num}', bank=bank, key=key_num))
        if hotkeys_doc is not None:
            resolved = hotkey_profile.resolve(hotkeys_doc, main_job)
            for chord in sorted(resolved, key=hotkey_profile.chord_display):
                if action_identity(resolved[chord].entry) == target_id:
                    found.append(BindingRef('hotkey', hotkey_profile.chord_display(chord), chord=chord))
        return tuple(found)

    if current_lgs_text and lgs_keys:
        for bank in controls_edit.PAGES:
            for key_num in range(1, 23):
                if bank == current_bank and key_num == current_key:
                    continue
                if lgs_keys.get((bank, key_num)) != current_lgs_text:
                    continue
                res = controls_edit.resolve_controls_key(controls_map, main_job, sub_job, bank, key_num)
                if res.entry is None:
                    found.append(BindingRef('g13', f'{bank} G{key_num}', bank=bank, key=key_num))
    return tuple(found)


def command_preview(entry: Mapping | None, *, lgs_text: str | None = None) -> str:
    """Truthful single-line command summary for the picked-key details card."""
    if entry and not entry.get('remove'):
        cmd = str(entry.get('command') or '').strip()
        args = [str(a) for a in (entry.get('args') or ())]
        target_char = str(entry.get('target_character') or '').strip()
        low = cmd.lower()
        if low in _GAME_PREFIX and args:
            line = f'{_GAME_PREFIX[low]} "{args[0]}"'
            if len(args) >= 2 and args[1]:
                line += f' {args[1]}'
            if target_char:
                line = f'send {target_char} {line}'
            return line
        if low == 'addon':
            op_id = args[0] if args else ''
            info = g13_actions.addon_operation_info(op_id)
            if info and info.get('requires_value') and len(args) >= 2:
                return f"{info['addon_name']} · {info['title']}: {args[1]}"
            if info:
                return f"{info['addon_name']} · {info['title']}"
            return ' '.join([cmd, *args]).strip()
        base = ' '.join([cmd, *args]).strip()
        return f'send {target_char} {base}'.strip() if target_char else base
    if lgs_text is not None:
        return f'Types "{lgs_text}" (no Enter)'
    return ''


def _short_entry_label(entry: Mapping | None) -> str:
    if entry is None:
        return '—'
    if entry.get('remove'):
        return 'Disabled'
    label = str(entry.get('label') or '').strip()
    if label:
        return label
    args = list(entry.get('args') or ())
    if entry.get('command') == 'addon' and args:
        op_id = str(args[0])
        if op_id in g13_actions.PICKED_ADDON_OPS and len(args) >= 2:
            return g13_actions.default_picked_label(op_id, str(args[1]))
        info = g13_actions.addon_operation_info(op_id)
        if info:
            return info['label']
    return str(args[0]) if args else str(entry.get('command') or '—')


def scope_chain(
    controls_map: dict,
    main_job: str,
    sub_job: str,
    bank: str,
    key: int,
) -> tuple[tuple[str, str, bool], ...]:
    """Scope inheritance chain `((scope_name, display, is_winner), ...)`, or () if all empty."""
    shared_e = (controls_map.get('shared') or {}).get(bank, {}).get(key)
    jnode = (controls_map.get('jobs') or {}).get(main_job) or {}
    job_e = (jnode.get('all') or {}).get(bank, {}).get(key)
    sub_e = ((jnode.get('subjobs') or {}).get(sub_job) or {}).get(bank, {}).get(key) if sub_job else None
    if shared_e is None and job_e is None and sub_e is None:
        return ()

    winner = 'sub' if sub_e is not None else ('all' if job_e is not None else 'shared')
    steps = [
        ('Shared', _short_entry_label(shared_e), winner == 'shared'),
        (main_job, _short_entry_label(job_e), winner == 'all'),
    ]
    if sub_job:
        steps.append((f'/{sub_job}', _short_entry_label(sub_e), winner == 'sub'))
    return tuple(steps)
