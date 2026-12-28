"""What the Settings "GearSwap framework" section shows and offers. Qt-free; the writes are framework_install's."""
import os
from dataclasses import dataclass, field

from . import framework_install, gearswap_files
from .framework_read import payload_dir


@dataclass(frozen=True)
class Character:
    name: str
    server: int


@dataclass(frozen=True)
class JobChoice:
    job: str
    ok: bool
    reason: str = ''              # player words when the job can't get a Nexus entry


@dataclass
class Profile:
    character: str
    profile_id: str
    jobs: list = field(default_factory=list)
    folder: str = ''


@dataclass(frozen=True)
class StatusView:
    text: str
    tone: str                     # widgets.pill tone: 'success', 'warning', 'danger' or ''
    action: str                   # 'install', 'update' or '' (nothing to offer)


def characters(store) -> list[Character]:
    """Characters with a server-tagged scan (an install needs the server). One row per character: the server its
    displayed snapshot came from, else its newest scan."""
    if store is None:
        return []
    newest = {}
    for name, server, updated in store.scans():
        key = name.casefold()
        if key not in newest or updated > newest[key][2]:
            newest[key] = (name, server, updated)
    found = []
    for name, server, _updated in newest.values():
        shown = store.display_server(name)
        if shown is not None and shown in store.servers_for(name):
            server = shown
        found.append(Character(name, server))
    return sorted(found, key=lambda c: c.name.casefold())


def supported_jobs(payload: str = None) -> list[str]:
    folder = os.path.join(payload or payload_dir(), 'jobs')
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    return sorted(name[:-4].upper() for name in names if name.lower().endswith('.lua'))


def _shown_path(windower_dir: str, path: str) -> str:
    gs = os.path.normcase(os.path.abspath(gearswap_files.gearswap_dir(windower_dir)))
    full = os.path.abspath(path)
    if os.path.normcase(full).startswith(gs + os.sep):
        return os.path.relpath(full, os.path.dirname(gearswap_files.gearswap_dir(windower_dir))).replace('\\', '/')
    return full


def job_choices(windower_dir: str, character: str, appdata: str = None, payload: str = None,
                app_data_dir: str = None) -> list[JobChoice]:
    out = []
    for job in supported_jobs(payload):
        plan = framework_install.plan_entry(windower_dir, character, job, appdata)
        if plan.ok:
            out.append(JobChoice(job, True))
            continue
        if app_data_dir and framework_install.find_record(app_data_dir, windower_dir, plan.current_winner)[0]:
            out.append(JobChoice(job, False, f'{job} is already set up by Nexus.'))
            continue
        shown = _shown_path(windower_dir, plan.current_winner)
        out.append(JobChoice(job, False, f'You already have a GearSwap file for {job}: {shown}. '
                                         'Nexus leaves it alone.'))
    return out


def suggest_profile_id(windower_dir: str, character: str) -> str:
    """Choose a profile ID for a character with no Nexus record."""
    name = ''.join(ch for ch in character.lower() if ch.isalnum()) or 'profile'
    parent = os.path.join(framework_install.data_root(windower_dir), 'PlayerProfiles')
    if os.path.lexists(os.path.join(parent, name)):
        raise framework_install.InstallError(
            f'{character} already has a GearSwap profile folder ({name}). '
            'Nexus has no setup record for it. Move or rename that folder first, then try again.'
        )
    return name


def installed_profiles(app_data_dir: str, windower_dir: str) -> list[Profile]:
    root = os.path.normcase(os.path.abspath(framework_install.data_root(windower_dir)))
    found = []
    for record in framework_install.load_records(app_data_dir):
        if os.path.normcase(os.path.abspath(record.get('data_root') or '')) != root:
            continue
        profile_id = str(record.get('profile_id') or '')
        found.append(Profile(str(record.get('character') or ''), profile_id, list(record.get('jobs') or []),
                             os.path.join(framework_install.data_root(windower_dir), 'PlayerProfiles', profile_id)))
    return sorted(found, key=lambda p: (p.character.casefold(), p.profile_id))


def read_status(windower_dir: str):
    """framework_install.framework_status, or None when there is no GearSwap data folder to look in."""
    if not windower_dir or not os.path.isdir(framework_install.data_root(windower_dir)):
        return None
    return framework_install.framework_status(windower_dir)


def describe_status(status) -> StatusView:
    if status is None:
        return StatusView('GearSwap not found. Set the Windower folder above and install GearSwap in Windower.',
                          '', '')
    state, installed, bundled = status['state'], status['installed'], status['bundled']
    if state == 'missing':
        return StatusView('Not installed', '', 'install')
    if state == 'current':
        return StatusView(f'Installed, up to date ({installed})', 'success', 'install')
    if state == 'update':
        if installed == bundled:
            return StatusView(f'Update available for {bundled}', 'warning', 'update')
        return StatusView(f'Update available: {installed} to {bundled}', 'warning', 'update')
    if state == 'newer':
        return StatusView(f'The installed framework ({installed}) is newer than this Nexus ({bundled}). '
                          'Update Nexus first.', 'warning', '')
    return StatusView('An unrecognised PlayerSystem folder is installed. Updating keeps all of it in a backup.',
                      'warning', 'update')
