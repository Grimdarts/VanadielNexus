"""Protected path checks shared by pytest and its Python descendants."""
import os
import sys


def path_key(path):
    path = os.path.normcase(os.path.abspath(os.fsdecode(path)))
    if os.name == 'nt':
        path = path.removeprefix('\\\\?\\')
    return path.rstrip(os.sep) + os.sep


_PATH_EVENTS = {
    'open': 1, 'os.listdir': 1, 'os.scandir': 1, 'os.walk': 1,
    'os.mkdir': 1, 'os.remove': 1, 'os.rmdir': 1, 'os.chmod': 1,
    'os.utime': 1, 'os.rename': 2, 'os.link': 2, 'os.symlink': 2,
}


class PathGuard:
    def __init__(self, blocked):
        self.blocked = blocked

    def check(self, path):
        if isinstance(path, (str, bytes, os.PathLike)) and path_key(path).startswith(self.blocked):
            raise AssertionError(f'Test tried to access a protected path: {path}')

    def audit(self, event, args):
        count = _PATH_EVENTS.get(event, 0)
        if count:
            for path in args[:count]:
                self.check(path)

    def checked_stat(self, original):
        # Python has no audit event for stat/lstat.
        def stat(path, *args, **kwargs):
            self.check(path)
            return original(path, *args, **kwargs)

        return stat


def install_child_guard(blocked):
    guard = PathGuard(blocked)
    sys.addaudithook(guard.audit)
    os.stat = guard.checked_stat(os.stat)
    os.lstat = guard.checked_stat(os.lstat)
