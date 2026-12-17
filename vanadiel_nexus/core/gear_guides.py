"""Guide equipment targets, kept separate from owned equipment and player edits."""
import re
from collections import Counter
from copy import deepcopy
from functools import lru_cache
from . import paths
from .paths import resource_path
from .equipment_matching import identity, RANK_RE, PATH_RE, requirements_match
from .guide_catalog import decode_json, index_records, records, require, text, validate_requirements


# FFXI abbreviations that title-casing GearSwap names turned into words ("Dt Idle", "Enmity Ja").
_ABBREVIATIONS = re.compile(r'\b(Dt|Pdt|Mdt|Bdt|Ja|Ws|Wsd|Tp|Fc|Sird|Mab|Hp|Mp)\b')


@lru_cache(maxsize=1)
def _display_labels():
    with open(paths.resource_path('gear_guide_labels.json'), encoding='utf-8') as source:
        return decode_json(source.read())


def display_source(source) -> str:
    """Describe the linked page without exposing the catalog's research notes."""
    return _display_labels()['sources'].get(source['id'], source.get('title') or 'Guide reference')


def display_set_name(name: str) -> str:
    """How a guide set's name is shown: "Dt Idle" reads "DT Idle". Display only: the stored target stays
    unchanged, because saved guide choices and revisions are keyed on it."""
    return _ABBREVIATIONS.sub(lambda match: match[1].upper(), _display_labels()['sets'].get(name, name))


# What each guide set is for, in picker order, with one plain line about when GearSwap would wear it.
# tools/classify_guide_sets.py gives every catalog set one of these purposes.
PURPOSES = {
    'Idle': 'Worn while standing around or moving, not fighting (GearSwap idle sets).',
    'Defense': 'Worn to take less damage: physical, magical or both (GearSwap defense / DT sets).',
    'Melee / TP': 'Worn while engaged and building TP (GearSwap engaged sets).',
    'Weapon skill': 'Worn for the moment you use this weapon skill (GearSwap precast weapon skill sets).',
    'Ranged': 'Worn while shooting (GearSwap ranged midcast sets).',
    'Precast': 'Worn as you start a spell, shot or Blood Pact to make it faster (GearSwap precast sets).',
    'Midcast: healing': 'Worn while a Cure or other healing spell lands (GearSwap midcast sets).',
    'Midcast: enhancing': 'Worn while a buff spell lands, for potency or duration (GearSwap midcast sets).',
    'Midcast: enfeebling': 'Worn while a debuff spell lands, for accuracy, potency or duration (GearSwap midcast sets).',
    'Midcast: nuking': 'Worn while a damage spell lands, including magic bursts (GearSwap midcast sets).',
    'Midcast: blue magic': 'Worn while a blue magic spell lands (GearSwap midcast sets).',
    'Midcast: ninjutsu': 'Worn while a ninjutsu spell lands (GearSwap midcast sets).',
    'Job ability': 'Worn for the moment you use this job ability (GearSwap precast job ability sets).',
    'Pet': 'Worn while your pet acts, so its move gets your gear bonuses (GearSwap pet midcast sets).',
    'Gear reference': 'Not a GearSwap set: a full AF, Relic or Empyrean set to check which pieces you own.',
}


def load_catalog(*, windower_dir=''):
    with open(resource_path('gear_guides.json'), encoding='utf-8') as source:
        catalog = decode_json(source.read())
    if isinstance(catalog, dict) and catalog.get('schema_version') == 2:
        from . import item_res
        from .guide_catalog import validate_catalog
        from .equipment_hands import hand_types
        items = item_res.items(windower_dir)
        return validate_catalog(catalog, items=items, hand_types=hand_types(items))
    # Preserve the shipped v1 catalog and its selector policy.
    require(isinstance(catalog, dict) and type(catalog.get('schema_version')) is int
            and catalog['schema_version'] == 1, 'catalog', 'expected legacy schema_version 1')
    text(catalog.get('reviewed_on'), 'catalog.reviewed_on')
    entries = index_records(catalog.get('sets'), 'sets')
    guides = records(catalog.get('guides'), 'guides')
    for guide in guides:
        text(guide.get('job'), 'guide.job')
        text(guide.get('url'), 'guide.url')
    for key, entry in entries.items():
        for field in ('label', 'url', 'purpose', 'target'):
            text(entry.get(field), key + '.' + field)
        require(entry['purpose'] in PURPOSES, key, 'unknown purpose')
        require(type(entry.get('version_rank')) is int and entry['version_rank'] >= 1,
                key, 'version rank required')
        for src in records(entry.get('sources'), key + '.sources'):
            text(src.get('job'), key + '.source.job')
            text(src.get('guide_url'), key + '.source.guide_url')
        for item in records(entry.get('items'), key + '.items'):
            text(item.get('name'), key + '.item.name')
            require(type(item.get('item_id')) is int and item['item_id'] > 0, key, 'item ID required')
            validate_requirements(item.get('requirements', {}), key + '.requirements')
    return catalog


