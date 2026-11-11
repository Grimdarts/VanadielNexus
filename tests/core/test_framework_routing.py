"""B3: a recorded Nexus entry (matching bytes) reads through the trusted framework reader; anything else does not."""
import shutil
from pathlib import Path

import pytest

pytest.importorskip('lupa')

from vanadiel_nexus.core import framework_install, framework_read, gearswap_reader  # noqa: E402

FIXTURE = Path(__file__).resolve().parents[2] / 'gearswap' / 'tests' / 'fixtures' / 'rdm_slice1'


@pytest.fixture
def installed(tmp_path):
    windower = tmp_path / 'Windower4'
    (windower / 'addons' / 'GearSwap' / 'data').mkdir(parents=True)
    roaming = tmp_path / 'roaming'
    roaming.mkdir()
    app = tmp_path / 'app'
    framework_install.install(
        str(windower), str(app), profile_id='rdm_test', character='Testchar', server=28, source_dir=str(FIXTURE),
        appdata=str(roaming), read_profile=lambda d, e: framework_read.run({'profile_dir': d, 'expected': e}))
    gearswap_reader.clear_cache()
    yield windower, app, roaming
    gearswap_reader.clear_cache()


def entry(windower):
    return windower / 'addons' / 'GearSwap' / 'data' / 'Testchar_RDM.lua'


def test_recorded_entry_reads_through_the_framework_reader(installed):
    windower, app, roaming = installed
    read = gearswap_reader.read_job(str(windower), 'Testchar', 'RDM', 'WHM', appdata=str(roaming),
                                    install_dir=str(app))
    assert read.error == '' and read.framework is not None
    assert read.path == str(entry(windower)) and read.sub_job == 'WHM'
    paths = {s.path for s in read.sets}
    assert 'sets.midcast.Cure' in paths
    assert read.framework.profile['profile_id'] == 'rdm_test' and read.framework.profile['server'] == 28
    again = gearswap_reader.read_job(str(windower), 'Testchar', 'RDM', 'WHM', appdata=str(roaming),
                                     install_dir=str(app))
    assert again is read   # cached until a file changes


def test_framework_entry_needs_record_matching_bytes_character_and_job(installed):
    windower, app, _ = installed
    path = str(entry(windower))
    assert gearswap_reader.framework_entry(str(windower), str(app), path, 'testchar', 'RDM') is not None
    assert gearswap_reader.framework_entry(str(windower), None, path, 'Testchar', 'RDM') is None
    assert gearswap_reader.framework_entry(str(windower), str(app), path, 'Otherchar', 'RDM') is None
    assert gearswap_reader.framework_entry(str(windower), str(app), path, 'Testchar', 'WHM') is None
    profile_file = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerProfiles' / 'rdm_test' / 'Sets' / 'RDM.lua'
    assert gearswap_reader.framework_entry(str(windower), str(app), str(profile_file), 'Testchar', 'RDM') is None
    entry(windower).write_bytes(entry(windower).read_bytes() + b'-- edited\n')
    assert gearswap_reader.framework_entry(str(windower), str(app), path, 'Testchar', 'RDM') is None


def test_without_the_record_the_entry_is_not_a_framework_read(installed):
    windower, _, roaming = installed
    read = gearswap_reader.read_job(str(windower), 'Testchar', 'RDM', appdata=str(roaming))
    assert read.framework is None


def test_edited_entry_falls_back_to_the_sandbox(installed):
    windower, app, roaming = installed
    entry(windower).write_bytes(b'function get_sets() sets.idle = {head="Plain Hat"} end\n')
    read = gearswap_reader.read_job(str(windower), 'Testchar', 'RDM', appdata=str(roaming), install_dir=str(app))
    assert read.framework is None


def test_broken_profile_is_an_error_not_a_sandbox_run(installed):
    windower, app, roaming = installed
    sets = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerProfiles' / 'rdm_test' / 'Sets' / 'RDM.lua'
    shutil.copyfile(FIXTURE / 'invalid_sets.lua', sets)
    read = gearswap_reader.read_job(str(windower), 'Testchar', 'RDM', appdata=str(roaming), install_dir=str(app))
    assert read.framework is None and read.sets == []
    assert "couldn't read the Nexus profile rdm_test" in read.error and 'Sets/RDM.lua' in read.error
    assert str(sets) in read.files   # fixing the file re-reads
