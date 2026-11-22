"""B2 minimal framework install (contract §§2, 3, 6; plan D1 fix 7). Qt-free.

`install()` for slice 1:
1. checks the bundled `PlayerSystem/` against trusted package metadata shipped in this module (the manifest alone is
   not trusted, contract §3), then every file against the verified manifest;
2. plans each job entry with GearSwap's own directory-first search (`gearswap_files.find_job_file`): an entry is
   created only when no file wins for that character and job today, so it can't be shadowed, replace the effective
   incumbent or clash with another entry (§2). Nexus never renames, overwrites or deletes a player's file;
3. copies `PlayerSystem/` (or keeps an identical one; anything else is refused: updates are Phase C);
4. creates `PlayerProfiles/<profile>/` with `Profile.lua` plus the data files from `source_dir` (default the bundled
   `gearswap/examples`), every file created exclusively;
5. reads the new profile back through the trusted reader (`framework_read`, op `managed_read`) with the expected
   identity, and verifies the installed `PlayerSystem/` against the manifest;
6. creates each entry exclusively and checks it is now GearSwap's winner;
7. writes the install record in app data (`framework_installs.json`): the provenance that grants write access (§5).

If a step fails, the files this run created are removed again (only while they still hold the bytes it wrote), so a
failed install leaves the folder as it found it. Tests always pass tmp folders; nothing here runs on its own.
"""
import hashlib
import json
import os
import re
import tempfile
import time
from dataclasses import dataclass, field

from . import gearswap_files
from .framework_read import payload_dir

RECORD_FILE = 'framework_installs.json'
RECORD_VERSION = 1
# Trusted package metadata (§3): framework version -> sha256 of the bundled manifest.lua. Kept outside the manifest,
# so a changed payload needs a change here too (tests pin the bundled manifest to this table).
TRUSTED_MANIFESTS = {
    '1.0.10': 'b0f2345451836d97e62e8300159d8cda21e279b7b60a3f52d8675079e2a71595',
}
DATA_FILES = ('Equipment.lua', 'Settings.lua', 'Hotkeys.lua')
_PROFILE_ID_RE = re.compile(r'^[A-Za-z0-9_-]{1,64}$')
_CHARACTER_RE = re.compile(r'^[A-Za-z]{3,15}$')
_MAX_SERVER = 9007199254740991

ENTRY_TEMPLATE = """local data_root = lua_base_path .. 'data'
local bootstrap = dofile(data_root .. '/PlayerSystem/core/bootstrap.lua')
return bootstrap.install(_G, data_root, {{
    profile_id = '{profile_id}', character = '{character}', server = {server}, job = '{job}',
}})
"""


class InstallError(Exception):
    """Install refused or failed. The message is player-facing."""


@dataclass
class Manifest:
    framework_version: str
    files: dict                      # path relative to PlayerSystem/ (forward slashes) -> sha256
    manifest_sha256: str


@dataclass
class EntryPlan:
    job: str
    path: str                        # the entry Nexus would create: data/<Character>_<JOB>.lua
    current_winner: str | None       # the file GearSwap loads for this character and job today
    ok: bool
    reason: str = ''


@dataclass
class InstallResult:
    record: dict
    entries: list = field(default_factory=list)       # EntryPlan per job (all ok on success)
    reused_payload: bool = False                      # an identical PlayerSystem/ was already there


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def data_root(windower_dir: str) -> str:
    return os.path.join(gearswap_files.gearswap_dir(windower_dir), 'data')


# ---- trusted payload --------------------------------------------------------------------------------------------

