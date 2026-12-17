"""What each GearSwap set needs and whether this character can wear it. Qt-free.

Bag rules, augment matching as GearSwap does it, per-set allocation, purposes, tier upgrades and copy-paste
fix plans. See docs/SET-MANAGER-ENG-REVIEW.md section 5. No function here writes a player's Lua.
"""
import re
from pathlib import Path
from collections import Counter
from dataclasses import dataclass, field, replace

from . import item_res
from .gear_guides import PURPOSES
from .equipment_matching import (identity, split_augments, augment_key, equip_match, canonical_slot,
                                 units as _units, maximum_matching as _kuhn)
from .gearswap_reader import SLOT_ORDER, JobRead, Piece, SetRead, normalise_path, strip_comments
from .item_res import bag_key

# Bags GearSwap can equip from (res/bags.lua equippable=true), as bag_keys.
REACHABLE_BAGS = frozenset({'inventory', 'wardrobe'} | {f'wardrobe{n}' for n in range(2, 9)})
SNAPSHOT_STATES = ('absent', 'empty', 'ok')
SLOT_LABELS = {'main': 'Main', 'sub': 'Sub', 'range': 'Range', 'ammo': 'Ammo', 'head': 'Head', 'neck': 'Neck',
               'ear1': 'Ear 1', 'ear2': 'Ear 2', 'body': 'Body', 'hands': 'Hands', 'ring1': 'Ring 1',
               'ring2': 'Ring 2', 'back': 'Back', 'waist': 'Waist', 'legs': 'Legs', 'feet': 'Feet'}
OTHER = 'Other'


def reachable(bag: str) -> bool:
    return bag_key(bag) in REACHABLE_BAGS


def on_slip(bag: str) -> bool:
    return bag_key(bag).startswith('storageslip')


def snapshot_state(snapshot: dict, character: str) -> str:
    """'absent' (character never logged in with the addon), 'empty' (no rows), or 'ok'."""
    for key, rows in (snapshot or {}).items():
        if not key.startswith('Imported: ') and key.casefold() == (character or '').casefold():
            return 'ok' if rows else 'empty'
    return 'absent'


# ---------------------------------------------------------------- game data per read

@dataclass
class GameData:
    """The res lookups one Sets-page read needs (parent process only)."""
    items: dict
    by_name: dict
    job_ids: dict      # 'BLU' -> 16
    bag_names: dict    # bag_key -> GearSwap name

    @classmethod
    def load(cls, windower_dir: str) -> 'GameData':
        return cls(item_res.items(windower_dir), item_res.by_name(windower_dir),
                   {short: value[0] for short, value in item_res.jobs(windower_dir).items()},
                   item_res.bags(windower_dir))


def resolve(piece: Piece, game: GameData, job: str) -> tuple[list[int], str]:
    """(ids GearSwap would accept for this slot and job, problem). problem is '' when at least one id fits
    and the job can wear it; else 'unknown' (not in game data), 'wrong_slot' or 'not_wearable'."""
    ids = game.by_name.get(piece.name.casefold(), [])
    if not ids:
        return [], 'unknown'
    fitting = [i for i in ids if item_res.fits(game.items[i], piece.slot)]
    if not fitting:
        return [], 'wrong_slot'
    job_id = game.job_ids.get(job)
    wearable = [i for i in fitting if job_id is None or item_res.wearable(game.items[i], job_id)]
    if not wearable:
        return fitting, 'not_wearable'
    return wearable, ''


# ---------------------------------------------------------------- allocation

@dataclass
class SlotStatus:
    kind: str                     # owned unreachable missing other_character unknown no_snapshot empty not_set
    bag: str = ''                 # the bag of the copy taken
    detail: str = ''              # the caption word: "Mog Safe 1", "only 1 owned", "On Aynon"...
    row: dict | None = None       # the snapshot row taken
    note: str = ''                # requirements GearSwap checks that the app can't: race, superior level
    piece: Piece | None = None


ATTENTION = ('unreachable', 'missing', 'other_character', 'unknown')


def _matching(units, piece, ids, game, ignore_bag=False):
    wanted = set(ids)
    designated = bag_key(piece.bag) if piece.bag and not ignore_bag else ''
    rare = any(game.items[i].rare for i in ids if i in game.items)
    return [index for index, row in units
            if row.get('item_id') in wanted
            and (not designated or bag_key(row.get('bag', '')) == designated)
            and equip_match(piece.augments, row.get('augments', ''), rare)]


def _requirements_note(item_ids, game) -> str:
    notes = []
    items = [game.items[i] for i in item_ids if i in game.items]
    if items and all(item_res.race_limited(item) for item in items):
        notes.append('race-limited: check your race')
    levels = [item.superior_level for item in items if item.superior_level]
    if items and len(levels) == len(items):
        notes.append(f'needs superior level {min(levels)}')
    return ' · '.join(notes)


def allocate(set_read: SetRead, rows_char: list, rows_all: list, game: GameData, job: str,
             state: str, character: str = '') -> dict[str, SlotStatus]:
    """One status per slot in SLOT_ORDER. Each owned copy serves at most one slot of this set.

    Copies are matched to slots as a maximum matching (D20): first among reachable bags (what GearSwap can
    equip), then the remaining slots among stored copies. Within each, plain copies are tried first for pieces
    that name no augments, then copies by bag name.
    """
    result = {}
    needs = {}
    for slot in SLOT_ORDER:
        piece = set_read.pieces.get(slot)
        if piece is None:
            result[slot] = SlotStatus('not_set')
        elif piece.empty:
            result[slot] = SlotStatus('empty', piece=piece)
        elif state == 'absent':
            result[slot] = SlotStatus('no_snapshot', detail='No snapshot', piece=piece)
        else:
            ids, problem = resolve(piece, game, job)
            if problem == 'unknown':
                result[slot] = SlotStatus('unknown', detail='Unknown item', piece=piece)
            elif problem == 'wrong_slot':
                result[slot] = SlotStatus('unknown', detail='Wrong slot', piece=piece)
            elif problem == 'not_wearable':
                result[slot] = SlotStatus('missing', detail=f"{job} can't wear this", piece=piece)
            else:
                needs[slot] = (piece, ids)

    units = list(enumerate(_units(rows_char)))
    candidates = {slot: _matching(units, piece, ids, game) for slot, (piece, ids) in needs.items()}

    def ordered(slot, pool):
        plain_first = not needs[slot][0].augments

        def preference(unit):
            row = units[unit][1]
            augmented = plain_first and bool(split_augments(row.get('augments', '')))
            return augmented, bag_key(row.get('bag', '')), unit
        return sorted((u for u in candidates[slot] if u in pool), key=preference)

    reachable_units = {u for u, row in units if reachable(row.get('bag', ''))}
    taken = _kuhn(list(needs), {slot: ordered(slot, reachable_units) for slot in needs})
    stored_units = {u for u, _ in units} - reachable_units
    rest = [slot for slot in needs if slot not in taken]
    taken.update(_kuhn(rest, {slot: ordered(slot, stored_units) for slot in rest}))

    for slot, (piece, ids) in needs.items():
        if slot in taken:
            row = units[taken[slot]][1]
            bag = row.get('bag', '')
            if reachable(bag):
                result[slot] = SlotStatus('owned', bag, bag, row, _requirements_note([row.get('item_id')], game), piece)
            else:
                detail = 'on a slip' if on_slip(bag) else bag
                result[slot] = SlotStatus('unreachable', bag, detail, row, '', piece)
            continue
        own = identity(character or (rows_char[0].get('character') if rows_char else ''))
        rare = any(game.items[i].rare for i in ids if i in game.items)
        others = [row for row in rows_all
                  if identity(row.get('character')) != own and row.get('item_id') in set(ids)
                  and equip_match(piece.augments, row.get('augments', ''), rare)]
        if others:
            result[slot] = SlotStatus('other_character', detail=f"On {others[0].get('character', '?')}", piece=piece)
            continue
        copies = len(candidates[slot])
        if copies:
            detail = f'only {copies} owned'
        elif _matching(units, piece, ids, game, ignore_bag=True):
            detail = f'not in {piece.bag}'
        elif [u for u, row in units if row.get('item_id') in set(ids)]:
            detail = 'augments differ'
        else:
            detail = 'Not owned'
        result[slot] = SlotStatus('missing', detail=detail, piece=piece)
    return result


