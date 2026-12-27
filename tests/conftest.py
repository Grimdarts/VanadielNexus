import os
import site
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.path_guard import PathGuard, path_key  # noqa: E402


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


_BLOCKED = tuple(path_key(path) for path in _protected_roots())
_GUARD = PathGuard(_BLOCKED)


# Opt in only for deliberately selected tests that read an installed profile.
# The legacy real-files tests now use a fixture, and the old SMN test is absent.
_ALLOW_LIVE = os.environ.get("VN_TESTS_ALLOW_LIVE") == "1"
if not _ALLOW_LIVE:
    sys.addaudithook(_GUARD.audit)


def _offline_bridge(bridge_type):
    class OfflineBridge(bridge_type):
        def __init__(self, parent):
            super().__init__(parent, listen_port=0)
            self._sock.close()
            self._sweep.stop()
            self.listening = False

        def _send_port(self, message, port):
            pass

    return OfflineBridge


_PENDING_QT_DISPOSAL: list = []


def dispose_qobject(obj) -> None:
    """Dispose of a test QObject (AppContext or GameBridge) and its timers on the GUI thread."""
    if obj is None:
        return
    from PySide6.QtCore import QCoreApplication, QEvent
    from shiboken6 import isValid

    if isValid(obj):
        obj.deleteLater()
        QCoreApplication.sendPostedEvents(obj, QEvent.Type.DeferredDelete)


def register_for_disposal(obj):
    """Queue a test QObject built by a helper so _offline_app disposes of it on the GUI thread at teardown."""
    if obj is not None:
        _PENDING_QT_DISPOSAL.append(obj)
    return obj


@pytest.fixture
def offline_startup():
    """Run the normal source entry point with the child AppContext disconnected."""
    launcher = """
import os
import runpy
from tests.conftest import _offline_bridge
from vanadiel_nexus.core import item_icon_dat, my_addons
from vanadiel_nexus.ui import context

context.GameBridge = _offline_bridge(context.GameBridge)
item_icon_dat._install_candidates = lambda: ()
my_addons.default_dir = lambda: os.path.join(os.environ['VN_DATA_DIR'], 'MyAddons')
runpy.run_module('vanadiel_nexus', run_name='__main__', alter_sys=True)
"""
    return [sys.executable, "-c", launcher, "--startup-check"]


@pytest.fixture(scope="session")
def _offline_root(tmp_path_factory):
    root = tmp_path_factory.mktemp("offline-app")
    (root / "empty-windower").mkdir()
    return root


@pytest.fixture(scope="session")
def _child_guard_directory(tmp_path_factory):
    if _ALLOW_LIVE:
        return None
    directory = tmp_path_factory.mktemp("child-guard")
    # Embed the roots captured before the parent's app folders were redirected.
    (directory / "sitecustomize.py").write_text(
        "try:\n"
        "    from tests.path_guard import install_child_guard\n"
        f"    install_child_guard({_BLOCKED!r})\n"
        "except Exception as error:\n"
        "    raise SystemExit('Could not install the test path guard') from error\n",
        encoding="utf-8",
    )
    return directory


@pytest.fixture(autouse=True)
def _offline_app(tmp_path, tmp_path_factory, _offline_root, _child_guard_directory, monkeypatch):
    # Tests can override these with their own fixtures. Child processes inherit
    # temporary app folders and the original protected roots.
    offline = _offline_root / tmp_path.name
    monkeypatch.setenv("VN_DATA_DIR", str(offline / "nexus"))
    monkeypatch.setenv("APPDATA", str(offline / "roaming"))
    monkeypatch.setenv("LOCALAPPDATA", str(offline / "local"))
    # Windows derives the Python user-site directory from APPDATA.
    if os.name == "nt" and site.USER_SITE in sys.path:
        monkeypatch.setenv("PYTHONPATH", site.USER_SITE, prepend=os.pathsep)

    if _child_guard_directory is not None:
        # Root is needed by children started outside the checkout, including spawn.
        paths = os.pathsep.join((str(_child_guard_directory), str(ROOT)))
        monkeypatch.setenv("PYTHONPATH", paths, prepend=os.pathsep)

    from vanadiel_nexus.core import item_icon_dat, my_addons, windower
    from vanadiel_nexus.ui import context

    temp_root = path_key(tmp_path_factory.getbasetemp())
    empty_windower = _offline_root / "empty-windower"

    def fixture_candidates(app_dir):
        # Preserve discovery beside an explicitly staged app directory.
        candidates = [
            os.path.join(os.path.dirname(app_dir), "Windower4"),
            os.path.join(app_dir, "Windower4"),
        ]
        return [p for p in candidates if path_key(p).startswith(temp_root)] + [str(empty_windower)]

    monkeypatch.setattr(windower, "candidate_dirs", fixture_candidates)
    monkeypatch.setattr(my_addons, "default_dir", lambda: str(offline / "my-addons"))
    monkeypatch.setattr(item_icon_dat, "_install_candidates", lambda: ())
    monkeypatch.setattr(item_icon_dat, "_missing", bytearray(65536 // 8))
    item_icon_dat._find_install.cache_clear()
    item_icon_dat._cache_dir.cache_clear()

    if not _ALLOW_LIVE:
        for name in ("stat", "lstat"):
            monkeypatch.setattr(os, name, _GUARD.checked_stat(getattr(os, name)))

    monkeypatch.setattr(context, "GameBridge", _offline_bridge(context.GameBridge))

    global _PENDING_QT_DISPOSAL
    previous_pending = _PENDING_QT_DISPOSAL
    pending = []
    _PENDING_QT_DISPOSAL = pending
    try:
        yield
    finally:
        # pytest-qt has closed its widgets and queued deleteLater(), but its
        # processEvents() calls do not drain DeferredDelete between tests.
        from PySide6.QtCore import QCoreApplication, QEvent

        if QCoreApplication.instance() is not None:
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        while pending:
            dispose_qobject(pending.pop())
        _PENDING_QT_DISPOSAL = previous_pending
