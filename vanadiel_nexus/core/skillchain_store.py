"""The Skillchain Calculator's memory: the current party, its settings, and named parties."""

import os
from dataclasses import asdict, dataclass

from .jsonfile import read_json, write_json
from .skillchain_party import AeonicAftermath, ExtraSelection, PartyMember

_MAX_PARTY = 6


@dataclass(frozen=True)
class SavedParty:
    members: tuple[PartyMember, ...] = ()
    sortie: bool = False


def _whole(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _ids(value) -> tuple[int, ...]:
    if not isinstance(value, (list, tuple)) or not all(_whole(v) for v in value):
        raise ValueError('expected a list of ids')
    return tuple(value)


def _member(row) -> PartyMember | None:
    """A saved row as a member, or None when it can't be read. The catalog still checks it before a search."""
    try:
        name, job_id, level, limit = row['name'], row['job_id'], row['level'], row.get('max_steps')
        if not isinstance(name, str) or not name.strip() or not _whole(job_id) or not _whole(level):
            return None
        if limit is not None and not (_whole(limit) and 1 <= limit <= 6):
            return None
        aftermath, extra = row.get('aftermath'), row.get('extra')
        if aftermath is not None:
            aftermath = AeonicAftermath(*_ids([aftermath['weapon_id'], aftermath['level']]))
        if extra is not None:
            pet, charges = extra['pet'], extra['charges']
            if not isinstance(pet, str) or not _whole(charges):
                return None
            extra = ExtraSelection(_ids(extra['action_ids']), pet, extra['rapid'] is True, charges)
        return PartyMember(
            name, job_id, level, _ids(row['weapon_ids']), _ids(row['confirmed_skill_ids']), aftermath, extra, limit,
        )
    except (AttributeError, KeyError, TypeError, ValueError):
        return None


def _party(row) -> SavedParty:
    if not isinstance(row, dict) or not isinstance(row.get('members'), list):
        return SavedParty()
    members = {}
    for saved in row['members']:
        member = _member(saved)
        if member is not None:
            members.setdefault(member.name.casefold(), member)
    return SavedParty(tuple(members.values())[:_MAX_PARTY], row.get('sortie') is True)


class SkillchainStore:
    """Kept in the player's data folder. Without a folder it only remembers until the app closes."""

    def __init__(self, data_dir: str = ''):
        self.path = os.path.join(data_dir, 'skillchain_parties.json') if data_dir else ''
        data = (read_json(self.path, validator=lambda v: isinstance(v, dict)) if self.path else None) or {}
        self.current = _party(data.get('current'))
        self.settings = data['settings'] if isinstance(data.get('settings'), dict) else {}
        saved = data['saved'] if isinstance(data.get('saved'), dict) else {}
        self.saved = {name: party for name, row in saved.items() if name.strip() and (party := _party(row)).members}

    def remember(self, current: SavedParty, settings: dict) -> None:
        if (current, settings) != (self.current, self.settings):
            self.current, self.settings = current, dict(settings)
            self._write()

    def find(self, name: str) -> str | None:
        """The stored spelling of a party name, ignoring capitals."""
        wanted = name.strip().casefold()
        return next((stored for stored in self.saved if stored.casefold() == wanted), None)

    def save_party(self, name: str, party: SavedParty) -> str:
        name = name.strip()
        if not name or not party.members:
            raise ValueError('Enter a name and add at least one party member.')
        self.saved.pop(self.find(name), None)
        self.saved[name] = party
        self._write()
        return name

    def remove_party(self, name: str) -> None:
        if self.saved.pop(name, None) is not None:
            self._write()

    def _write(self) -> None:
        if self.path:
            write_json(self.path, {
                'current': asdict(self.current), 'settings': self.settings,
                'saved': {name: asdict(party) for name, party in self.saved.items()},
            })