def attention_count(statuses: dict) -> int:
    return sum(1 for status in statuses.values() if status.kind in ATTENTION)


# ---------------------------------------------------------------- purposes

_SHORT_WORD_SPLIT = re.compile(r'[^a-z0-9]+')
RULES = (
    ('Weapon skill', {'ws'}, {'weaponskill'}, set(), 'ws'),
    ('Job ability', {'ja'}, {'jobability', 'buff'}, set(), 'ja'),
    ('Idle', set(), {'idle', 'perp', 'town', 'kite'}, set(), None),
    ('Pet', set(), {'pet', 'pact', 'avatar', 'ready', 'spirit'}, set(), None),
    ('Precast', {'fc'}, {'precast', 'fastcast'}, set(), None),
    ('Defense', {'dt', 'pdt', 'mdt', 'meva'}, {'defense', 'damagetaken'}, set(), None),
    ('Melee / TP', {'tp'}, {'engaged', 'melee'}, set(), None),
    ('Ranged', set(), {'ranged', 'snapshot'}, {'ra'}, None),
    ('Midcast: blue magic', set(), {'bluemagic'}, set(), None),
    ('Midcast: ninjutsu', set(), {'ninjutsu', 'utsusemi'}, set(), None),
    ('Midcast: healing', {'cura'}, {'cure', 'curaga', 'healing', 'waltz'}, set(), None),  # 'cura' is in acCURAcy
    ('Midcast: enhancing', set(), {'enhancing'}, set(), None),
    ('Midcast: enfeebling', set(), {'enfeebl'}, set(), None),
    ('Midcast: nuking', {'mab'}, {'nuke', 'elemental', 'magical', 'burst'}, set(), None),
)
# Long tokens that count only when some key in the path contains "midcast".
GATED_LONG = {'Midcast: enhancing': {'refresh', 'regen', 'haste', 'phalanx', 'stoneskin', 'aquaveil', 'protect',
                                     'shell', 'storm', 'barspell'},
              'Midcast: enfeebling': {'slow', 'paralyze', 'silence', 'sleep', 'dispel'}}


def key_words(key) -> list[str]:
    """`OneHandedTP` → ['one', 'handed', 'tp']; `DTRefresh` → ['dt', 'refresh']."""
    text = str(key)
    text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)
    text = re.sub(r'([A-Z]+)([A-Z][a-z])', r'\1 \2', text)
    text = re.sub(r'(\d+)', r' \1 ', text)
    return [word for word in _SHORT_WORD_SPLIT.split(text.casefold()) if word]


def joined_key(key) -> str:
    return re.sub(r'[^0-9a-z]', '', str(key).casefold())


def classify(path_keys, ws_names=frozenset(), ja_names=frozenset()) -> str:
    """The purpose of a set from its path keys (rules in order, first match wins)."""
    keys = [k for k in path_keys if isinstance(k, str)]
    words = [set(key_words(k)) for k in keys]
    joined = [joined_key(k) for k in keys]
    midcast = any('midcast' in j for j in joined)
    for purpose, short, long, gated_short, names in RULES:
        if any(short & w for w in words):
            return purpose
        if midcast and any(gated_short & w for w in words):
            return purpose
        tokens = long | (GATED_LONG.get(purpose, set()) if midcast else set())
        if any(token in j for token in tokens for j in joined):
            return purpose
        lookup = ws_names if names == 'ws' else ja_names if names == 'ja' else ()
        if lookup and any(j in lookup for j in joined):
            return purpose
    return OTHER


UTILITY = 'Utility'
OVERLAYS = 'Overlays'
WEAPONS = 'Weapons'
PURPOSE_ORDER = [p for p in PURPOSES if p != 'Gear reference'] + [WEAPONS, UTILITY, OVERLAYS, OTHER]

# Contract v1.3 §2: when each framework utility/overlay set applies, in player words (Sets page tooltips).
APPLIES_WHEN = {
    ('idle', 'Town'): 'Idle in a town, Mog House or Adoulin while your Idle mode is at its default.',
    ('utility', 'Doom'): 'While you are Doomed; holds its slots until Doom wears off.',
    ('utility', 'Kiting'): 'Kiting toggle on, or (if movement detection is on) while you move. Idle only unless '
                           'Kiting on engaged is on.',
    ('utility', 'SleepWakeUp'): 'While asleep, if you are not charmed or Doomed, your HP is above the floor and no '
                                'damage-over-time is on you. Off unless you turn Sleep wake-up on.',
    ('utility', 'PhalanxReceived'): 'While a party member casts Phalanx on you (or Accession Phalanx near you).',
    ('utility', 'RefreshReceived'): 'While a party member casts Refresh on you (or Accession Refresh near you).',
    ('utility', 'CursnaReceived'): 'While a party member casts Cursna on you.',
    ('utility', 'CureReceived'): 'While a party member casts a Cure on you, or Curaga/Cura near you.',
    ('utility', 'Sheltered'): 'While a party member casts Protect/Shell on you, or Protectra/Shellra near you.',
    ('utility', 'TH'): 'Treasure Hunter mode Tag (until the target is tagged) or Fulltime.',
    ('overlay', 'Hachirin'): 'Elemental actions when the day/weather bonus beats Orpheus (never on Helix).',
    ('overlay', 'Orpheus'): 'Elemental actions when the distance bonus is at least the Obi bonus.',
    ('overlay', 'MaxTP'): 'Weapon skills at high TP: its earring replaces Moonshade Earring in that ear.',
    ('overlay', 'Lugra'): 'Weapon skills between 17:00 and 7:00 game time.',
    # Contract v1.4 (framework 1.2.0): shared and Tier 2 routes.
    ('utility', 'Weakness'): 'While you are weakened after a raise, if the Weakness setting is on. Doom, crisis '
                             'defense and your locks still come first.',
    ('utility', 'CP'): 'While CP mode is on (//gs c ps mode CP) and the Capacity Points setting is on. Usually '
                       'just a Capacity Point cape in the back slot, laid over your other gear.',
    ('engaged', 'Aftermath'): "Engaged while your weapon's Aftermath is up (AM1, AM2 or AM3), laid over your "
                              'engaged set.',
    ('idle', 'Aftermath'): "Idle while your weapon's Aftermath is up (AM1, AM2 or AM3).",
    ('midcast', 'RA', 'Aftermath'): "Ranged attacks while your weapon's Aftermath is up.",
    ('engaged', 'DW'): 'Engaged with the Dual Wield tier your haste needs: the DW tier mode, or GearInfo/HasteInfo '
                       'when that source is on in GearSwap settings.',
    ('utility', 'Cover'): 'While Cover is up (PLD), laid over your other gear.',
    ('utility', 'Rampart'): 'While Rampart is up (PLD), laid over your other gear.',
    ('utility', 'FallbackShield'): 'When your chosen shield is not available (PLD).',
    ('utility', 'Embolden'): 'While Embolden is up, for the enhancing spell it boosts (RUN).',
    ('utility', 'Encumbrance'): 'While you have Encumbrance (RUN).',
    ('utility', 'DeathResist'): 'Run defense mode Death Resist (RUN).',
    ('utility', 'MagicEvasion'): 'Run defense mode Magic Evasion (RUN).',
    ('utility', 'DreadSpikes'): 'While Dread Spikes is up, if you choose to hold it (DRK).',
    ('utility', 'Camouflage'): 'While Camouflage is up, if you choose to hold it (RNG).',
    ('utility', 'Migawari'): 'While Migawari is up (NIN).',
    ('utility', 'Sange'): 'While Sange is up (NIN).',
    ('utility', 'SaberDance'): 'While Saber Dance is up (DNC).',
    ('utility', 'FanDance'): 'While Fan Dance is up (DNC).',
    ('utility', 'ClosedPosition'): 'While Closed Position is up, if that setting is on (DNC).',
    ('utility', 'ClimacticFlourish'): 'While Climactic Flourish is up (DNC).',
    ('utility', 'Counterstance'): 'While Counterstance is up (MNK).',
    ('utility', 'HundredFists'): 'While Hundred Fists is up (MNK).',
    ('utility', 'PerfectCounter'): 'While Perfect Counter is up (MNK).',
    ('utility', 'FormlessStrikes'): 'While Formless Strikes is up (MNK).',
    ('utility', 'CaitSith'): 'Special defense mode Cait Sith (MNK).',
    ('utility', 'Overdrive'): 'While Overdrive is up (PUP).',
    ('utility', 'Learning'): 'Learning mode on, to learn new blue magic (BLU).',
    ('utility', 'PetHP'): 'While your luopan needs its HP held (GEO).',
    ('utility', 'LockedEnfeebles'): 'Enfeebling while your head slot is held for the luopan (GEO).',
    ('utility', 'Killer'): 'Killer mode (BST).',
    ('utility', 'SubtleBlow'): 'Subtle Blow mode, laid over your engaged set.',
    ('utility', 'PDL'): 'Physical damage limit mode, laid over your weapon skill or engaged set.',
    ('utility', 'Knockback'): 'Extra defense mode Knockback (PLD).',
    ('utility', 'MP'): 'Extra defense mode MP (PLD).',
    ('utility', 'MPKnockback'): 'Extra defense mode MP + Knockback (PLD).',
}
# v1.4: Aftermath sets are laid over the engaged/idle/ranged set (sparse), so they list with the overlays.
_AFTERMATH_PREFIXES = (('engaged', 'Aftermath'), ('idle', 'Aftermath'), ('midcast', 'RA', 'Aftermath'))

