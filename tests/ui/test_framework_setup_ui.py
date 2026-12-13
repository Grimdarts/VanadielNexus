"""Settings → GearSwap framework: status, the install dialog and Update. tmp folders only; nothing under Windower."""
import hashlib
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QMessageBox

from vanadiel_nexus.core import framework_install as fi
from vanadiel_nexus.core import framework_read
from vanadiel_nexus.core.database import Database
from vanadiel_nexus.core.inventory_servers import ServerSnapshots
from vanadiel_nexus.core.settings import Settings
from vanadiel_nexus.ui import framework_setup as ui_setup
from vanadiel_nexus.ui.pages import settings as settings_page


class Events(QObject):
    windower_changed = Signal(str)


@pytest.fixture
def windower(tmp_path):
    root = tmp_path / 'Windower4'
    (root / 'addons' / 'GearSwap' / 'data').mkdir(parents=True)
    return root


@pytest.fixture
def appdata(tmp_path):
    folder = tmp_path / 'roaming'
    folder.mkdir()
    return str(folder)


@pytest.fixture
def ctx(tmp_path, windower):
    data = tmp_path / 'app'
    data.mkdir()
    store = ServerSnapshots(str(data / 'inventory_servers.json'))
    store.record('Testchar', 28, [], 10.0)
    events = Events()
    return SimpleNamespace(db=Database(str(data)), data_dir=str(data), settings=Settings(str(data)), version='test',
                           windower_dir=str(windower), windower_changed=events.windower_changed, _events=events,
                           server_snapshots=store, job='RDM',
                           bridge=SimpleNamespace(state={'player_name': 'Testchar', 'main_job': 'BLU'}))


def page_for(qtbot, ctx):
    page = settings_page.SettingsPage(ctx)
    qtbot.addWidget(page)
    return page


def test_settings_shows_not_installed_and_offers_set_up(qtbot, ctx):
    page = page_for(qtbot, ctx)
    assert page.framework_label.text() == 'Not installed'
    assert page.framework_install_btn.isEnabled()
    assert page.framework_update_btn.isHidden()
    assert page.framework_profiles.text() == 'None set up yet'


def test_settings_without_gearswap_offers_nothing(qtbot, ctx, tmp_path):
    ctx.windower_dir = str(tmp_path / 'nowhere')
    page = page_for(qtbot, ctx)
    assert 'GearSwap not found' in page.framework_label.text()
    assert not page.framework_install_btn.isEnabled()
    assert page.framework_update_btn.isHidden()


def test_dialog_lists_jobs_explains_blocked_ones_and_ticks_the_live_job(qtbot, ctx, windower, appdata):
    (windower / 'addons' / 'GearSwap' / 'data' / 'Testchar_COR.lua').write_text('-- mine\n')
    dialog = ui_setup.InstallDialog(ctx, pool=None, appdata=appdata)
    qtbot.addWidget(dialog)
    assert dialog.character.currentText() == 'Testchar'
    assert 'COR' not in dialog.boxes and len(dialog.boxes) == 21
    assert 'Testchar_COR.lua' in dialog.blocked.text() and 'leaves it alone' in dialog.blocked.text()
    assert dialog.selected_jobs() == ['BLU']                  # the job the live character is on
    dialog.clear.click()
    assert not dialog.install_btn.isEnabled()
    dialog.select_all.click()
    assert len(dialog.selected_jobs()) == 21 and dialog.install_btn.isEnabled()


def test_dialog_with_no_scanned_character_says_how_to_get_one(qtbot, ctx, tmp_path):
    ctx.server_snapshots = ServerSnapshots(str(tmp_path / 'empty.json'))
    dialog = ui_setup.InstallDialog(ctx, pool=None)
    qtbot.addWidget(dialog)
    assert not dialog.no_characters.isHidden() and '//vn scan' in dialog.no_characters.text()
    assert not dialog.install_btn.isEnabled()


