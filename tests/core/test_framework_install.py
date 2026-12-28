"""B2 minimal install: trusted payload, entry rules, exclusive creation, readback, install record. tmp folders only."""
import hashlib
import json
import os
import shutil
from pathlib import Path

import pytest

pytest.importorskip('lupa')

from vanadiel_nexus.core import framework_install as fi  # noqa: E402
from vanadiel_nexus.core import framework_read, gearswap_files  # noqa: E402

FIXTURE = Path(__file__).resolve().parents[2] / 'gearswap' / 'tests' / 'fixtures' / 'rdm_slice1'
PAYLOAD = Path(framework_read.payload_dir())


def reader(profile_dir, expected):
    return framework_read.run({'profile_dir': profile_dir, 'expected': expected})


@pytest.fixture
def windower(tmp_path):
    root = tmp_path / 'Windower4'
    (root / 'addons' / 'GearSwap' / 'data').mkdir(parents=True)
    return root


@pytest.fixture
def appdata(tmp_path):
    folder = tmp_path / 'roaming'      # no Windower/GearSwap folder there
    folder.mkdir()
    return str(folder)


def do_install(windower, tmp_path, appdata, **kwargs):
    args = dict(profile_id='rdm_test', character='Testchar', server=28, jobs=('RDM',), appdata=appdata,
                read_profile=reader, now=1.0)
    args.update(kwargs)
    return fi.install(str(windower), str(tmp_path / 'app'), **args)


def tree(folder):
    return sorted(str(p.relative_to(folder)) for p in Path(folder).rglob('*'))


def test_bundled_manifest_is_trusted_and_every_file_matches():
    manifest = fi.verify_payload()
    assert manifest.framework_version in fi.TRUSTED_MANIFESTS
    assert 'core/managed_data.lua' in manifest.files and 'jobs/RDM.lua' in manifest.files
    on_disk = sorted(p.relative_to(PAYLOAD).as_posix() for p in PAYLOAD.rglob('*.lua'))
    assert on_disk == sorted(list(manifest.files) + ['manifest.lua'])


def test_changed_payload_or_manifest_is_refused(tmp_path):
    copy = tmp_path / 'PlayerSystem'
    shutil.copytree(PAYLOAD, copy)
    (copy / 'jobs' / 'RDM.lua').write_bytes(b'-- changed\n')
    with pytest.raises(fi.InstallError, match='does not match its manifest'):
        fi.verify_payload(str(copy))
    shutil.copyfile(PAYLOAD / 'jobs' / 'RDM.lua', copy / 'jobs' / 'RDM.lua')
    manifest = copy / 'manifest.lua'
    manifest.write_bytes(manifest.read_bytes().replace(b"reads_schema = {1},", b"reads_schema = {1}, "))
    with pytest.raises(fi.InstallError, match='does not match what this build of Nexus trusts'):
        fi.verify_payload(str(copy))


def test_install_creates_payload_profile_entry_and_record(windower, tmp_path, appdata):
    result = do_install(windower, tmp_path, appdata)
    data = windower / 'addons' / 'GearSwap' / 'data'
    entry = data / 'Testchar_RDM.lua'
    assert entry.read_bytes() == fi.render_entry('rdm_test', 'Testchar', 28, 'RDM')
    assert b"profile_id = 'rdm_test', character = 'Testchar', server = 28, job = 'RDM'," in entry.read_bytes()
    assert gearswap_files.find_job_file(str(windower), 'Testchar', 'RDM', appdata).path == str(entry)
    assert fi.check_installed(str(data), fi.verify_payload()) == []
    profile = data / 'PlayerProfiles' / 'rdm_test'
    for name in ('Equipment.lua', 'Settings.lua', 'Hotkeys.lua', 'Sets/RDM.lua'):
        assert (profile / name).read_bytes() == (fi.examples_dir() and Path(fi.examples_dir()) / name).read_bytes()
    response = reader(str(profile), {'profile_id': 'rdm_test', 'character': 'Testchar', 'server': 28})['response']
    assert response['ok'] and response['profile']['created_by'] == 'nexus' and response['profile']['jobs'] == ['RDM']

    record = result.record
    assert record['profile_id'] == 'rdm_test' and record['server'] == 28 and record['jobs'] == ['RDM']
    assert record['framework_version'] == '1.4.9' and not record['payload_reused']
    kinds = {f['path']: f['kind'] for f in record['files']}
    assert kinds['Testchar_RDM.lua'] == 'entry'
    assert kinds['PlayerProfiles/rdm_test/Sets/RDM.lua'] == 'profile'
    assert kinds['PlayerSystem/core/bootstrap.lua'] == 'payload'
    for item in record['files']:
        assert hashlib.sha256((data / item['path']).read_bytes()).hexdigest() == item['sha256']
    assert fi.load_records(str(tmp_path / 'app')) == [record]
    found, item = fi.find_record(str(tmp_path / 'app'), str(windower), str(profile / 'Sets' / 'RDM.lua'))
    assert found == record and item['path'] == 'PlayerProfiles/rdm_test/Sets/RDM.lua'
    assert fi.find_record(str(tmp_path / 'app'), str(windower), str(data / 'Other.lua')) == (None, None)


