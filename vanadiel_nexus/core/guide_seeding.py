"""Guide seeding (contract v1.2 §5): turn one T7 Guide revision into a per-slot fill plan for a framework set.

Qt-free. `propose()` matches every selected guide slot against the character's inventory snapshot with the same
strict rules the Guides page uses (item ID, rank/path/augment requirements, one physical copy per slot), and says
for each slot whether an owned copy can be written, whether an owned piece from a fallback revision can stand in,
or whether it is missing. `picks()` turns the player's choices into the (slot, owned row) list that
`framework_edit.plan_set_fill` writes in one transaction.

Missing-piece choices (per slot, chosen in the preview):
- KEEP: leave the set's current slot alone (the default for a missing piece).
- FALLBACK: write the owned piece from a fallback revision (shown as "fallback from <label>").
- UNSET: write nothing for that slot (no key, never `{empty=true}`); optionally add the guide piece to the
  Wishlist (app data only).

The T7 catalog has no tier ladder, so the fallbacks offered are the set's other revisions, newest first, as the
caller passes them. Unowned pieces are never written.
"""
from dataclasses import dataclass, field

from .equipment_matching import SLOTS, allocate_requirements, identity
from .item_res import bag_key

WRITE, KEEP, FALLBACK, UNSET = 'write', 'keep', 'fallback', 'unset'
WEAPON_KEPT = 'weapon_kept'      # status: a weapon slot (or its ammo) guide seeding never changes


@dataclass
class SlotProposal:
    slot: str                    # canonical slot name
    guide_name: str              # the guide's piece ('' when the guide leaves the slot out)
    guide_item_id: object
    status: str                  # 'owned' | 'fallback' | 'missing' | 'not_in_guide' | WEAPON_KEPT
    row: object = None           # the owned inventory row to write (owned), or the fallback's row
    fallback_label: str = ''     # which revision the fallback comes from
    choice: str = KEEP
    wishlist: bool = False       # with UNSET: also add the guide piece to the Wishlist
    choices: tuple = field(default=(KEEP,))


def _observed(inventory, character, bags):
    """Inventory rows of this character, tagged for strict allocation, each remembering its source row."""
    bag_ids = {bag_key(b['en']): b['id'] for b in bags}
    out = []
    for index, row in enumerate(inventory or ()):
        if row.get('character') is not None and identity(row.get('character')) != identity(character):
            continue
        bag_id = row.get('bag_id')
        if type(bag_id) is not int:
            bag_id = bag_ids.get(bag_key(row.get('bag')))
        count = row.get('count', 1)
        out.append({**row, 'character_key': character, 'item_id': row.get('item_id', row.get('id')),
                    'bag_id': bag_id, 'count': count if type(count) is int and 1 <= count <= 9999 else 1,
                    '_source': index})
    return out


def _owned_by_slot(revision, observed, character, equippable):
    slots = [s for s in revision.get('slots', []) if s.get('state') == 'selected']
    allocation = allocate_requirements(slots, observed, character, equippable_bag_ids=equippable)
    expanded = [row for row in observed for _ in range(row['count'])]
    found = {}
    for slot, match in allocation.items():
        if match.get('owned') and match.get('unit') is not None:
            found[slot] = expanded[match['unit']]['_source']
    return found


def propose(revision, inventory, character, *, bags=(), fallbacks=(), items=None):
    """[SlotProposal] for every slot, in SLOTS order. `fallbacks` are other revisions of the same guide set,
    in the order to try them. `items` (id -> resource) only improves names."""
    items = items or {}
    equippable = {b['id'] for b in bags if b.get('equippable') is True}
    observed = _observed(inventory, character, bags)
    owned = _owned_by_slot(revision, observed, character, equippable)
    used = set(owned.values())
    fallback_owned = [(_owned_by_slot(r, observed, character, equippable), r) for r in fallbacks]
    by_slot = {s['slot']: s for s in revision.get('slots', [])}
    proposals = []
    for slot in SLOTS:
        record = by_slot.get(slot)
        if record is None or record.get('state') != 'selected':
            proposals.append(SlotProposal(slot, '', None, 'not_in_guide'))
            continue
        resource = items.get(record.get('item_id'))
        name = getattr(resource, 'en', None) or record.get('name') or f'Item #{record.get("item_id")}'
        if slot in owned:
            proposals.append(SlotProposal(slot, name, record.get('item_id'), 'owned', inventory[owned[slot]],
                                          choice=WRITE, choices=(WRITE, KEEP)))
            continue
        fallback = None
        for found, other in fallback_owned:
            source = found.get(slot)
            if source is not None and source not in used:
                fallback = (source, other)
                break
        if fallback is not None:
            used.add(fallback[0])
            proposals.append(SlotProposal(slot, name, record.get('item_id'), 'fallback', inventory[fallback[0]],
                                          fallback[1].get('label', ''), choice=KEEP,
                                          choices=(KEEP, FALLBACK, UNSET)))
        else:
            proposals.append(SlotProposal(slot, name, record.get('item_id'), 'missing', choice=KEEP,
                                          choices=(KEEP, UNSET)))
    return proposals


def picks(proposals):
    """(slot, owned row) for every slot the player chose to write (owned pieces and chosen fallbacks)."""
    out = []
    for p in proposals:
        if p.choice not in p.choices:
            raise ValueError(f'{p.slot}: "{p.choice}" is not a choice for this slot')
        if (p.choice == WRITE and p.status == 'owned') or (p.choice == FALLBACK and p.status == 'fallback'):
            out.append((p.slot, p.row))
    return out


def wishlist_additions(proposals):
    """Guide pieces the player asked to add to the Wishlist (UNSET + wishlist)."""
    return [(p.slot, p.guide_name, p.guide_item_id) for p in proposals
            if p.choice == UNSET and p.wishlist and p.status in ('missing', 'fallback')]


def keeps(proposals):
    """Slots whose current value the player chose to keep (only meaningful when replacing an occupied set)."""
    return [p.slot for p in proposals if p.choice == KEEP]


def for_free_destination(proposals):
    """A free destination has nothing to keep: KEEP becomes UNSET (no key) for every slot."""
    for p in proposals:
        p.choices = tuple(dict.fromkeys(UNSET if c == KEEP else c for c in p.choices))  # (KEEP, UNSET): once
        if p.choice == KEEP:
            p.choice = UNSET
    return proposals
