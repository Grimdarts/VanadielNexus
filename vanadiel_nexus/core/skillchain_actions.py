"""Chain-capable spells and pet actions using local Windower resources."""

import re
from dataclasses import dataclass
from pathlib import Path

from . import item_res

BST, SMN, BLU, PUP, SCH = 9, 15, 16, 18, 20
_ACTION_KIND = {BST: 'Ready', SMN: 'Blood Pact', BLU: 'Blue Magic', PUP: 'Automaton', SCH: 'Immanence'}

# Windower stores base spell details, but omits Blue Magic skillchain attributes.
# Game data cross-reference: https://github.com/Ivaar/Skillchains/blob/master/skills.lua
_BLUE_PROPERTIES = {
    519: ('Transfixion', 'Scission'),
    527: ('Detonation',),
    529: ('Liquefaction',),
    539: ('Compression', 'Reverberation'),
    540: ('Scission', 'Detonation'),
    543: ('Induration',),
    545: ('Compression',),
    551: ('Reverberation',),
    554: ('Compression', 'Reverberation'),
    560: ('Induration',),
    564: ('Impaction',),
    567: ('Transfixion',),
    569: ('Impaction',),
    577: ('Detonation',),
    585: ('Fragmentation',),
    587: ('Scission',),
    589: ('Transfixion', 'Impaction'),
    594: ('Liquefaction', 'Impaction'),
    596: ('Liquefaction',),
    597: ('Reverberation',),
    599: ('Compression',),
    603: ('Transfixion',),
    611: ('Distortion',),
    617: ('Gravitation',),
    620: ('Impaction',),
    622: ('Induration',),
    623: ('Impaction',),
    628: ('Impaction',),
    631: ('Reverberation',),
    638: ('Transfixion',),
    640: ('Reverberation',),
    641: ('Detonation',),
    643: ('Fusion',),
    650: ('Induration', 'Detonation'),
    652: ('Transfixion',),
    653: ('Liquefaction', 'Impaction'),
    654: ('Fragmentation',),
    665: ('Fusion',),
    666: ('Fusion', 'Impaction'),
    667: ('Transfixion', 'Scission'),
    669: ('Scission', 'Detonation'),
    670: ('Gravitation', 'Transfixion'),
    673: ('Distortion', 'Scission'),
    677: ('Compression', 'Scission'),
    682: ('Liquefaction', 'Detonation'),
    688: ('Fragmentation', 'Transfixion'),
    692: ('Detonation',),
    693: ('Liquefaction', 'Scission', 'Impaction'),
    697: ('Gravitation',),
    699: ('Distortion', 'Scission'),
    704: ('Gravitation',),
    706: ('Fragmentation',),
    709: ('Fusion',),
    714: ('Gravitation', 'Reverberation'),
    723: ('Fragmentation', 'Distortion'),
    740: ('Light', 'Fragmentation'),
    742: ('Darkness', 'Gravitation'),
    743: ('Darkness', 'Distortion'),
}
_IMMANENCE = (
    'Liquefaction', 'Induration', 'Detonation', 'Scission',
    'Impaction', 'Reverberation', 'Transfixion', 'Compression',
)
_LEVEL_ROW = re.compile(r'^\s*\[(\d+)\]\s*=.*?\blevels=\{([^}]*)\}')
_JOB_LEVEL = re.compile(r'\[(\d+)\]=(\d+)')
_AVATARS = {
    'Carbuncle': (513,), 'Cait Sith': (521, 780), 'Fenrir': (528, 529, 534),
    'Ifrit': (544, 546, 547, 550), 'Titan': (560, 562, 563, 566, 570),
    'Leviathan': (576, 578, 582), 'Garuda': (592, 598), 'Shiva': (608, 612, 614),
    'Ramuh': (624, 630, 634), 'Diabolos': (656, 667), 'Siren': (961, 964, 970),
}
_AUTOMATONS = {
    'Harlequin': (1943, 2067, 2301),
    'Stormwaker': (1943, 2067, 2301),
    'Valoredge': (1940, 1941, 2065, 2299, 2743),
    'Sharpshot': (1942, 2066, 2300, 2744),
}


@dataclass(frozen=True)
class ExtraAction:
    id: int
    name: str
    kind: str
    properties: tuple[str, ...]
    minimum_level: int = 1
    cost: int = 1


def action_kind(job_id: int) -> str:
    return _ACTION_KIND.get(job_id, '')


def pet_options(job_id: int) -> tuple[str, ...]:
    if job_id == SMN:
        return tuple(sorted(_AVATARS))
    if job_id == PUP:
        return tuple(sorted(_AUTOMATONS))
    return ()


