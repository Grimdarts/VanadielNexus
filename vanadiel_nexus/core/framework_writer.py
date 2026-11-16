"""Safe-write layer for Nexus-installed framework data files (plan B8 commit, contract section 5; task T1).

This is the private foundation the edit planner (B8 `plan_edit`) will call once it has a previewed
candidate. It knows nothing about Lua: it takes the previewed preimage bytes, the new bytes and the
dependency hashes the preview used, and either commits them safely or refuses with a plain reason.

`commit_bytes` order (plan B8 steps 1-8):
1. take the Nexus writer lock (one Nexus writer at a time, in app data);
2. open the destination and every dependency with share-read only, so no other process can write,
   rename or delete them while held (Windows `CreateFileW`; refusing if they can't be opened that way);
3. recheck the bytes through the held handles against the preview, then run the caller's recheck
   (binding, pinned copy against the current server-tagged snapshot);
4. copy the verified preimage to the backup folder (exclusive create, redirection-checked);
5. write a journal entry (destination, preimage hash, backup path, new-bytes hash) in app data;
6. truncate and write the new bytes through the held handle, flush;
7. read back through the handle; must equal the new bytes and pass the caller's `verify` (re-resolve);
8. release handles and clear the journal.

On failure after step 6 began the destination is still held, so whatever it holds is this transaction's
bytes: put the preimage back through the same handle. If that fails too, the journal stays and
`recover_pending()` deals with it at the next start. Recovery never guesses: a destination holding the
new bytes or the preimage is cleared silently; anything else becomes a "Restore backup" / "Keep current
file" choice for the player.

Paths: the destination, dependencies and backup folder must be inside the configured root, and nothing
between the root and them may be a symlink, junction or other reparse point. The check is done on the
path before opening and again on the opened handle (its final path must be the root's final path plus the
same relative path), so a swap between check and open is caught. The root itself may be redirected.

Rename-based replacement is deliberately not used: a probe showed a POSIX rename can replace a file held
with share-delete, and replacing changes the file identity the held handle protects.
"""
import hashlib
import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .gear_workspace import WorkspaceConflict, writer_lock

LOCK_NAME = 'framework-writer.lock'
JOURNAL_VERSION = 1
RESTORE = 'Restore backup'
KEEP = 'Keep current file'

_FILE_ATTRIBUTE_REPARSE_POINT = 0x400


class WriterRefused(Exception):
    """Nothing was written. The message is plain text for the player."""


class WriteFailed(Exception):
    """Writing began and failed. `restored` says whether the file is back to its preimage."""

    def __init__(self, message, backup, restored):
        super().__init__(message)
        self.backup = backup
        self.restored = restored


@dataclass(frozen=True)
class Dependency:
    path: Path
    sha256: str


@dataclass(frozen=True)
class CommitResult:
    destination: Path
    backup: Path
    preimage_sha256: str
    new_sha256: str


@dataclass(frozen=True)
class RecoveryChoice:
    """A journal entry recovery can't settle on its own. `options` are the buttons to show."""
    entry: Path
    destination: object          # Path, or None when the entry itself is unreadable
    backup: object
    root: object
    current: object              # destination bytes when recovery looked, None if missing
    backup_bytes: object         # None if the backup is missing
    options: tuple = field(default=(RESTORE, KEEP))
    problem: str = ''


def _sha(data):
    return hashlib.sha256(data).hexdigest()


# ---- Windows handles ----------------------------------------------------------------------------

_GENERIC_READ, _GENERIC_WRITE = 0x80000000, 0x40000000
_FILE_SHARE_READ = 0x1
_CREATE_NEW, _OPEN_EXISTING = 1, 3
_FILE_ATTRIBUTE_NORMAL = 0x80
_FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
_ERROR_FILE_NOT_FOUND, _ERROR_PATH_NOT_FOUND = 2, 3
_ERROR_SHARING_VIOLATION, _ERROR_LOCK_VIOLATION = 32, 33
_ERROR_FILE_EXISTS, _ERROR_ALREADY_EXISTS = 80, 183

_kernel32 = None


def _k32():
    global _kernel32
    if _kernel32 is None:
        import ctypes
        from ctypes import wintypes
        k = ctypes.WinDLL('kernel32', use_last_error=True)
        k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                  wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        k.CreateFileW.restype = wintypes.HANDLE
        k.GetFinalPathNameByHandleW.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD,
                                                wintypes.DWORD]
        k.GetFinalPathNameByHandleW.restype = wintypes.DWORD
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        k.CloseHandle.restype = wintypes.BOOL
        _kernel32 = k
    return _kernel32


