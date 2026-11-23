"""Adding jobs to a profile Nexus installed: Profile.lua through the safe writer, new Sets and entries created only
where nothing exists, the record updated, and everything put back when a step fails. tmp folders only."""
import hashlib
import os
from pathlib import Path

import pytest

pytest.importorskip('lupa')

from vanadiel_nexus.core import framework_install as fi  # noqa: E402
from vanadiel_nexus.core import framework_read  # noqa: E402

pytestmark = pytest.mark.skipif(os.name != 'nt', reason='the safe writer needs Windows file protection')


def reader(profile_dir, expected):
    return framework_read.run({'profile_dir': profile_dir, 'expected': expected})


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


def data(windower):
    return windower / 'addons' / 'GearSwap' / 'data'


def install(windower, tmp_path, appdata, jobs=('RDM',)):
    return fi.install(str(windower), str(tmp_path / 'app'), profile_id='testchar', character='Testchar', server=28,
                      jobs=jobs, appdata=appdata, read_profile=reader, now=1.0)


def add(windower, tmp_path, appdata, jobs, **kwargs):
    return fi.add_jobs(str(windower), str(tmp_path / 'app'), profile_id='testchar', jobs=jobs,
                       journal_dir=str(tmp_path / 'journal'), appdata=appdata, read_profile=reader, now=2.0,
                       **kwargs)


def test_add_jobs_extends_the_profile_and_the_record(windower, tmp_path, appdata):
    install(windower, tmp_path, appdata)
    profile = data(windower) / 'PlayerProfiles' / 'testchar'
    equipment = (profile / 'Equipment.lua').read_bytes()
    rdm_sets = (profile / 'Sets' / 'RDM.lua').read_bytes()

    result = add(windower, tmp_path, appdata, ('blu', 'COR'))

    text = (profile / 'Profile.lua').read_text()
    assert "jobs = {'RDM', 'BLU', 'COR'}" in text
    assert (profile / 'Sets' / 'BLU.lua').is_file() and (profile / 'Sets' / 'COR.lua').is_file()
    assert (data(windower) / 'Testchar_BLU.lua').is_file() and (data(windower) / 'Testchar_COR.lua').is_file()
    assert (profile / 'Equipment.lua').read_bytes() == equipment          # shared gear file untouched
    assert (profile / 'Sets' / 'RDM.lua').read_bytes() == rdm_sets
    assert [p.name for p in (profile / '.backups').iterdir()][0].startswith('Profile.')
    assert [e.job for e in result.entries] == ['BLU', 'COR']

    record = fi.load_records(str(tmp_path / 'app'))[0]
    assert record['jobs'] == ['RDM', 'BLU', 'COR'] and record['updated_at'] == 2.0
    for item in record['files']:
        assert hashlib.sha256((data(windower) / item['path']).read_bytes()).hexdigest() == item['sha256']
    paths = {item['path'] for item in record['files']}
    assert {'Testchar_BLU.lua', 'PlayerProfiles/testchar/Sets/COR.lua'} <= paths
    for job in ('RDM', 'BLU', 'COR'):
        response = reader(str(profile), {'profile_id': 'testchar', 'character': 'Testchar', 'server': 28,
                                         'job': job})['response']
        assert response['ok'], response


@pytest.mark.parametrize('jobs, match', [
    ((), 'at least one job'),
    (('RDM',), 'already set up'),
    (('BLU', 'BLU'), 'each job once'),
    (('XYZ',), 'does not support XYZ'),
])
def test_bad_job_lists_are_refused(windower, tmp_path, appdata, jobs, match):
    install(windower, tmp_path, appdata)
    with pytest.raises(fi.InstallError, match=match):
        add(windower, tmp_path, appdata, jobs)


def test_unknown_profile_is_refused(windower, tmp_path, appdata):
    install(windower, tmp_path, appdata)
    with pytest.raises(fi.InstallError, match='did not set up'):
        fi.add_jobs(str(windower), str(tmp_path / 'app'), profile_id='someone_else', jobs=('BLU',),
                    journal_dir=str(tmp_path / 'journal'), appdata=appdata, read_profile=reader)


def test_a_hand_edited_profile_file_is_never_rewritten(windower, tmp_path, appdata):
    install(windower, tmp_path, appdata)
    profile_lua = data(windower) / 'PlayerProfiles' / 'testchar' / 'Profile.lua'
    edited = profile_lua.read_bytes() + b'-- mine\n'
    profile_lua.write_bytes(edited)
    with pytest.raises(fi.InstallError, match='changed outside Nexus'):
        add(windower, tmp_path, appdata, ('BLU',))
    assert profile_lua.read_bytes() == edited
    assert not (data(windower) / 'Testchar_BLU.lua').exists()


def test_a_player_file_for_the_job_blocks_it(windower, tmp_path, appdata):
    install(windower, tmp_path, appdata)
    mine = data(windower) / 'Testchar_BLU.lua'
    mine.write_bytes(b'-- mine\n')
    before = (data(windower) / 'PlayerProfiles' / 'testchar' / 'Profile.lua').read_bytes()
    with pytest.raises(fi.InstallError, match='already exists. Nexus never overwrites it'):
        add(windower, tmp_path, appdata, ('BLU',))
    assert mine.read_bytes() == b'-- mine\n'
    assert (data(windower) / 'PlayerProfiles' / 'testchar' / 'Profile.lua').read_bytes() == before


def test_an_existing_sets_file_in_the_profile_is_never_overwritten(windower, tmp_path, appdata):
    install(windower, tmp_path, appdata)
    sets = data(windower) / 'PlayerProfiles' / 'testchar' / 'Sets' / 'BLU.lua'
    sets.write_bytes(b'-- left here\n')
    with pytest.raises(fi.InstallError, match='BLU.lua already exists'):
        add(windower, tmp_path, appdata, ('BLU',))
    assert sets.read_bytes() == b'-- left here\n'


def test_an_outdated_framework_must_be_updated_first(windower, tmp_path, appdata):
    install(windower, tmp_path, appdata)
    (data(windower) / 'PlayerSystem' / 'jobs' / 'RDM.lua').write_bytes(b'-- changed\n')
    with pytest.raises(fi.InstallError, match='Update the framework first'):
        add(windower, tmp_path, appdata, ('BLU',))


def test_failed_readback_puts_everything_back(windower, tmp_path, appdata):
    install(windower, tmp_path, appdata)
    profile = data(windower) / 'PlayerProfiles' / 'testchar'
    before = {p: p.read_bytes() for p in data(windower).rglob('*') if p.is_file()}
    record_before = fi.load_records(str(tmp_path / 'app'))

    def broken(profile_dir, expected):
        return {'response': {'ok': False, 'diagnostics': [{'message': 'nope'}]}, 'files': {}}

    with pytest.raises(fi.InstallError, match='did not read back'):
        fi.add_jobs(str(windower), str(tmp_path / 'app'), profile_id='testchar', jobs=('BLU',),
                    journal_dir=str(tmp_path / 'journal'), appdata=appdata, read_profile=broken)
    after = {p: p.read_bytes() for p in data(windower).rglob('*') if p.is_file() and '.backups' not in p.parts}
    assert after == before
    assert not (profile / 'Sets' / 'BLU.lua').exists()
    assert fi.load_records(str(tmp_path / 'app')) == record_before
    assert not any(Path(tmp_path / 'journal').glob('*.json'))          # no pending recovery left behind
