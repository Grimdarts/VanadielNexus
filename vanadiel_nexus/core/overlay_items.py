"""Single-item sets (contract v1.3 §2/§6, extended by v1.4): "Use owned <item>" for one-piece destinations.

1.1.0: `overlay.Hachirin/Orpheus/MaxTP/Lugra`. 1.2.0 adds `utility.CP` (a Capacity Point cape) and the
required-item routes: Dispelga (Daybreak), Impact (a cloak; the framework keeps the head slot empty), and BRD's
Honor March (Marsyas) and Aria of Passion (Loughnashade). Each is offered only when this job declares the
destination and the installed manifest declares its feature.

These sets are one piece each, so they are not guide-mapped: the Sets page offers an owned piece for the slot and
writes it as an ordinary destination fill (`framework_edit.DestinationFill` with `slots`), through the same
preview and transaction as Fill from Guides. Qt-free.
"""
from dataclasses import dataclass

from . import item_res
from .equipment_matching import identity
from .framework_edit import SLOT_ORDER, DestinationFill, sparse_destination
from .gearswap_reader import render_path
from .set_manager import reachable

_DAYBREAK = ('Daybreak',)
_CLOAKS = ('Crepuscular Cloak', 'Twilight Cloak')
_CP_CAPES = ('Mecistopins Mantle', 'Aptitude Mantle +1', 'Aptitude Mantle')
_IMPACT_NOTE = 'The cloak covers your head too, so GearSwap keeps the head slot empty for this spell.'

# path -> (slots the piece may go in, known item names first in the picker, manifest feature that gates it,
#          strict: only the known items work, note shown in the dialog)
OVERLAYS = {
    ('overlay', 'Hachirin'): (('waist',), ('Hachirin-no-Obi',), 'elemental_belt', False, ''),
    ('overlay', 'Orpheus'): (('waist',), ("Orpheus's Sash",), 'elemental_belt', False, ''),
    ('overlay', 'MaxTP'): (('ear1', 'ear2'), (), 'moonshade', False, ''),
    ('overlay', 'Lugra'): (('ear1', 'ear2'), ('Lugra Earring +1', 'Lugra Earring'), 'lugra', False, ''),
    # v1.4 (framework 1.2.0)
    ('utility', 'CP'): (('back',), _CP_CAPES, 'cp', True, ''),
    ('precast', 'FC', 'Dispelga'): (('main',), _DAYBREAK, 'required_gear', True, ''),
    ('midcast', 'Dispelga'): (('main',), _DAYBREAK, 'required_gear', True, ''),
    ('precast', 'FC', 'Impact'): (('body',), _CLOAKS, 'required_gear', True, _IMPACT_NOTE),
    ('midcast', 'Impact'): (('body',), _CLOAKS, 'required_gear', True, _IMPACT_NOTE),
    ('precast', 'FC', 'Honor March'): (('range',), ('Marsyas',), 'required_gear', True, ''),
    ('midcast', 'Song', 'Honor March'): (('range',), ('Marsyas',), 'required_gear', True, ''),
    ('precast', 'FC', 'Aria of Passion'): (('range',), ('Loughnashade',), 'required_gear', True, ''),
    ('midcast', 'Song', 'Aria of Passion'): (('range',), ('Loughnashade',), 'required_gear', True, ''),
}
LABELS = {('overlay', 'Hachirin'): 'Hachirin-no-Obi (day/weather belt)',
          ('overlay', 'Orpheus'): "Orpheus's Sash (distance belt)",
          ('overlay', 'MaxTP'): 'Max-TP earring (replaces Moonshade at high TP)',
          ('overlay', 'Lugra'): 'Lugra Earring (night weapon skills)',
          ('utility', 'CP'): 'Capacity Point cape (CP mode)',
          ('precast', 'FC', 'Dispelga'): 'Daybreak for Dispelga (casting start)',
          ('midcast', 'Dispelga'): 'Daybreak for Dispelga',
          ('precast', 'FC', 'Impact'): 'Cloak for Impact (casting start)',
          ('midcast', 'Impact'): 'Cloak for Impact',
          ('precast', 'FC', 'Honor March'): 'Marsyas for Honor March (casting start)',
          ('midcast', 'Song', 'Honor March'): 'Marsyas for Honor March',
          ('precast', 'FC', 'Aria of Passion'): 'Loughnashade for Aria of Passion (casting start)',
          ('midcast', 'Song', 'Aria of Passion'): 'Loughnashade for Aria of Passion'}


@dataclass
class OverlayDestination:
    path: tuple
    label: str
    set_path: str
    slots: tuple
    known: tuple
    occupied: bool
    strict: bool = False
    note: str = ''
    definition_id: str = None
    sparse: bool = True


def destinations(info, features) -> list:
    """The single-item destinations this job declares whose feature the installed framework runs."""
    declared = {tuple(str(p) for p in row.get('path') or []): row for row in getattr(info, 'destinations', None) or []}
    out = []
    for path, (slots, known, gate, strict, note) in OVERLAYS.items():
        row = declared.get(path)
        if row is None or (features is not None and gate not in features):
            continue
        out.append(OverlayDestination(path, LABELS[path], render_path(list(path)), slots, known,
                                      row.get('definition_id') is not None, strict, note, row.get('definition_id'),
                                      sparse_destination(path, row.get('family', ''), row.get('sparse'))))
    return out


def candidates(destination, slot, owned, game, job) -> list:
    """Owned rows that fit `slot` and the job, the known pieces first, then by name (only the known pieces when the
    destination needs that exact item)."""
    job_id = game.job_ids.get(job)
    known = [identity(n) for n in destination.known]
    out = []
    for row in owned or ():
        item = game.items.get(row.get('item_id'))
        if item is None or not reachable(row.get('bag', '')) or not item_res.fits(item, slot):
            continue
        if job_id is not None and not item_res.wearable(item, job_id):
            continue
        if getattr(destination, 'strict', False) and identity(row.get('name')) not in known:
            continue
        out.append(row)
    rank = {name: i for i, name in enumerate(known)}
    out.sort(key=lambda r: (rank.get(identity(r.get('name')), len(rank)), str(r.get('name', '')).casefold()))
    return out


def fill(destination, slot, row, info=None) -> DestinationFill:
    """The one-piece fill. Every slot the overlay may use is in `slots`, so a sparse replace drops the piece in the
    other ear (MaxTP reads one earring; Lugra layers both ears), and the set holds exactly the chosen piece. A full
    set that already exists (e.g. a Dispelga midcast set with magic accuracy gear) keeps its other slots."""
    keep = ()
    if destination.occupied and not getattr(destination, 'sparse', True) and info is not None:
        provenance = getattr(info, 'provenance', None) or {}
        keep = tuple(s for s in SLOT_ORDER if s not in destination.slots and (
            (provenance.get((destination.definition_id, s)) or {}).get('state') not in (None, 'not_specified')))
    return DestinationFill(destination.path, [(slot, row)], keep=keep, replace=destination.occupied,
                           slots=tuple(destination.slots))
