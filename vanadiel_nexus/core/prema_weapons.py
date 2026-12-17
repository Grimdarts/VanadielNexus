"""S11: Relic, Mythic, Empyrean, Aeonic, Ergon and Prime weapons read from the inventory scan.

The owner's call (CLAUDE-20261208-01, 2026-12-08): the Weapons tab shows only the weapons you own, at any stage, plus
the ones you add yourself to plan for. The weapon list and item IDs per stage come from
resources/prema_weapons.json (built by tools/build_prema_weapons.py from the game's item list).
"""
import json
from functools import lru_cache

from .equipment_matching import identity
from .paths import resource_path

TYPES = ('Relic', 'Mythic', 'Empyrean', 'Aeonic', 'Ergon', 'Prime')


@lru_cache(maxsize=1)
def catalog() -> tuple:
    with open(resource_path('prema_weapons.json'), encoding='utf-8') as handle:
        return tuple(json.load(handle)['weapons'])


def find(name: str, weapons=None) -> dict | None:
    key = identity(name)
    return next((w for w in (weapons if weapons is not None else catalog()) if identity(w['name']) == key), None)


def for_job(job: str, weapons=None) -> list:
    """Weapons this job can use, by type then name (the Add weapon list)."""
    weapons = weapons if weapons is not None else catalog()
    return sorted((w for w in weapons if not job or job in w['jobs']),
                  key=lambda w: (TYPES.index(w['type']), w['name']))


def job_label(weapon: dict) -> str:
    jobs = weapon.get('jobs') or []
    return '/'.join(jobs) if len(jobs) <= 3 else f"{'/'.join(jobs[:2])} +{len(jobs) - 2}"


def owned(inventory, character: str = '', weapons=None) -> list:
    """Every listed weapon the character has, at its best stage: {name, type, jobs, stage, item_id, location}."""
    weapons = weapons if weapons is not None else catalog()
    mine = {}
    for row in inventory:
        if character and identity(row.get('character')) != identity(character):
            continue
        item_id = row.get('item_id', row.get('id'))
        if isinstance(item_id, int):
            mine.setdefault(item_id, row)
    result = []
    for weapon in weapons:
        best = None
        for item_id, stage in weapon['stages']:  # ordered lowest stage first
            if item_id in mine:
                best = (item_id, stage)
        if best:
            result.append({'name': weapon['name'], 'type': weapon['type'], 'jobs': list(weapon['jobs']),
                           'stage': best[1], 'item_id': best[0], 'location': mine[best[0]].get('bag') or ''})
    return result