def picker_tree(catalog, job):
    """{purpose: {target: [sets, best version first]}} for one job, purposes in PURPOSES order, targets A-Z."""
    tree = {}
    for entry in catalog['sets']:
        if any(src['job'] == job for src in entry['sources']):
            tree.setdefault(entry.get('purpose', 'Gear reference'), {}).setdefault(
                entry.get('target') or entry['label'], []).append(entry)
    ordered = {}
    for purpose in [p for p in PURPOSES if p in tree] + [p for p in tree if p not in PURPOSES]:
        ordered[purpose] = {target: sorted(sets, key=lambda e: (e.get('version_rank', 1), e['label']))
                            for target, sets in sorted(tree[purpose].items(), key=lambda kv: kv[0].casefold())}
    return ordered


def candidates(target, inventory, character=''):
    names = {identity(target['name']), *(identity(n) for n in target.get('aliases', []))}
    return [row for row in inventory
            if (not character or identity(row.get('character')) == identity(character))
            and ((target.get('item_id') and row.get('item_id', row.get('id')) == target['item_id'])
                 or identity(row.get('name')) in names)]


def equipment_status(target, inventory, character='', required_count=1):
    """One physical copy must satisfy all requirements; never combine different copies' augments."""
    matching = candidates(target, inventory, character)
    total = sum(int(row.get('count', 1)) for row in matching)
    if total < required_count:
        relatives=[]
        for relative in target.get('tier_family', []):
            if candidates(relative, inventory, character):
                relatives.append(relative['name'])
        if not matching and relatives:
            return 'Upgrade tier', 'Other tiers owned: '+', '.join(relatives)+'. Exact target tier still needed or must be reviewed.'
        elsewhere = candidates(target, inventory) if character else []
        if not matching and elsewhere:
            return 'Other character', 'Owned elsewhere; not available on this character.'
        mine = [row for row in inventory if not character or identity(row.get('character')) == identity(character)]
        lower = None if matching else lower_tier_owned(target.get('name'), mine)
        if lower:
            return f'Upgrade (have {lower})', f"You have the {lower} one; this asks for {target['name']}."
        return 'Missing', f'{total}/{required_count} copies in the selected character snapshot.'
    requirements = target.get('requirements', {})
    minimum_rank = requirements.get('rank')
    augments = requirements.get('augments', [])
    path = requirements.get('path')
    if not (minimum_rank is not None or augments or path):
        if target.get('augmentable'):
            return 'Verify augments', 'Base piece owned. Guide path, rank and augments are not confirmed.'
        return 'Owned', f'{total}/{required_count} copies found.'
    complete = 0
    for row in matching:
        if not requirements_match(requirements, row, legacy_substrings=True):
            continue
        complete += int(row.get('count', 1))
    if complete >= required_count:
        return 'Owned', 'Observed rank/path/augments meet the explicit target.'
    return 'Upgrade / verify', 'Base piece owned; required rank/path/augments are unmet or unreported.'


def set_rows(equipment_set, inventory, character=''):
    counts = Counter(item['item_id'] for item in equipment_set['items'])
    result = []
    for item in equipment_set['items']:
        status, detail = equipment_status(item, inventory, character, counts[item['item_id']])
        result.append({**item, 'status': status, 'detail': detail,
                       'requirement': item.get('requirement_note', 'See linked guide; assumptions may differ by set.')})
    return result


def is_item_wishlisted(db, target, job):
    """Match a job's item across sets, including older rows without an item ID."""
    for row in db['wishlist']:
        if identity(row.get('job')) != identity(job):
            continue
        item_id = row.get('guideItemId')
        if item_id:
            if str(item_id) == str(target['item_id']):
                return True
        elif identity(row.get('name')) == identity(target['name']):
            return True
    return False


