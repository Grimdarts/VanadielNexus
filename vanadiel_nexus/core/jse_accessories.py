"""Inventory-backed JSE necklaces and Sortie earrings for the JSE & PREMA page."""

from itertools import accumulate

from .equipment_matching import identity, observed_rank_path, split_augments

TIERS = ('NQ', '+1', '+2')
NECK_RANK_CAPS = dict(zip(TIERS, (15, 20, 25)))
# RP needed to advance from ranks 1 through 24, indexed by current rank.
RP_TO_NEXT = dict(enumerate((
    50, 80, 120, 170, 220, 280, 340, 410, 480, 560, 650, 750,
    860, 980, 1110, 1250, 1410, 1580, 1760, 1960, 2170, 2400, 2650, 2910,
), start=1))
TOTAL_RP_AT_RANK = dict(enumerate(accumulate(RP_TO_NEXT.values(), initial=0), start=1))

# Gemini's 2026-12-18 JSE neck/earring research, with IDs and English names checked
# against Windower resources. Each six-ID block is neck NQ/+1/+2, then earring NQ/+1/+2.
_JOB_ITEMS = {
    'WAR': (25417,
            ("Warrior's Beads", "War. Beads +1", "War. Beads +2"),
            ("Boii Earring", "Boii Earring +1", "Boii Earring +2")),
    'MNK': (25423,
            ("Monk's Nodowa", "Mnk. Nodowa +1", "Mnk. Nodowa +2"),
            ("Bhikku Earring", "Bhikku Earring +1", "Bhikku Earring +2")),
    'WHM': (25429,
            ("Cleric's Torque", "Clr. Torque +1", "Clr. Torque +2"),
            ("Ebers Earring", "Ebers Earring +1", "Ebers Earring +2")),
    'BLM': (25435,
            ("Sorcerer's Stole", "Src. Stole +1", "Src. Stole +2"),
            ("Wicce Earring", "Wicce Earring +1", "Wicce Earring +2")),
    'RDM': (25441,
            ("Duelist's Torque", "Dls. Torque +1", "Dls. Torque +2"),
            ("Lethargy Earring", "Leth. Earring +1", "Leth. Earring +2")),
    'THF': (25447,
            ("Assassin's Gorget", "Asn. Gorget +1", "Asn. Gorget +2"),
            ("Skulker's Earring", "Skulk. Earring +1", "Skulk. Earring +2")),
    'PLD': (25453,
            ("Knight's Beads", "Kgt. Beads +1", "Kgt. Beads +2"),
            ("Chev. Earring", "Chev. Earring +1", "Chev. Earring +2")),
    'DRK': (25459,
            ("Abyssal Beads", "Abyssal Beads +1", "Abyssal Beads +2"),
            ("Heathen's Earring", "Heath. Earring +1", "Heath. Earring +2")),
    'BST': (25465,
            ("Beastmaster Collar", "Bst. Collar +1", "Bst. Collar +2"),
            ("Nukumi Earring", "Nukumi Earring +1", "Nukumi Earring +2")),
    'BRD': (25471,
            ("Bard's Charm", "Bard's Charm +1", "Bard's Charm +2"),
            ("Fili Earring", "Fili Earring +1", "Fili Earring +2")),
    'RNG': (25477,
            ("Scout's Gorget", "Scout's Gorget +1", "Scout's Gorget +2"),
            ("Amini Earring", "Amini Earring +1", "Amini Earring +2")),
    'SAM': (25483,
            ("Samurai's Nodowa", "Sam. Nodowa +1", "Sam. Nodowa +2"),
            ("Kasuga Earring", "Kasuga Earring +1", "Kasuga Earring +2")),
    'NIN': (25489,
            ("Ninja Nodowa", "Ninja Nodowa +1", "Ninja Nodowa +2"),
            ("Hattori Earring", "Hattori Earring +1", "Hattori Earring +2")),
    'DRG': (25495,
            ("Dragoon's Collar", "Dgn. Collar +1", "Dgn. Collar +2"),
            ("Peltast's Earring", "Pel. Earring +1", "Pel. Earring +2")),
    'SMN': (25501,
            ("Summoner's Collar", "Smn. Collar +1", "Smn. Collar +2"),
            ("Beck. Earring", "Beck. Earring +1", "Beck. Earring +2")),
    'BLU': (25507,
            ("Mirage Stole", "Mirage Stole +1", "Mirage Stole +2"),
            ("Hashishin Earring", "Hashi. Earring +1", "Hashi. Earring +2")),
    'COR': (25513,
            ("Commodore Charm", "Comm. Charm +1", "Comm. Charm +2"),
            ("Chas. Earring", "Chas. Earring +1", "Chas. Earring +2")),
    'PUP': (25519,
            ("Pup. Collar", "Pup. Collar +1", "Pup. Collar +2"),
            ("Karagoz Earring", "Kara. Earring +1", "Kara. Earring +2")),
    'DNC': (25525,
            ("Etoile Gorget", "Etoile Gorget +1", "Etoile Gorget +2"),
            ("Maculele Earring", "Macu. Earring +1", "Macu. Earring +2")),
    'SCH': (25531,
            ("Argute Stole", "Argute Stole +1", "Argute Stole +2"),
            ("Arbatel Earring", "Arbatel Earring +1", "Arbatel Earring +2")),
    'GEO': (25537,
            ("Bagua Charm", "Bagua Charm +1", "Bagua Charm +2"),
            ("Azimuth Earring", "Azimuth Earring +1", "Azimuth Earring +2")),
    'RUN': (25543,
            ("Futhark Torque", "Futhark Torque +1", "Futhark Torque +2"),
            ("Erilaz Earring", "Erilaz Earring +1", "Erilaz Earring +2")),
}

