"""Framework setup helpers behind the Settings section: characters, job choices, profile names, status words."""
import json

import pytest

from vanadiel_nexus.core import framework_install as fi
from vanadiel_nexus.core import framework_setup as fs
from vanadiel_nexus.core.inventory_servers import ServerSnapshots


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


def test_characters_come_from_server_tagged_scans(tmp_path):
    store = ServerSnapshots(str(tmp_path / 'servers.json'))
    store.record('Someonesmall', 28, [], 10.0)
    store.record('Altchar', 28, [], 20.0)
    store.record('Altchar', 5, [], 5.0)
    store.set_display('Altchar', 5)
    found = fs.characters(store)
    assert [(c.name, c.server) for c in found] == [('Altchar', 5), ('Someonesmall', 28)]


def test_characters_without_a_display_server_use_the_newest_scan(tmp_path):
    store = ServerSnapshots(str(tmp_path / 'servers.json'))
    store.record('Altchar', 5, [], 5.0)
    store.record('Altchar', 28, [], 20.0)
    store.set_display('Altchar', None)
    assert [(c.name, c.server) for c in fs.characters(store)] == [('Altchar', 28)]


def test_characters_with_no_store_is_empty():
    assert fs.characters(None) == []


def test_job_choices_cover_every_bundled_job_and_explain_blocked_ones(windower, appdata):
    data = windower / 'addons' / 'GearSwap' / 'data'
    (data / 'Testchar_BLU.lua').write_text('-- mine\n')
    (data / 'Testchar').mkdir()
    (data / 'Testchar' / 'COR.lua').write_text('-- mine\n')
    choices = {c.job: c for c in fs.job_choices(str(windower), 'Testchar', appdata)}
    assert len(choices) == 22
    assert choices['RDM'].ok and choices['RDM'].reason == ''
    assert not choices['BLU'].ok
    assert 'Testchar_BLU.lua' in choices['BLU'].reason and 'leaves it alone' in choices['BLU'].reason
    assert not choices['COR'].ok
    assert 'Testchar' in choices['COR'].reason and 'COR.lua' in choices['COR'].reason
    assert str(windower) not in choices['COR'].reason     # paths are shown from the GearSwap folder down


def test_profile_name_is_the_character_and_never_reuses_a_folder(windower):
    data = windower / 'addons' / 'GearSwap' / 'data'
    assert fs.suggest_profile_id(str(windower), 'Someonesmall') == 'someonesmall'
    (data / 'PlayerProfiles' / 'someonesmall').mkdir(parents=True)
    with pytest.raises(fi.InstallError, match=r'Someonesmall already has a GearSwap profile folder \(someonesmall\)'):
        fs.suggest_profile_id(str(windower), 'Someonesmall')


def test_installed_profiles_lists_only_this_windower(windower, tmp_path):
    app = tmp_path / 'app'
    app.mkdir()
    root = fi.data_root(str(windower))
    records = {'version': fi.RECORD_VERSION, 'installs': [
        {'data_root': root, 'profile_id': 'someonesmall', 'character': 'Someonesmall', 'jobs': ['RDM', 'BLU'],
         'framework_version': '1.0.12'},
        {'data_root': str(tmp_path / 'Other' / 'data'), 'profile_id': 'x', 'character': 'Other', 'jobs': ['WAR']},
    ]}
    (app / fi.RECORD_FILE).write_text(json.dumps(records))
    found = fs.installed_profiles(str(app), str(windower))
    assert [(p.character, p.jobs) for p in found] == [('Someonesmall', ['RDM', 'BLU'])]
    assert found[0].folder.endswith('someonesmall')


@pytest.mark.parametrize('state, installed, words, action', [
    ('missing', '', 'Not installed', 'install'),
    ('current', '1.0.12', 'Installed, up to date (1.0.12)', 'install'),
    ('update', '1.0.11', 'Update available: 1.0.11 to 1.0.12', 'update'),
    ('unknown', '', 'An unrecognised PlayerSystem folder', 'update'),
    ('newer', '1.0.13', 'newer than this Nexus', ''),
])
def test_status_words(state, installed, words, action):
    view = fs.describe_status({'state': state, 'installed': installed, 'bundled': '1.0.12'})
    assert words in view.text
    assert view.action == action


def test_status_without_windower_or_gearswap():
    assert fs.describe_status(None).action == ''
    assert 'Windower' in fs.describe_status(None).text


def test_read_status_reports_a_missing_gearswap_folder(tmp_path):
    assert fs.read_status(str(tmp_path)) is None
    assert fs.read_status('') is None
