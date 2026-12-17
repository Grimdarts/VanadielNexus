"""Guide group → GearSwap destination map and the Auto-Build plan (contract v1.2 §5). Qt-free.

The map (`resources/guide_destinations.json`, owner Claude, Nova reviews the path names) says which T7 guide
set fills which declared destination of a job. Auto-Build can also create empty sets at selected free
destinations without a guide.

A map row is either the destination path (a list) or an object `{"path": [...], "slots": [...], "auto_build": false,
"note": "..."}` (Nova's review, contract §5):
- `slots` seeds only those slots of the guide set (an effect overlay such as Saboteur hands); the rest are treated as
  not in the guide, so they keep their current value or stay unset.
- `auto_build: false` keeps the row in Auto-Build but unticked, because a full seed there would overwrite gear from
  another active route. `note` says why, in Auto-Build and in Fill from Guide.

- `mapped_destinations()` lists the mapped destinations a profile declares, free or occupied.
- `auto_build()` proposes one fill per mapped destination from the character's inventory: the guide set's default
  revision, with its other revisions as fallbacks (the T7 catalog has no tier ladder). Free destinations start
  ticked, occupied ones unticked (Q2).
- `fills()` turns the ticked rows into `framework_edit.DestinationFill`s for one plan, one transaction.
"""
import json
import os
import re
from dataclasses import dataclass, field

from . import guide_seeding
from .equipment_matching import SLOTS
from .framework_edit import DestinationFill
from .gear_guides import revision_tree
from .gearswap_reader import render_path

MAP_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'resources',
                        'guide_destinations.json')
# Rows for framework 1.2.0 destinations (contract v1.4, Step 3), merged by `load_routes` once it is bundled.
STAGED_FILE = os.path.join(os.path.dirname(MAP_FILE), 'guide_destinations_120.json')


WEAPON_SLOTS = ('main', 'sub', 'range')


@dataclass(frozen=True)
class Route:
    path: tuple
    slots: tuple = None         # None = every slot of the guide set
    auto_build: bool = True
    note: str = ''
    weapon_slots: tuple = ()    # weapon slots this row may seed (named exceptions, e.g. BRD instruments)


def route(value) -> Route:
    """A map row (path list, Route, or {"path", "slots", "auto_build", "note", "weapon_slots"}) as a Route."""
    if isinstance(value, Route):
        return value
    if isinstance(value, dict):
        slots = value.get('slots')
        if slots is not None:
            unknown = [s for s in slots if s not in SLOTS]
            if unknown:
                raise ValueError(f'unknown slot(s) in guide map: {unknown}')
            slots = tuple(slots)
        weapons = tuple(value.get('weapon_slots') or ())
        if any(s not in WEAPON_SLOTS for s in weapons):
            raise ValueError(f'weapon_slots must be among {WEAPON_SLOTS}: {list(weapons)}')
        return Route(tuple(value['path']), slots, bool(value.get('auto_build', True)), value.get('note', ''),
                     weapons)
    return Route(tuple(value))


def mid_fight_action(path) -> bool:
    """Weapon skill and job ability sets: a weapon swap right before one wipes TP, so the WS would fail."""
    path = tuple(path or ())
    return len(path) >= 2 and path[0] == 'precast' and path[1] in ('WS', 'JA')


def held_slots(destination, revision) -> set:
    """Slots guide seeding leaves alone. The owner (2026-12-06): sets take the guide's weapons (owned copies only, like
    every slot) and swap weapons by default; a picked Weapon Set (or Weapon Lock) keeps them from changing
    weapons, and the Default step hands weapons back to the sets. Weapon skill and job ability sets still hold
    main, sub and range (unless the row names them as an exception), plus ammo whenever the guide set carries a
    ranged weapon (its ammo belongs to that weapon), because a weapon swap there wipes TP."""
    if not mid_fight_action(getattr(destination, 'path', ())):
        return set()
    held = set(WEAPON_SLOTS) - set(getattr(destination, 'weapon_slots', ()) or ())
    ranged = any(s.get('slot') == 'range' and s.get('state') == 'selected' for s in revision.get('slots', []))
    if ranged and 'range' in held:
        held.add('ammo')
    return held


@dataclass
class MappedDestination:
    guide_id: str
    guide_title: str            # "<purpose>: <target>" as the Guides page shows it
    path: tuple                 # declared destination path keys
    label: str                  # rendered path, e.g. sets.midcast.Cure
    family: str = ''
    definition_id: str = None   # set when the destination is occupied (canonical ID, aliases included)
    slots: tuple = None         # seed only these slots (None = all)
    auto_build: bool = True     # False: Auto-Build lists it unticked
    note: str = ''              # why the row is sparse or unticked
    weapon_slots: tuple = ()    # weapon slots this row may seed

    @property
    def occupied(self) -> bool:
        return self.definition_id is not None