def _parse_manifest(data: bytes) -> dict:
    """The manifest through the bundled strict validator (literal data, never run as code)."""
    try:
        from lupa import luajit21 as lupa
    except ImportError as error:
        raise InstallError('The Lua runtime (lupa) is missing, so the framework files cannot be checked.') from error
    lua = lupa.LuaRuntime(encoding=None, unpack_returned_tuples=True, register_eval=False, register_builtins=False)
    try:
        with open(os.path.join(payload_dir(), 'core', 'managed_data.lua'), 'rb') as handle:
            reader = lua.execute(handle.read())
        manifest = reader[b'manifest'](reader[b'parse'](data, b'manifest.lua'))
    except (OSError, lupa.LuaError) as error:
        raise InstallError(f'The framework manifest is not valid: {str(error).splitlines()[0] if str(error) else error}'
                           ) from error
    return {'framework_version': manifest[b'framework_version'].decode('utf-8'),
            'files': {k.decode('utf-8'): v.decode('ascii') for k, v in manifest[b'files'].items()}}


def verify_payload(payload: str = None) -> Manifest:
    """The bundled PlayerSystem's manifest, after checking it against TRUSTED_MANIFESTS and every file against it."""
    payload = payload or payload_dir()
    try:
        with open(os.path.join(payload, 'manifest.lua'), 'rb') as handle:
            raw = handle.read()
    except OSError as error:
        raise InstallError('The framework files are missing from this build of Nexus.') from error
    digest = _sha(raw)
    parsed = _parse_manifest(raw)
    version = parsed['framework_version']
    if TRUSTED_MANIFESTS.get(version) != digest:
        raise InstallError(f'The bundled framework {version} does not match what this build of Nexus trusts.')
    for rel, expected in parsed['files'].items():
        path = os.path.join(payload, *rel.split('/'))
        try:
            with open(path, 'rb') as handle:
                actual = _sha(handle.read())
        except OSError as error:
            raise InstallError(f'The bundled framework file {rel} is missing.') from error
        if actual != expected:
            raise InstallError(f'The bundled framework file {rel} does not match its manifest.')
    return Manifest(version, parsed['files'], digest)


def _payload_files(manifest: Manifest) -> list[str]:
    return sorted(manifest.files) + ['manifest.lua']


def check_installed(root: str, manifest: Manifest) -> list[str]:
    """Problems with `<data>/PlayerSystem` against the verified manifest ([] = identical, readback ok)."""
    problems = []
    base = os.path.join(root, 'PlayerSystem')
    for rel in _payload_files(manifest):
        try:
            with open(os.path.join(base, *rel.split('/')), 'rb') as handle:
                digest = _sha(handle.read())
        except OSError:
            problems.append(f'{rel} is missing')
            continue
        expected = manifest.manifest_sha256 if rel == 'manifest.lua' else manifest.files[rel]
        if digest != expected:
            problems.append(f'{rel} differs')
    return problems


# ---- entries ----------------------------------------------------------------------------------------------------

def entry_path(windower_dir: str, character: str, job: str) -> str:
    return os.path.join(data_root(windower_dir), f'{character}_{job.upper()}.lua')


def plan_entry(windower_dir: str, character: str, job: str, appdata: str = None) -> EntryPlan:
    """Whether Nexus may create `<Character>_<JOB>.lua` (contract §2 entry rules).

    GearSwap searches directory by directory, and the entry's folder (`data`) comes after `libs-dev`, `libs`,
    `data/<Character>` and `data/common`. Any file that wins today would either shadow the entry or be replaced by
    it, so the only safe case is "no file wins today". The player resolves anything else; Nexus never moves files.
    """
    job = job.upper()
    path = entry_path(windower_dir, character, job)
    winner = gearswap_files.find_job_file(windower_dir, character, job, appdata).path
    if winner is None:
        return EntryPlan(job, path, None, True)
    if os.path.normcase(os.path.abspath(winner)) == os.path.normcase(os.path.abspath(path)):
        reason = f'{os.path.basename(path)} already exists. Nexus never overwrites it.'
    else:
        shadow = os.path.normcase(os.path.dirname(os.path.abspath(winner))) != os.path.normcase(
            os.path.abspath(data_root(windower_dir))) and _searched_before(windower_dir, character, winner)
        reason = (f'GearSwap loads {winner} for {character} {job}' +
                  (', which comes first, so a new entry would never load.' if shadow else
                   '. A new entry would take its place.') +
                  ' Move or rename that file yourself first if you want the framework here.')
    return EntryPlan(job, path, winner, False, reason)