def test_dialog_install_passes_character_server_jobs_and_a_free_profile_name(qtbot, ctx, windower, appdata):
    calls = []

    def fake(windower_dir, app_data_dir, **kwargs):
        calls.append((windower_dir, app_data_dir, kwargs))
        return SimpleNamespace(record={'character': 'Testchar', 'jobs': list(kwargs['jobs'])})

    dialog = ui_setup.InstallDialog(ctx, run_install=fake, pool=None, appdata=appdata)
    qtbot.addWidget(dialog)
    dialog.boxes['RDM'].setChecked(True)
    dialog.install_btn.click()
    assert dialog.result is not None and dialog.result.record['jobs'] == ['BLU', 'RDM']
    windower_dir, app_data_dir, kwargs = calls[0]
    assert (windower_dir, app_data_dir) == (str(windower), ctx.data_dir)
    assert kwargs == dict(profile_id='testchar', character='Testchar', server=28, jobs=('BLU', 'RDM'),
                          appdata=appdata)


def test_dialog_refuses_an_unrecorded_profile_without_writing(qtbot, ctx, windower, appdata):
    data = windower / 'addons' / 'GearSwap' / 'data'
    manual = data / 'PlayerProfiles' / 'testchar'
    manual.mkdir(parents=True)
    (manual / 'Profile.lua').write_bytes(b'-- set up by hand')
    before = sorted(windower.rglob('*'))

    dialog = ui_setup.InstallDialog(ctx, run_install=_real_install(appdata), pool=None, appdata=appdata)
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.install_btn.click()

    assert dialog.result is None
    assert not dialog.error.isHidden()
    assert dialog.error.text() == (
        'Testchar already has a GearSwap profile folder (testchar). '
        'Nexus has no setup record for it. Move or rename that folder first, then try again.'
    )
    assert dialog.install_btn.isEnabled() and dialog.cancel_btn.isEnabled()
    assert dialog.height() >= dialog.heightForWidth(dialog.width())
    assert sorted(windower.rglob('*')) == before
    assert (manual / 'Profile.lua').read_bytes() == b'-- set up by hand'
    assert fi.load_records(ctx.data_dir) == []


def test_dialog_shows_a_refusal_and_stays_open(qtbot, ctx, appdata):
    def refuse(windower_dir, app_data_dir, **kwargs):
        raise fi.InstallError('GearSwap loads something else.')

    dialog = ui_setup.InstallDialog(ctx, run_install=refuse, pool=None, appdata=appdata)
    qtbot.addWidget(dialog)
    dialog.install_btn.click()
    assert dialog.result is None
    assert not dialog.error.isHidden() and 'Not installed. GearSwap loads something else.' == dialog.error.text()
    assert dialog.install_btn.text() == 'Install' and dialog.cancel_btn.isEnabled()


def _real_install(appdata):
    pytest.importorskip('lupa')

    def run(windower_dir, app_data_dir, **kwargs):
        kwargs['appdata'] = appdata
        return fi.install(windower_dir, app_data_dir, read_profile=lambda d, e: framework_read.run(
            {'profile_dir': d, 'expected': e}), **kwargs)
    return run


