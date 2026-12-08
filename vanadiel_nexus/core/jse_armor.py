"""S11: every job's Artifact, Relic and Empyrean armour, with the tier read from the inventory scan.

The pieces and their item IDs per tier come from resources/jse_armor.json (built by tools/build_jse_armor.py from
the game's item list). Scan rows are matched by item ID only: the game's names differ between tiers.
"""
import json
from functools import lru_cache

from .equipment_matching import identity
from .paths import resource_path

# The game's job numbering (res/items.lua `jobs` bit n = JOBS[n-1]).
JOBS = ('WAR', 'MNK', 'WHM', 'BLM', 'RDM', 'THF', 'PLD', 'DRK', 'BST', 'BRD', 'RNG', 'SAM', 'NIN', 'DRG', 'SMN',
        'BLU', 'COR', 'PUP', 'DNC', 'SCH', 'GEO', 'RUN')
SETS = ('AF', 'Relic', 'Empyrean')
SLOTS = ('Head', 'Body', 'Hands', 'Legs', 'Feet')
TIERS = ('NQ', '+1', '+2', '+3', '+4')
NOT_OWNED = 'None'  # fits the narrow Tier column (players' saved widths keep it at 60px)


def max_tier(set_name: str) -> str:
    """Artifact and Relic armour go to +4; Empyrean stops at +3."""
    return '+3' if set_name == 'Empyrean' else '+4'


@lru_cache(maxsize=1)
def catalog() -> dict:
    with open(resource_path('jse_armor.json'), encoding='utf-8') as handle:
        return json.load(handle)['jobs']


def piece_key(job: str, set_name: str, slot: str) -> str:
    """Stable key for the player's own notes on one piece, e.g. 'rdm-empyrean-legs'."""
    return f'{job}-{set_name}-{slot}'.lower()


def rows(job: str, inventory, character: str = '', *, pieces=None) -> list:
    """One row per piece of this job (15), with the best tier the character owns and the bag it is in.

    character '' means no character is known yet: every character's bags count, as on Guide upgrades.
    """
    pieces = pieces if pieces is not None else catalog()
    mine = [r for r in inventory if not character or identity(r.get('character')) == identity(character)]
    by_id = {}
    for row in mine:
        item_id = row.get('item_id', row.get('id'))
        if isinstance(item_id, int):
            by_id.setdefault(item_id, row)
    result = []
    for set_name in SETS:
        for slot in SLOTS:
            piece = pieces.get(job, {}).get(set_name, {}).get(slot)
            if not piece:
                continue
            tier, item_id, where = NOT_OWNED, None, ''
            for name in reversed(TIERS):
                found = next((i for i in piece['ids'].get(name, ()) if i in by_id), None)
                if found is not None:
                    tier, item_id = name, found
                    where = by_id[found].get('bag') or ''
                    break
            result.append({'id': piece_key(job, set_name, slot), 'job': job, 'set': set_name, 'slot': slot,
                           'name': piece['name'] if tier in (NOT_OWNED, 'NQ') else f"{piece['name']} {tier}",
                           'base_name': piece['name'], 'tier': tier, 'item_id': item_id or piece['ids']['NQ'][0],
                           'owned': item_id is not None, 'location': where, 'max_tier': max_tier(set_name)})
    return result


def match_old_record(job: str, record: dict) -> str:
    """The piece a hand-typed jse_by_job record is about ('' when it doesn't name one), by set and slot."""
    typed = str(record.get('set') or '').strip().lower()
    set_name = ('AF' if typed == 'af' or typed.startswith('art') else 'Relic' if typed.startswith('rel')
                else 'Empyrean' if typed.startswith('emp') else None)  # 'Empy' is common
    slot = str(record.get('slot') or '').strip().title()
    if set_name is None or slot not in SLOTS or job not in JOBS:
        return ''
    return piece_key(job, set_name, slot)