# "New set…" groups (contract v1.4): the order the dialog lists free destinations in.
NEW_SET_GROUPS = ('Idle', 'Engaged', 'Utility', 'Overlays', 'Fast Cast', 'Job abilities', 'Weapon skills',
                  'Midcast', 'Ranged', 'Pet', 'Weapons', 'Other')
_PRECAST_GROUPS = {'WS': 'Weapon skills', 'JA': 'Job abilities', 'FC': 'Fast Cast', 'RA': 'Ranged',
                   'BP': 'Pet'}
_TOP_GROUPS = {'idle': 'Idle', 'engaged': 'Engaged', 'utility': 'Utility', 'overlay': 'Overlays',
               'midcast': 'Midcast', 'pet_midcast': 'Pet', 'weapon': 'Weapons', 'weapons': 'Weapons'}


def framework_group(path_keys):
    """'Utility' / 'Overlays' for framework utility and overlay sets (contract v1.3 §2; v1.4 Aftermath), 'Weapons'
    for Weapon Sets (`sets.weapons.<Name>`; the owner 2026-12-06: they had landed in Other), else None."""
    keys = [str(k) for k in path_keys or []]
    if len(keys) == 2 and keys[0] == 'weapons':
        return WEAPONS
    if keys[:1] == ['utility']:
        return UTILITY
    if keys[:1] == ['overlay'] or any(tuple(keys[:len(p)]) == p and len(keys) > len(p)
                                      for p in _AFTERMATH_PREFIXES):
        return OVERLAYS
    return None


def weapon_set_fit(set_read, game) -> str:
    """Which subjobs a Weapon Set is offered on (framework 1.2.18, the owner 2026-12-06); '' for other sets. A weapon in
    the off-hand makes it a dual wield set; a shield, grip or empty off-hand fits every subjob; `subjobs` narrows it."""
    keys = [str(k) for k in getattr(set_read, 'keys', None) or []]
    if len(keys) != 2 or keys[0] != 'weapons':
        return ''
    sub = (getattr(set_read, 'pieces', None) or {}).get('sub')
    dual = False
    if sub is not None and not sub.empty and game is not None:
        for item_id in game.by_name.get(sub.name.casefold(), []):
            item = game.items[item_id]
            skill = getattr(item, 'skill', 0) or 0
            if getattr(item, 'category', '') == 'Weapon' and 2 <= skill <= 12 and not getattr(item, 'shield_size', 0):
                dual = True
                break
    subjobs = list(getattr(set_read, 'subjobs', None) or [])
    if subjobs:
        only = ', '.join('/' + code for code in subjobs)
        return f'Dual wield, only on {only}' if dual else f'Only on {only}'
    return 'Dual wield (/NIN, /DNC, or a job with Dual Wield)' if dual else 'Any subjob'


def weapon_set_badge(fit: str) -> str:
    """The short word the Sets tree shows after a Weapon Set's name; '' when it fits every subjob."""
    if not fit or fit == 'Any subjob':
        return ''
    if fit.startswith('Dual wield,'):
        return 'dual wield, ' + fit.split(', ', 1)[1].lower()
    return fit.split(' (')[0].lower()


def applies_when(path_keys) -> str:
    keys = tuple(str(k) for k in path_keys or [])
    return APPLIES_WHEN.get(keys[:3]) or APPLIES_WHEN.get(keys[:2], '')


def destination_group(path_keys) -> str:
    """The "New set…" group for a declared destination path."""
    keys = [str(k) for k in path_keys or []]
    if not keys:
        return 'Other'
    if framework_group(keys) == OVERLAYS:
        return 'Overlays'
    if keys[0] == 'precast':
        return _PRECAST_GROUPS.get(keys[1] if len(keys) > 1 else '', 'Fast Cast')
    if keys[0] == 'midcast' and len(keys) > 1 and keys[1] == 'RA':
        return 'Ranged'
    return _TOP_GROUPS.get(keys[0], 'Other')


def new_set_applies(path_keys) -> str:
    """When a destination's set is used, in player words; a generic line for action sets without an entry."""
    keys = [str(k) for k in path_keys or []]
    text = applies_when(keys)
    if text:
        return text
    if keys[:2] == ['precast', 'WS'] and len(keys) > 2:
        return f'When you use the weapon skill {keys[2]}.'
    if keys[:2] == ['precast', 'JA'] and len(keys) > 2:
        return f'When you use {keys[2]}.'
    if keys[:2] == ['precast', 'FC']:
        return 'While you start casting' + (f' {keys[2]}.' if len(keys) > 2 else ' a spell.')
    if keys[:1] == ['midcast'] and len(keys) > 1:
        return f'While {" ".join(keys[1:])} is being cast or fired.'
    if keys[:1] == ['idle']:
        return 'While idle' + (f' in {" ".join(keys[1:])} mode.' if len(keys) > 1 else '.')
    if keys[:1] == ['engaged']:
        return 'While engaged' + (f' in {" ".join(keys[1:])} mode.' if len(keys) > 1 else '.')
    return ''


