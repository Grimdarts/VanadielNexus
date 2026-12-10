"""S14: every upgrade stage of every Artifact, Relic and Empyrean piece, and the next one for what you own.

The stages come from resources/jse_upgrades.json (built by tools/build_jse_upgrades.py from BG-Wiki; item IDs from
Windower's res/items.lua). A piece's stages run from the first piece you can get (often the old, pre-reforge
version such as Warlock's or Estoqueur's) to the top reforged tier. Each stage says which item it needs
(`needs_item_id`), so the next step for a scanned item is simply the stages that need that item.

Some items have two ways forward: an old piece can be upgraded (optional) or reforged straight away. The main route
comes first; the others are listed as alternatives.
"""
import json
from functools import lru_cache

from .equipment_matching import identity
from .paths import resource_path

OLD = 'Old'  # the Tier column word for an old, pre-reforge piece (fits the narrow column)


@lru_cache(maxsize=1)
def catalog() -> dict:
    with open(resource_path('jse_upgrades.json'), encoding='utf-8') as handle:
        return json.load(handle)['jobs']


def piece(job: str, set_name: str, slot: str, *, stages=None) -> dict:
    """{base_name, stages} for one piece, or {} when the catalog doesn't know it."""
    data = stages if stages is not None else catalog()
    found = data.get(job, {}).get(set_name, {}).get(slot)
    return found if isinstance(found, dict) else {}


def owned_by_id(inventory, character: str = '') -> dict:
    """{item_id: first scan row} for one character's bags ('' = every character), as jse_armor.rows counts them."""
    by_id = {}
    for row in inventory or ():
        if character and identity(row.get('character')) != identity(character):
            continue
        item_id = row.get('item_id', row.get('id'))
        if isinstance(item_id, int):
            by_id.setdefault(item_id, row)
    return by_id


def best_old(found: dict, by_id: dict):
    """The furthest-along old (pre-reforge) item of this piece you own, as (stage, scan row), or (None, None)."""
    best = (None, None)
    for stage in found.get('stages', ()):
        result = stage.get('result') or {}
        if result.get('tier') == 'old' and result.get('item_id') in by_id:
            best = (stage, by_id[result['item_id']])
    return best


def _route_rank(stage) -> int:
    """Main route first: reforging (or a reforged upgrade), then the optional old upgrades."""
    result = stage.get('result') or {}
    if stage.get('step') == 'reforge':
        return 0
    return 2 if result.get('tier') == 'old' else 1


def next_stages(found: dict, owned_item_id=None, owned_tier: str = '') -> list:
    """The stages that take you on from what you own, main route first.

    owned_item_id None means you own no version yet: the ways to obtain the piece. When the exact item has no stage
    (e.g. another race's version), a stage that needs an item of the same tier is used instead."""
    stages = list(found.get('stages', ()))
    if owned_item_id is None:
        picked = [s for s in stages if s.get('step') == 'obtain']
    else:
        picked = [s for s in stages if s.get('needs_item_id') == owned_item_id]
        if not picked and owned_tier:
            tier_of = {(s.get('result') or {}).get('item_id'): (s.get('result') or {}).get('tier') for s in stages}
            want = 'old' if owned_tier == OLD else owned_tier
            picked = [s for s in stages if s.get('needs_item_id') is not None and s.get('step') != 'obtain'
                      and tier_of.get(s['needs_item_id']) == want]
            # one stage per result: race versions repeat the same upgrade
            seen, unique = set(), []
            for s in picked:
                key = (s.get('step'), (s.get('result') or {}).get('name'))
                if key not in seen:
                    seen.add(key)
                    unique.append(s)
            picked = unique
    return sorted(picked, key=_route_rank)


def summary(stage) -> str:
    """One line for the Next step column, e.g. 'Lethargy Fuseau +1 · Port Jeuno (I-8), Monisette'."""
    if not stage:
        return ''
    result = (stage.get('result') or {}).get('name', '')
    place = stage.get('where') or stage.get('how') or ''
    verb = {'obtain': 'Get', 'reforge': 'Reforge to', 'upgrade': 'Upgrade to'}.get(stage.get('step'), '')
    text = f'{verb} {result}'.strip()
    return f'{text} · {place}' if place else text


def apply(row: dict, by_id: dict, *, stages=None) -> dict:
    """Adds the upgrade path to one jse_armor.rows row, in place, and returns it.

    An old (pre-reforge) piece you own shows as tier 'Old' with its own name. Adds:
      next_stage   the main next stage (None at the top tier)
      alternatives other stages you could do instead
      next_step    the one-line summary for the table
      at_top       True when nothing is left to do
    """
    found = piece(row.get('job'), row.get('set'), row.get('slot'), stages=stages)
    row.update(next_stage=None, alternatives=[], next_step='', at_top=False)
    if not found:
        return row
    owned_id = row.get('item_id') if row.get('owned') else None
    tier = row.get('tier') or ''
    if owned_id is None:
        stage, scan = best_old(found, by_id)
        if stage is not None:
            result = stage['result']
            owned_id, tier = result['item_id'], OLD
            row.update(tier=OLD, name=result['name'], item_id=owned_id, owned=True, old=True,
                       location=scan.get('bag') or '')
    following = next_stages(found, owned_id, tier)
    if not following:
        row['at_top'] = owned_id is not None
        row['next_step'] = 'Fully upgraded' if row['at_top'] else ''
        return row
    row['next_stage'] = following[0]
    row['alternatives'] = following[1:]
    row['next_step'] = summary(following[0])
    return row


def materials(stage) -> list:
    """The stage's materials as the materials checklist expects them: [{name, need, item_id}]."""
    if not stage:
        return []
    return [{'name': m['name'], 'need': int(m.get('need') or 1), 'item_id': m.get('item_id')}
            for m in stage.get('materials', ()) if m.get('name')]
