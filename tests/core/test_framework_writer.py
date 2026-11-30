"""Safe-write layer for framework data files (plan B8 commit, section 7; task T1).

Fictional file contents only. Outside-process checks run a real subprocess while the writer holds its
handles (from the recheck hook, which runs after the handles are open and the bytes are verified).
"""
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

import pytest

from vanadiel_nexus.core import framework_writer as fw
from vanadiel_nexus.core.framework_writer import (
    Dependency, WriteFailed, WriterRefused, commit_bytes, recover_pending, resolve_recovery,
)

pytestmark = pytest.mark.skipif(os.name != 'nt', reason='share-mode protection is Windows only')

OLD = b'-- fictional\r\nreturn { slots = { head = "Old Cap" } }\r\n'
NEW = b'-- fictional\r\nreturn { slots = { head = "New Cap" } }\r\n'
DEP = b'return { items = {} }\n'
NOW = datetime(2026, 11, 8, 12, 0, 0, tzinfo=timezone.utc)


def sha(data):
    return hashlib.sha256(data).hexdigest()


@pytest.fixture
def env(tmp_path):
    root = tmp_path / 'GearSwap'
    profile = root / 'data' / 'PlayerProfiles' / 'Alice_28'
    (profile / 'Sets').mkdir(parents=True)
    dest = profile / 'Sets' / 'RDM.lua'
    dest.write_bytes(OLD)
    dep = profile / 'Equipment.lua'
    dep.write_bytes(DEP)
    journal = tmp_path / 'appdata' / 'journal'

    class Env:
        pass

    e = Env()
    e.root, e.profile, e.dest, e.dep, e.journal = root, profile, dest, dep, journal
    e.backups = profile / '.backups'
    return e


def commit(e, **kw):
    args = dict(root=e.root, destination=e.dest, expected_preimage=OLD, new_bytes=NEW,
                dependencies=[Dependency(e.dep, sha(DEP))], backup_dir=e.backups,
                journal_dir=e.journal, now=NOW)
    args.update(kw)
    return commit_bytes(**args)


def journal_entries(e):
    return sorted(e.journal.glob('*.json')) if e.journal.exists() else []


PROBE = r'''
import json, os, sys
path, other = sys.argv[1], sys.argv[2]
out = {}
def attempt(name, fn):
    try:
        fn(); out[name] = 'ok'
    except OSError as err:
        out[name] = 'blocked:%s' % type(err).__name__
attempt('read', lambda: open(path, 'rb').read())
def write():
    with open(path, 'r+b') as f:
        f.write(b'X')
attempt('write', write)
attempt('rename', lambda: os.rename(path, path + '.moved'))
attempt('delete', lambda: os.remove(path))
attempt('replace_onto', lambda: os.replace(other, path))
print(json.dumps(out))
'''


