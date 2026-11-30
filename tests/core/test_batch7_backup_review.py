"""Regressions from Nova's batch 7 review of backup pruning (fixed after the review)."""
import json
import os

import pytest

from tests.core.test_framework_writer import OLD, NEW, _fake_backups, commit, env
from vanadiel_nexus.core import framework_writer as fw


pytestmark = pytest.mark.skipif(os.name != 'nt', reason='Exercises native Windows writer and backup archival.')


def test_unexpected_journal_shape_cannot_break_a_completed_save(env):
    _fake_backups(env, fw.KEEP_BACKUPS + 1)
    env.journal.mkdir(parents=True)
    malformed = env.journal / 'malformed.json'
    malformed.write_text('[]', encoding='utf-8')

    result = commit(env)

    assert env.dest.read_bytes() == NEW
    assert result.backup.read_bytes() == OLD
    assert malformed.read_text(encoding='utf-8') == '[]'


def test_unreadable_journal_protects_the_backup_it_names(env, monkeypatch):
    names = _fake_backups(env, 2)
    protected = env.backups / names[0]
    env.journal.mkdir(parents=True)
    entry = env.journal / 'pending.json'
    entry.write_text(json.dumps({'backup': str(protected)}), encoding='utf-8')
    read_text = fw.Path.read_text

    def locked(path, *args, **kwargs):
        if path == entry:
            raise PermissionError('journal temporarily locked')
        return read_text(path, *args, **kwargs)

    monkeypatch.setattr(fw.Path, 'read_text', locked)
    assert fw.prune_backups(env.root, env.backups, env.dest, env.journal, keep=1) == []
    assert protected.exists()


def test_same_second_saves_keep_twenty_newest_even_after_first_archive_move(env):
    before = OLD
    saved_preimages = []
    for count in range(fw.KEEP_BACKUPS + 2):
        after = f'-- save {count}'.encode()
        commit(env, expected_preimage=before, new_bytes=after)
        saved_preimages.append(before)
        before = after

    kept = {path.read_bytes() for path in env.backups.glob('RDM.*.lua')}
    archived = {path.read_bytes() for path in (env.backups / 'archive').glob('RDM.*.lua')}
    assert kept == set(saved_preimages[-fw.KEEP_BACKUPS:])
    assert archived == set(saved_preimages[:-fw.KEEP_BACKUPS])
