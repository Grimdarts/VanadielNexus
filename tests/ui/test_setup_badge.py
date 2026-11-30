"""The Setup badge clears by itself once the addon is updated while the app is open."""
import os
import shutil
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

FIXTURE = Path(__file__).parents[1] / 'fixtures' / 'gearswap'


@pytest.fixture
def window(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("VN_DATA_DIR", str(tmp_path / 'data'))
    (tmp_path / 'data').mkdir()
    (tmp_path / 'data' / 'settings.json').write_text('{"setup_dismissed": true}')
    tree = tmp_path / 'Windower'
    shutil.copytree(FIXTURE, tree)
    (tree / 'windower.exe').write_bytes(b'')
    from vanadiel_nexus import __version__
    from vanadiel_nexus.core import windower
    from vanadiel_nexus.ui.context import AppContext
    from vanadiel_nexus.ui.main_window import MainWindow
    ctx = AppContext(__version__)
    ctx.windower_dir = str(tree)
    addon = Path(windower.addon_lua_path(str(tree)))
    addon.parent.mkdir(parents=True, exist_ok=True)
    addon.write_text('-- an older addon', encoding='utf-8')
    win = MainWindow(ctx)
    qtbot.addWidget(win)
    win.show()
    from tests.conftest import dispose_qobject
    yield win, ctx, addon
    dispose_qobject(ctx)


def update_addon(addon):
    from vanadiel_nexus.core import setup_check
    addon.write_text(setup_check.bundled_addon_lua(), encoding='utf-8')


def test_badge_refreshes_when_the_updated_addon_reports_in(window):
    win, ctx, addon = window
    before = win.setup_pill.text()
    assert before.startswith('Setup ')
    update_addon(addon)
    ctx.bridge.state_received.emit({'player_name': 'Alice', 'main_job': 'BLU', 'sub_job': 'NIN'})
    assert win.setup_pill.text() != before


def test_badge_refreshes_when_the_window_is_activated(window, monkeypatch):
    win, _ctx, addon = window
    before = win.setup_pill.text()
    update_addon(addon)
    monkeypatch.setattr(win, 'isActiveWindow', lambda: True)
    win.changeEvent(QEvent(QEvent.ActivationChange))
    assert win.setup_pill.text() != before
