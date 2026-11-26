"""Single-item overlay sets (contract v1.3 §2/§6): "Use owned <item>" for overlay.Hachirin/Orpheus/MaxTP/Lugra.

These overlays are one piece each, so they are not guide-mapped: the Sets page offers an owned piece for the
overlay's slot and writes it as an ordinary sparse destination fill (`framework_edit.DestinationFill` with
`slots`), through the same preview and transaction as Fill from Guides. Qt-free.
"""
from dataclasses import dataclass

from . import item_res
from .equipment_matching import identity
from .framework_edit import DestinationFill
from .gearswap_reader import render_path
from .set_manager import reachable

# path -> (slots the piece may go in, known item names first in the picker, manifest feature that gates it)
OVERLAYS = {
    ('overlay', 'Hachirin'): (('waist',), ('Hachirin-no-Obi',), 'elemental_belt'),
    ('overlay', 'Orpheus'): (('waist',), ("Orpheus's Sash",), 'elemental_belt'),
    ('overlay', 'MaxTP'): (('ear1', 'ear2'), (), 'moonshade'),
    ('overlay', 'Lugra'): (('ear1', 'ear2'), ('Lugra Earring +1', 'Lugra Earring'), 'lugra'),
}
LABELS = {('overlay', 'Hachirin'): 'Hachirin-no-Obi (day/weather belt)',
          ('overlay', 'Orpheus'): "Orpheus's Sash (distance belt)",
          ('overlay', 'MaxTP'): 'Max-TP earring (replaces Moonshade at high TP)',
          ('overlay', 'Lugra'): 'Lugra Earring (night weapon skills)'}


@dataclass
class OverlayDestination:
    path: tuple
    label: str
    set_path: str
    slots: tuple
    known: tuple
    occupied: bool


def destinations(info, features) -> list:
    """The overlay destinations this job declares whose feature the installed framework runs."""
    declared = {tuple(str(p) for p in row.get('path') or []): row for row in getattr(info, 'destinations', None) or []}
    out = []
    for path, (slots, known, gate) in OVERLAYS.items():
        row = declared.get(path)
        if row is None or (features is not None and gate not in features):
            continue
        out.append(OverlayDestination(path, LABELS[path], render_path(list(path)), slots, known,
                                      row.get('definition_id') is not None))
    return out


def candidates(destination, slot, owned, game, job) -> list:
    """Owned rows that fit `slot` and the job, the overlay's known pieces first, then by name."""
    job_id = game.job_ids.get(job)
    known = [identity(n) for n in destination.known]
    out = []
    for row in owned or ():
        item = game.items.get(row.get('item_id'))
        if item is None or not reachable(row.get('bag', '')) or not item_res.fits(item, slot):
            continue
        if job_id is not None and not item_res.wearable(item, job_id):
            continue
        out.append(row)
    rank = {name: i for i, name in enumerate(known)}
    out.sort(key=lambda r: (rank.get(identity(r.get('name')), len(rank)), str(r.get('name', '')).casefold()))
    return out


def fill(destination, slot, row) -> DestinationFill:
    """The one-piece fill. Every slot the overlay may use is in `slots`, so a replace drops the piece in the other
    ear (MaxTP reads one earring; Lugra layers both ears), and the set holds exactly the chosen piece."""
    return DestinationFill(destination.path, [(slot, row)], replace=destination.occupied,
                           slots=tuple(destination.slots))