def new_set_choices(rows) -> list:
    """[(group, path tuple, shown name, applies-when)] for free destinations[] rows, grouped in dialog order."""
    out = []
    for row in rows or ():
        path = tuple(row.get('path') or ())
        if not path:
            continue
        out.append((destination_group(path), path, '.'.join(str(p) for p in path), new_set_applies(path)))
    rank = {g: i for i, g in enumerate(NEW_SET_GROUPS)}
    return sorted(out, key=lambda c: (rank.get(c[0], len(rank)), c[2].casefold()))


# ---------------------------------------------------------------- the page's view of a read

@dataclass
class SetView:
    set_read: SetRead
    purpose: str
    statuses: dict[str, SlotStatus] = field(default_factory=dict)
    upgrades: dict[str, list] = field(default_factory=dict)

    @property
    def attention(self) -> int:
        return attention_count(self.statuses)

    @property
    def filled(self) -> int:
        return sum(1 for status in self.statuses.values() if status.kind != 'not_set')


def build_views(job_read: JobRead, snapshot: dict, windower_dir: str, ws_names=None, ja_names=None) -> list[SetView]:
    """Statuses and purposes for every set in a read, against the inventory snapshot (no Lua runs here)."""
    game = GameData.load(windower_dir)
    ws_names = item_res.ws_names(windower_dir) if ws_names is None else ws_names
    ja_names = item_res.ja_names(windower_dir) if ja_names is None else ja_names
    state = snapshot_state(snapshot, job_read.character)
    rows_char = []
    rows_all = []
    for key, rows in (snapshot or {}).items():
        if key.startswith('Imported: '):
            continue
        for row in rows or []:
            row = {**row, 'character': row.get('character') or key}
            rows_all.append(row)
            if key.casefold() == job_read.character.casefold():
                rows_char.append(row)
    families = {}
    for row in rows_char:
        item = game.items.get(row.get('item_id'))
        if item is not None:
            families.setdefault(_tier(item.en)[0], []).append(row)
    upgrade_cache = {}

    def upgrades(piece):
        key = piece.name.casefold(), piece.slot
        if key not in upgrade_cache:
            upgrade_cache[key] = tier_upgrades(piece, game, rows_char, game.job_ids.get(job_read.job), _families=families)
        return upgrade_cache[key]

    def free_upgrades(slot, piece, statuses):
        # A copy another slot of this set already wears isn't an upgrade for this slot (one ring can't be in
        # both ring slots). Rows are shared objects with the allocation, so count copies taken per row.
        taken = Counter(id(status.row) for other, status in statuses.items()
                        if other != slot and status.row is not None)
        return [row for row in upgrades(piece) if len(list(_units([row]))) > taken[id(row)]]

    views = []
    for s in job_read.sets:
        statuses = allocate(s, rows_char, rows_all, game, job_read.job, state, job_read.character)
        views.append(SetView(s, framework_group(s.keys) or classify(s.keys, ws_names, ja_names), statuses,
                             {slot: free_upgrades(slot, piece, statuses)
                              for slot, piece in s.pieces.items() if not piece.empty}))
    return views


# The framework's mode rotation (PlayerSystem core/managed_data.lua `base_modes`), in cycle order. A key that is a
# mode name sorts by its place here; any other key sorts by name after them.
MODE_ROTATION = ('Normal', 'Accuracy', 'Defensive', 'Recovery', 'MagicAccuracy')


def list_order(set_read) -> tuple:
    """Sort key for the Sets list (S40 P7): a base set before the sets under it, mode sets in rotation order, the rest
    by name. The reader hands sets over in no fixed order, so without this the list could change between reads."""
    rank = {mode.casefold(): i for i, mode in enumerate(MODE_ROTATION)}
    return tuple((rank.get(str(key).casefold(), len(rank)), str(key).casefold())
                 for key in (getattr(set_read, 'keys', None) or [set_read.path]))


def summary_counts(views) -> Counter:
    return Counter(view.purpose for view in views)


# ---------------------------------------------------------------- copy-paste fixes (never writes Lua)

def _tier(name):
    match = re.search(r'\s\+(\d+)$', name)
    return identity(name[:match.start()] if match else name), int(match[1]) if match else 0


def tier_upgrades(piece: Piece, game: GameData, rows_char: list, job_id: int | None, *, _families=None) -> list:
    ids, problem = resolve(piece, game, next((j for j, i in game.job_ids.items() if i == job_id), ''))
    if piece.empty or problem:
        return []
    families = {_tier(game.items[i].en) for i in ids}
    result = []
    pool = rows_char if _families is None else [row for base in {base for base, _tier_number in families}
                                               for row in _families.get(base, [])]
    for row in pool:
        item = game.items.get(row.get('item_id'))
        if item is None or not item_res.fits(item, piece.slot) or (job_id is not None and not item_res.wearable(item, job_id)):
            continue
        base, tier = _tier(item.en)
        if any(base == old_base and tier > old_tier for old_base, old_tier in families):
            result.append(row)
    return sorted(result, key=lambda r: (-_tier(game.items[r['item_id']].en)[1],
                                         not reachable(r.get('bag', '')), bag_key(r.get('bag', ''))))


def lua_str(value: str, quote: str = '"') -> str:
    """A quoted Lua string; three-digit control escapes cannot swallow a following digit."""
    if quote not in ('"', "'"):
        raise ValueError('Lua quote must be single or double')
    escaped = []
    for char in str(value):
        escaped.append('\\' + char if char in ('\\', quote) else
                       {'\n': r'\n', '\r': r'\r', '\t': r'\t'}.get(char, '\\%03d' % ord(char))
                       if ord(char) < 32 or ord(char) == 127 else char)
    return quote + ''.join(escaped) + quote


def _replacement(piece, new_row, bag_names=None, table=False):
    augments = split_augments(new_row.get('augments', ''))
    assert equip_match(augments, new_row.get('augments', ''))
    name = lua_str(new_row['name'])
    if not (table or augments or piece.priority is not None or piece.bag):
        return name
    fields = ['name=' + name]
    if augments:
        fields.append('augments={' + ','.join(lua_str(a, "'") for a in augments) + '}')
    if piece.priority is not None:
        fields.append(f'priority={int(piece.priority)}')
    if piece.bag:
        key = bag_key(new_row.get('bag', ''))
        defaults = {'inventory': 'Inventory', 'wardrobe': 'Wardrobe',
                    **{f'wardrobe{n}': f'Wardrobe {n}' for n in range(2, 9)}}
        bag = (bag_names or {}).get(key, defaults.get(key, new_row.get('bag', '')))
        if not reachable(bag):
            raise ValueError('Move this copy to an inventory bag before making a designated-bag fix')
        fields.append('bag=' + lua_str(bag))
    return '{ ' + ', '.join(fields) + ' }'


def fix_snippet(piece: Piece, new_row: dict, bag_names=None) -> str:
    # gstack-shortcut(dec-4891397d): snippets instead of writing hand-written sets,
    # upgrade when copy-paste fixes feel too tedious (Approach B).
    key = piece.original_key
    if not re.fullmatch(r'[A-Za-z_]\w*', key):
        key = '[' + lua_str(key) + ']'
    return key + '=' + _replacement(piece, new_row, bag_names) + ','


@dataclass
class Location:
    candidates: list[tuple[str, int]] = field(default_factory=list)

    @property
    def verified(self):
        return len(self.candidates) == 1

    @property
    def file(self):
        return self.candidates[0][0] if self.verified else ''

    @property
    def line(self):
        return self.candidates[0][1] if self.verified else None


