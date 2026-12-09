"""Sets page wiring for contract v1.3: GearSwap settings… (save, cancel, refusal, Apply Now) and Use an owned item."""
import os
import shutil
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtWidgets import QDialog  # noqa: E402

pytest.importorskip('lupa')

from vanadiel_nexus.core import (controls_edit, framework_adapter, framework_install, framework_read,  # noqa: E402
                                 settings_edit)
from vanadiel_nexus.core.framework_edit import Refusal  # noqa: E402

TIER1 = Path(__file__).resolve().parents[2] / 'gearswap' / 'tests' / 'fixtures' / 'tier1'


def reader(profile_dir, expected=None):
    return framework_read.run({'profile_dir': profile_dir, 'expected': expected})


@pytest.fixture
def page(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv('VN_DATA_DIR', str(tmp_path / 'data'))
    from vanadiel_nexus import __version__
    from vanadiel_nexus.ui.context import AppContext
    from vanadiel_nexus.ui.pages.sets import SetsPage
    ctx = AppContext(__version__)
    windower = tmp_path / 'Windower4'
    (windower / 'addons' / 'GearSwap' / 'data').mkdir(parents=True)
    source = tmp_path / 'source'
    (source / 'Sets').mkdir(parents=True)
    for name in ('Equipment.lua', 'Hotkeys.lua', 'Settings.lua', 'Sets/THF.lua', 'Sets/RDM.lua'):
        shutil.copyfile(TIER1 / name, source / name)
    (tmp_path / 'roaming').mkdir()
    framework_install.install(str(windower), ctx.data_dir, profile_id='tier1', character='Fictional', server=123,
                              jobs=('THF', 'RDM'), source_dir=str(source), appdata=str(tmp_path / 'roaming'),
                              read_profile=reader)
    ctx.windower_dir = str(windower)
    ctx.bridge.state = {}
    monkeypatch.setattr(ctx, 'snapshot_server', lambda _character: 123)
    profile = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerProfiles' / 'tier1'
    result = reader(str(profile))
    view = SetsPage(ctx)
    qtbot.addWidget(view)
    view.read = framework_adapter.to_job_read(result['response'], 'Fictional', 'THF', 'NIN', str(profile), '',
                                              result['files'])
    view.messages, view.requests = [], []
    monkeypatch.setattr(view, 'info', lambda title, text: view.messages.append((title, text)))
    monkeypatch.setattr(view, 'status', lambda text: view.messages.append(('status', text)))
    monkeypatch.setattr(view, 'request', lambda force=False: view.requests.append(force))
    monkeypatch.setattr(view, '_settle_journal', lambda: True)
    monkeypatch.setattr(view, '_settings_reader', reader)
    view.settings_file = profile / 'Settings.lua'
    from tests.conftest import dispose_qobject
    yield view
    dispose_qobject(ctx)


def accept_with(change):
    """A _run_dialog stand-in: edits the settings dialog with `change`, accepts it and the confirm dialog."""
    def run(dialog):
        if hasattr(dialog, 'switches'):
            change(dialog)
        return QDialog.Accepted
    return run


def test_saving_settings_writes_reloads_and_says_it_loads_on_next_reload(page, monkeypatch):
    before = page.settings_file.read_bytes()
    monkeypatch.setattr(page, '_run_dialog', accept_with(
        lambda d: d.switches[('transport_lock', 'enabled')].setChecked(True)))
    assert page.open_framework_settings()
    assert page.settings_file.read_bytes() != before
    assert b'transport_lock = {enabled = true, window = 180}' in page.settings_file.read_bytes()
    assert page.requests == [True]                                     # the page re-reads after the save
    notice = page._action_notice.text()
    assert 'Saved GearSwap settings' in notice and '//gs reload' in notice


def test_cancel_and_no_change_write_nothing(page, monkeypatch):
    before = page.settings_file.read_bytes()
    monkeypatch.setattr(page, '_run_dialog', lambda dialog: QDialog.Rejected)
    assert not page.open_framework_settings()
    monkeypatch.setattr(page, '_run_dialog', accept_with(lambda d: None))
    assert not page.open_framework_settings()
    assert page.settings_file.read_bytes() == before and not page.requests
    assert ('status', 'No GearSwap settings changed.') in page.messages


def test_a_refusal_is_shown_and_nothing_is_written(page, monkeypatch):
    before = page.settings_file.read_bytes()
    monkeypatch.setattr(settings_edit, 'plan_settings_edits', lambda *a, **k: Refusal('Nope, not today.'))
    monkeypatch.setattr(page, '_run_dialog', accept_with(lambda d: d.switches[('town_idle',)].setChecked(False)))
    assert not page.open_framework_settings()
    assert ("Can't save these settings", 'Nope, not today.') in page.messages
    assert page.settings_file.read_bytes() == before


def test_a_running_game_gets_apply_now_with_the_shared_request_number(page, monkeypatch):
    sent = []
    live = SimpleNamespace(main='THF', sub='NIN', profile_id='tier1', character='Fictional', server=123,
                           session_nonce='n1', fresh=True)
    monkeypatch.setattr(page, '_live_for', lambda _profile: live)
    monkeypatch.setattr(controls_edit, 'send_apply_now', lambda bridge, l, **kw: sent.append(kw) or True)
    monkeypatch.setattr(page, '_run_dialog', accept_with(lambda d: d.switches[('kiting', 'engaged')].setChecked(True)))
    assert page.open_framework_settings()
    [request] = sent
    assert request['revision'].startswith('ps-rev-1:') and request['request_no'] > 1_000_000_000
    assert any('Sent to the game (Apply Now)' in text for _t, text in page.messages)


def test_use_owned_item_says_so_when_the_installed_framework_has_no_overlays(page, monkeypatch):
    page.ctx.inventory_snapshot = {'Fictional': []}
    monkeypatch.setattr(framework_read, 'installed_features', lambda _w: set())
    assert not page.open_overlay_item()
    assert page.messages and page.messages[-1][0] == 'Use an owned item'
    assert 'no overlay sets' in page.messages[-1][1]