def _searched_before(windower_dir, character, winner):
    """True when the winner's folder is searched before `data` (so it would shadow a new entry there)."""
    dirs = [os.path.normcase(os.path.abspath(d)) for d in gearswap_files.search_dirs(windower_dir, character)]
    data = os.path.normcase(os.path.abspath(data_root(windower_dir)))
    folder = os.path.normcase(os.path.dirname(os.path.abspath(winner)))
    return folder in dirs and dirs.index(folder) < dirs.index(data)


def render_entry(profile_id: str, character: str, server: int, job: str) -> bytes:
    return ENTRY_TEMPLATE.format(profile_id=profile_id, character=character, server=int(server),
                                 job=job.upper()).encode('utf-8')


def render_profile(profile_id: str, character: str, server: int, jobs, framework_version: str) -> bytes:
    job_list = ', '.join(f"'{job}'" for job in jobs)
    return ('-- Created by Vana\'diel Nexus. Identifies this profile; edit your gear in the other files.\n'
            'return {\n'
            "    schema = 1, kind = 'profile',\n"
            f"    profile_id = '{profile_id}', character = '{character}', server = {int(server)},\n"
            f"    created_by = 'nexus', framework_version = '{framework_version}', jobs = {{{job_list}}},\n"
            '}\n').encode('utf-8')


# ---- install record ---------------------------------------------------------------------------------------------

def record_path(app_data_dir: str) -> str:
    return os.path.join(app_data_dir, RECORD_FILE)


def load_records(app_data_dir: str) -> list[dict]:
    try:
        with open(record_path(app_data_dir), 'r', encoding='utf-8') as handle:
            data = json.load(handle)
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        return []
    if not isinstance(data, dict) or data.get('version') != RECORD_VERSION or not isinstance(data.get('installs'), list):
        return []
    return [r for r in data['installs'] if isinstance(r, dict)]


def records_problem(app_data_dir: str) -> str:
    """'' when the record file is absent or readable by this version; else why an install must not replace it.

    `load_records` treats an unreadable file as no records, which is right for reading (nothing is editable) but
    would let the next install save over it and drop every earlier profile's write provenance."""
    path = record_path(app_data_dir)
    try:
        with open(path, 'r', encoding='utf-8') as handle:
            data = json.load(handle)
    except FileNotFoundError:
        return ''
    except (OSError, ValueError) as error:
        return f"The install record ({RECORD_FILE}) could not be read ({error}). Nexus won't replace it; move that file aside to install."
    if not isinstance(data, dict) or not isinstance(data.get('installs'), list):
        return f"The install record ({RECORD_FILE}) is not in a form Nexus knows. Nexus won't replace it; move that file aside to install."
    if data.get('version') != RECORD_VERSION:
        return (f"The install record ({RECORD_FILE}) was written by another version of Nexus. "
                "Nexus won't replace it; move that file aside to install.")
    return ''


def _save_records(app_data_dir: str, records: list[dict]) -> None:
    os.makedirs(app_data_dir, exist_ok=True)
    target = record_path(app_data_dir)
    fd, tmp = tempfile.mkstemp(prefix='framework_installs.', suffix='.tmp', dir=app_data_dir)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            json.dump({'version': RECORD_VERSION, 'installs': records}, handle, indent=1, sort_keys=True)
        os.replace(tmp, target)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def find_record(app_data_dir: str, windower_dir: str, path: str) -> tuple[dict, dict] | tuple[None, None]:
    """(install record, file entry) when Nexus created this file (by GearSwap-data-relative path), else (None, None).

    Provenance only: the caller still compares the file's bytes and validates it (contract §5)."""
    root = os.path.normcase(os.path.abspath(data_root(windower_dir)))
    target = os.path.normcase(os.path.abspath(path))
    for record in load_records(app_data_dir):
        if os.path.normcase(os.path.abspath(record.get('data_root', ''))) != root:
            continue
        for entry in record.get('files', []):
            if os.path.normcase(os.path.join(root, *entry.get('path', '').split('/'))) == target:
                return record, entry
    return None, None


