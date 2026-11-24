"""Offline skillchain routes for a party's explicitly available actions."""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from functools import cache

from .item_res import cached, parse_rows


_BURST_ELEMENTS = {
    'Liquefaction': ('Fire',),
    'Induration': ('Ice',),
    'Detonation': ('Wind',),
    'Scission': ('Earth',),
    'Impaction': ('Lightning',),
    'Reverberation': ('Water',),
    'Transfixion': ('Light',),
    'Compression': ('Dark',),
    'Fusion': ('Fire', 'Light'),
    'Fragmentation': ('Wind', 'Lightning'),
    'Distortion': ('Ice', 'Water'),
    'Gravitation': ('Earth', 'Dark'),
    'Light': ('Fire', 'Wind', 'Lightning', 'Light'),
    'Darkness': ('Ice', 'Earth', 'Water', 'Dark'),
}

# Ordered property pair -> resonating result. Cross-reference:
# https://github.com/Ivaar/Skillchains/blob/master/Skillchains.lua
_TRANSITIONS = {
    'Liquefaction': {'Impaction': 'Fusion', 'Scission': 'Scission'},
    'Induration': {'Reverberation': 'Fragmentation', 'Compression': 'Compression', 'Impaction': 'Impaction'},
    'Detonation': {'Compression': 'Gravitation', 'Scission': 'Scission'},
    'Scission': {'Liquefaction': 'Liquefaction', 'Reverberation': 'Reverberation', 'Detonation': 'Detonation'},
    'Impaction': {'Liquefaction': 'Liquefaction', 'Detonation': 'Detonation'},
    'Reverberation': {'Induration': 'Induration', 'Impaction': 'Impaction'},
    'Transfixion': {'Scission': 'Distortion', 'Reverberation': 'Reverberation', 'Compression': 'Compression'},
    'Compression': {'Transfixion': 'Transfixion', 'Detonation': 'Detonation'},
    'Fusion': {'Fragmentation': 'Light', 'Gravitation': 'Gravitation'},
    'Fragmentation': {'Fusion': 'Light', 'Distortion': 'Distortion'},
    'Distortion': {'Gravitation': 'Darkness', 'Fusion': 'Fusion'},
    'Gravitation': {'Distortion': 'Darkness', 'Fragmentation': 'Fragmentation'},
    'Light': {'Light': 'Double Light'},
    'Darkness': {'Darkness': 'Double Darkness'},
}
_TERMINAL = {'Double Light': 'Light', 'Double Darkness': 'Darkness', 'Radiance': 'Light', 'Umbra': 'Darkness'}
_ULTIMATE = {'Double Light': 'Radiance', 'Double Darkness': 'Umbra'}
_MAX_STEPS = 6


@dataclass(frozen=True)
class WeaponSkill:
    id: int
    name: str
    combat_skill_id: int
    properties: tuple[str, ...]


@dataclass(frozen=True)
class PartyAction:
    member: str
    name: str
    properties: tuple[str, ...]
    aeonic_aftermath: int = 0
    kind: str = 'Weapon skill'
    route_limit: int = 0
    route_cost: int = 1


@dataclass(frozen=True)
class ChainStep:
    action: PartyAction
    result: str | None = None

    @property
    def burst_elements(self) -> tuple[str, ...]:
        return _BURST_ELEMENTS.get(_TERMINAL.get(self.result, self.result), ())


def weapon_skills(windower_dir: str) -> tuple[WeaponSkill, ...]:
    """Read the base properties for chain-capable player weapon skills.

    Combat skill IDs allow the caller to filter by weapon type. The resource
    does not establish a player's job, unlocks, or weapon-specific eligibility.
    """
    return cached('skillchain_ws', windower_dir, 'weapon_skills.lua', _load_weapon_skills)


def _load_weapon_skills(path: str | None) -> tuple[WeaponSkill, ...]:
    skills = []
    for row in parse_rows(path) if path else ():
        properties = tuple(
            row[field] for field in ('skillchain_a', 'skillchain_b', 'skillchain_c') if row.get(field)
        )
        if row.get('prefix') == '/weaponskill' and row.get('skill') and properties:
            skills.append(WeaponSkill(row['id'], row['en'], row['skill'], properties))
    return tuple(skills)


def skillchain_outcomes() -> tuple[str, ...]:
    return (*_BURST_ELEMENTS, *_TERMINAL)