def test_install_then_settings_lists_the_character_and_update_replaces_an_older_framework(
        qtbot, ctx, windower, appdata, monkeypatch):
    dialog = ui_setup.InstallDialog(ctx, run_install=_real_install(appdata), pool=None, appdata=appdata)
    qtbot.addWidget(dialog)
    dialog.install_btn.click()
    assert dialog.result is not None, dialog.error.text()
    data = windower / 'addons' / 'GearSwap' / 'data'
    assert (data / 'Testchar_BLU.lua').is_file() and (data / 'PlayerProfiles' / 'testchar' / 'Sets' / 'BLU.lua').is_file()

    page = page_for(qtbot, ctx)
    assert page.framework_label.text().startswith('Installed, up to date')
    assert page.framework_profiles.text() == 'Testchar: BLU'

    again = ui_setup.InstallDialog(ctx, pool=None, appdata=appdata)
    qtbot.addWidget(again)
    assert 'BLU' not in again.boxes and 'BLU is already set up by Nexus.' in again.blocked.text()

    manifest = data / 'PlayerSystem' / 'manifest.lua'
    raw = manifest.read_bytes().replace(b"framework_version = '1.2.37'", b"framework_version = '1.0.11'")
    manifest.write_bytes(raw)
    monkeypatch.setitem(fi.PRIOR_MANIFESTS, hashlib.sha256(raw).hexdigest(), '1.0.11')
    page.refresh_framework()
    assert page.framework_label.text() == 'Update available: 1.0.11 to 1.2.37'
    assert not page.framework_update_btn.isHidden() and not page.framework_install_btn.isEnabled()

    shown = []
    monkeypatch.setattr(QMessageBox, 'question', lambda *a, **k: QMessageBox.Yes)
    monkeypatch.setattr(QMessageBox, 'information', lambda _p, title, text: shown.append((title, text)))
    page.framework_update_btn.click()
    assert shown and shown[0][0] == 'Framework updated' and 'Updated to 1.2.37' in shown[0][1]
    assert 'PlayerSystem.backups' in shown[0][1]
    assert page.framework_label.text().startswith('Installed, up to date')
    assert any((data / 'PlayerSystem.backups').iterdir())


def test_update_cancelled_changes_nothing(qtbot, ctx, windower, monkeypatch):
    monkeypatch.setattr(settings_page.framework_setup, 'read_status',
                        lambda _w: {'state': 'update', 'installed': '1.0.11', 'bundled': '1.2.0'})
    page = page_for(qtbot, ctx)
    monkeypatch.setattr(QMessageBox, 'question', lambda *a, **k: QMessageBox.No)
    called = []
    monkeypatch.setattr(settings_page.framework_install, 'update', lambda *a, **k: called.append(a))
    page.framework_update_btn.click()
    assert called == []


def test_a_character_already_set_up_gets_jobs_added_to_its_profile(qtbot, ctx, windower, appdata):
    first = ui_setup.InstallDialog(ctx, run_install=_real_install(appdata), pool=None, appdata=appdata)
    qtbot.addWidget(first)
    first.install_btn.click()
    assert first.result is not None, first.error.text()

    calls = []

    def add(windower_dir, app_data_dir, **kwargs):
        calls.append(kwargs)
        kwargs['appdata'] = appdata
        return fi.add_jobs(windower_dir, app_data_dir, read_profile=lambda d, e: framework_read.run(
            {'profile_dir': d, 'expected': e}), **kwargs)

    second = ui_setup.InstallDialog(ctx, run_add=add, pool=None, appdata=appdata)
    qtbot.addWidget(second)
    assert second.heading.text() == "Add jobs to Testchar's GearSwap"
    assert second.install_btn.text() == 'Add jobs' and 'BLU' not in second.boxes
    second.boxes['COR'].setChecked(True)
    second.install_btn.click()
    assert second.result is not None, second.error.text()
    assert calls[0]['profile_id'] == 'testchar' and calls[0]['jobs'] == ('COR',)
    data = windower / 'addons' / 'GearSwap' / 'data'
    assert not (data / 'PlayerProfiles' / 'testchar_2').exists()
    assert (data / 'PlayerProfiles' / 'testchar' / 'Sets' / 'COR.lua').is_file()
    page = page_for(qtbot, ctx)
    assert page.framework_profiles.text() == 'Testchar: BLU, COR'


def test_adding_jobs_shows_a_refusal(qtbot, ctx, windower, appdata):
    first = ui_setup.InstallDialog(ctx, run_install=_real_install(appdata), pool=None, appdata=appdata)
    qtbot.addWidget(first)
    first.install_btn.click()

    def refuse(windower_dir, app_data_dir, **kwargs):
        raise fi.InstallError('Profile.lua was changed outside Nexus.')

    second = ui_setup.InstallDialog(ctx, run_add=refuse, pool=None, appdata=appdata)
    qtbot.addWidget(second)
    second.boxes['COR'].setChecked(True)
    second.install_btn.click()
    assert second.result is None
    assert second.error.text() == 'Not added. Profile.lua was changed outside Nexus.'
    assert second.install_btn.text() == 'Add jobs'