def probe(path, tmp_path):
    other = tmp_path / ('intruder-%s.lua' % os.getpid())
    other.write_bytes(b'intruder')
    done = subprocess.run([sys.executable, '-c', PROBE, str(path), str(other)],
                          capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


# ---- happy path ---------------------------------------------------------------------------------

def test_commit_writes_new_bytes_keeps_backup_and_clears_journal(env):
    result = commit(env)
    assert env.dest.read_bytes() == NEW
    assert result.backup.parent == env.backups
    assert result.backup.name == 'RDM.20261108T120000Z.lua'
    assert result.backup.read_bytes() == OLD
    assert result.preimage_sha256 == sha(OLD) and result.new_sha256 == sha(NEW)
    assert journal_entries(env) == []


def test_backup_names_never_collide(env):
    commit(env)
    env.dest.write_bytes(OLD)
    second = commit(env)
    assert second.backup.name == 'RDM.20261108T120000Z-2.lua'
    assert len(list(env.backups.iterdir())) == 2


def test_verify_receives_readback_bytes(env):
    seen = []
    commit(env, verify=lambda data: seen.append(data) or True)
    assert seen == [NEW]


# ---- outside processes are held off ------------------------------------------------------------

def test_outside_process_cannot_write_rename_or_delete_held_destination(env, tmp_path):
    results = {}
    commit(env, recheck=lambda: results.update(probe(env.dest, tmp_path)))
    assert results['read'] == 'ok'
    for action in ('write', 'rename', 'delete', 'replace_onto'):
        assert results[action].startswith('blocked'), (action, results)
    assert env.dest.read_bytes() == NEW


def test_outside_process_cannot_write_or_rename_held_dependency(env, tmp_path):
    results = {}
    commit(env, recheck=lambda: results.update(probe(env.dep, tmp_path)))
    assert results['read'] == 'ok'
    for action in ('write', 'rename', 'delete', 'replace_onto'):
        assert results[action].startswith('blocked'), (action, results)
    assert env.dep.read_bytes() == DEP


def test_destination_open_for_writing_elsewhere_is_refused(env):
    with open(env.dest, 'r+b'):
        with pytest.raises(WriterRefused, match='in use'):
            commit(env)
    assert env.dest.read_bytes() == OLD
    assert not env.backups.exists() and journal_entries(env) == []


def test_dependency_open_for_writing_elsewhere_is_refused(env):
    with open(env.dep, 'r+b'):
        with pytest.raises(WriterRefused, match='in use'):
            commit(env)
    assert env.dest.read_bytes() == OLD


def test_second_nexus_writer_is_refused(env):
    from vanadiel_nexus.core.gear_workspace import writer_lock
    env.journal.mkdir(parents=True)
    with writer_lock(env.journal / fw.LOCK_NAME):
        with pytest.raises(WriterRefused, match='Another Nexus edit'):
            commit(env)
    assert env.dest.read_bytes() == OLD


# ---- recheck after locking ---------------------------------------------------------------------

def test_destination_changed_since_preview_is_refused(env):
    env.dest.write_bytes(OLD + b'-- edited\r\n')
    with pytest.raises(WriterRefused, match='changed since the preview'):
        commit(env)
    assert env.dest.read_bytes() == OLD + b'-- edited\r\n'
    assert not env.backups.exists() and journal_entries(env) == []


def test_dependency_changed_since_preview_is_refused(env):
    env.dep.write_bytes(DEP + b'-- edited\n')
    with pytest.raises(WriterRefused, match='Equipment.lua changed'):
        commit(env)
    assert env.dest.read_bytes() == OLD


def test_caller_recheck_refusal_writes_nothing(env):
    def recheck():
        raise WriterRefused('Copy no longer found')
    with pytest.raises(WriterRefused, match='Copy no longer found'):
        commit(env, recheck=recheck)
    assert env.dest.read_bytes() == OLD
    assert not env.backups.exists() and journal_entries(env) == []


def test_missing_destination_is_refused(env):
    env.dest.unlink()
    with pytest.raises(WriterRefused, match='not found'):
        commit(env)


# ---- paths and redirection ---------------------------------------------------------------------

def junction(link, target):
    done = subprocess.run(['cmd', '/c', 'mklink', '/J', str(link), str(target)], capture_output=True, text=True)
    if done.returncode != 0:
        pytest.skip('could not create a junction: ' + done.stdout + done.stderr)


def test_destination_outside_root_is_refused(env, tmp_path):
    stray = tmp_path / 'stray.lua'
    stray.write_bytes(OLD)
    with pytest.raises(WriterRefused, match='outside'):
        commit(env, destination=stray)
    assert stray.read_bytes() == OLD


def test_destination_reached_through_junction_is_refused(env, tmp_path):
    outside = tmp_path / 'elsewhere'
    outside.mkdir()
    (outside / 'RDM.lua').write_bytes(OLD)
    link = env.profile / 'Linked'
    junction(link, outside)
    with pytest.raises(WriterRefused, match='redirect'):
        commit(env, destination=link / 'RDM.lua')
    assert (outside / 'RDM.lua').read_bytes() == OLD


def test_backup_dir_through_junction_is_refused(env, tmp_path):
    outside = tmp_path / 'elsewhere-backups'
    outside.mkdir()
    junction(env.backups, outside)
    with pytest.raises(WriterRefused, match='redirect'):
        commit(env)
    assert env.dest.read_bytes() == OLD
    assert list(outside.iterdir()) == []


def test_redirected_root_itself_is_allowed(env, tmp_path):
    link = tmp_path / 'RootLink'
    junction(link, env.root)
    rel = env.dest.relative_to(env.root)
    commit(env, root=link, destination=link / rel, dependencies=[Dependency(link / 'data' / 'PlayerProfiles'
                                                                            / 'Alice_28' / 'Equipment.lua', sha(DEP))],
           backup_dir=link / env.backups.relative_to(env.root))
    assert env.dest.read_bytes() == NEW


# ---- failure after writing began ---------------------------------------------------------------

def test_readback_mismatch_restores_preimage(env, monkeypatch):
    real = fw._HeldFile.replace

    def corrupt(self, data):
        real(self, data[:-5])
    monkeypatch.setattr(fw._HeldFile, 'replace', corrupt, raising=True)
    monkeypatch.setattr(fw._HeldFile, 'restore', lambda self, data: real(self, data), raising=False)
    with pytest.raises(WriteFailed) as caught:
        commit(env)
    assert caught.value.restored is True
    assert env.dest.read_bytes() == OLD
    assert caught.value.backup.read_bytes() == OLD
    assert journal_entries(env) == []


def test_verify_rejection_restores_preimage(env):
    with pytest.raises(WriteFailed, match='did not re-resolve') as caught:
        commit(env, verify=lambda data: False)
    assert caught.value.restored is True
    assert env.dest.read_bytes() == OLD
    assert journal_entries(env) == []


def test_write_error_restores_preimage(env, monkeypatch):
    real = fw._HeldFile.replace
    calls = []

    def fail_first(self, data):
        calls.append(data)
        if len(calls) == 1:
            real(self, data[:3])
            raise OSError('disk full')
        real(self, data)
    monkeypatch.setattr(fw._HeldFile, 'replace', fail_first)
    with pytest.raises(WriteFailed) as caught:
        commit(env)
    assert caught.value.restored is True
    assert env.dest.read_bytes() == OLD


def test_failed_restore_leaves_journal_for_recovery(env, monkeypatch):
    real = fw._HeldFile.replace

    def always_fail(self, data):
        real(self, data[:3])
        raise OSError('device gone')
    monkeypatch.setattr(fw._HeldFile, 'replace', always_fail)
    with pytest.raises(WriteFailed) as caught:
        commit(env)
    assert caught.value.restored is False
    assert caught.value.backup.read_bytes() == OLD
    assert len(journal_entries(env)) == 1
    monkeypatch.undo()
    choices = recover_pending(env.journal)
    assert len(choices) == 1 and choices[0].destination == env.dest


# ---- startup recovery --------------------------------------------------------------------------

def leave_journal(env, current):
    """A crash right after the journal entry was written: backup present, destination holds `current`."""
    env.backups.mkdir(parents=True, exist_ok=True)
    backup = env.backups / 'RDM.20261108T120000Z.lua'
    backup.write_bytes(OLD)
    env.dest.write_bytes(current)
    env.journal.mkdir(parents=True, exist_ok=True)
    entry = env.journal / 'abc.json'
    entry.write_text(json.dumps({'version': 1, 'root': str(env.root), 'destination': str(env.dest),
                                 'preimage_sha256': sha(OLD), 'backup': str(backup),
                                 'new_sha256': sha(NEW)}), encoding='utf-8')
    return backup


def test_recovery_clears_finished_write(env):
    leave_journal(env, NEW)
    assert recover_pending(env.journal) == []
    assert journal_entries(env) == [] and env.dest.read_bytes() == NEW


def test_recovery_clears_unwritten_transaction(env):
    leave_journal(env, OLD)
    assert recover_pending(env.journal) == []
    assert journal_entries(env) == [] and env.dest.read_bytes() == OLD


def test_recovery_offers_choice_for_anything_else(env):
    backup = leave_journal(env, NEW[:10])
    choices = recover_pending(env.journal)
    assert len(choices) == 1
    choice = choices[0]
    assert choice.destination == env.dest and choice.backup == backup
    assert choice.current == NEW[:10] and choice.backup_bytes == OLD
    assert choice.options == ('Restore backup', 'Keep current file')
    assert env.dest.read_bytes() == NEW[:10]
    assert len(journal_entries(env)) == 1


def test_recovery_restore_backup(env):
    leave_journal(env, b'someone else edited this')
    choice, = recover_pending(env.journal)
    resolve_recovery(choice, 'Restore backup')
    assert env.dest.read_bytes() == OLD
    assert journal_entries(env) == []


def test_recovery_keep_current_file(env):
    leave_journal(env, b'someone else edited this')
    choice, = recover_pending(env.journal)
    resolve_recovery(choice, 'Keep current file')
    assert env.dest.read_bytes() == b'someone else edited this'
    assert journal_entries(env) == []


def test_recovery_restore_refused_if_file_changed_after_choice(env):
    leave_journal(env, b'someone else edited this')
    choice, = recover_pending(env.journal)
    env.dest.write_bytes(b'and again')
    with pytest.raises(WriterRefused, match='changed'):
        resolve_recovery(choice, 'Restore backup')
    assert env.dest.read_bytes() == b'and again'
    assert len(journal_entries(env)) == 1


def test_recovery_with_missing_backup_offers_keep_only(env):
    backup = leave_journal(env, b'partial')
    backup.unlink()
    choice, = recover_pending(env.journal)
    assert choice.backup_bytes is None and choice.options == ('Keep current file',)
    with pytest.raises(WriterRefused):
        resolve_recovery(choice, 'Restore backup')


def test_recovery_with_missing_destination_offers_choice(env):
    leave_journal(env, NEW)
    env.dest.unlink()
    choice, = recover_pending(env.journal)
    assert choice.current is None
    resolve_recovery(choice, 'Restore backup')
    assert env.dest.read_bytes() == OLD


def test_unreadable_journal_entry_is_reported_not_deleted(env):
    env.journal.mkdir(parents=True)
    bad = env.journal / 'bad.json'
    bad.write_text('{not json', encoding='utf-8')
    choice, = recover_pending(env.journal)
    assert choice.destination is None and choice.options == ('Keep current file',)
    assert bad.exists()


def test_recovery_with_no_journal_dir(env):
    assert recover_pending(env.journal) == []


# ---- review 2026-11-15 --------------------------------------------------------------------------

def test_journal_that_cannot_be_removed_does_not_fail_a_finished_write(env, monkeypatch):
    real = fw.Path.unlink

    def locked(self, *args, **kwargs):
        if self.suffix == '.json':
            raise PermissionError(13, 'in use by a scanner')
        return real(self, *args, **kwargs)
    monkeypatch.setattr(fw.Path, 'unlink', locked)
    result = commit(env)
    assert env.dest.read_bytes() == NEW and result.backup.read_bytes() == OLD
    assert len(journal_entries(env)) == 1
    monkeypatch.undo()
    assert recover_pending(env.journal) == [] and journal_entries(env) == []


def test_recovery_restore_reports_a_folder_that_cannot_be_opened(env, monkeypatch):
    leave_journal(env, b'half written')
    choice = recover_pending(env.journal)[0]

    def gone(_root):
        raise OSError(None, 'The device is not ready', None, 21)
    monkeypatch.setattr(fw, '_root_final', gone)
    with pytest.raises(WriterRefused, match='Nothing was restored'):
        resolve_recovery(choice, fw.RESTORE)
    assert env.dest.read_bytes() == b'half written' and len(journal_entries(env)) == 1


def test_recovery_restore_reports_a_write_error(env, monkeypatch):
    leave_journal(env, b'half written')
    choice = recover_pending(env.journal)[0]

    def fail(self, data):
        raise OSError('device gone')
    monkeypatch.setattr(fw._HeldFile, 'replace', fail)
    with pytest.raises(WriteFailed, match="couldn't be restored"):
        resolve_recovery(choice, fw.RESTORE)
    assert len(journal_entries(env)) == 1


# ---- backup pruning (decision CLAUDE-20261129-02, B1) ------------------------------------------

def _fake_backups(e, count, stem='RDM', suffix='.lua'):
    e.backups.mkdir(parents=True, exist_ok=True)
    names = []
    for i in range(count):
        name = f'{stem}.202611{(i // 24) + 1:02d}T{i % 24:02d}0000Z{suffix}'
        (e.backups / name).write_bytes(b'old copy %d' % i)
        names.append(name)
    return names


def test_a_save_keeps_the_newest_20_backups_and_archives_the_rest(env):
    old = _fake_backups(env, 25)
    other = env.backups / 'Hotkeys.20261101T000000Z.lua'      # another file's backups are left alone
    other.write_bytes(b'x')
    stray = env.backups / 'notes.txt'
    stray.write_bytes(b'y')
    result = commit(env)
    kept = sorted(p.name for p in env.backups.glob('RDM.*.lua'))
    archived = sorted(p.name for p in (env.backups / 'archive').iterdir())
    assert len(kept) == fw.KEEP_BACKUPS
    assert result.backup.name in kept                           # the backup this save made is kept
    assert archived == sorted(old)[:6]                          # the six oldest moved, nothing deleted
    assert len(kept) + len(archived) == 26
    assert other.exists() and stray.exists()


def test_same_second_backups_sort_by_attempt_number(env):
    env.backups.mkdir(parents=True)
    for name in ['RDM.20261101T000000Z.lua', 'RDM.20261101T000000Z-2.lua', 'RDM.20261101T000000Z-10.lua']:
        (env.backups / name).write_bytes(b'z')
    moved = fw.prune_backups(env.root, env.backups, env.dest, env.journal, keep=1)
    assert sorted(p.name for p in moved) == ['RDM.20261101T000000Z-2.lua', 'RDM.20261101T000000Z.lua']


def test_pruning_never_moves_a_backup_a_journal_still_needs(env):
    names = _fake_backups(env, 3)
    env.journal.mkdir(parents=True)
    (env.journal / 'pending.json').write_text(json.dumps({'backup': str(env.backups / names[0])}))
    moved = fw.prune_backups(env.root, env.backups, env.dest, env.journal, keep=1)
    assert [p.name for p in moved] == [names[1]]
    assert (env.backups / names[0]).exists()


def test_pruning_never_overwrites_a_file_already_in_the_archive(env):
    names = _fake_backups(env, 2)
    (env.backups / 'archive').mkdir()
    (env.backups / 'archive' / names[0]).write_bytes(b'earlier archive')
    assert fw.prune_backups(env.root, env.backups, env.dest, env.journal, keep=1) == []
    assert (env.backups / names[0]).read_bytes() == b'old copy 0'
    assert (env.backups / 'archive' / names[0]).read_bytes() == b'earlier archive'
