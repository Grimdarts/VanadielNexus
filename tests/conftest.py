import os
import site
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _path_key(path):
    path = os.path.normcase(os.path.abspath(os.fsdecode(path)))
    if os.name == "nt":
        path = path.removeprefix("\\\\?\\")
    return path.rstrip(os.sep) + os.sep


def _protected_roots():
    profile = Path.home()
    games = profile / "Games"
    yield from (
        ROOT / "data",
        games / "VN-app" / "data",
        games / "VanadielNexus" / "data",
        games / "Windower4",
        profile / "Documents" / "VanadielNexus" / "MyAddons",
    )
    for variable, relative in (
        ("APPDATA", "VanadielNexus"),
        ("APPDATA", "Windower"),
        ("LOCALAPPDATA", "VanadielNexus"),
        ("LOCALAPPDATA", "Logitech"),
    ):
        if os.environ.get(variable):
            yield Path(os.environ[variable]) / relative


_BLOCKED = tuple(_path_key(path) for path in _protected_roots())
_PATH_EVENTS = {
    "open": 1, "os.listdir": 1, "os.scandir": 1, "os.walk": 1,
    "os.mkdir": 1, "os.remove": 1, "os.rmdir": 1, "os.chmod": 1,
    "os.utime": 1, "os.rename": 2, "os.link": 2, "os.symlink": 2,
}


def _check_path(path):
    if isinstance(path, (str, bytes, os.PathLike)) and _path_key(path).startswith(_BLOCKED):
        raise AssertionError(f"Test tried to access a protected path: {path}")


def _guard_paths(event, args):
    count = _PATH_EVENTS.get(event, 0)
    if count:
        for path in args[:count]:
            _check_path(path)


# Opt in only for deliberately selected tests that read an installed profile.
# The legacy real-files tests now use a fixture, and the old SMN test is absent.
_ALLOW_LIVE = os.environ.get("VN_TESTS_ALLOW_LIVE") == "1"
if not _ALLOW_LIVE:
    sys.addaudithook(_guard_paths)


def _offline_bridge(bridge_type):
    class OfflineBridge(bridge_type):
        def __init__(self, parent):
            super().__init__(parent, listen_port=0)
            self._sock.close()
            self.listening = False

        def _send_port(self, message, port):
            pass

    return OfflineBridge


@pytest.fixture
def offline_startup():
    """Run the normal source entry point with the child AppContext disconnected."""
    launcher = """
import os
import runpy
from tests.conftest import _offline_bridge
from vanadiel_nexus.core import my_addons
from vanadiel_nexus.ui import context

context.GameBridge = _offline_bridge(context.GameBridge)
my_addons.default_dir = lambda: os.path.join(os.environ['VN_DATA_DIR'], 'MyAddons')
runpy.run_module('vanadiel_nexus', run_name='__main__', alter_sys=True)
"""
    return [sys.executable, "-c", launcher, "--startup-check"]


@pytest.fixture(scope="session")
def _offline_root(tmp_path_factory):
    root = tmp_path_factory.mktemp("offline-app")
    (root / "empty-windower").mkdir()
    return root


@pytest.fixture(autouse=True)
def _offline_app(tmp_path, tmp_path_factory, _offline_root, monkeypatch):
    # Tests can override these with their own fixtures. Child processes inherit
    # temporary app folders even when they do not load this conftest.
    offline = _offline_root / tmp_path.name
    monkeypatch.setenv("VN_DATA_DIR", str(offline / "nexus"))
    monkeypatch.setenv("APPDATA", str(offline / "roaming"))
    monkeypatch.setenv("LOCALAPPDATA", str(offline / "local"))
    # Windows derives the Python user-site directory from APPDATA.
    if os.name == "nt" and site.USER_SITE in sys.path:
        monkeypatch.setenv("PYTHONPATH", site.USER_SITE, prepend=os.pathsep)

    from vanadiel_nexus.core import my_addons, windower
    from vanadiel_nexus.ui import context

    temp_root = _path_key(tmp_path_factory.getbasetemp())
    empty_windower = _offline_root / "empty-windower"

    def fixture_candidates(app_dir):
        # Preserve discovery beside an explicitly staged app directory.
        candidates = [
            os.path.join(os.path.dirname(app_dir), "Windower4"),
            os.path.join(app_dir, "Windower4"),
        ]
        return [p for p in candidates if _path_key(p).startswith(temp_root)] + [str(empty_windower)]

    monkeypatch.setattr(windower, "candidate_dirs", fixture_candidates)
    monkeypatch.setattr(my_addons, "default_dir", lambda: str(offline / "my-addons"))

    if not _ALLOW_LIVE:
        # Python has no audit event for stat/lstat. Guard discovery probes too.
        for name in ("stat", "lstat"):
            original = getattr(os, name)

            def checked_stat(path, *args, _original=original, **kwargs):
                _check_path(path)
                return _original(path, *args, **kwargs)

            monkeypatch.setattr(os, name, checked_stat)

    monkeypatch.setattr(context, "GameBridge", _offline_bridge(context.GameBridge))