def action_candidates(windower_dir: str, job_id: int, level: int, pet: str = '') -> tuple[ExtraAction, ...]:
    if job_id in (SCH, BLU):
        actions = item_res.cached('skillchain_spells', windower_dir, 'spells.lua', _spells)
        options = actions[job_id]
    elif job_id in (BST, SMN, PUP):
        job_actions = item_res.cached('skillchain_pet_commands', windower_dir, 'job_abilities.lua', _rows)
        monster_actions = item_res.cached('skillchain_pet_moves', windower_dir, 'monster_abilities.lua', _rows)
        options = _pet_moves(job_id, pet, job_actions, monster_actions)
    else:
        return ()
    return tuple(sorted(
        (action for action in options if action.minimum_level <= level),
        key=lambda action: action.name.casefold(),
    ))


def action_limits(job_id: int, level: int, rapid: bool, charges: int) -> int:
    if job_id == SCH:
        maximum = 5 if level >= 90 else 4
        if not 1 <= charges <= maximum:
            raise ValueError(f'Choose 1 to {maximum} available stratagem charges.')
        return charges
    if job_id == BST:
        if not 1 <= charges <= 3:
            raise ValueError('Choose 1 to 3 available Ready charges.')
        return charges
    if job_id == SMN:
        if rapid and level < 96:
            raise ValueError('Astral Conduit requires Summoner level 96.')
        return 0 if rapid else 1
    if job_id == BLU:
        if not rapid and level < 40:
            raise ValueError('Chain Affinity requires Blue Mage level 40. Select active Azure Lore to plan spells below that level.')
        return 0 if rapid else 1
    return 0


def _rows(path: str | None) -> dict[int, dict]:
    return {row['id']: row for row in item_res.parse_rows(path) if 'id' in row} if path else {}


def immanence_spell(spell_id: int) -> bool:
    return (144 <= spell_id <= 173 or 278 <= spell_id <= 285
            or spell_id == 503 or 885 <= spell_id <= 892)


def _spells(path: str | None) -> dict[int, list[ExtraAction]]:
    actions = {SCH: [], BLU: []}
    if not path:
        return actions

    levels = {}
    try:
        with Path(path).open(encoding='utf-8', errors='replace') as source:
            for line in source:
                match = _LEVEL_ROW.match(line)
                if match:
                    levels[int(match[1])] = {int(job): int(level) for job, level in _JOB_LEVEL.findall(match[2])}
    except OSError:
        return actions

    for spell_id, row in _rows(path).items():
        job_levels = levels.get(spell_id, {})
        if row.get('type') == 'BlueMagic' and spell_id in _BLUE_PROPERTIES and BLU in job_levels:
            actions[BLU].append(ExtraAction(
                spell_id, row['en'], _ACTION_KIND[BLU], _BLUE_PROPERTIES[spell_id], job_levels[BLU],
            ))
        elif SCH in job_levels and immanence_spell(spell_id):
            # Windower encodes JP-gated spells as values such as 1200. The player confirms the unlock.
            element = row.get('element')
            if row.get('type') == 'BlackMagic' and isinstance(element, int) and 0 <= element < len(_IMMANENCE):
                level = 99 if job_levels[SCH] > 99 else job_levels[SCH]
                actions[SCH].append(ExtraAction(spell_id, row['en'], _ACTION_KIND[SCH], (_IMMANENCE[element],), max(87, level)))
    return actions


def _properties(row: dict) -> tuple[str, ...]:
    return tuple(row[field] for field in ('skillchain_a', 'skillchain_b', 'skillchain_c') if row.get(field))


def _pet_moves(job_id: int, pet: str, job_actions: dict[int, dict], monster_actions: dict[int, dict]) -> list[ExtraAction]:
    kind = _ACTION_KIND[job_id]
    if job_id == SMN:
        return [
            ExtraAction(action_id, row['en'], kind, _properties(row))
            for action_id in _AVATARS.get(pet, ())
            if (row := job_actions.get(action_id)) and row.get('type') == 'BloodPactRage' and _properties(row)
        ]
    if job_id == PUP:
        return [
            ExtraAction(action_id, row['en'], kind, _properties(row))
            for action_id in _AUTOMATONS.get(pet, ())
            if (row := monster_actions.get(action_id)) and _properties(row)
        ]

    # Ready uses command IDs in job_abilities and distinct execution IDs in monster_abilities.
    executed = {row['en']: _properties(row) for action_id, row in monster_actions.items()
                if 3840 <= action_id <= 4000 and row.get('en') and _properties(row)}
    return [
        ExtraAction(action_id, row['en'], kind, executed[row['en']], cost=row['mp_cost'])
        for action_id, row in job_actions.items()
        if row.get('type') == 'Monster' and row.get('recast_id') == 102
        and row.get('en') in executed and 1 <= row.get('mp_cost', 0) <= 3
    ]
