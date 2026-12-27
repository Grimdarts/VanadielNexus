"""Settings for the optional job and status icons on the in-game Party bars."""
from functools import cache
from pathlib import Path

from . import item_icon_dat, jse_armor, overlay_look
from .small_addons import choice, overlay_number


_HEADPIECE_SETS = {"artifact": "AF", "relic": "Relic", "empyrean": "Empyrean"}


def headpiece_path(job: str, icon_set: str = "empyrean") -> Path | None:
    """Return the cached 32×32 PNG for a job's NQ headpiece, or None for the drawn fallback.

    Call only while the Job icons option is on. The PNG is read from the player's own FFXI install
    on first use and cached beside the app's other item icons.
    """
    if not isinstance(job, str) or not isinstance(icon_set, str):
        return None
    set_name = _HEADPIECE_SETS.get(icon_set)
    if set_name is None:
        return None
    piece = jse_armor.catalog().get(job.upper(), {}).get(set_name, {}).get("Head")
    ids = piece["ids"].get("NQ") if piece else None
    return item_icon_dat.dat_icon_path(ids[0], texture=True) if ids else None


@cache
def _headpiece_wire_paths(icon_set: str) -> tuple[str, str]:
    directory = "-"
    entries = []
    for job in jse_armor.JOBS:
        path = headpiece_path(job, icon_set)
        if path is not None:
            directory = path.parent.absolute().as_posix()
            entries.append(f"{job}:{path.stem}")
    return directory, ",".join(entries) or "-"


def read(settings):
    return {
        "party_job_icons": settings.get("party_job_icons") is True,
        "party_job_icon_set": choice(settings, "party_job_icon_set", _HEADPIECE_SETS, "empyrean"),
        "party_job_icon_tile": settings.get("party_job_icon_tile") is not False,
        "party_job_icon_theme": choice(settings, "party_job_icon_theme", overlay_look.themes(), "party"),
        "party_buffs": settings.get("party_buffs") is True,
        "party_buffs_max": overlay_number(settings, "party_buffs_max", 4, 32, 12),
        "party_buffs_side": choice(settings, "party_buffs_side", ("left", "right", "auto"), "auto"),
    }


def wire_values(settings, *, with_headpieces=False):
    values = read(settings)
    fields = (
        str(int(values["party_job_icons"])), str(int(values["party_buffs"])),
        str(values["party_buffs_max"]), values["party_buffs_side"],
    )
    if with_headpieces:
        icon_set = values["party_job_icon_set"]
        directory, entries = _headpiece_wire_paths(icon_set) if values["party_job_icons"] else ("-", "-")
        fields += (icon_set, str(int(values["party_job_icon_tile"])), values["party_job_icon_theme"],
                   directory, entries)
    return "|".join(fields)
