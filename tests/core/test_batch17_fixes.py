"""Claude's batch 17 fixes: a Move tells identical binds apart by their whole line, and is undone when it can't."""

from tests.core.test_batch8_review import binds, job  # noqa: F401
from tests.core.test_batch14_review import _assignable_page, _stage
from tests.core.test_batch15_review import _capture_nexus_save
from vanadiel_nexus.core import hotkey_profile as hp, hotkey_sources as hs


CURE = b"send_command('bind ^e input /ma Cure <t>')\n"


def _page():
    return _assignable_page(hp.HotkeyEntry('item', ('Echo Drops', '<me>')))


def test_rows_carry_their_whole_line(job, tmp_path):
    job.write_bytes(b'-- top\r\n' + CURE.replace(b'\n', b' -- note\r\n'))
    (row,) = binds(tmp_path)
    assert row['line_text'] == "send_command('bind ^e input /ma Cure <t>') -- note"


def test_identical_lines_one_staged_shift_is_undone_visibly(job, tmp_path, monkeypatch):
    job.write_bytes(CURE + CURE)
    page = _page()
    _, selected = binds(tmp_path)
    _stage(page, selected)
    said = []
    page.status = said.append
    job.write_bytes(b'-- inserted\n' + CURE + CURE)
    page._scan_done(binds(tmp_path))
    assert page._pending == {}
    assert page._doc.same_bindings(page._saved)
    assert said and 'undone' in said[-1]
    _capture_nexus_save(page, tmp_path, monkeypatch)
    page.apply()
    assert job.read_bytes() == b'-- inserted\n' + CURE + CURE


def test_unselected_line_still_in_place_keeps_its_line(job, tmp_path):
    """Delete the selected (second) of two identical lines: the first, unchanged at line 1, is not taken."""
    job.write_bytes(CURE + CURE)
    page = _page()
    rows = binds(tmp_path)
    page.entries = rows
    _stage(page, rows[1])
    job.write_bytes(CURE)
    page._scan_done(binds(tmp_path))
    assert page._pending == {}
    assert page._doc.same_bindings(page._saved)


def test_edited_line_text_undoes_the_move(job, tmp_path):
    job.write_bytes(b'-- top\n' + CURE)
    page = _page()
    (row,) = binds(tmp_path)
    _stage(page, row)
    job.write_bytes(b'-- top\n' + CURE.replace(b'\n', b' -- edited\n'))
    page._scan_done(binds(tmp_path))
    assert page._pending == {}


def test_unchanged_rescan_keeps_the_move(job, tmp_path):
    job.write_bytes(CURE + CURE)
    page = _page()
    _, selected = binds(tmp_path)
    _stage(page, selected)
    page._scan_done(binds(tmp_path))
    assert list(page._pending) == [hs.entry_id(selected)]
