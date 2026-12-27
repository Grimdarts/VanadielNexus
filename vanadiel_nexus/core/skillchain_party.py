"""Turn exact equipment and confirmed weapon skills into planner actions."""

from dataclasses import dataclass

from . import item_res, skillchain_actions
from .skillchains import PartyAction, WeaponSkill, weapon_skills

_WEAPON_SLOTS = ('main', 'range')
# May 2023 Square Enix update roster, matched to Windower's weapon skill IDs.
_PRIME_SKILL_IDS = frozenset({62, 78, 94, 110, 126, 142, 159, 204, 222, 231, 232, 233, 234, 235})

# Each associated merit skill gains this additional property under Aeonic aftermath.
# Cross-reference: https://github.com/Ivaar/Skillchains/blob/master/skills.lua
_AEONIC_PROPERTIES = {
    15: 'Light', 60: 'Light', 77: 'Darkness', 93: 'Light', 109: 'Darkness',
    125: 'Darkness', 141: 'Light', 157: 'Light', 174: 'Light', 191: 'Darkness',
    203: 'Light', 221: 'Light', 224: 'Light', 226: 'Darkness',
}


@dataclass(frozen=True)
class AeonicAftermath:
    weapon_id: int
    level: int


@dataclass(frozen=True)
class ExtraSelection:
    action_ids: tuple[int, ...]
    pet: str = ''
    rapid: bool = False
    charges: int = 2


@dataclass(frozen=True)
class PartyMember:
    name: str
    job_id: int
    level: int
    weapon_ids: tuple[int, ...]
    confirmed_skill_ids: tuple[int, ...]
    aftermath: AeonicAftermath | None = None
    extra: ExtraSelection | None = None
    max_steps: int | None = None