def test_install_from_slice1_files_ignores_their_profile_and_writes_its_own(windower, tmp_path, appdata):
    do_install(windower, tmp_path, appdata, source_dir=str(FIXTURE))
    profile = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerProfiles' / 'rdm_test'
    assert (profile / 'Sets' / 'RDM.lua').read_bytes() == (FIXTURE / 'Sets' / 'RDM.lua').read_bytes()
    assert b"character = 'Testchar', server = 28" in (profile / 'Profile.lua').read_bytes()
    response = reader(str(profile), None)['response']
    assert response['ok'] and 'cure' in response['jobs']['RDM']['definitions']


@pytest.mark.parametrize('where', ['data', 'character_folder', 'shared'])
def test_any_current_winner_blocks_the_entry_and_nothing_is_written(windower, tmp_path, appdata, where):
    data = windower / 'addons' / 'GearSwap' / 'data'
    incumbent = {'data': data / 'Testchar_RDM.lua', 'character_folder': data / 'Testchar' / 'Testchar_RDM.lua',
                 'shared': data / 'RDM.lua'}[where]
    incumbent.parent.mkdir(parents=True, exist_ok=True)
    incumbent.write_bytes(b'-- the player file\n')
    before = tree(data)
    plan = fi.plan_entry(str(windower), 'Testchar', 'RDM', appdata)
    assert not plan.ok and plan.current_winner == str(incumbent)
    if where == 'character_folder':
        assert 'never load' in plan.reason
    with pytest.raises(fi.InstallError):
        do_install(windower, tmp_path, appdata)
    assert tree(data) == before and incumbent.read_bytes() == b'-- the player file\n'
    assert fi.load_records(str(tmp_path / 'app')) == []


def test_existing_profile_is_never_overwritten(windower, tmp_path, appdata):
    profile = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerProfiles' / 'rdm_test'
    profile.mkdir(parents=True)
    with pytest.raises(fi.InstallError, match='already exists'):
        do_install(windower, tmp_path, appdata)
    assert list(profile.iterdir()) == []


def test_identical_payload_is_reused_and_a_different_one_refused(windower, tmp_path, appdata):
    data = windower / 'addons' / 'GearSwap' / 'data'
    shutil.copytree(PAYLOAD, data / 'PlayerSystem')
    result = do_install(windower, tmp_path, appdata)
    assert result.reused_payload and not any(f['kind'] == 'payload' for f in result.record['files'])
    (data / 'PlayerSystem' / 'core' / 'lifecycle.lua').write_bytes(b'-- hand edit\n')
    with pytest.raises(fi.InstallError, match='different PlayerSystem'):
        do_install(windower, tmp_path, appdata, profile_id='rdm_two', character='Otherchar')


def test_failed_readback_takes_back_everything_it_created(windower, tmp_path, appdata):
    data = windower / 'addons' / 'GearSwap' / 'data'
    source = tmp_path / 'bad'
    shutil.copytree(FIXTURE, source)
    shutil.copyfile(FIXTURE / 'invalid_sets.lua', source / 'Sets' / 'RDM.lua')
    with pytest.raises(fi.InstallError, match='did not read back'):
        do_install(windower, tmp_path, appdata, source_dir=str(source))
    assert tree(data) == []
    assert fi.load_records(str(tmp_path / 'app')) == []


def test_entry_appearing_meanwhile_is_not_overwritten(windower, tmp_path, appdata):
    data = windower / 'addons' / 'GearSwap' / 'data'

    def racing_reader(profile_dir, expected):
        (data / 'Testchar_RDM.lua').write_bytes(b'-- appeared\n')
        return reader(profile_dir, expected)

    with pytest.raises(fi.InstallError, match='appeared while installing'):
        do_install(windower, tmp_path, appdata, read_profile=racing_reader)
    assert (data / 'Testchar_RDM.lua').read_bytes() == b'-- appeared\n'
    assert tree(data) == ['Testchar_RDM.lua']