_SOURCE_TOKEN = re.compile(r'''"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\[(=*)\[.*?\]\1\]|[A-Za-z_]\w*|\d+|[^\s]''', re.S)


def _string_value(token):
    if token.startswith(('"', "'")):
        escapes = {'n': '\n', 'r': '\r', 't': '\t', 'a': '\a', 'b': '\b', 'f': '\f', 'v': '\v'}
        return re.sub(r'\\(\d{1,3}|.)', lambda m: chr(int(m[1])) if m[1].isdigit()
                      else escapes.get(m[1], m[1]), token[1:-1])
    match = re.match(r'\[(=*)\[', token)
    return token[match.end():-(len(match[1]) + 2)].lstrip('\n') if match else None


def _table_fields(tokens, values, start, end):
    """Literal table fields as (key position, key, value start, value end), excluding nested fields."""
    i = start + 1
    while i < end and tokens[i][0] != '}':
        if tokens[i][0] in (',', ';'):
            i += 1
            continue
        key_pos, key, equal = i, tokens[i][0], i + 1
        if key == '[' and i + 3 < end and values[i+1] is not None and tokens[i+2][0] == ']':
            key, equal = values[i+1], i + 3
        named = equal < end and tokens[equal][0] == '='
        value_start = equal + 1 if named else i
        j, stack = value_start, []
        while j < end:
            token = tokens[j][0]
            if not stack and token in (',', ';', '}'):
                break
            if token in ('{', '(', '['):
                stack.append(token)
            elif token in ('}', ')', ']'):
                if stack:
                    stack.pop()
                else:
                    break
            j += 1
        if named:
            yield key_pos, key, value_start, j
        i = max(j, i + 1)


def _literal_item_name(tokens, values, start, end, old_name):
    if end == start + 1:
        return values[start] is not None and identity(values[start]) == identity(old_name)
    if start < end and tokens[start][0] == '{':
        names = [(a, b) for _pos, key, a, b in _table_fields(tokens, values, start, end) if key == 'name']
        return len(names) == 1 and _literal_item_name(tokens, values, *names[0], old_name)
    return False


def _set_arguments(tokens, start, end):
    """Token ranges a set expression is built from: the literal itself or each set_combine argument; None otherwise."""
    if tokens[start][0] == '{':
        return [(start, end)]
    if tokens[start][0] != 'set_combine':
        return None
    arguments, stack, first = [], [], start + 2
    for i in range(first, end - 1):
        token = tokens[i][0]
        if token == ',' and not stack:
            arguments.append((first, i))
            first = i + 1
        elif token in ('{', '(', '['):
            stack.append(token)
        elif token in ('}', ')', ']') and stack:
            stack.pop()
    arguments.append((first, end - 1))
    return arguments


def _is_literal(tokens, a, b):
    return a < b and tokens[a][0] == '{' and tokens[b-1][0] == '}'


def _slot_field_positions(tokens, values, start, end, slot, old_name):
    # Only the set literal itself or literal arguments to set_combine are verified. Dynamic builders and
    # function bodies cannot prove where the runtime value came from, so they retain ambiguous guidance.
    if any(t == 'function' for t, _pos in tokens[start:end]):
        return []
    arguments = _set_arguments(tokens, start, end)
    if arguments is None:
        return []
    found = []
    for a, b in arguments:
        if not _is_literal(tokens, a, b):
            found = []  # A later unresolved argument may override any earlier literal slot.
            continue
        for pos, key, value_start, value_end in _table_fields(tokens, values, a, b):
            if identity(key) == identity(slot):
                found = [pos] if _literal_item_name(tokens, values, value_start, value_end, old_name) else []
    return found


def _source_tokens(filename, _sources=None):
    """(comment-blanked source, tokens, string values) for one file, read once per plan; None if unreadable."""
    cached = _sources.get(filename) if _sources is not None else None
    if cached is None:
        try:
            source = strip_comments(Path(filename).read_text(encoding='utf-8-sig', errors='replace'))
        except OSError:
            return None
        tokens = [(m[0], m.start()) for m in _SOURCE_TOKEN.finditer(source)]
        values = [_string_value(t) for t, _ in tokens]
        cached = source, tokens, values
        if _sources is not None:
            _sources[filename] = cached
    return cached


def _set_assignments(source, tokens):
    """Every `sets.<path> = …` statement as (sets token index, '=' index, normalised path)."""
    assignments = []
    for i, (token, pos) in enumerate(tokens):
        if token != 'sets' or (i and tokens[i-1][0] in ('.', ':')):
            continue
        j = i + 1
        while j < len(tokens):
            if tokens[j][0] == '.' and j + 1 < len(tokens) and re.fullmatch(r'[A-Za-z_]\w*', tokens[j+1][0]):
                j += 2
            elif tokens[j][0] == '[' and j + 2 < len(tokens) and tokens[j+2][0] == ']':
                j += 3
            else:
                break
        if j < len(tokens) and tokens[j][0] == '=' and (j+1 == len(tokens) or tokens[j+1][0] != '='):
            assignments.append((i, j, normalise_path(source[pos:tokens[j][1]], case_sensitive=True)))
    return assignments


def _rhs_end(tokens, first, end):
    """Bound the right-hand side starting at `first`: an unrelated string later in the function is not evidence."""
    if tokens[first][0] in ('{', '('):
        opening = first
    elif first + 1 < end and tokens[first + 1][0] == '(':
        opening = first + 1  # e.g. set_combine(...)
    else:
        return first + 1
    stack = []
    for k in range(opening, end):
        token = tokens[k][0]
        if token in ('{', '('):
            stack.append(token)
        elif token in ('}', ')'):
            if stack:
                stack.pop()
            if not stack:
                return k + 1
    return end


def find_line(files, set_path: str, old_name: str, old_augments=(), *, slot: str = '', _sources=None) -> Location:
    """Verify one source location, or retain candidates without guessing (eng D22).

    A tiny lexer keeps strings out of path/brace matching. Shared item definitions must contain the name
    and every old augment in one item table, never just a common first augment in a neighbouring table.
    Slot fixes also verify the original slot field; another slot's matching item is never its destination.
    """
    candidates = []
    slot_reassigned = False
    set_assignments = 0
    for filename in dict.fromkeys(files):
        cached = _source_tokens(filename, _sources)
        if cached is None:
            continue
        source, tokens, values = cached
        if not set_path and not any(identity(v) == identity(old_name) for v in values if v is not None):
            continue
        if set_path:
            assignments = _set_assignments(source, tokens)
            # A field snippet cannot replace a standalone assignment, and its presence means an earlier
            # set-literal field may be overwritten. Across includes the execution order is not provable.
            prefix = normalise_path(set_path, case_sensitive=True) + '.'
            set_assignments += sum(path == prefix[:-1] for _i, _j, path in assignments)
            if slot and any(path.startswith(prefix) and identity(path[len(prefix):]) == identity(slot)
                            for _i, _j, path in assignments):
                slot_reassigned = True
            for n, (i, j, path) in enumerate(assignments):
                end = assignments[n+1][0] if n+1 < len(assignments) else len(tokens)
                if path != normalise_path(set_path, case_sensitive=True) or j + 1 >= end:
                    continue
                first = j + 1
                end = _rhs_end(tokens, first, end)
                if slot:
                    positions = _slot_field_positions(tokens, values, first, end, slot, old_name)
                else:
                    positions = [k for k in range(first, end) if values[k] is not None
                                 and identity(values[k]) == identity(old_name)]
                candidates.extend((filename, source.count('\n', 0, tokens[k][1]) + 1) for k in positions)
        else:
            stack = []
            for i, (token, pos) in enumerate(tokens):
                if token == '{':
                    stack.append(i)
                elif token == '}' and stack:
                    start = stack.pop()
                    # Only a direct name= field identifies an item table (not its outer registry).
                    depth, named = 0, False
                    for j in range(start + 1, i - 1):
                        t = tokens[j][0]
                        if t == '{':
                            depth += 1
                        elif t == '}':
                            depth -= 1
                        elif depth == 0 and t == 'name' and tokens[j+1][0] == '=' and identity(values[j+2]) == identity(old_name):
                            named = True
                    strings = Counter(v for v in values[start+1:i] if v is not None)
                    if named and not (Counter(split_augments(old_augments)) - strings):
                        candidates.append((filename, source.count('\n', 0, tokens[start][1]) + 1))
    # Multiple whole-set assignments can replace a matching literal with a dynamic table. Without an
    # execution trace, a single surviving name literal does not prove which definition is active.
    unique = list(dict.fromkeys(candidates))
    if slot_reassigned or (slot and set_assignments > 1 and len(unique) == 1):
        return Location()
    return Location(unique)