CATALOG = {
    job: {
        kind: {
            tier: {'item_id': base_id + slot_offset + offset, 'name': name}
            for offset, (tier, name) in enumerate(zip(TIERS, names))
        }
        for kind, slot_offset, names in (('neck', 0, necks), ('earring', 3, earrings))
    }
    for job, (base_id, necks, earrings) in _JOB_ITEMS.items()
}

NECK_AUGMENT_UNLOCK = (
    "After entering any Dynamis - Divergence zone, trade the necklace to Oboro "
    "in Port Jeuno (E-6) to unlock Path A. This permanently binds the necklace."
)
NECK_RP_METHODS = (
    'Trade the necklace with Heroism Crystals (10 RP each) or Heroism Aggregates '
    '(50 RP each) to Oboro in Port Jeuno (E-6).',
    'Defeat enemies in Dynamis - Divergence while wearing the necklace. RP is split '
    'evenly across equipped uncapped RP items.',
)

_EARRING_REVEAL = (
    'Open the case to get an unidentified earring for a random job. Use that '
    'earring to reveal its augments.'
)
ACQUISITION = {
    'neck': dict(zip(TIERS, (
        'Buy the normal-quality necklace from the AH or a bazaar, or obtain it as a '
        'normal synthesis result using the appropriate Moldy necklace piece from Dynamis - Divergence.',
        'Buy the +1 necklace from the AH or a bazaar, or obtain it as the HQ1 result '
        'of the appropriate Moldy necklace synthesis from Dynamis - Divergence.',
        'Buy the +2 necklace from the AH or a bazaar, or obtain it as the HQ2 result '
        'of the appropriate Moldy necklace synthesis from Dynamis - Divergence.',
    ))),
    'earring': {
        'NQ': ('Get an Old Case from Sortie coffers, caskets, bosses or the one-time '
               'boss objectives. Ruspix also sells it for 80,000 Gallimaufry after your '
               'first Sortie run. An Old Case usually yields NQ. ' + _EARRING_REVEAL),
        '+1': ('Old Case +1 usually yields +1. Find it in Sortie coffers, caskets, '
               'boss drops (guaranteed from Aminon) or the one-time basement boss objectives. '
               'Vana\'Bout Limit also awards one. An Old Case can rarely yield +1. ' + _EARRING_REVEAL),
        '+2': ('Old Case +2 guarantees the +2 tier and comes from the one-time '
               'Subjugate: Aminon objective. Old Case +1 can rarely yield +2. ' + _EARRING_REVEAL),
    },
}


def _neck_progress(row, tier):
    cap = NECK_RANK_CAPS[tier]
    if 'jse_neck' in row:
        decoded = row['jse_neck']
        if not isinstance(decoded, dict):
            decoded = {}
        rank, path = decoded.get('rank'), decoded.get('path')
        earned = decoded.get('rp_earned')
    else:
        rank, path = observed_rank_path(row)
        earned = None
    if type(rank) is not int or not 1 <= rank <= cap or identity(path) != 'a':
        rank = None

    to_next = to_cap = None
    if rank == cap:
        to_next = to_cap = 0
    elif rank is not None and type(earned) is int and 0 <= earned < RP_TO_NEXT[rank]:
        to_next = RP_TO_NEXT[rank] - earned
        to_cap = TOTAL_RP_AT_RANK[cap] - TOTAL_RP_AT_RANK[rank] - earned
    return dict(rank=rank, rank_cap=cap, path='A' if rank is not None else None,
                rp_to_next=to_next, rp_to_cap=to_cap)


def _earring_augments(row):
    lines = row.get('jse_earring_augments')
    if lines is None:
        raw = row.get('augments')
        lines = split_augments(raw) if isinstance(raw, (str, list, tuple)) else ()
    if not isinstance(lines, (list, tuple)):
        return None
    # The library emits a diagnostic string when it cannot resolve an augment ID.
    return tuple(line for line in lines
                 if isinstance(line, str) and line.strip()
                 and line != 'none' and not line.startswith('System: ')) or None


def progress(job: str, inventory, character: str) -> dict:
    """Return neck and earring progress for one character and job.

    Use the character-tagged rows from AppContext.all_inventory(). A blank character
    matches no rows. Each slot reports its highest owned tier and copies grouped by
    tier, with each physical copy's bag and observations kept together. Upgrade steps
    describe acquisition of a separate item. None denotes unknown rank, RP or rolls.
    """
    items = CATALOG.get(job.strip().upper())
    if items is None:
        return {}
    owner = identity(character)
    by_id = {}
    if owner:
        for row in inventory:
            item_id = row.get('item_id', row.get('id'))
            if type(item_id) is int and identity(row.get('character')) == owner:
                by_id.setdefault(item_id, []).append(row)

    result = {}
    for kind, tiers in items.items():
        owned = {}
        for tier, item in tiers.items():
            copies = []
            for row in by_id.get(item['item_id'], ()):
                copy = {**item, 'bag': row.get('bag') or ''}
                if kind == 'neck':
                    copy.update(_neck_progress(row, tier))
                else:
                    copy['augment_lines'] = _earring_augments(row)
                copies.append(copy)
            if copies:
                owned[tier] = copies

        highest = next(reversed(owned), None)
        next_tier = TIERS.index(highest) + 1 if highest else 0
        target = TIERS[next_tier] if next_tier < len(TIERS) else None
        step = (dict(tier=target, **tiers[target], instructions=ACQUISITION[kind][target])
                if target else None)
        result[kind] = dict(owned_tier=highest, copies_by_tier=owned, next_step=step)
    return result