class PartyCatalog:
    """Windower equipment and weapon skill records used by the party editor."""

    def __init__(self, windower_dir: str):
        self.windower_dir = windower_dir
        self.skills = {skill.id: skill for skill in weapon_skills(windower_dir)}
        skill_types = {skill.combat_skill_id for skill in self.skills.values()}
        self.weapons = {
            item.id: item for item in item_res.items(windower_dir).values()
            if item.category == 'Weapon' and item.skill in skill_types
            and any(item_res.fits(item, slot) for slot in _WEAPON_SLOTS)
        }

        names = {skill.name.casefold(): skill_id for skill_id, skill in self.skills.items()
                 if skill_id in _PRIME_SKILL_IDS or skill_id in _AEONIC_PROPERTIES}
        self.prime_grants, self.aeonic_grants = item_res.cached(
            ('skillchain_weapon_grants', tuple(sorted(names.items()))), windower_dir, 'item_descriptions.lua',
            lambda path: _weapon_grants(path, names),
        ) if names else ({}, {})

    def weapons_for(self, job_id: int, level: int, slot: str) -> tuple[item_res.Item, ...]:
        if slot not in _WEAPON_SLOTS:
            raise ValueError(f'Unsupported weapon slot: {slot}')
        return tuple(sorted(
            (item for item in self.weapons.values()
             if item_res.fits(item, slot) and item_res.wearable(item, job_id, level)),
            key=lambda item: (item.en.casefold(), item.id),
        ))

    def skill_candidates(self, weapon_ids: tuple[int, ...], *, in_sortie: bool = False) -> tuple[WeaponSkill, ...]:
        """Filter by weapon type and verified exact-weapon restrictions."""
        skill_types = {self.weapons[weapon_id].skill for weapon_id in weapon_ids}
        permitted_prime = {
            skill_id for weapon_id in weapon_ids if weapon_id in self.prime_grants
            for skill_id, sortie_only in (self.prime_grants[weapon_id],)
            if in_sortie or not sortie_only
        }
        return tuple(sorted(
            (skill for skill in self.skills.values() if skill.combat_skill_id in skill_types
             and (skill.id not in _PRIME_SKILL_IDS or skill.id in permitted_prime)),
            key=lambda skill: skill.name.casefold(),
        ))

    def extra_candidates(self, job_id: int, level: int, pet: str = '') -> tuple[skillchain_actions.ExtraAction, ...]:
        return skillchain_actions.action_candidates(self.windower_dir, job_id, level, pet)

    def actions(self, member: PartyMember, *, in_sortie: bool = False) -> tuple[PartyAction, ...]:
        name = member.name.strip()
        if not name:
            raise ValueError('Enter a name for each party member.')
        if member.max_steps is not None and (
            isinstance(member.max_steps, bool) or not isinstance(member.max_steps, int) or member.max_steps < 1
        ):
            raise ValueError(f'{name}: most steps must be at least 1, or left blank for no limit.')
        occupied_slots = set()
        for weapon_id in member.weapon_ids:
            item = self.weapons.get(weapon_id)
            if item is None:
                raise ValueError(f'{name}: unknown weapon item {weapon_id}.')
            if not item_res.wearable(item, member.job_id, member.level):
                raise ValueError(f'{name}: the selected job and level cannot equip {item.en}.')
            slot = next(slot for slot in _WEAPON_SLOTS if item_res.fits(item, slot))
            if slot in occupied_slots:
                raise ValueError(f'{name}: choose at most one weapon for each slot.')
            occupied_slots.add(slot)

        aftermath_skill = None
        if member.aftermath is not None:
            if member.aftermath.weapon_id not in member.weapon_ids or member.aftermath.level not in (1, 2, 3):
                raise ValueError(f'{name}: choose active aftermath from an equipped Aeonic weapon.')
            aftermath_skill = self.skills.get(self.aeonic_grants.get(member.aftermath.weapon_id))
            if aftermath_skill is None:
                raise ValueError(f'{name}: choose active aftermath from an equipped Aeonic weapon.')

        candidates = {skill.id: skill for skill in self.skill_candidates(member.weapon_ids, in_sortie=in_sortie)}
        actions = []
        for skill_id in dict.fromkeys(member.confirmed_skill_ids):
            skill = candidates.get(skill_id)
            if skill is None:
                if skill_id in _PRIME_SKILL_IDS and skill_id in self.skills:
                    skill_name = self.skills[skill_id].name
                    raise ValueError(f'{name}: {skill_name} requires a Prime weapon that grants it in this area.')
                raise ValueError(f'{name}: weapon skill {skill_id} does not match the selected weapons.')
            properties = skill.properties
            aftermath_level = 0
            if aftermath_skill and skill.combat_skill_id == aftermath_skill.combat_skill_id:
                aftermath_level = member.aftermath.level
                if skill.id == aftermath_skill.id:
                    properties = tuple(dict.fromkeys((*properties, _AEONIC_PROPERTIES[skill.id])))
            actions.append(PartyAction(name, skill.name, properties, aftermath_level))
        if member.extra and member.extra.action_ids:
            options = {option.id: option for option in self.extra_candidates(member.job_id, member.level, member.extra.pet)}
            limit = skillchain_actions.action_limits(member.job_id, member.level, member.extra.rapid, member.extra.charges)
            for action_id in dict.fromkeys(member.extra.action_ids):
                option = options.get(action_id)
                if option is None:
                    raise ValueError(f'{name}: action {action_id} is unavailable for this job, level, or pet.')
                if limit and option.cost > limit:
                    raise ValueError(f'{name}: {option.name} needs {option.cost} charges.')
                actions.append(PartyAction(
                    name, option.name, option.properties, kind=option.kind, route_limit=limit, route_cost=option.cost,
                ))
        if not actions:
            raise ValueError(f'{name}: select at least one weapon skill, spell, or pet action available in game.')
        return tuple(actions)


def _weapon_grants(path: str | None, skill_names: dict[str, int]):
    """Read Prime area restrictions and Aeonic merit skill grants from exact item descriptions."""
    prime = {}
    aeonic = {}
    for row in item_res.parse_rows(path) if path else ():
        lines = tuple(line.strip().casefold() for line in row.get('en', '').splitlines())
        if 'ultimate skillchain' in lines:
            for line in lines:
                skill_id = skill_names.get(line.strip('"'))
                if skill_id in _AEONIC_PROPERTIES:
                    aeonic[row['id']] = skill_id
                    break
        else:
            for line in lines:
                area, separator, name = line.partition(': ')
                skill_id = skill_names.get(name if area == 'sortie' and separator else line)
                if skill_id in _PRIME_SKILL_IDS:
                    prime[row['id']] = (skill_id, area == 'sortie')
                    break
    return prime, aeonic