@dataclass
class FixTarget:
    key: tuple
    path: str
    slot: str
    snippet: str
    affected_sets: list[str]
    location: Location
    blocked_reason: str = ''


@dataclass
class FixPlan:
    old_name: str
    new_name: str
    targets: list[FixTarget] = field(default_factory=list)

    @property
    def copyable_targets(self):
        return [target for target in self.targets if target.snippet and not target.blocked_reason]

    def text(self):
        # Comments must stay on one line even when player-supplied names/paths contain controls.
        clean = lambda s: str(s).replace('\r', ' ').replace('\n', ' ')
        lines = [f'-- Vana\'diel Nexus: {clean(self.old_name)} → {clean(self.new_name)} ({len(self.copyable_targets)} places)']
        for target in self.targets:
            where = (f'{target.location.file}, line {target.location.line}' if target.location.verified else
                     f'Location ambiguous: search your files for {target.path or self.old_name}')
            lines.append(f'-- {clean(target.path or "shared definition")} ({clean(where)})')
            lines.append('-- Skipped: ' + clean(target.blocked_reason) if target.blocked_reason else target.snippet)
        return '\n'.join(lines)


def _slot_heirs(job_read: JobRead, root_path: str, slot: str) -> list[str]:
    """The set itself, then every set whose `slot` is inherited from it (directly or through other sets)."""
    sets = {s.path: s for s in job_read.sets}
    heirs = [root_path]
    for s in job_read.sets:
        path, seen = s.path, set()
        while path in sets and path not in seen and path != root_path:
            seen.add(path)
            p = sets[path].pieces.get(slot)
            path = p.inherited_from if p else ''
        if path == root_path and s.path != root_path:
            heirs.append(s.path)
    return heirs


def _set_site(files, set_path: str, key: str, *, add: bool, _sources=None) -> Location:
    """Where a per-set swap goes: the slot's own field (replace) or the set's literal table (add a line).

    Verified only for exactly one assignment of the set, built from a literal or set_combine whose relevant
    argument is a literal, with no later `sets.<path>.<slot> =` that could replace it.
    """
    target = normalise_path(set_path, case_sensitive=True)
    prefix = target + '.'
    found, count, reassigned = [], 0, False
    for filename in dict.fromkeys(files):
        cached = _source_tokens(filename, _sources)
        if cached is None:
            continue
        source, tokens, values = cached
        assignments = _set_assignments(source, tokens)
        for n, (i, j, path) in enumerate(assignments):
            if path.startswith(prefix) and identity(path[len(prefix):]) == identity(key):
                reassigned = True
            if path != target:
                continue
            count += 1
            end = assignments[n+1][0] if n+1 < len(assignments) else len(tokens)
            first = j + 1
            if first >= end:
                continue
            end = _rhs_end(tokens, first, end)
            arguments = _set_arguments(tokens, first, end)
            if not arguments or any(t == 'function' for t, _pos in tokens[first:end]):
                continue
            position = None
            if add:
                a, b = arguments[-1]
                position = a if _is_literal(tokens, a, b) else None
            else:
                for a, b in arguments:
                    if not _is_literal(tokens, a, b):
                        position = None  # a later dynamic argument may replace the literal field
                        continue
                    for pos, field_key, _vs, _ve in _table_fields(tokens, values, a, b):
                        if identity(field_key) == identity(key):
                            position = pos
            if position is not None:
                found.append((filename, source.count('\n', 0, tokens[position][1]) + 1))
    return Location(found) if count == 1 and not reassigned else Location()


@dataclass
class SwapChange:
    """One staged swap to copy: `target` is 'override' (this set, the D24 default) or 'base' (where it's inherited from)."""
    slot: str
    new_row: dict
    target: str = 'override'


@dataclass
class SwapTarget:
    key: tuple                 # ('set', set path, canonical slot)
    path: str                  # the set whose text changes
    slot: str
    mode: str                  # 'replace' the slot's line, or 'add' a line inside the set's table
    snippet: str
    affected_sets: list[str]
    location: Location
    old_name: str              # '' when the slot was not set, 'empty' when it removes gear
    new_name: str
    blocked_reason: str = ''
    warning: str = ''          # GearSwap may pick an owned copy other than the staged one (D41)
    field_key: str = ''        # the slot's key as the set's text spells it
    value: str = ''            # the snippet's right-hand side, for the full-set patch


@dataclass
class FullSet:
    """"Copy full set" (D40): the selected set's own statement with its changes patched in, or why it's off."""
    text: str = ''
    reason: str = ''
    file: str = ''
    first_line: int = 0
    last_line: int = 0
    separate: list = field(default_factory=list)   # base-set changes, never folded in

    @property
    def available(self):
        return bool(self.text)


@dataclass
class SwapCopyPlan:
    set_path: str
    targets: list[SwapTarget] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    full_set: FullSet = field(default_factory=FullSet)

    @property
    def conflicts(self) -> dict:
        """Places that more than one copyable change would edit (D29): {key: [targets]}, offered one at a time."""
        groups = {}
        for target in self.targets:
            if target.snippet and not target.blocked_reason:
                groups.setdefault(target.key, []).append(target)
        return {key: group for key, group in groups.items() if len(group) > 1}

    @property
    def copyable_targets(self):
        clashing = self.conflicts
        return [target for target in self.targets
                if target.snippet and not target.blocked_reason and target.key not in clashing]

    def single(self, target: SwapTarget) -> 'SwapCopyPlan':
        """The copy text for one change on its own (a split conflict, or a row's own "Copy")."""
        return SwapCopyPlan(self.set_path, [target], list(self.notes))

    def text(self):
        clean = lambda s: str(s).replace('\r', ' ').replace('\n', ' ')
        count = len(self.copyable_targets)
        clashing = self.conflicts
        lines = [f"-- Vana'diel Nexus: {count} change{'' if count == 1 else 's'} for {clean(self.set_path)}"]
        lines += ['-- ' + clean(note) for note in self.notes]
        for target in self.targets:
            where = (f'{target.location.file}, line {target.location.line}' if target.location.verified else
                     f'Location ambiguous: search your files for {target.path}')
            action = "replace this slot's line" if target.mode == 'replace' else "add inside this set's table"
            lines.append(f'-- {clean(target.path)} {target.slot}: {clean(target.old_name or "not set")} → '
                         f'{clean(target.new_name)} ({clean(where)}; {action})')
            if target.blocked_reason:
                lines.append('-- Skipped: ' + clean(target.blocked_reason))
            elif target.key in clashing:
                n = len(clashing[target.key])
                lines.append(f"-- Can't copy together: {'both' if n == 2 else f'all {n}'} change "
                             f"{clean(target.path)} {target.slot} (copy each on its own)")
            else:
                if target.warning:
                    lines.append('-- Warning: ' + clean(target.warning))
                lines.append(target.snippet)
        return '\n'.join(lines)