@pytest.mark.parametrize('kwargs,match', [
    ({'server': None}, 'server is unknown'),
    ({'server': 0}, 'server is unknown'),
    ({'character': 'X1'}, 'character name'),
    ({'profile_id': '../up'}, 'profile name'),
    ({'jobs': ('XYZ',)}, 'does not support XYZ'),
])
def test_bad_inputs_are_refused_before_anything_is_written(windower, tmp_path, appdata, kwargs, match):
    with pytest.raises(fi.InstallError, match=match):
        do_install(windower, tmp_path, appdata, **kwargs)
    assert tree(windower / 'addons' / 'GearSwap' / 'data') == []


def test_records_keep_other_installs_and_read_a_broken_file_as_none(windower, tmp_path, appdata):
    app = tmp_path / 'app'
    app.mkdir()
    (app / fi.RECORD_FILE).write_text('not json')
    assert fi.load_records(str(app)) == []       # reading: nothing is editable (installing over it is refused, below)
    (app / fi.RECORD_FILE).unlink()
    do_install(windower, tmp_path, appdata)
    do_install(windower, tmp_path, appdata, profile_id='rdm_two', character='Otherchar')
    assert [r['profile_id'] for r in fi.load_records(str(app))] == ['rdm_test', 'rdm_two']
    assert json.loads((app / fi.RECORD_FILE).read_text())['version'] == fi.RECORD_VERSION


@pytest.mark.parametrize('content', [b'{ not json', b'{"version": 2, "installs": []}', b'[]'])
def test_install_never_replaces_a_record_file_it_cannot_read(windower, tmp_path, appdata, content):
    # Review 2026-11-15: an unreadable or newer record file read as "no installs" and the next install saved
    # over it, dropping the write provenance of every earlier profile.
    app = tmp_path / 'app'
    app.mkdir()
    (app / fi.RECORD_FILE).write_bytes(content)
    before = tree(windower)
    with pytest.raises(fi.InstallError, match="won't replace it"):
        do_install(windower, tmp_path, appdata)
    assert (app / fi.RECORD_FILE).read_bytes() == content
    assert tree(windower) == before


# ---- update (contract §6) ----

def _data(windower):
    return windower / 'addons' / 'GearSwap' / 'data'


def _make_older(windower, monkeypatch, version='1.0.11'):
    """Turn the installed tree into a known older framework: same files, manifest renamed to `version`."""
    manifest = _data(windower) / 'PlayerSystem' / 'manifest.lua'
    raw = manifest.read_bytes().replace(b"framework_version = '1.4.9'", f"framework_version = '{version}'".encode())
    manifest.write_bytes(raw)
    monkeypatch.setitem(fi.PRIOR_MANIFESTS, hashlib.sha256(raw).hexdigest(), version)


def _player_files(windower):
    data = _data(windower)
    return {p: p.read_bytes() for p in data.rglob('*') if p.is_file()
            and 'PlayerSystem' not in p.relative_to(data).parts[0]}


def test_update_moves_the_old_framework_to_a_backup_and_installs_the_bundled_one(windower, tmp_path, appdata,
                                                                               monkeypatch):
    do_install(windower, tmp_path, appdata)
    _make_older(windower, monkeypatch)
    installed = _data(windower) / 'PlayerSystem'
    (installed / 'jobs' / 'RDM.lua').write_bytes(b'-- my tweak\n')
    (installed / 'extra.lua').write_bytes(b'-- mine\n')
    players = _player_files(windower)
    assert fi.framework_status(str(windower))['state'] == 'update'

    result = fi.update(str(windower), str(tmp_path / 'app'), now=1700000000.0)
    assert (result.from_version, result.to_version, result.up_to_date) == ('1.0.11', '1.4.9', False)
    assert result.local_changes == ['extra.lua', 'jobs/RDM.lua']
    backup = Path(result.backup_dir)
    assert backup.parent.name == 'PlayerSystem.backups' and backup.name.startswith('1.0.11-')
    assert (backup / 'jobs' / 'RDM.lua').read_bytes() == b'-- my tweak\n' and (backup / 'extra.lua').exists()
    assert fi.check_installed(str(_data(windower)), fi.verify_payload()) == []
    assert not (installed / 'extra.lua').exists()
    assert _player_files(windower) == players                     # player files byte-identical
    assert fi.framework_status(str(windower))['state'] == 'current'
    record = fi.load_records(str(tmp_path / 'app'))[0]
    assert record['framework_version'] == '1.4.9' and record['updated_at'] == 1700000000.0
    for item in record['files']:
        assert hashlib.sha256((_data(windower) / item['path']).read_bytes()).hexdigest() == item['sha256']


