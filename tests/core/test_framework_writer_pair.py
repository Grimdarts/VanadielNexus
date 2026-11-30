"""Two-file transaction (contract v1.2 §5): Equipment.lua additions first, then Sets/<JOB>.lua. Fictional data."""
import hashlib
import json
import os
from datetime import datetime, timezone

import pytest

from vanadiel_nexus.core import framework_writer as fw
from vanadiel_nexus.core.framework_writer import (
    Dependency, PairFile, WriteFailed, WriterRefused, commit_pair, recover_pending, resolve_recovery,
)

pytestmark = pytest.mark.skipif(os.name != 'nt', reason='share-mode protection is Windows only')

EQ_OLD = b"return { schema = 1, kind = 'equipment', items = {\r\n    capA = {name = 'Old Cap'},\r\n} }\r\n"
EQ_NEW = (b"return { schema = 1, kind = 'equipment', items = {\r\n    capA = {name = 'Old Cap'},\r\n"
          b"    capB = {name = 'New Cap', augments = {'HP+10'}},\r\n} }\r\n")
SETS_OLD = b"return { slots = { head = {ref = 'capA'} } }\r\n"
SETS_NEW = b"return { slots = { head = {ref = 'capB'} } }\r\n"
SETTINGS = b'return {}\n'
NOW = datetime(2026, 11, 22, 12, 0, 0, tzinfo=timezone.utc)


def sha(data):
    return hashlib.sha256(data).hexdigest()


@pytest.fixture
def env(tmp_path):
    root = tmp_path / 'GearSwap'
    profile = root / 'data' / 'PlayerProfiles' / 'Alice_28'
    (profile / 'Sets').mkdir(parents=True)
    e = type('Env', (), {})()
    e.root, e.profile = root, profile
    e.eq, e.sets, e.settings = profile / 'Equipment.lua', profile / 'Sets' / 'RDM.lua', profile / 'Settings.lua'
    e.eq.write_bytes(EQ_OLD)
    e.sets.write_bytes(SETS_OLD)
    e.settings.write_bytes(SETTINGS)
    e.journal, e.backups = tmp_path / 'appdata' / 'journal', profile / '.backups'
    return e


def commit(e, **kw):
    args = dict(root=e.root, first=PairFile(e.eq, EQ_OLD, EQ_NEW), second=PairFile(e.sets, SETS_OLD, SETS_NEW),
                dependencies=[Dependency(e.settings, sha(SETTINGS))], backup_dir=e.backups, journal_dir=e.journal,
                now=NOW)
    args.update(kw)
    return commit_pair(**args)


def entries(e):
    return sorted(e.journal.glob('*.json')) if e.journal.exists() else []


def test_commits_both_files_with_two_backups_and_no_journal_left(env):
    seen = {}
    result = commit(env, verify=lambda readbacks: seen.update(readbacks) or True)
    assert env.eq.read_bytes() == EQ_NEW and env.sets.read_bytes() == SETS_NEW
    assert seen == {env.eq: EQ_NEW, env.sets: SETS_NEW}
    assert [r.destination for r in result.results] == [env.eq, env.sets]
    assert [r.backup.read_bytes() for r in result.results] == [EQ_OLD, SETS_OLD]
    assert not entries(env)


def test_changed_second_file_refuses_before_anything_is_written(env):
    env.sets.write_bytes(b'-- edited by hand\r\n' + SETS_OLD)
    with pytest.raises(WriterRefused, match='RDM.lua changed since the preview'):
        commit(env)
    assert env.eq.read_bytes() == EQ_OLD
    assert not env.backups.exists() and not entries(env)


def test_changed_dependency_refuses(env):
    env.settings.write_bytes(b'return { x = 1 }\n')
    with pytest.raises(WriterRefused, match='Settings.lua changed'):
        commit(env)
    assert env.eq.read_bytes() == EQ_OLD and env.sets.read_bytes() == SETS_OLD


def test_failed_verify_restores_both_files(env):
    with pytest.raises(WriteFailed) as failure:
        commit(env, verify=lambda readbacks: False)
    assert failure.value.restored
    assert env.eq.read_bytes() == EQ_OLD and env.sets.read_bytes() == SETS_OLD
    assert not entries(env)


def test_second_write_failure_restores_in_reverse_order(env, monkeypatch):
    order = []
    real_replace = fw._HeldFile.replace

    def replace(self, data):
        order.append((self.path.name, data))
        if data == SETS_NEW:
            raise OSError(5, 'denied')
        real_replace(self, data)

    monkeypatch.setattr(fw._HeldFile, 'replace', replace)
    with pytest.raises(WriteFailed) as failure:
        commit(env)
    assert failure.value.restored
    assert [name for name, _ in order] == ['Equipment.lua', 'RDM.lua', 'RDM.lua', 'Equipment.lua']
    assert env.eq.read_bytes() == EQ_OLD and env.sets.read_bytes() == SETS_OLD