def _create(path, access, share, disposition, flags=_FILE_ATTRIBUTE_NORMAL):
    """Raw handle, or OSError carrying the Windows error code in `winerror`."""
    import ctypes
    k = _k32()
    handle = k.CreateFileW(str(path), access, share, None, disposition, flags, None)
    if handle is None or handle == ctypes.c_void_p(-1).value:
        code = ctypes.get_last_error()
        raise OSError(None, ctypes.FormatError(code).strip(), str(path), code)
    return handle


def _final_path(handle):
    import ctypes
    k = _k32()
    size = 1024
    while True:
        buffer = ctypes.create_unicode_buffer(size)
        length = k.GetFinalPathNameByHandleW(handle, buffer, size, 0)
        if length == 0:
            code = ctypes.get_last_error()
            raise OSError(None, ctypes.FormatError(code).strip(), None, code)
        if length < size:
            text = buffer.value
            break
        size = length + 1
    if text.startswith('\\\\?\\UNC\\'):
        return '\\\\' + text[8:]
    if text.startswith('\\\\?\\'):
        return text[4:]
    return text


def _root_final(root):
    handle = _create(root, 0, 0x7, _OPEN_EXISTING, _FILE_FLAG_BACKUP_SEMANTICS)
    try:
        return _final_path(handle)
    finally:
        _k32().CloseHandle(handle)


def _refusal_for(error, path):
    code = getattr(error, 'winerror', None)
    name = Path(path).name
    if code in (_ERROR_SHARING_VIOLATION, _ERROR_LOCK_VIOLATION):
        return WriterRefused(f'{name} is in use by another program. Close it and try again.')
    if code in (_ERROR_FILE_NOT_FOUND, _ERROR_PATH_NOT_FOUND):
        return WriterRefused(f'{name} was not found.')
    return WriterRefused(f"{name} couldn't be opened for a safe edit ({error.strerror or error}).")


class _HeldFile:
    """A file held with share-read only: others may read it, nobody may write, rename or delete it."""

    def __init__(self, path, writable, create=False):
        import msvcrt
        access = _GENERIC_READ | (_GENERIC_WRITE if writable else 0)
        handle = _create(path, access, _FILE_SHARE_READ, _CREATE_NEW if create else _OPEN_EXISTING)
        try:
            self.final = _final_path(handle)
            flags = (os.O_RDWR if writable else os.O_RDONLY) | os.O_BINARY
            self.fd = msvcrt.open_osfhandle(handle, flags)
        except BaseException:
            _k32().CloseHandle(handle)
            raise
        self.path = Path(path)

    def read(self):
        os.lseek(self.fd, 0, os.SEEK_SET)
        chunks = []
        while True:
            chunk = os.read(self.fd, 1 << 16)
            if not chunk:
                return b''.join(chunks)
            chunks.append(chunk)

    def replace(self, data):
        """Truncate and write in place through the held handle, then flush to disk."""
        self._put(data)

    def _put(self, data):
        os.lseek(self.fd, 0, os.SEEK_SET)
        os.ftruncate(self.fd, 0)
        view = memoryview(data)
        while view:
            written = os.write(self.fd, view)
            view = view[written:]
        os.fsync(self.fd)

    def restore(self, data):
        self.replace(data)

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


def _close_all(held):
    for item in reversed(held):
        try:
            item.close()
        except OSError:
            pass


# ---- paths --------------------------------------------------------------------------------------

def _relative(root, path):
    root_abs, path_abs = os.path.abspath(root), os.path.abspath(path)
    try:
        rel = os.path.relpath(path_abs, root_abs)
    except ValueError:
        rel = os.pardir
    if rel == os.curdir or rel == os.pardir or rel.startswith(os.pardir + os.sep) or os.path.isabs(rel):
        raise WriterRefused(f'{Path(path).name} is outside the GearSwap folder Nexus manages.')
    return rel


def _check_no_redirect(root, path):
    """Every existing component below the root must be a plain file or folder."""
    rel = _relative(root, path)
    current = os.path.abspath(root)
    for part in rel.split(os.sep):
        current = os.path.join(current, part)
        try:
            attributes = os.lstat(current).st_file_attributes
        except FileNotFoundError:
            return rel
        if attributes & _FILE_ATTRIBUTE_REPARSE_POINT:
            raise WriterRefused(f'{Path(path).name} is reached through a redirected folder or link; '
                                'Nexus only edits plain files.')
    return rel


def _check_handle(root_final, rel, held):
    expected = os.path.normcase(os.path.join(root_final, rel))
    if os.path.normcase(held.final) != expected:
        raise WriterRefused(f'{held.path.name} is reached through a redirected folder or link; '
                            'Nexus only edits plain files.')


