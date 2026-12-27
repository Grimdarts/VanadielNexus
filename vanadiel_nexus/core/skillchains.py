"""Offline skillchain routes for a party's explicitly available actions."""

from collections.abc import Callable, Iterable, Iterator, Mapping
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


def skillchain_level(result: str | None) -> int:
    if result in _TERMINAL:
        return 4
    return {1: 1, 2: 2, 4: 3}.get(len(_BURST_ELEMENTS.get(result, ())), 0)


def chain_result(opening: tuple[str, ...], closer: PartyAction, count: int = 2) -> str | None:
    """Resolve one transition in game property order. Count includes both actions."""
    result = next((
        _TRANSITIONS[prop][closing]
        for prop in opening
        for closing in closer.properties
        if closing in _TRANSITIONS.get(prop, {})
    ), None)
    if closer.aeonic_aftermath and count >= 5 - closer.aeonic_aftermath:
        return _ULTIMATE.get(result, result)
    return result


def route_member_counts(route: tuple[ChainStep, ...]) -> tuple[tuple[str, int], ...]:
    """Return (member, step_count) in first-appearance order for members acting 2+ times."""
    counts: dict[str, int] = {}
    for step in route:
        counts[step.action.member] = counts.get(step.action.member, 0) + 1
    return tuple((member, count) for member, count in counts.items() if count >= 2)


def consecutive_ws_members(route: tuple[ChainStep, ...]) -> tuple[str, ...]:
    """Return members who perform 2+ weaponskills in a row, in first-occurrence order."""
    found: list[str] = []
    seen: set[str] = set()
    for prev, curr in zip(route, route[1:]):
        if (
            prev.action.member == curr.action.member
            and prev.action.kind == 'Weapon skill'
            and curr.action.kind == 'Weapon skill'
            and curr.action.member not in seen
        ):
            seen.add(curr.action.member)
            found.append(curr.action.member)
    return tuple(found)


CHAT_LIMIT = 120  # the same safe length the Combat Parser's chat line uses


def _short_names(names: list[str]) -> dict[str, str]:
    """The shortest clear piece of each name: its start, or its end when the starts are alike."""
    for cut in (slice(5), slice(6), slice(-5, None), slice(-6, None)):
        short = {name: name[cut] for name in names}
        if len(set(short.values())) == len(short):
            return short
    return {name: name for name in names}


def route_chat_line(route: tuple[ChainStep, ...]) -> str:
    """One line for party chat, trimmed in stages until it fits: middle results, bursts, names, then skills."""
    names = list(dict.fromkeys(step.action.member for step in route))
    full = {name: name for name in names}
    short = _short_names(names)
    result = route[-1].result or ''
    bursts = '/'.join(route[-1].burst_elements)

    def line(who, *, middle=False, burst=True, clip=None):
        steps = []
        for step in route:
            skill = step.action.name.removeprefix('Tachi: ').removeprefix('Blade: ')
            text = f'{who[step.action.member]} {skill[:clip].strip()}'
            if middle and step.result and step is not route[-1]:
                text += f' ({step.result})'
            steps.append(text)
        return ' > '.join(steps) + f' = {result}' + (f', MB {bursts}' if burst and bursts else '')

    for text in (
        line(full, middle=True), line(full), line(short), line(full, burst=False), line(short, burst=False),
        line(short, burst=False, clip=12),
    ):
        if len(text) <= CHAT_LIMIT:
            return text
    return line(short, burst=False, clip=7)[:CHAT_LIMIT]