def test_same_file_twice_is_refused(env):
    with pytest.raises(WriterRefused, match='two different files'):
        commit(env, second=PairFile(env.eq, EQ_OLD, EQ_NEW))


def _crash_entry(env):
    """A journal entry as a crash would leave it, with backups in place."""
    env.backups.mkdir(parents=True, exist_ok=True)
    eq_backup, sets_backup = env.backups / 'Equipment.bak.lua', env.backups / 'RDM.bak.lua'
    eq_backup.write_bytes(EQ_OLD)
    sets_backup.write_bytes(SETS_OLD)
    env.journal.mkdir(parents=True, exist_ok=True)
    entry = env.journal / 'crash.json'
    entry.write_text(json.dumps({'version': 1, 'kind': 'pair', 'root': str(env.root), 'files': [
        {'destination': str(env.eq), 'preimage_sha256': sha(EQ_OLD), 'new_sha256': sha(EQ_NEW),
         'backup': str(eq_backup)},
        {'destination': str(env.sets), 'preimage_sha256': sha(SETS_OLD), 'new_sha256': sha(SETS_NEW),
         'backup': str(sets_backup)}]}), encoding='utf-8')
    return entry


@pytest.mark.parametrize('eq, sets', [(EQ_OLD, SETS_OLD), (EQ_NEW, SETS_NEW)])
def test_recovery_clears_untouched_and_finished_pairs_silently(env, eq, sets):
    _crash_entry(env)
    env.eq.write_bytes(eq)
    env.sets.write_bytes(sets)
    assert recover_pending(env.journal) == []
    assert not entries(env)


def test_recovery_notes_new_unused_records_once(env):
    _crash_entry(env)
    env.eq.write_bytes(EQ_NEW)
    choices = recover_pending(env.journal)
    assert len(choices) == 1 and choices[0].notice and choices[0].options == (fw.NOTED,)
    assert 'no set uses them' in choices[0].problem
    resolve_recovery(choices[0], fw.NOTED)
    assert not entries(env)
    assert env.eq.read_bytes() == EQ_NEW and env.sets.read_bytes() == SETS_OLD


def test_recovery_restores_both_or_keeps_both(env):
    _crash_entry(env)
    env.eq.write_bytes(EQ_NEW)
    env.sets.write_bytes(b'return { half')
    choices = recover_pending(env.journal)
    assert choices[0].options == (fw.RESTORE_BOTH, fw.KEEP_BOTH)
    resolve_recovery(choices[0], fw.RESTORE_BOTH)
    assert env.eq.read_bytes() == EQ_OLD and env.sets.read_bytes() == SETS_OLD
    assert not entries(env)


def test_recovery_restore_refuses_when_a_file_moved_on(env):
    _crash_entry(env)
    env.eq.write_bytes(EQ_NEW)
    env.sets.write_bytes(b'return { half')
    choice = recover_pending(env.journal)[0]
    env.sets.write_bytes(b'-- player fixed it\r\n' + SETS_NEW)
    with pytest.raises(WriterRefused, match='changed since recovery'):
        resolve_recovery(choice, fw.RESTORE_BOTH)
    assert env.eq.read_bytes() == EQ_NEW
    assert entries(env)


def test_recovery_offers_only_keep_when_a_backup_is_gone(env):
    _crash_entry(env)
    env.eq.write_bytes(b'garbage')
    (env.backups / 'RDM.bak.lua').unlink()
    choice = recover_pending(env.journal)[0]
    assert choice.options == (fw.KEEP_BOTH,)
    resolve_recovery(choice, fw.KEEP_BOTH)
    assert not entries(env)


def test_a_pair_save_keeps_20_backups_of_each_file(env):
    """Decision CLAUDE-20261129-02 (B1): older copies move to .backups/archive, nothing is deleted."""
    env.backups.mkdir()
    for stem in ('Equipment', 'RDM'):
        for hour in range(22):
            (env.backups / f'{stem}.20261101T{hour:02d}0000Z.lua').write_bytes(b'old')
    commit(env)
    for stem in ('Equipment', 'RDM'):
        assert len(list(env.backups.glob(f'{stem}.*.lua'))) == 20
        assert sorted(p.name for p in (env.backups / 'archive').glob(f'{stem}.*.lua')) == [
            f'{stem}.20261101T000000Z.lua', f'{stem}.20261101T010000Z.lua', f'{stem}.20261101T020000Z.lua']