def _open_checked(root, root_final, path, writable, create=False):
    rel = _check_no_redirect(root, path)
    try:
        held = _HeldFile(path, writable, create=create)
    except OSError as error:
        raise _refusal_for(error, path) from error
    try:
        _check_handle(root_final, rel, held)
    except BaseException:
        held.close()
        raise
    return held


# ---- journal ------------------------------------------------------------------------------------

def _write_journal(journal_dir, entry):
    journal_dir.mkdir(parents=True, exist_ok=True)
    name = uuid.uuid4().hex
    temporary = journal_dir / (name + '.tmp')
    final = journal_dir / (name + '.json')
    with open(temporary, 'wb') as stream:
        stream.write(json.dumps(entry, indent=2).encode('utf-8'))
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, final)
    return final


def _clear_journal(entry):
    """Remove a settled entry. A file that can't be removed now (a scanner holding it) is left: the next
    `recover_pending` finds the destination holding the old or the new bytes and clears it then."""
    try:
        entry.unlink(missing_ok=True)
    except OSError:
        pass


@dataclass
class _Lock:
    journal_dir: Path

    def __enter__(self):
        self.journal_dir.mkdir(parents=True, exist_ok=True)
        self._context = writer_lock(self.journal_dir / LOCK_NAME)
        try:
            self._context.__enter__()
        except WorkspaceConflict as error:
            raise WriterRefused('Another Nexus edit is in progress. Try again in a moment.') from error
        return self

    def __exit__(self, *exc):
        return self._context.__exit__(*exc)


def _require_windows():
    if os.name != 'nt':
        raise WriterRefused('Direct edits need Windows file protection; use copy-and-paste instead.')


# ---- commit -------------------------------------------------------------------------------------

def _create_backup(root, root_final, backup_dir, destination, preimage, now):
    _check_no_redirect(root, backup_dir)
    try:
        backup_dir.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise WriterRefused(f"The backup folder couldn't be created ({error.strerror or error}).") from error
    _check_no_redirect(root, backup_dir)
    stamp = now.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    stem, suffix = destination.stem, destination.suffix
    for attempt in range(1, 1000):
        name = f'{stem}.{stamp}{suffix}' if attempt == 1 else f'{stem}.{stamp}-{attempt}{suffix}'
        path = backup_dir / name
        try:
            held = _open_checked(root, root_final, path, writable=True, create=True)
        except WriterRefused as refusal:
            cause = refusal.__cause__
            if getattr(cause, 'winerror', None) in (_ERROR_FILE_EXISTS, _ERROR_ALREADY_EXISTS):
                continue
            raise
        try:
            held._put(preimage)
            if held.read() != preimage:
                raise WriterRefused("The backup couldn't be verified, so nothing was changed.")
        except OSError as error:
            raise WriterRefused(f"The backup couldn't be written ({error.strerror or error}).") from error
        finally:
            held.close()
        return path
    raise WriterRefused('Too many backups with the same timestamp.')


def commit_bytes(*, root, destination, expected_preimage, new_bytes, dependencies=(), backup_dir,
                 journal_dir, recheck=None, verify=None, now=None):
    """Write `new_bytes` over `destination` if it still holds `expected_preimage`. See module docstring.

    `recheck()` runs while every file is held and verified; it raises `WriterRefused` to stop.
    `verify(readback)` runs on the bytes read back through the held handle; False means failure.
    Raises `WriterRefused` (nothing written) or `WriteFailed` (writing began).
    """
    _require_windows()
    root, destination = Path(root), Path(destination)
    backup_dir, journal_dir = Path(backup_dir), Path(journal_dir)
    now = now or datetime.now(timezone.utc)
    dest_key = os.path.normcase(os.path.abspath(destination))
    dependencies = [d for d in dependencies if os.path.normcase(os.path.abspath(d.path)) != dest_key]

    with _Lock(journal_dir):
        try:
            root_final = _root_final(root)
        except OSError as error:
            raise WriterRefused(f"The GearSwap folder couldn't be opened ({error.strerror or error}).") from error
        held = []
        try:
            target = _open_checked(root, root_final, destination, writable=True)
            held.append(target)
            for dependency in dependencies:
                held.append(_open_checked(root, root_final, Path(dependency.path), writable=False))

            if target.read() != expected_preimage:
                raise WriterRefused(f'{destination.name} changed since the preview. Review the edit again.')
            for dependency, item in zip(dependencies, held[1:]):
                if _sha(item.read()) != dependency.sha256:
                    raise WriterRefused(f'{Path(dependency.path).name} changed since the preview. '
                                        'Review the edit again.')
            if recheck is not None:
                recheck()

            backup = _create_backup(root, root_final, backup_dir, destination, expected_preimage, now)
            preimage_sha, new_sha = _sha(expected_preimage), _sha(new_bytes)
            entry = _write_journal(journal_dir, {
                'version': JOURNAL_VERSION, 'root': str(root), 'destination': str(destination),
                'preimage_sha256': preimage_sha, 'backup': str(backup), 'new_sha256': new_sha,
                'created': now.astimezone(timezone.utc).isoformat()})

            problem = None
            try:
                target.replace(new_bytes)
                readback = target.read()
                if readback != new_bytes:
                    problem = f"{destination.name} didn't read back as written."
                elif verify is not None and not verify(readback):
                    problem = f'{destination.name} did not re-resolve to what the preview showed.'
            except Exception as error:  # noqa: BLE001 - any failure here must restore
                problem = f"{destination.name} couldn't be written ({getattr(error, 'strerror', None) or error})."

            if problem is not None:
                # Still held: whatever the file holds now is this transaction's bytes.
                restored = False
                try:
                    target.restore(expected_preimage)
                    restored = target.read() == expected_preimage
                except Exception:  # noqa: BLE001
                    restored = False
                _close_all(held)
                held = []
                if restored:
                    _clear_journal(entry)
                    raise WriteFailed(f'{problem} Your file is unchanged; the backup is at {backup}.',
                                      backup, True)
                raise WriteFailed(f'{problem} The file could not be put back. Nexus will offer to restore '
                                  f'the backup ({backup}) the next time it starts.', backup, False)
        finally:
            _close_all(held)
        _clear_journal(entry)
        return CommitResult(destination, backup, preimage_sha, new_sha)