def wishlist_obtain_how(row):
    """Hide the old guide-generated Needs copy while keeping a player's source text."""
    text = row.get('obtainHow') or ''
    if row.get('guideSet') and text in ((row.get('guideTarget') or {}).get('requirement_note'),
                                       'Check the guide for augments and conditions.'):
        return ''
    return text


def track_item(db, equipment_set, target, job):
    """Add one guide target and leave any existing Wishlist entry intact."""
    if is_item_wishlisted(db, target, job):
        return False
    key = f"guide-{job}-{equipment_set['id']}-{target['item_id']}"
    source = db.get('catalog_db', {}).get(target['name']) or {}
    db['wishlist'].append({'id': key, 'name': target['name'], 'job': job,
        'slot': target.get('slot', ''), 'sourceType': 'Guide target',
        'obtainHow': target.get('obtainHow') or source.get('obtainHow') or '',
        'wikiUrl': equipment_set['url'], 'guideSet': equipment_set['id'],
        'guideItemId': target['item_id'], 'guideTarget': deepcopy(target), 'pinned': False})
    return True


def track_set(db, equipment_set, job):
    """Add each item through the same Wishlist check as a single item."""
    return sum(track_item(db, equipment_set, target, job) for target in equipment_set['items'])


def revision_tree(catalog, job):
    """The existing purpose/set/version picker, with immutable revision identities.

    Retired revisions are history only: they are never listed, selected or proposed.
    """
    tree = {}
    retired = catalog.get('_retirements') or {}
    for group in catalog['sets']:
        if job not in group['jobs']:
            continue
        revisions = [dict(r, group=deepcopy(group)) for r in catalog['revisions']
                     if r['set_id'] == group['id'] and r['id'] not in retired]
        revisions.sort(key=lambda r: (r['id'] != group.get('default_revision_id'), r['version_order'], r['label']))
        # IDs, rather than titles, distinguish two conceptual contexts with equal labels.
        tree.setdefault(group['purpose'], {})[group['id']] = revisions
    return tree


def effective_slots(revision, target=None):
    slots = deepcopy(revision.get('slots', []))
    overrides = {o['slot']: o['requirements'] for o in (target or {}).get('overrides', [])}
    for slot in slots:
        if slot['slot'] in overrides:
            slot['requirements'] = deepcopy(overrides[slot['slot']])
    return slots


def requirement_text(requirements):
    parts = []
    if 'rank' in requirements:
        parts.append(f"Rank ≥ {requirements['rank']}")
    if requirements.get('path'):
        parts.append('Path ' + requirements['path'])
    parts.extend(requirements.get('augments', []))
    return '; '.join(parts) or 'Any copy'


SLOT_LABELS = {'ring1': 'Ring 1', 'ring2': 'Ring 2', 'ear1': 'Ear 1', 'ear2': 'Ear 2'}


def _unmet_reason(slot, record, expanded, allocation):
    """Why an item the player owns doesn't count for this slot, in plain words (LC-7)."""
    item_id = record.get('item_id')
    requirements = record.get('requirements', {})
    copies = [r for r in expanded if r.get('item_id') == item_id]
    fits = [r for r in copies if requirements_match(requirements, r)]
    users = [SLOT_LABELS.get(other, other.title()) for other, m in allocation.items()
             if other != slot and m['owned'] and expanded[m['unit']].get('item_id') == item_id]
    own = 'You own one' if len(copies) == 1 else f'You own {len(copies)}'
    if fits and users:
        used = ' and '.join(users)
        return (f"{own}; {used} already {'uses' if len(users) == 1 else 'use'} "
                f"{'it' if len(copies) == 1 else 'them'}. This slot needs another copy.")
    if not fits and requirements:
        which = "it doesn't" if len(copies) == 1 else ('neither has' if len(copies) == 2 else 'none has')
        return f'{own}, but {which} what this set asks for: {requirement_text(requirements)}.'
    return f"{own}, but this slot can't use that copy."


_TIER_RE = re.compile(r'^(.*?)\s*\+(\d+)$')


def _tier(name):
    """('leth. fuseau', 3) for 'Leth. Fuseau +3'; a name with no +N is tier 0."""
    name = str(name or '').strip()
    match = _TIER_RE.match(name)
    return (identity(match[1]), int(match[2])) if match else (identity(name), 0)