SERVER_UNKNOWN_NOTE = "Server unknown: owned copies can't be checked, so no bag is added"


def _copy_matches(new_row, owned, game, bag=''):
    """Owned copies (one per unit) in GearSwap-equippable bags that the copy text could select."""
    rare = bool(getattr(game.items.get(new_row.get('item_id')), 'rare', False))
    augments = split_augments(new_row.get('augments', ''))
    return [r for r in _units(owned)
            if r.get('item_id') == new_row.get('item_id') and reachable(r.get('bag', ''))
            and (not bag or bag_key(r.get('bag', '')) == bag_key(bag))
            and equip_match(augments, r.get('augments', ''), rare)]


def _pick_copy(site_piece, new_row, owned, game):
    """(piece to write from, warning): name the staged copy's bag when that alone singles it out (D41)."""
    if owned is None or not any(r == new_row for r in owned) or not reachable(new_row.get('bag', '')):
        return site_piece, ''   # server unknown (D48) or a planned piece: no owned copy to single out
    written_bag = new_row['bag'] if site_piece.bag else ''
    count = len(_copy_matches(new_row, owned, game, written_bag))
    if count <= 1:
        return site_piece, ''
    if not written_bag and len(_copy_matches(new_row, owned, game, new_row['bag'])) == 1:
        return replace(site_piece, bag=new_row['bag']), ''
    return site_piece, f'GearSwap may equip another copy ({count} owned match)'


def swap_copy_plan(job_read: JobRead, selected: SetRead, swaps, game: GameData, owned=None) -> SwapCopyPlan:
    """Copy text for staged swaps: each changes only its own slot in one set (eng D31/D32), never shared tables.

    `owned` is this character's rows from the known server's snapshot; None when the server is unknown (D48):
    then no bag is added (D41 skipped) and the plan says so.
    """
    plan = SwapCopyPlan(selected.path)
    if owned is None and swaps:
        plan.notes.append(SERVER_UNKNOWN_NOTE)
    sets = {s.path: s for s in job_read.sets}
    job_id = game.job_ids.get(job_read.job)
    sources = {}
    for change in swaps:
        slot = canonical_slot(change.slot)   # 'left_ring' and 'ring1' are one place (D29 keys)
        piece = selected.pieces.get(slot)
        inherited_piece = piece is not None and bool(piece.inherited_from or piece.origin_path)
        site, mode, site_piece = selected, 'add', piece or Piece(slot, slot)
        if change.target == 'base' and inherited_piece:
            root = sets.get(piece.origin_path or piece.inherited_from)
            if root is not None and slot in root.pieces:
                site, mode, site_piece = root, 'replace', root.pieces[slot]
        elif piece is not None and not inherited_piece:
            mode = 'replace'
        old_name = 'empty' if site_piece.empty else site_piece.name
        new_name = change.new_row.get('name', '')
        target = SwapTarget(('set', site.path, slot), site.path, slot, mode, '', _slot_heirs(job_read, site.path, slot),
                            Location(), old_name, new_name)
        item = game.items.get(change.new_row.get('item_id'))
        if item is None or not item_res.fits(item, slot) or (job_id is not None and not item_res.wearable(item, job_id)):
            target.blocked_reason = f"{new_name} can't be worn in {slot} on {job_read.job}"
        else:
            try:
                written, target.warning = _pick_copy(site_piece, change.new_row, owned, game)
                target.snippet = fix_snippet(written, change.new_row, game.bag_names)
                target.value = _replacement(written, change.new_row, game.bag_names)
            except ValueError as error:
                target.blocked_reason = str(error)
        target.field_key = site_piece.original_key
        if not site.odd_path:
            target.location = _set_site(job_read.files, site.path, site_piece.original_key, add=mode == 'add',
                                        _sources=sources)
        plan.targets.append(target)
    plan.full_set = _full_set(job_read, selected, plan, sources)
    return plan


def _set_statement(files, set_path, _sources):
    """(file, source, tokens, values, start, first, end) for the set's only `sets.<path> = …`; None otherwise."""
    target = normalise_path(set_path, case_sensitive=True)
    found = []
    for filename in dict.fromkeys(files):
        cached = _source_tokens(filename, _sources)
        if cached is None:
            continue
        source, tokens, values = cached
        assignments = _set_assignments(source, tokens)
        for n, (i, j, path) in enumerate(assignments):
            if path == target:
                end = assignments[n+1][0] if n+1 < len(assignments) else len(tokens)
                found.append((filename, source, tokens, values, i, j + 1, end))
    if len(found) != 1:
        return None
    filename, source, tokens, values, i, first, end = found[0]
    if first >= end:
        return None
    return filename, source, tokens, values, i, first, _rhs_end(tokens, first, end)


def _plain_table(tokens, first, end):
    """The literal arguments of a set built from one table, or set_combine of tables and `sets.` references."""
    arguments = _set_arguments(tokens, first, end)
    if not arguments or any(t == 'function' for t, _pos in tokens[first:end]):
        return None
    for a, b in arguments:
        reference = (b - a) % 2 == 1 and tokens[a][0] == 'sets' and all(
            tokens[k][0] == '.' if (k - a) % 2 else re.fullmatch(r'[A-Za-z_]\w*', tokens[k][0])
            for k in range(a, b))
        if not (_is_literal(tokens, a, b) or reference):
            return None
    literals = [(a, b) for a, b in arguments if _is_literal(tokens, a, b)]
    return literals if literals and literals[-1] == arguments[-1] else None


def _token_end(tokens, k):
    return tokens[k][1] + len(tokens[k][0])


def _add_edits(raw, tokens, a, b, fields):
    """Text edits that add `fields` (in order) inside the literal table tokens[a:b], in the table's own style."""
    close = tokens[b-1][1]
    edits = []
    has_fields = b - a > 2
    last = b - 2
    if has_fields and tokens[last][0] not in (',', ';'):
        edits.append((_token_end(tokens, last), 0, ','))
    line_start = raw.rfind('\n', 0, close) + 1
    if raw[line_start:close].strip() == '':           # '}' on its own line: one new line per field
        if has_fields:
            first_pos = tokens[a+1][1]
            first_line = raw.rfind('\n', 0, first_pos) + 1
            indent = raw[first_line:first_pos] if raw[first_line:first_pos].strip() == '' else raw[line_start:close] + '    '
        else:
            indent = raw[line_start:close] + '    '
        insert = ''.join(f'{indent}{text},\n' for text in fields)
        edits.append((line_start, 1, insert))
    else:
        joined = ', '.join(fields)
        spaced = raw[close-1:close].isspace()
        if has_fields:
            insert = joined + ' ' if spaced else ' ' + joined
        else:
            insert = joined + ' ' if spaced else joined
        edits.append((close, 1, insert))
    return edits


