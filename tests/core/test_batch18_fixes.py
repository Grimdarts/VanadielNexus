"""Claude's batch 18 fixes: Apply re-checks a moved line's file, Keep here keeps the stack in order, and two
edits in one second don't overwrite the first backup."""

import time

from tests.core.test_batch8_review import binds, job  # noqa: F401
from tests.core.test_batch14_review import _assignable_page, _stage
from tests.core.test_batch15_review import _capture_nexus_save
from vanadiel_nexus.core import hotkey_profile as hp, hotkeys, windower


CURE = b"send_command('bind ^e input /ma Cure <t>')\n"
DIA = b"send_command('bind ^r input /ma Dia <t>')\n"


def _page():
    return _assignable_page(hp.HotkeyEntry('item', ('Echo Drops', '<me>')))


def test_backup_never_overwrites_one_made_the_same_second(tmp_path, monkeypatch):
    path = tmp_path / 'init.txt'
    path.write_bytes(b'first\n')
    monkeypatch.setattr(time, 'strftime', lambda *_a: '20261130-120000')
    one = windower.backup_file(str(path))
    path.write_bytes(b'second\n')
    two = windower.backup_file(str(path))
    assert one != two
    assert open(one, 'rb').read() == b'first\n' and open(two, 'rb').read() == b'second\n'


def test_two_moves_in_one_file_keep_the_pristine_backup(job, tmp_path, monkeypatch):
    source = CURE + DIA
    job.write_bytes(source)
    page = _page()
    rows = binds(tmp_path)
    page.entries = rows
    for row in rows:
        _stage(page, row)
    monkeypatch.setattr(time, 'strftime', lambda *_a: '20261130-120000')
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    page.rescan = lambda: None
    page.apply()
    assert len(commits) == 1
    assert binds(tmp_path) == []                       # both turned off: the second edit saw the first's file
    backups = sorted(job.parent.glob(job.name + '.*.bak'))
    assert len(backups) == 2 and source in [b.read_bytes() for b in backups]


def test_edit_between_check_and_write_turns_nothing_off(job, tmp_path):
    job.write_bytes(CURE)
    (row,) = binds(tmp_path)
    job.write_bytes(CURE + CURE)                       # same line 1, but the file isn't what was checked
    assert not hotkeys.disable_bind(row, expect_digest=row['source_digest'])
    assert job.read_bytes() == CURE + CURE
    assert hotkeys.disable_bind(row, expect_digest=hotkeys.source_digest_now(str(job)))


def test_direct_apply_refuses_a_shifted_line_until_a_refresh(job, tmp_path, monkeypatch):
    job.write_bytes(CURE)
    page = _page()
    (row,) = binds(tmp_path)
    page.entries = [row]
    _stage(page, row)
    job.write_bytes(b'-- a note on top\n' + CURE)     # line 1 no longer holds the bind at all
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    page.rescan = lambda: None
    page.apply()
    assert commits == [] and job.read_bytes() == b'-- a note on top\n' + CURE
    assert page.shown[-1][0] == 'Hotkeys not saved' and not page._pending


def test_refresh_then_apply_follows_a_shifted_unique_line(job, tmp_path, monkeypatch):
    job.write_bytes(CURE)
    page = _page()
    (row,) = binds(tmp_path)
    page.entries = [row]
    _stage(page, row)
    job.write_bytes(b'-- a note on top\n' + CURE)
    page._scan_done(binds(tmp_path))
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    page.rescan = lambda: None
    page.apply()
    assert len(commits) == 1
    assert job.read_bytes().splitlines()[0] == b'-- a note on top'
    assert binds(tmp_path) == []


def test_direct_apply_with_pasted_copy_explains_and_saves_nothing(job, tmp_path, monkeypatch):
    job.write_bytes(CURE)
    page = _page()
    (row,) = binds(tmp_path)
    page.entries = [row]
    _stage(page, row)
    job.write_bytes(CURE + CURE)
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    page.apply()
    assert commits == [] and job.read_bytes() == CURE + CURE
    assert page.shown and "can't be sure which line" in page.shown[-1][1]
    assert page._doc.same_bindings(page._saved)