def skillchain_routes(
    actions: Iterable[PartyAction], *, max_steps: int, min_steps: int = 2,
    target: str | None = None, shortest_first: bool = False, longest_first: bool = False,
    required_members: Iterable[str] | None = None,
    member_limits: Mapping[str, int] | None = None,
    rest_steps: int = 0, opener: str | None = None, closer: str | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> Iterator[tuple[ChainStep, ...]]:
    """Yield routes through the chosen number of actions, including the opener.

    Omit target to explore every result. Include one action per available
    member/skill combination. A member can act more than once unless capped by
    member_limits. Pass required_members to require every named member to act at
    least once. Set rest_steps to make each member sit out at least that many
    steps between their own (1 means no back-to-back turns), whatever the action
    kind. Name an opener or closer to fix who takes the first or last step.
    Set min_steps == max_steps for exact-length routes, and shortest_first or
    longest_first to order results by step count.
    As an offline planner this assumes the party can meet the TP and timing
    requirements. The configured Aeonic aftermath is already active before the
    opener. Actions with a route limit share their budget by member and kind.
    """
    if not 2 <= max_steps <= _MAX_STEPS:
        raise ValueError(f'max_steps must be between 2 and {_MAX_STEPS}')
    if not 2 <= min_steps <= max_steps:
        raise ValueError(f'min_steps must be between 2 and {max_steps}')
    if shortest_first and longest_first:
        raise ValueError('Choose either shortest_first or longest_first.')
    if isinstance(rest_steps, bool) or not isinstance(rest_steps, int) or rest_steps < 0:
        raise ValueError('rest_steps must be 0 or more.')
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

    cap_by_member: dict[str, int] = {}
    if member_limits:
        for member, limit in member_limits.items():
            if limit is None:
                continue
            if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
                raise ValueError(f'Invalid step limit for {member}.')
            cap_by_member[member] = limit

    if not available:
        return
    if target in _ULTIMATE.values() and not any(action.aeonic_aftermath for action in available):
        return

    available_members = {action.member for action in available}
    req_list = tuple(dict.fromkeys(required_members)) if required_members else ()
    if req_list and (len(req_list) > max_steps or any(m not in available_members for m in req_list)):
        return
    effective_min = max(min_steps, len(req_list))
    if effective_min > max_steps:
        return
    if len(available_members) < min(rest_steps + 1, effective_min):
        return
    if any(name is not None and name not in available_members for name in (opener, closer)):
        return
    if all(m in cap_by_member for m in available_members):
        if sum(cap_by_member[m] for m in available_members) < effective_min:
            return

    if target is not None:
        can_ever_produce = False
        for next_map in _TRANSITIONS.values():
            for action in available:
                res = next((next_map[c] for c in action.properties if c in next_map), None)
                if res is None:
                    continue
                if res == target or (action.aeonic_aftermath and _ULTIMATE.get(res) == target):
                    can_ever_produce = True
                    break
            if can_ever_produce:
                break
        if not can_ever_produce:
            return

    req_bit = {member: 1 << idx for idx, member in enumerate(req_list)}
    all_req_mask = (1 << len(req_list)) - 1
    limited_members = tuple(
        m for m in dict.fromkeys(a.member for a in available)
        if m in cap_by_member and cap_by_member[m] < max_steps
    )
    limit_idx = {m: idx for idx, m in enumerate(limited_members)}
    initial_member_left = tuple(cap_by_member[m] for m in limited_members)
    limited_req_bits = tuple(req_bit.get(m, 0) for m in limited_members)

    action_req_bit = {a: req_bit.get(a.member, 0) for a in available}
    action_limit_idx = {a: limit_idx.get(a.member, -1) for a in available}
    has_aeonic = any(a.aeonic_aftermath for a in available)

    @cache
    def continuations(properties: tuple[str, ...], eff_count: int) -> tuple[ChainStep, ...]:
        steps = []
        for action in available:
            result = chain_result(properties, action, eff_count)
            if result:
                steps.append(ChainStep(action, result))
        return tuple(steps)

    @cache
    def unique_continuations(properties: tuple[str, ...], eff_count: int) -> tuple[ChainStep, ...]:
        seen = set()
        deduped = []
        for step in continuations(properties, eff_count):
            a = step.action
            sig = (a.member, step.result, a.kind if a.route_limit else '', a.route_cost if a.route_limit else 0)
            if sig not in seen:
                seen.add(sig)
                deduped.append(step)
        return tuple(deduped)

    def spend_kind(action: PartyAction, spent: tuple[tuple[str, str], ...]) -> tuple[tuple[str, str], ...] | None:
        if not action.route_limit:
            return spent
        key = (action.member, action.kind)
        if spent.count(key) + action.route_cost > action.route_limit:
            return None
        return tuple(sorted(spent + (key,) * action.route_cost))

    def spend_member(idx: int, member_left: tuple[int, ...]) -> tuple[int, ...] | None:
        if idx < 0:
            return member_left
        rem = member_left[idx]
        if rem <= 0:
            return None
        return member_left[:idx] + (rem - 1,) + member_left[idx + 1:]

    def norm_left(member_left: tuple[int, ...], remaining: int, missing_mask: int) -> tuple[int, ...]:
        if not member_left:
            return ()
        slack = remaining - missing_mask.bit_count()
        return tuple(
            min(left, slack + (1 if (missing_mask & bit) else 0))
            for left, bit in zip(member_left, limited_req_bits)
        )

    openers = tuple(a for a in available if opener in (None, a.member))

    def now_resting(resting: tuple[str, ...], member: str) -> tuple[str, ...]:
        return (*resting, member)[-rest_steps:] if rest_steps else ()

    if shortest_first or longest_first or effective_min == max_steps:
        @cache
        def exact_choices(properties, eff_count, last, required_mask, deduplicate):
            steps = (unique_continuations(properties, eff_count) if deduplicate
                     else continuations(properties, eff_count))
            # A terminal chain cannot extend. At the last slot, only the
            # selected outcome can match. If every slot is needed for a
            # different member, skip other members before spending budgets.
            return tuple(
                step for step in steps
                if (not required_mask or action_req_bit[step.action] & required_mask)
                and ((target is None or step.result == target) and closer in (None, step.action.member)
                     if last else step.result not in _TERMINAL)
            )

        # resting holds the members who acted in the last rest_steps steps. It stays
        # empty without a rest rule, so normal searches keep sharing their cached look-ahead.
        @cache
        def can_finish(
            properties: tuple[str, ...], remaining: int, eff_count: int,
            spent: tuple, member_left: tuple[int, ...], missing_mask: int, resting: tuple[str, ...],
        ) -> bool:
            missing_count = missing_mask.bit_count()
            if missing_count > remaining or (cancelled and cancelled()):
                return False
            required_mask = missing_mask if missing_count == remaining else 0
            next_eff = (eff_count + 1) if has_aeonic else 0
            for step in exact_choices(properties, eff_count, remaining == 1, required_mask, True):
                a = step.action
                if a.member in resting:
                    continue
                bit = action_req_bit[a]
                next_left = spend_member(action_limit_idx[a], member_left)
                if next_left is None:
                    continue
                next_spent = spend_kind(a, spent)
                if next_spent is None:
                    continue
                if remaining == 1:
                    return True
                next_missing = missing_mask & ~bit
                if can_finish(
                    (step.result,), remaining - 1, next_eff,
                    next_spent, norm_left(next_left, remaining - 1, next_missing), next_missing,
                    now_resting(resting, a.member),
                ):
                    return True
            return False

        def exact(
            route: tuple[ChainStep, ...], properties: tuple[str, ...], remaining: int,
            spent: tuple, member_left: tuple[int, ...], missing_mask: int, resting: tuple[str, ...],
        ):
            action_count = len(route) + 1
            eff_count = action_count if has_aeonic else 0
            next_eff = (action_count + 1) if has_aeonic else 0
            missing_count = missing_mask.bit_count()
            if missing_count > remaining or (cancelled and cancelled()):
                return
            required_mask = missing_mask if missing_count == remaining else 0
            for step in exact_choices(properties, eff_count, remaining == 1, required_mask, False):
                a = step.action
                if a.member in resting:
                    continue
                bit = action_req_bit[a]
                next_left = spend_member(action_limit_idx[a], member_left)
                if next_left is None:
                    continue
                next_spent = spend_kind(a, spent)
                if next_spent is None:
                    continue
                next_missing = missing_mask & ~bit
                if remaining == 1:
                    yield (*route, step)
                elif can_finish(
                    (step.result,), remaining - 1, next_eff,
                    next_spent, norm_left(next_left, remaining - 1, next_missing), next_missing,
                    now_resting(resting, a.member),
                ):
                    yield from exact(
                        (*route, step), (step.result,), remaining - 1, next_spent, next_left, next_missing,
                        now_resting(resting, a.member),
                    )

        depths = (
            range(max_steps - 1, effective_min - 2, -1)
            if longest_first else range(effective_min - 1, max_steps)
        )
        start_eff = 2 if has_aeonic else 0
        for remaining in depths:
            for action in openers:
                if cancelled and cancelled():
                    return
                next_left = spend_member(action_limit_idx[action], initial_member_left)
                if next_left is None:
                    continue
                next_spent = spend_kind(action, ())
                if next_spent is None:
                    continue
                next_missing = all_req_mask & ~action_req_bit[action]
                if can_finish(
                    action.properties, remaining, start_eff,
                    next_spent, norm_left(next_left, remaining, next_missing), next_missing,
                    now_resting((), action.member),
                ):
                    yield from exact(
                        (ChainStep(action),), action.properties, remaining, next_spent, next_left, next_missing,
                        now_resting((), action.member),
                    )
        return

    def extend(
        route: tuple[ChainStep, ...], properties: tuple[str, ...],
        spent: tuple, member_left: tuple[int, ...], missing_mask: int,
    ) -> Iterator[tuple[ChainStep, ...]]:
        if cancelled and cancelled():
            return
        action_count = len(route) + 1
        eff_count = action_count if has_aeonic else 0
        slots_after = max_steps - action_count
        for step in continuations(properties, eff_count):
            a = step.action
            if rest_steps and any(past.action.member == a.member for past in route[-rest_steps:]):
                continue
            next_left = spend_member(action_limit_idx[a], member_left)
            if next_left is None:
                continue
            next_spent = spend_kind(a, spent)
            if next_spent is None:
                continue
            next_missing = missing_mask & ~action_req_bit[a]
            if next_missing.bit_count() > slots_after:
                continue
            extended = (*route, step)
            if (action_count >= effective_min and next_missing == 0 and (target is None or target == step.result)
                    and closer in (None, a.member)):
                yield extended
            if action_count < max_steps and step.result not in _TERMINAL:
                yield from extend(extended, (step.result,), next_spent, next_left, next_missing)

    for action in openers:
        if cancelled and cancelled():
            return
        next_left = spend_member(action_limit_idx[action], initial_member_left)
        if next_left is None:
            continue
        next_spent = spend_kind(action, ())
        if next_spent is None:
            continue
        next_missing = all_req_mask & ~action_req_bit[action]
        if next_missing.bit_count() > max_steps - 1:
            continue
        yield from extend((ChainStep(action),), action.properties, next_spent, next_left, next_missing)