def skillchain_routes(
    actions: Iterable[PartyAction], *, max_steps: int, target: str | None = None,
    shortest_first: bool = False,
) -> Iterator[tuple[ChainStep, ...]]:
    """Yield routes through the chosen number of actions, including the opener.

    Omit target to explore every result. Include one action per available
    member/skill combination. A member can act more than once. As an offline
    planner this assumes the party can meet the TP and timing requirements.
    Shortest-first searches skip prefixes that cannot complete at the chosen depth.
    The configured Aeonic aftermath is already active before the opener.
    Actions with a route limit share their budget by member and action kind.
    """
    if not 2 <= max_steps <= _MAX_STEPS:
        raise ValueError(f'max_steps must be between 2 and {_MAX_STEPS}')
    if target is not None and target not in _BURST_ELEMENTS and target not in _TERMINAL:
        raise ValueError(f'Unknown skillchain: {target}')

    available = tuple(dict.fromkeys(actions))
    limits = {}
    for action in available:
        action_key = (action.member, action.kind)
        previous_limit = limits.setdefault(action_key, action.route_limit)
        if previous_limit != action.route_limit or action.route_limit < 0 or action.route_cost < 1:
            raise ValueError(f'Invalid {action.kind} budget for {action.member}.')
        if action.aeonic_aftermath not in (0, 1, 2, 3):
            raise ValueError(f'Invalid Aeonic aftermath level for {action.member}.')
        if any(prop not in _TRANSITIONS for prop in action.properties):
            raise ValueError(f'Unknown skillchain property for {action.name}: {action.properties}')

    @cache
    def continuations(properties: tuple[str, ...], action_count: int) -> tuple[ChainStep, ...]:
        steps = []
        for action in available:
            result = next((
                _TRANSITIONS[opener][closer]
                for opener in properties
                for closer in action.properties
                if closer in _TRANSITIONS[opener]
            ), None)
            if result:
                # The count includes both the opener and the closer.
                if action.aeonic_aftermath and action_count >= 5 - action.aeonic_aftermath:
                    result = _ULTIMATE.get(result, result)
                steps.append(ChainStep(action, result))
        return tuple(steps)

    def spend(action: PartyAction, spent: tuple[tuple[str, str], ...]) -> tuple[tuple[str, str], ...] | None:
        if not action.route_limit:
            return spent
        key = (action.member, action.kind)
        if spent.count(key) + action.route_cost > action.route_limit:
            return None
        return tuple(sorted(spent + (key,) * action.route_cost))

    def choices(properties: tuple[str, ...], action_count: int, spent: tuple):
        for step in continuations(properties, action_count):
            budget = spend(step.action, spent)
            if budget is not None:
                yield step, budget

    def starters():
        for action in available:
            budget = spend(action, ())
            if budget is not None:
                yield action, budget

    def extend(route: tuple[ChainStep, ...], properties: tuple[str, ...], spent: tuple) -> Iterator[tuple[ChainStep, ...]]:
        for step, budget in choices(properties, len(route) + 1, spent):
            extended = (*route, step)
            if target is None or target == step.result:
                yield extended
            if len(extended) < max_steps and step.result not in _TERMINAL:
                yield from extend(extended, (step.result,), budget)

    if shortest_first:
        @cache
        def can_finish(properties: tuple[str, ...], remaining: int, action_count: int, spent: tuple) -> bool:
            return any(
                (target is None or step.result == target) if remaining == 1 else
                (step.result not in _TERMINAL and can_finish((step.result,), remaining - 1, action_count + 1, budget))
                for step, budget in choices(properties, action_count, spent)
            )

        def exact(route: tuple[ChainStep, ...], properties: tuple[str, ...], remaining: int, spent: tuple):
            action_count = len(route) + 1
            for step, budget in choices(properties, action_count, spent):
                if remaining == 1:
                    if target is None or step.result == target:
                        yield (*route, step)
                elif step.result not in _TERMINAL and can_finish((step.result,), remaining - 1, action_count + 1, budget):
                    yield from exact((*route, step), (step.result,), remaining - 1, budget)

        for remaining in range(1, max_steps):
            for action, budget in starters():
                if can_finish(action.properties, remaining, 2, budget):
                    yield from exact((ChainStep(action),), action.properties, remaining, budget)
        return

    for action, budget in starters():
        yield from extend((ChainStep(action),), action.properties, budget)