# ---- startup recovery ---------------------------------------------------------------------------

def _read_plain(path):
    try:
        return Path(path).read_bytes()
    except FileNotFoundError:
        return None


def recover_pending(journal_dir):
    """Settle journal entries left by a crash. Returns the choices only the player can make."""
    journal_dir = Path(journal_dir)
    if not journal_dir.is_dir():
        return []
    choices = []
    with _Lock(journal_dir):
        for entry in sorted(journal_dir.glob('*.json')):
            try:
                data = json.loads(entry.read_text(encoding='utf-8'))
                destination, backup = Path(data['destination']), Path(data['backup'])
                root = Path(data['root'])
                preimage_sha, new_sha = data['preimage_sha256'], data['new_sha256']
            except (OSError, ValueError, KeyError, TypeError) as error:
                choices.append(RecoveryChoice(entry, None, None, None, None, None, (KEEP,),
                                              problem=f'Unreadable edit journal entry: {error}'))
                continue
            current = _read_plain(destination)
            if current is not None and _sha(current) in (new_sha, preimage_sha):
                _clear_journal(entry)
                continue
            backup_bytes = _read_plain(backup)
            if backup_bytes is not None and _sha(backup_bytes) != preimage_sha:
                backup_bytes = None
            options = (RESTORE, KEEP) if backup_bytes is not None else (KEEP,)
            choices.append(RecoveryChoice(entry, destination, backup, root, current, backup_bytes, options))
    return choices


def resolve_recovery(choice, option):
    """Apply the player's answer to one `RecoveryChoice`."""
    if option not in choice.options:
        raise WriterRefused(f'"{option}" is not available for this file.')
    journal_dir = choice.entry.parent
    if option == KEEP:
        with _Lock(journal_dir):
            _clear_journal(choice.entry)
        return
    _require_windows()
    with _Lock(journal_dir):
        if _read_plain(choice.backup) != choice.backup_bytes:
            raise WriterRefused('The backup changed since recovery looked at it. Nothing was restored.')
        try:
            root_final = _root_final(choice.root)
        except OSError as error:
            raise WriterRefused(f"The GearSwap folder couldn't be opened ({error.strerror or error}). "
                                'Nothing was restored.') from error
        missing = choice.current is None
        if missing and choice.destination.exists():
            raise WriterRefused(f'{choice.destination.name} changed since recovery looked at it. '
                                'Nothing was restored.')
        target = _open_checked(choice.root, root_final, choice.destination, writable=True, create=missing)
        try:
            if not missing and target.read() != choice.current:
                raise WriterRefused(f'{choice.destination.name} changed since recovery looked at it. '
                                    'Nothing was restored.')
            try:
                target.replace(choice.backup_bytes)
                restored = target.read() == choice.backup_bytes
            except OSError as error:
                raise WriteFailed(f"{choice.destination.name} couldn't be restored ({error.strerror or error}). "
                                  f'The backup is at {choice.backup}.', choice.backup, False) from error
            if not restored:
                raise WriteFailed(f"{choice.destination.name} didn't read back as restored.", choice.backup, False)
        finally:
            target.close()
        _clear_journal(choice.entry)