def test_install_from_source_keeps_controls_with_pet_pages(windower, tmp_path, appdata):
    source = tmp_path / 'source'
    shutil.copytree(FIXTURE, source)
    controls = (b"return {kind='controls',schema=1,jobs={RDM={pets={['Sample Pet']={\r\n"
                b"    M1={[4]={command='ps.help'}}, -- preserve exact source\r\n"
                b"}}}}}\r\n")
    (source / 'Controls.lua').write_bytes(controls)
    do_install(windower, tmp_path, appdata, source_dir=str(source))

    installed = _data(windower) / 'PlayerProfiles' / 'rdm_test' / 'Controls.lua'
    assert installed.read_bytes() == controls
    assert (source / 'Controls.lua').read_bytes() == controls
    assert reader(str(installed.parent), None)['response']['ok']
    record, = fi.load_records(str(tmp_path / 'app'))
    assert any(f['path'].endswith('/Controls.lua') and f['sha256'] == hashlib.sha256(controls).hexdigest()
               for f in record['files'])


def test_update_recognizes_an_earlier_manifest_with_the_same_version(windower, tmp_path, appdata, monkeypatch):
    from vanadiel_nexus.core import framework_setup

    do_install(windower, tmp_path, appdata)
    assert fi.PRIOR_MANIFESTS['116bf3241bb6b5c9fdd49c48b115484e347d440ec28bc31d40f6a28dac9e2d89'] == '1.4.9'
    installed = _data(windower) / 'PlayerSystem' / 'manifest.lua'
    prior = installed.read_bytes() + b'\n-- An earlier payload with the same version.\n'
    installed.write_bytes(prior)
    monkeypatch.setitem(fi.PRIOR_MANIFESTS, hashlib.sha256(prior).hexdigest(), '1.4.9')
    status = fi.framework_status(str(windower))
    assert status == {'state': 'update', 'installed': '1.4.9', 'bundled': '1.4.9'}
    assert framework_setup.describe_status(status).action == 'update'
    players = _player_files(windower)

    result = fi.update(str(windower), str(tmp_path / 'app'))
    assert (result.from_version, result.to_version, result.up_to_date) == ('1.4.9', '1.4.9', False)
    assert (Path(result.backup_dir) / 'manifest.lua').read_bytes() == prior
    assert _player_files(windower) == players
    assert fi.framework_status(str(windower))['state'] == 'current'


def test_update_of_an_unknown_framework_keeps_all_of_it(windower, tmp_path, appdata):
    do_install(windower, tmp_path, appdata)
    manifest = _data(windower) / 'PlayerSystem' / 'manifest.lua'
    manifest.write_bytes(manifest.read_bytes().replace(b"'1.4.9'", b"'1.0.4'"))
    assert fi.framework_status(str(windower)) == {'state': 'unknown', 'installed': '1.0.4', 'bundled': '1.4.9'}
    result = fi.update(str(windower), str(tmp_path / 'app'), now=5.0)
    assert result.from_version == '' and 'manifest.lua' in result.local_changes
    assert Path(result.backup_dir).name.startswith('1.0.4-')
    assert fi.check_installed(str(_data(windower)), fi.verify_payload()) == []


def test_update_when_current_newer_or_missing(windower, tmp_path, appdata, monkeypatch):
    with pytest.raises(fi.InstallError, match='not installed yet'):
        fi.update(str(windower), str(tmp_path / 'app'))
    assert fi.framework_status(str(windower))['state'] == 'missing'
    do_install(windower, tmp_path, appdata)
    assert fi.update(str(windower), str(tmp_path / 'app')).up_to_date
    assert not (_data(windower) / 'PlayerSystem.backups').exists()
    _make_older(windower, monkeypatch, version='1.9.99')
    before = tree(_data(windower))
    assert fi.framework_status(str(windower))['state'] == 'newer'
    with pytest.raises(fi.InstallError, match='newer than the one in this Nexus'):
        fi.update(str(windower), str(tmp_path / 'app'))
    assert tree(_data(windower)) == before


def test_failed_update_puts_the_old_framework_back(windower, tmp_path, appdata, monkeypatch):
    do_install(windower, tmp_path, appdata)
    _make_older(windower, monkeypatch)
    installed = _data(windower) / 'PlayerSystem'
    before = {p.relative_to(installed): p.read_bytes() for p in installed.rglob('*') if p.is_file()}
    records = fi.load_records(str(tmp_path / 'app'))
    monkeypatch.setattr(fi, 'check_installed', lambda root, manifest: ['core/bootstrap.lua differs'])
    with pytest.raises(fi.InstallError, match='previous framework was put back'):
        fi.update(str(windower), str(tmp_path / 'app'), now=9.0)
    assert {p.relative_to(installed): p.read_bytes() for p in installed.rglob('*') if p.is_file()} == before
    assert list((_data(windower) / 'PlayerSystem.backups').iterdir()) == []
    assert fi.load_records(str(tmp_path / 'app')) == records