def lower_tier_owned(name, rows, items=None):
    """The best lower tier of the same piece in rows ('+2', or 'base' for the plain one), or None (S10).

    The owner's example: the guide wants Leth. Fuseau +3 and he owns +2 → '+2'. Only a target that has a +N tier
    can have a lower one; the plain piece never counts as an upgrade of something else.
    """
    base, tier = _tier(name)
    if tier < 1 or not base:
        return None
    items = items or {}
    best = None
    for row in rows:
        resource = items.get(row.get('item_id', row.get('id')))
        own_base, own_tier = _tier(resource.en if resource is not None else row.get('name'))
        if own_base == base and own_tier < tier and (best is None or own_tier > best):
            best = own_tier
    if best is None:
        return None
    return f'+{best}' if best else 'base'


def revision_rows(revision, inventory, character, *, target=None, items=None, bags=(), snapshot_available=False):
    """Strict simultaneous comparison against one named snapshot; never name-match IDs.

    Bag records come from res/bags.lua. Unknown locations cannot establish readiness.
    Observations and personal requirements are detached from curated revisions.
    """
    from .equipment_matching import SLOTS, allocate_requirements, units
    from .item_res import bag_key
    items = items or {}
    # res/bags.lua calls the first wardrobe "Wardrobe"; players and the rest of the app say "Wardrobe 1" (I-17)
    bag_names = {b['id']: 'Wardrobe 1' if b['en'] == 'Wardrobe' else b['en'] for b in bags}
    bag_ids = {bag_key(b['en']): b['id'] for b in bags}
    equippable = {b['id'] for b in bags if b.get('equippable') is True}
    observed = []
    for row in inventory:
        if identity(row.get('character')) != identity(character):
            continue
        bag_id = row.get('bag_id')
        # Unknown numeric IDs stay unknown, never infer reachability from names alone.
        if type(bag_id) is not int:
            bag_id = bag_ids.get(bag_key(row.get('bag')))
        observed.append({**row, 'character_key': character, 'item_id': row.get('item_id', row.get('id')),
                         'bag_id': bag_id})
    slots = effective_slots(revision, target)
    bindings = (target or {}).get('bindings', [])
    allocation = allocate_requirements(slots, observed, character, bindings,
                                       equippable_bag_ids=equippable) if snapshot_available else {}
    expanded = list(units(observed))
    binding_map = {b['slot']: b['bag_id'] for b in bindings}
    slot_map = {s['slot']: s for s in slots}
    result = []
    for slot in SLOTS:
        record = slot_map.get(slot, {'slot': slot, 'state': 'omitted'})
        state = record['state']
        name = {'empty': 'Intentional empty', 'unknown': 'Unknown equipment', 'omitted': 'Not specified'}.get(state)
        item_id = record.get('item_id')
        if state == 'selected':
            resource = items.get(item_id)
            name = resource.en if resource else f'Item #{item_id} (name unavailable)'
            match = allocation.get(slot)
            if match is None:
                status, detail = 'Unverified', 'No inventory scan for this character yet.'
            elif match['owned']:
                unit = expanded[match['unit']]
                location = bag_names.get(unit.get('bag_id'), unit.get('bag') or 'unknown bag')
                status = ('Ready' if match['ready'] else 'Owned · in another wardrobe'
                          if unit.get('bag_id') in equippable else 'Owned · not in a wardrobe')
                detail = f'In {location}.'
                if match['ambiguous']:
                    detail += ' You have more than one copy that fits.'
            else:
                base = any(r['item_id'] == item_id for r in observed)
                lower = None if base else lower_tier_owned(name, observed, items)
                status = 'Upgrade / verify' if base else f'Upgrade (have {lower})' if lower else 'Missing'
                detail = (_unmet_reason(slot, record, expanded, allocation) if base
                          else f"You have the {lower} one; this set asks for {name}." if lower
                          else "You don't have this (last inventory scan).")
        else:
            status = state.capitalize()
            detail = {'empty': 'This set leaves the slot empty.', 'unknown': "The guide's pick for this slot isn't clear.",
                      'omitted': "The guide doesn't say what goes here."}[state]
            if state == 'unknown' and record.get('diagnostic'):
                detail += ' ' + record['diagnostic']
        requirement = requirement_text(record.get('requirements', {})) if state == 'selected' else ''
        if slot in binding_map:
            requirement += ' · Designated: ' + bag_names.get(binding_map[slot], f"bag #{binding_map[slot]} (unverified)")
        result.append({**record, 'id': slot, 'name': name, 'item_id': item_id, 'status': status,
                       'detail': detail, 'requirement': requirement,
                       'slot': SLOT_LABELS.get(slot, slot.title()),
                       'canonical_slot': slot})
    return result