@dataclass
class AutoBuildRow:
    destination: MappedDestination
    revision: dict
    proposals: list
    ticked: bool
    note: str = ''              # why a row starts unticked ("already has a set", "you own none of these pieces")
    owned_count: int = 0
    fallbacks: list = field(default_factory=list)
    empty: bool = False

    @property
    def can_apply(self) -> bool:
        return self.owned_count > 0 or (self.empty and not self.destination.occupied)


def _version_key(version: str) -> tuple:
    return tuple(int(p) if p.isdigit() else 0 for p in str(version or '').split('.'))


def bundled_framework_version() -> str:
    """`framework_version` of the bundled `gearswap/PlayerSystem/manifest.lua` ('' when unreadable)."""
    from .framework_read import payload_dir
    try:
        with open(os.path.join(payload_dir(), 'manifest.lua'), encoding='utf-8', errors='replace') as handle:
            match = re.search(r"framework_version\s*=\s*['\"]([0-9][0-9.]*)['\"]", handle.read(65536))
    except OSError:
        return ''
    return match.group(1) if match else ''


def staged_active(path: str = STAGED_FILE) -> bool:
    """True when the bundled framework is at least the staged map's `requires_framework` (contract v1.4, Step 3:
    the 1.2.0 Tier 2 and weapon/variant rows switch on by themselves once PlayerSystem 1.2.0 is bundled)."""
    try:
        with open(path, encoding='utf-8') as handle:
            needed = json.load(handle).get('requires_framework') or ''
    except (OSError, ValueError):
        return False
    bundled = bundled_framework_version()
    return bool(needed and bundled) and _version_key(bundled) >= _version_key(needed)


def load_routes(path: str = MAP_FILE, staged=None) -> dict:
    """job -> {guide set ID: Route}."""
    jobs, _empty_paths = _load_mapping(path, staged)
    return jobs


def _load_mapping(path: str, staged=None):
    """job -> {guide set ID: Route}. For the shipped map, the staged 1.2.0 rows (`guide_destinations_120.json`)
    are merged when `staged` is true, or by default when the bundled framework is new enough (`staged_active`).
    A staged row never replaces a shipped one: one guide set per destination, and the shipped row wins."""
    with open(path, encoding='utf-8') as handle:
        doc = json.load(handle)
    out = {job: {gid: route(v) for gid, v in rows.items()} for job, rows in (doc.get('jobs') or {}).items()}
    empty_paths = doc.get('empty_when_unmapped', [])
    if path != MAP_FILE:
        return out, empty_paths
    if staged is None:
        staged = staged_active()
    if staged:
        with open(STAGED_FILE, encoding='utf-8') as handle:
            extra = json.load(handle)
        for job, rows in (extra.get('jobs') or {}).items():
            have = out.setdefault(job, {})
            taken = {r.path for r in have.values()}
            for gid, value in rows.items():
                r = route(value)
                if gid not in have and r.path not in taken:
                    have[gid] = r
                    taken.add(r.path)
    return out, empty_paths


def load(path: str = MAP_FILE) -> dict:
    """job -> {guide set ID: path tuple}."""
    return {job: {gid: r.path for gid, r in rows.items()} for job, rows in load_routes(path).items()}


def _groups(catalog, job):
    """guide set ID -> (group record, revisions in picker order: default first)."""
    out = {}
    for _purpose, groups in revision_tree(catalog, job).items():
        for gid, revisions in groups.items():
            if revisions:
                out[gid] = (revisions[0]['group'], revisions)
    return out


def mapped_destinations(job, info, catalog, mapping=None):
    """[MappedDestination] for every mapped guide set whose destination this profile declares, in map order."""
    mapping = load_routes() if mapping is None else mapping
    declared = {tuple(str(p) for p in row.get('path') or []): row for row in getattr(info, 'destinations', None) or []}
    groups = _groups(catalog, job)
    out = []
    for gid, value in (mapping.get(job) or {}).items():
        r = route(value)
        row = declared.get(tuple(str(p) for p in r.path))
        if row is None or gid not in groups:
            continue
        group = groups[gid][0]
        out.append(MappedDestination(gid, f'{group.get("purpose", "")}: {group.get("target", "")}', r.path,
                                     render_path(list(r.path)), row.get('family', ''), row.get('definition_id'),
                                     r.slots, r.auto_build, r.note, r.weapon_slots))
    return out