# ---- install ----------------------------------------------------------------------------------------------------

class _Created:
    """Files and folders this run created, so a failure can take exactly those back."""

    def __init__(self, root):
        self.root = root
        self.files = []     # (path, sha256)
        self.dirs = []

    def mkdirs(self, folder):
        missing = []
        current = folder
        while not os.path.isdir(current):
            missing.append(current)
            parent = os.path.dirname(current)
            if parent == current:
                break
            current = parent
        for path in reversed(missing):
            _no_redirect(self.root, path)
            os.mkdir(path)
            self.dirs.append(path)

    def write(self, path, data):
        _no_redirect(self.root, path)
        self.mkdirs(os.path.dirname(path))
        try:
            with open(path, 'xb') as handle:   # exclusive: fail if the file appeared meanwhile
                handle.write(data)
        except FileExistsError as error:
            raise InstallError(f'{os.path.relpath(path, self.root)} appeared while installing; nothing was '
                               'overwritten.') from error
        self.files.append((path, _sha(data)))

    def undo(self):
        for path, digest in reversed(self.files):
            try:
                with open(path, 'rb') as handle:
                    if _sha(handle.read()) != digest:
                        continue            # someone changed it: keep it
                os.unlink(path)
            except OSError:
                pass
        for path in reversed(self.dirs):
            try:
                os.rmdir(path)              # only when empty
            except OSError:
                pass


def _no_redirect(root, path):
    from .framework_writer import WriterRefused, _check_no_redirect
    try:
        _check_no_redirect(root, path)
    except WriterRefused as error:
        raise InstallError(str(error)) from error


def _rel(root, path):
    return os.path.relpath(path, root).replace(os.sep, '/')


def _source_bytes(source_dir: str, name: str) -> bytes:
    try:
        with open(os.path.join(source_dir, *name.split('/')), 'rb') as handle:
            return handle.read()
    except OSError as error:
        raise InstallError(f'The starter file {name} is missing.') from error


def examples_dir() -> str:
    return os.path.join(os.path.dirname(payload_dir()), 'examples')