def _full_set(job_read: JobRead, selected: SetRead, plan: SwapCopyPlan, sources) -> FullSet:
    """Patch every staged change of the selected set into its own text, comments and layout kept (D40)."""
    here = [t for t in plan.targets if t.path == selected.path]
    full = FullSet(separate=[t for t in plan.targets if t.path != selected.path])
    patchable = [t for t in here if t.snippet and not t.blocked_reason]
    if not patchable:
        full.reason = f'No change edits {selected.path} itself'
        return full
    statement = None if selected.odd_path else _set_statement(job_read.files, selected.path, sources)
    literals = statement and _plain_table(statement[2], statement[5], statement[6])
    if not literals:
        full.reason = f"{selected.path} isn't one plain table in your files, so it can't be copied whole"
        return full
    clashing = plan.conflicts
    for t in patchable:
        if t.key in clashing:
            full.reason = f'Two changes edit {t.path} {t.slot}: copy them one at a time'
            return full
        if not t.location.verified:
            full.reason = f"The place for {t.path} {t.slot} isn't verified, so the set can't be copied whole"
            return full
    filename, source, tokens, values, start, first, end = statement
    try:
        raw = Path(filename).read_text(encoding='utf-8-sig', errors='replace')
    except OSError:
        raw = None
    if raw is None or len(raw) != len(source):
        full.reason = f'{Path(filename).name} changed while reading; refresh and try again'
        return full
    edits, adds = [], []
    for t in patchable:
        if t.mode == 'add':
            adds.append(t.snippet[:-1])
            continue
        span = None
        for a, b in literals:
            for _pos, key, value_start, value_end in _table_fields(tokens, values, a, b):
                if identity(key) == identity(t.field_key):
                    span = (tokens[value_start][1], _token_end(tokens, value_end - 1))
        if span is None:
            full.reason = f"The place for {t.path} {t.slot} isn't verified, so the set can't be copied whole"
            return full
        edits.append((span[0], 0, span[1], t.value))
    if adds:
        a, b = literals[-1]
        edits.extend((pos, order, pos, text) for pos, order, text in _add_edits(raw, tokens, a, b, adds))
    begin, finish = tokens[start][1], _token_end(tokens, end - 1)
    text = raw
    # Apply from the end; at one position the comma (order 0) lands before the new fields (order 1).
    for pos, _order, stop, insert in sorted(edits, key=lambda e: (e[0], e[1]), reverse=True):
        text = text[:pos] + insert + text[stop:]
    finish += len(text) - len(raw)
    count = len(patchable)
    full.file = filename
    full.first_line = source.count('\n', 0, begin) + 1
    full.last_line = source.count('\n', 0, _token_end(tokens, end - 1)) + 1
    header = [f"-- Vana'diel Nexus: {selected.path} with {count} change{'' if count == 1 else 's'} "
              f"({filename}, lines {full.first_line}-{full.last_line}; replace the whole set)"]
    header += [f'-- Not included: {t.path} {t.slot} (a base set; copy that change on its own)' for t in full.separate]
    header += [f'-- Skipped: {t.path} {t.slot}: {t.blocked_reason}' for t in here if t.blocked_reason]
    clean = lambda s: str(s).replace('\r', ' ').replace('\n', ' ')
    full.text = '\n'.join(clean(line) for line in header) + '\n' + text[begin:finish]
    return full


def slot_fix_plan(job_read: JobRead, selected: SetRead, piece: Piece, new_row: dict, game: GameData) -> FixPlan:
    """An explicitly selected correction for an unknown name; never guess matching items or registry edits."""
    plan = FixPlan(piece.name, new_row['name'])
    item = game.items.get(new_row.get('item_id'))
    job_id = game.job_ids.get(job_read.job)
    if item is None or not item_res.fits(item, piece.slot) or (job_id is not None and not item_res.wearable(item, job_id)):
        return plan
    affected = _slot_heirs(job_read, selected.path, piece.slot)
    location = (Location() if selected.odd_path else
                find_line(job_read.files, selected.path, piece.name, slot=piece.original_key))
    plan.targets = [FixTarget(('set', selected.path, piece.slot), selected.path, piece.slot,
                             fix_snippet(piece, new_row, game.bag_names), affected, location)]
    return plan


def fix_plan(job_read: JobRead, old_item_id: int, old_aug_key, new_row: dict, game: GameData) -> FixPlan:
    """Deduplicate paste destinations, tracing inherited slots to their verified root first."""
    old_item = game.items.get(old_item_id)
    replacement = game.items.get(new_row.get('item_id'))
    plan = FixPlan(old_item.en if old_item else '', new_row['name'])
    job_id = game.job_ids.get(job_read.job)
    if old_item is None or replacement is None or (job_id is not None and not item_res.wearable(replacement, job_id)):
        return plan
    sets = {s.path: s for s in job_read.sets}
    direct = {}
    incompatible_tables = set()
    for s in job_read.sets:
        for p in s.pieces.values():
            if p.table_id and not item_res.fits(replacement, p.slot):
                incompatible_tables.add(p.table_id)
            if p.table_id and not p.origin_path and not p.inherited_from:
                direct.setdefault(p.table_id, set()).add(s.path)
    targets = {}
    sources = {}  # Source text/tokens are read once per plan, never cached across file changes.
    for s in job_read.sets:
        for slot, piece in s.pieces.items():
            ids, problem = resolve(piece, game, job_read.job)
            if (piece.empty or problem or old_item_id not in ids or not item_res.fits(replacement, slot)
                    or (piece.augments and augment_key(piece.augments) != old_aug_key)):
                continue
            root = sets.get(piece.origin_path or piece.inherited_from, s)
            base = root.pieces.get(slot, piece)
            shared = bool(base.table_id and base.table_id not in incompatible_tables
                          and len(direct.get(base.table_id, ())) > 1)
            key = ('table', base.table_id) if shared else ('set', root.path, slot)
            if key not in targets:
                blocked_reason = ''
                try:
                    snippet = (_replacement(base, new_row, game.bag_names, table=True) if shared else
                               fix_snippet(base, new_row, game.bag_names))
                except ValueError as error:
                    snippet, blocked_reason = '', str(error)
                location = (find_line(job_read.files, '', base.name, base.augments, _sources=sources) if shared else
                            Location() if root.odd_path else
                            find_line(job_read.files, root.path, base.name, slot=base.original_key, _sources=sources))
                targets[key] = FixTarget(key, '' if shared else root.path, slot, snippet, [], location, blocked_reason)
            if s.path not in targets[key].affected_sets:
                targets[key].affected_sets.append(s.path)
    plan.targets = list(targets.values())
    return plan


def copy_shortages(job_read: JobRead, targets: list[FixTarget], new_row: dict, rows_char: list, game: GameData) -> list[str]:
    """Warn when the proposed edit asks paired slots to share too few matching physical copies."""
    warnings = []
    for original in job_read.sets:
        pieces = dict(original.pieces)
        changed = False
        for target in targets:
            if target.blocked_reason or original.path not in target.affected_sets:
                continue
            for slot, piece in original.pieces.items():
                applies = piece.table_id == target.key[1] if target.key[0] == 'table' else slot == target.slot
                if applies:
                    pieces[slot] = replace(piece, name=new_row['name'], augments=split_augments(new_row.get('augments', '')),
                                           bag=new_row.get('bag', '') if piece.bag else '', empty=False)
                    changed = True
        if not changed:
            continue
        related = {slot: piece for slot, piece in pieces.items()
                   if not piece.empty and new_row['item_id'] in resolve(piece, game, job_read.job)[0]}
        if len(related) < 2:
            continue
        ids = {item_id for piece in related.values() for item_id in resolve(piece, game, job_read.job)[0]}
        rows = [row for row in rows_char if row.get('item_id') in ids]
        statuses = allocate(replace(original, pieces=related), rows, [], game, job_read.job, 'ok', job_read.character)
        if any(status.kind == 'missing' and status.detail.startswith('only ') for status in statuses.values()):
            slots = ' / '.join(SLOT_LABELS[slot] for slot in related)
            warnings.append(f'{original.path}: not enough matching copies for {slots}.')
    return warnings