def proposals_for(destination, revisions, inventory, character, *, bags=(), items=None, auto=False):
    """Per-slot proposals for filling `destination` from a guide set's revisions (default first)."""
    proposals = guide_seeding.propose(revisions[0], inventory, character, bags=bags, fallbacks=revisions[1:],
                                      items=items)
    if getattr(destination, 'slots', None) is not None:
        keep = set(destination.slots)
        proposals = [p if p.slot in keep else guide_seeding.SlotProposal(p.slot, '', None, 'not_in_guide')
                     for p in proposals]
    held = held_slots(destination, revisions[0])
    proposals = [guide_seeding.SlotProposal(p.slot, p.guide_name, p.guide_item_id, guide_seeding.WEAPON_KEPT)
                 if p.slot in held and p.status != 'not_in_guide' else p for p in proposals]
    if auto:
        for p in proposals:
            if p.status == 'fallback':
                p.choice = guide_seeding.FALLBACK     # Auto-Build prefers the best owned stand-in
    if not destination.occupied:
        guide_seeding.for_free_destination(proposals)
    return proposals


def _empty_destinations(info, mapped, paths):
    declared = {tuple(row['path']): row for row in getattr(info, 'destinations', None) or []}
    for parts in paths:
        path = tuple(parts)
        row = declared.get(path)
        if row is not None and not row.get('definition_id') and path not in mapped:
            yield MappedDestination('', '', path, render_path(list(path)), row.get('family', ''))


def auto_build(job, info, catalog, inventory, character, *, bags=(), items=None, mapping=None):
    """Preview mapped guide rows and optional `empty_when_unmapped` paths from the same mapping."""
    if mapping is None:
        mapping, empty_paths = _load_mapping(MAP_FILE)
    else:
        empty_paths = mapping.get('empty_when_unmapped', [])
    groups = _groups(catalog, job)
    rows = []
    for destination in mapped_destinations(job, info, catalog, mapping):
        revisions = groups[destination.guide_id][1]
        proposals = proposals_for(destination, revisions, inventory, character, bags=bags, items=items, auto=True)
        owned = len(guide_seeding.picks(proposals))
        if destination.occupied:
            ticked, note = False, 'Has a set · tick to replace it'
        elif not destination.auto_build:
            ticked, note = False, destination.note or 'Overlaps another set · tick to add it anyway'
        elif not owned:
            ticked, note = False, 'None owned yet'
        else:
            ticked, note = True, ''
        rows.append(AutoBuildRow(destination, revisions[0], proposals, ticked, note, owned,
                                 [r.get('label', '') for r in revisions[1:]]))
    mapped = {row.destination.path for row in rows}
    rows.extend(AutoBuildRow(destination, {}, [], False, 'Add gear on the Sets page', empty=True)
                for destination in _empty_destinations(info, mapped, empty_paths))
    return rows


def fill_for(destination, proposals):
    """The DestinationFill for one destination and the player's per-slot choices."""
    return DestinationFill(destination.path, guide_seeding.picks(proposals),
                           tuple(guide_seeding.keeps(proposals)) if destination.occupied else (),
                           replace=destination.occupied, slots=getattr(destination, 'slots', None))


def fills(rows):
    """DestinationFills for ticked rows that write gear or explicitly create an empty set."""
    out = []
    for row in rows:
        if not row.ticked or not row.can_apply:
            continue
        if row.empty:
            out.append(DestinationFill(row.destination.path, empty=True))
        else:
            fill = fill_for(row.destination, row.proposals)
            if fill.picks:
                out.append(fill)
    return out


def add_to_wishlist(db, job, guide_id, additions, url=''):
    """Add the guide pieces the player chose ("Leave unset" + Wishlist) to the app's Wishlist, once each, with the
    same keys as Guides' "Track this set". Returns how many were added. App data only; no GearSwap write."""
    added = 0
    for slot, name, item_id in additions:
        key = f'guide-{job}-{guide_id}-{item_id}'
        if any(row.get('id') == key for row in db['wishlist']):
            continue
        source = db.get('catalog_db', {}).get(name) or {}
        db['wishlist'].append({'id': key, 'name': name, 'job': job, 'slot': slot, 'sourceType': 'Guide target',
                               'obtainHow': source.get('obtainHow') or '', 'wikiUrl': url,
                               'guideSet': guide_id, 'guideItemId': item_id, 'pinned': False})
        added += 1
    return added