def install(windower_dir: str, app_data_dir: str, *, profile_id: str, character: str, server: int,
            jobs=('RDM',), source_dir: str = None, appdata: str = None, payload: str = None,
            read_profile=None, now: float = None) -> InstallResult:
    """Install the framework and one new profile for `character` on `server`. Raises InstallError (nothing kept).

    `read_profile(profile_dir, expected)` defaults to `framework_read.read` (the spawned trusted reader); tests may
    pass `framework_read.run`-based callables. `source_dir` supplies Equipment/Settings/Hotkeys and Sets/<JOB>.lua.
    """
    jobs = [job.upper() for job in jobs]
    if not _PROFILE_ID_RE.match(profile_id or ''):
        raise InstallError('The profile name may use letters, digits, "_" and "-" only.')
    if not _CHARACTER_RE.match(character or ''):
        raise InstallError('The character name must be 3 to 15 letters.')
    if isinstance(server, bool) or not isinstance(server, int) or not 1 <= server <= _MAX_SERVER:
        raise InstallError('The server is unknown. Scan your inventory in game first (//vn scan).')
    if not jobs or len(set(jobs)) != len(jobs):
        raise InstallError('Choose at least one job, each once.')
    payload = payload or payload_dir()
    for job in jobs:
        if not os.path.isfile(os.path.join(payload, 'jobs', f'{job}.lua')):
            raise InstallError(f'The framework does not support {job} yet.')
    problem = records_problem(app_data_dir)
    if problem:
        raise InstallError(problem)
    manifest = verify_payload(payload)
    source_dir = source_dir or examples_dir()
    root = data_root(windower_dir)
    if not os.path.isdir(root):
        raise InstallError("GearSwap's data folder was not found. Install GearSwap in Windower first.")
    _no_redirect(os.path.dirname(root), root)

    plans = [plan_entry(windower_dir, character, job, appdata) for job in jobs]
    blocked = [plan for plan in plans if not plan.ok]
    if blocked:
        raise InstallError(' '.join(plan.reason for plan in blocked))
    profile_dir = os.path.join(root, 'PlayerProfiles', profile_id)
    if os.path.lexists(profile_dir):
        raise InstallError(f'A profile named {profile_id} already exists. Nexus never overwrites a profile.')

    installed = os.path.join(root, 'PlayerSystem')
    reused = False
    if os.path.lexists(installed):
        problems = check_installed(root, manifest)
        if problems:
            raise InstallError('A different PlayerSystem folder is already installed (' + '; '.join(problems[:3]) +
                               '). Updating it is not supported yet.')
        reused = True

    created = _Created(root)
    try:
        if not reused:
            for rel in _payload_files(manifest):
                with open(os.path.join(payload, *rel.split('/')), 'rb') as handle:
                    created.write(os.path.join(installed, *rel.split('/')), handle.read())
            problems = check_installed(root, manifest)
            if problems:
                raise InstallError('The framework files did not read back correctly (' + '; '.join(problems[:3]) +
                                   ').')
        player_files = [('Profile.lua', render_profile(profile_id, character, server, jobs,
                                                       manifest.framework_version))]
        player_files += [(name, _source_bytes(source_dir, name)) for name in DATA_FILES]
        player_files += [(f'Sets/{job}.lua', _source_bytes(source_dir, f'Sets/{job}.lua')) for job in jobs]
        for name, data in player_files:
            created.write(os.path.join(profile_dir, *name.split('/')), data)

        if read_profile is None:
            from .framework_read import read as read_profile
        expected = {'profile_id': profile_id, 'character': character, 'server': server}
        result = read_profile(profile_dir, expected)
        response = result.get('response') or {}
        if not response.get('ok'):
            diagnostic = (response.get('diagnostics') or [{}])[0]
            where = diagnostic.get('file', '')
            raise InstallError('The new profile did not read back: ' + (f'{where}: ' if where else '') +
                               str(diagnostic.get('message', 'unknown problem')))
        missing = [job for job in jobs if job not in (response.get('jobs') or {})]
        if missing:
            raise InstallError(f'The new profile did not read back for {", ".join(missing)}.')

        for plan in plans:
            created.write(plan.path, render_entry(profile_id, character, server, plan.job))
            winner = gearswap_files.find_job_file(windower_dir, character, plan.job, appdata).path
            if winner is None or os.path.normcase(os.path.abspath(winner)) != os.path.normcase(
                    os.path.abspath(plan.path)):
                raise InstallError(f'After creating {os.path.basename(plan.path)}, GearSwap would load '
                                   f'{winner} instead.')

        record = {
            'windower_dir': os.path.abspath(windower_dir), 'data_root': os.path.abspath(root),
            'framework_version': manifest.framework_version, 'manifest_sha256': manifest.manifest_sha256,
            'profile_id': profile_id, 'character': character, 'server': server, 'jobs': jobs,
            'installed_at': time.time() if now is None else now,
            'payload_reused': reused,
            'files': [{'path': _rel(root, path), 'sha256': digest,
                       'kind': ('entry' if os.path.dirname(path) == root else
                                'payload' if path.startswith(installed + os.sep) else 'profile')}
                      for path, digest in created.files],
        }
        records = [r for r in load_records(app_data_dir)
                   if not (r.get('data_root') == record['data_root'] and r.get('profile_id') == profile_id)]
        _save_records(app_data_dir, records + [record])
    except BaseException:
        created.undo()
        raise
    return InstallResult(record, plans, reused)
