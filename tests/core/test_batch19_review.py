"""Synthetic checks for Hotkeys Apply identity, rescans, and Keep it here."""

from types import SimpleNamespace

import pytest

from tests.core.test_batch8_review import binds, job  # noqa: F401
from tests.core.test_batch10_review import lua_bytes  # noqa: F401
from tests.core.test_batch13_review import run_with_trace
from tests.core.test_batch14_review import _assignable_page, _stage
from tests.core.test_batch15_review import _capture_nexus_save, _change
from tests.core.test_batch18_review import ORIGINAL, _script_rows, _stage_row, _write_script
from vanadiel_nexus.core import hotkey_profile as hp, hotkey_sources as hs, hotkeys, windower


CURE = b"send_command('bind ^e input /ma Cure <t>')\n"
DIA = b"send_command('bind ^r input /ma Dia <t>')\n"


def _stage_all(page, rows):
    page.entries = rows
    for row in rows:
        _stage(page, row)


def test_apply_keeps_second_edit_after_nexus_save_plan(job, tmp_path, monkeypatch, lua_bytes):
    job.write_bytes(CURE)
    page = _assignable_page(ORIGINAL)
    _stage_row(page, binds(tmp_path), 0)
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    plan_save = hp.plan_hotkeys_save
    status = []
    page.status = status.append
    # The first edit keeps the unique bind identifiable, so Apply scans and proceeds.
    job.write_bytes(CURE + b'-- comment added before Apply\n')
    changed = CURE + job.read_bytes()

    def edit_after_plan(*args, **kwargs):
        plan = plan_save(*args, **kwargs)
        job.write_bytes(changed)
        return plan

    monkeypatch.setattr(hp, 'plan_hotkeys_save', edit_after_plan)
    page.apply()

    assert len(commits) == 1
    assert job.read_bytes() == changed
    assert run_with_trace(lua_bytes, changed)[0] == [b'bind ^e input /ma Cure <t>'] * 2
    assert "Couldn't turn off Ctrl+E" in status[-1]
    assert not list(job.parent.glob(job.name + '.*.bak'))


@pytest.mark.xfail(strict=True, reason="The write guard checks a different read from the source editor")
def test_apply_rejects_edit_between_write_digest_and_source_read(job, tmp_path, monkeypatch, lua_bytes):
    job.write_bytes(CURE)
    page = _assignable_page(ORIGINAL)
    _stage_row(page, binds(tmp_path), 0)
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    digest_now = hotkeys.source_digest_now
    reads = []

    def replace_after_guard_read(path):
        digest = digest_now(path)
        reads.append(digest)
        if len(reads) == 2:  # Apply checked once, and the source write is checking again.
            job.write_bytes(CURE * 2)
        return digest

    monkeypatch.setattr(hotkeys, 'source_digest_now', replace_after_guard_read)
    page.apply()

    assert len(commits) == 1 and len(reads) >= 2
    assert job.read_bytes() == CURE * 2
    assert run_with_trace(lua_bytes, job.read_bytes())[0] == [b'bind ^e input /ma Cure <t>'] * 2


@pytest.mark.xfail(strict=True, reason="Apply trusts foreign bytes read after its first source edit as its own output")
def test_apply_does_not_adopt_an_edit_between_its_two_writes(job, tmp_path, monkeypatch, lua_bytes):
    job.write_bytes(CURE + DIA)
    page = _assignable_page(ORIGINAL)
    _stage_all(page, binds(tmp_path))
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    disable = hotkeys.disable_bind
    externally_edited = []

    def edit_after_disable(entry, **kwargs):
        result = disable(entry, **kwargs)
        if result and entry['raw_key'] == '^e':
            lines = job.read_bytes().splitlines(keepends=True)
            lines.insert(1, DIA)
            externally_edited.append(b''.join(lines))
            job.write_bytes(externally_edited[0])
        return result

    monkeypatch.setattr(hotkeys, 'disable_bind', edit_after_disable)
    page.apply()

    assert len(commits) == 1 and len(externally_edited) == 1
    assert run_with_trace(lua_bytes, externally_edited[0])[0] == [b'bind ^r input /ma Dia <t>'] * 2
    assert job.read_bytes() == externally_edited[0]


def test_apply_second_move_below_a_multiline_comment(job, tmp_path, monkeypatch, lua_bytes):
    first = b"send_command(\n 'bind ^e input /ma Cure <t>')\n"
    source = b"mark('before'); " + first + DIA + b"mark('after')\n"
    job.write_bytes(source)
    page = _assignable_page(ORIGINAL)
    _stage_all(page, binds(tmp_path))
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    page.apply()

    assert len(commits) == 1
    edited = job.read_bytes()
    assert len(edited.splitlines()) == len(source.splitlines())
    assert b'--[=[' in edited and b']=]' in edited
    assert run_with_trace(lua_bytes, edited) == ([], [b'before', b'after'])
    assert not binds(tmp_path)


def test_apply_unrelated_file_edit_does_not_rescan_before_saving(job, tmp_path, monkeypatch, lua_bytes):
    job.write_bytes(CURE)
    other = tmp_path / 'scripts' / 'init.txt'
    source = b'bind ^r input /ma Dia <t>\n'
    _write_script(tmp_path, source)
    page = _assignable_page(ORIGINAL)
    _stage_row(page, binds(tmp_path), 0)
    changed = b'// unrelated edit\n' + source
    other.write_bytes(changed)
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)

    with monkeypatch.context() as patch:
        def unexpected_scan(*_args):
            pytest.fail('Apply synchronously scanned for a change in an unrelated file')
        patch.setattr(hotkeys, 'scan_all_hotkeys_and_conflicts', unexpected_scan)
        page.apply()

    assert len(commits) == 1
    assert other.read_bytes() == changed
    assert run_with_trace(lua_bytes, job.read_bytes())[0] == []


def test_synthetic_row_without_digest_can_bypass_identity_check(job, tmp_path, monkeypatch):
    job.write_bytes(CURE)
    (row,) = binds(tmp_path)
    assert row.pop('source_digest') is not None
    page = _assignable_page(ORIGINAL)
    _stage_row(page, [row], 0)
    job.write_bytes(CURE * 2)
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    page.apply()
    # Only an injected row can take this compatibility path.
    assert len(commits) == 1
    assert job.read_bytes().splitlines()[-1] == CURE.rstrip()
    assert len(binds(tmp_path)) == 1


def test_deleted_twin_cancels_once_then_restaged_unique_bind_follows(job, tmp_path):
    job.write_bytes(CURE * 2)
    page = _assignable_page(ORIGINAL)
    _stage_row(page, binds(tmp_path), 1)
    assert next(iter(page._pending.values()))[0]['twin']

    job.write_bytes(CURE)
    page._scan_done(binds(tmp_path))
    assert not page._pending and page._doc.same_bindings(page._saved)

    _stage(page, page.entries[0])
    assert not next(iter(page._pending.values()))[0]['twin']
    for count in (1, 2):
        job.write_bytes(b'-- shift\n' * count + CURE)
        (fresh,) = binds(tmp_path)
        page._scan_done([fresh])
        assert list(page._pending) == [hs.entry_id(fresh)]


@pytest.mark.xfail(strict=True, reason="An injected pre-scan row without peers can follow its surviving twin")
def test_staged_row_without_scan_peers_does_not_follow_deleted_twin(job, tmp_path):
    job.write_bytes(CURE * 2)
    page = _assignable_page(ORIGINAL)
    _, selected = binds(tmp_path)
    page.entries = []
    _stage(page, selected)
    job.write_bytes(CURE)
    page._scan_done(binds(tmp_path))

    assert not page._pending
    assert page._doc.same_bindings(page._saved)


@pytest.mark.xfail(strict=True, reason="A scan during confirmation can replace the rows used to record twin evidence")
def test_move_confirmation_preserves_evidence_from_the_displayed_row(job, tmp_path, monkeypatch, lua_bytes):
    job.write_bytes(CURE * 2)
    page = _assignable_page(ORIGINAL)
    selected, remaining = binds(tmp_path)
    page.entries = [selected, remaining]

    def confirm_after_scan(*_args):
        # The selected first bind was deleted, leaving its identical peer on line one.
        job.write_bytes(CURE)
        page._scan_done(binds(tmp_path))
        return True

    page.confirm = confirm_after_scan
    page.move_to_nexus(selected)
    commits = _capture_nexus_save(page, tmp_path, monkeypatch)
    page.apply()

    assert not commits
    assert job.read_bytes() == CURE
    assert run_with_trace(lua_bytes, CURE)[0] == [b'bind ^e input /ma Cure <t>']


@pytest.mark.parametrize('trailing_spaces', [b'', b'   '], ids=['exact', 'trailing-spaces'])
def test_follow_refuses_two_new_matching_lines(job, tmp_path, trailing_spaces):
    job.write_bytes(CURE)
    page = _assignable_page(ORIGINAL)
    _stage_row(page, binds(tmp_path), 0)
    job.write_bytes(b'-- shift\n' + CURE + CURE.rstrip(b'\n') + trailing_spaces + b'\n')
    assert len(binds(tmp_path)) == 2
    page._scan_done(binds(tmp_path))

    assert not page._pending
    assert page._doc.same_bindings(page._saved)


def test_long_string_internal_trailing_spaces_are_part_of_action(job, tmp_path, lua_bytes):
    call = b"send_command([=[bind ^e input /echo first%s\nsecond]=])\n"
    old, spaced = call % b'', call % b'   '
    job.write_bytes(old + spaced)
    before = binds(tmp_path)
    assert len(before) == 2
    assert before[0]['line_text'].rstrip() == before[1]['line_text'].rstrip()
    assert before[0]['action'] != before[1]['action']
    assert not hs.same_bind_moved(*before)
    assert run_with_trace(lua_bytes, old + spaced)[0] == [
        b'bind ^e input /echo first\nsecond', b'bind ^e input /echo first   \nsecond',
    ]
    job.write_bytes(b'-- shift\n' + spaced + old)
    fresh = binds(tmp_path)
    assert hs.same_bind_moved(before[0], fresh[1])
    assert hs.same_bind_moved(before[1], fresh[0])


@pytest.mark.parametrize('order', [
    pytest.param((3, 1, 0, 2), marks=pytest.mark.xfail(
        strict=True, reason="Canceling both relocations first strands the base on the vacant original key")),
    pytest.param((1, 2, 3, 0), marks=pytest.mark.xfail(
        strict=True, reason="Canceling the last relocation before the oldest move leaves the base unrestored")),
    (0, 3, 2, 1),
])
def test_keep_here_four_moves_two_relocations(tmp_path, order):
    _write_script(tmp_path, b''.join(
        b'bind ^e input /ma ' + spell + b' <t>\n'
        for spell in (b'Cure', b'Dia', b'Haste', b'Protect')
    ))
    rows = _script_rows(tmp_path)
    page = _assignable_page(ORIGINAL)
    page.entries = rows
    destinations = ('^%e', '^%r', '^%e', '^%t')
    for row, destination in zip(rows, destinations):
        _stage(page, row)
        if destination != '^%e':
            _change(page, '^%e', destination)
    assert page._moves_at() == {hs.entry_id(rows[1]): '^%r', hs.entry_id(rows[3]): '^%t'}

    for i in order:
        page.keep_here(rows[i])
    assert not page._pending and not page._moves_at()
    assert page._doc.same_bindings(page._saved)

def test_keep_here_after_relocating_back_to_original_chord(tmp_path):
    _write_script(tmp_path, b'bind ^e input /ma Cure <t>\nbind ^e input /ma Dia <t>\n')
    page = _assignable_page(ORIGINAL)
    rows = _script_rows(tmp_path)
    _stage_all(page, rows)
    _change(page, '^%e', '^%r')
    _change(page, '^%r', '^%e')

    page.keep_here(rows[0])
    assert page._doc.shared == {'^%e': hs.plan_move(rows[1])[0].entry}
    page.keep_here(rows[1])
    assert page._doc.same_bindings(page._saved)


def test_keep_here_preserves_player_edit_and_base_on_another_key(tmp_path):
    _write_script(tmp_path, b'bind ^e input /ma Cure <t>\nbind ^e input /ma Dia <t>\n'
                  b'bind ^e input /ma Haste <t>\n')
    page = _assignable_page(ORIGINAL)
    rows = _script_rows(tmp_path)
    _stage_all(page, rows)
    _change(page, '^%e', '^%r')
    page.keep_here(rows[0])
    player = hp.HotkeyEntry('ma', ('Protect', '<t>'))
    assert page.assign(hp.describe(player), '^%e', job='')
    assert page.assign(hp.describe(ORIGINAL), '^%t', job='')

    page.keep_here(rows[1])
    assert page._doc.shared['^%e'] == player
    page.keep_here(rows[2])
    assert page._doc.shared == {'^%e': player, '^%t': ORIGINAL}


def test_keep_here_does_not_restore_base_on_original_key_if_reassigned(tmp_path):
    _write_script(tmp_path, b'bind ^e input /ma Cure <t>\n')
    page = _assignable_page(ORIGINAL)
    (row,) = _script_rows(tmp_path)
    _stage_row(page, [row], 0)
    assert page.assign(hp.describe(ORIGINAL), '^%t', job='')
    page.keep_here(row)
    assert page._doc.shared == {'^%t': ORIGINAL}


def test_keep_here_is_independent_across_jobs_at_same_chord(job, tmp_path):
    job.write_bytes(CURE)
    other = job.with_name('Adventurer_WHM.lua')
    other.write_bytes(CURE.replace(b'Cure', b'Dia'))
    page = _assignable_page(ORIGINAL)
    page._profile = SimpleNamespace(jobs=('RDM', 'WHM'), server='')
    rows = binds(tmp_path)
    _stage_all(page, rows)
    rdm, whm = (next(row for row in rows if name in row['source_file']) for name in ('RDM', 'WHM'))
    whm_action = hp.resolve(page._doc, 'WHM')['^%e'].entry

    page.keep_here(rdm)
    assert hp.resolve(page._doc, 'RDM')['^%e'].entry == ORIGINAL
    assert hp.resolve(page._doc, 'WHM')['^%e'].entry == whm_action
    page.keep_here(whm)
    assert page._doc.same_bindings(page._saved)


def test_keep_here_inherited_matching_key_stays_shared(job, tmp_path):
    job.write_bytes(CURE)
    (row,) = binds(tmp_path)
    plan, _ = hs.plan_move(row, ('RDM',))
    page = _assignable_page(plan.entry)
    _stage_row(page, [row], 0)
    assert page._doc.scope('RDM') == {} and len(page._pending) == 1
    assert hp.resolve(page._doc, 'RDM')['^%e'].entry == plan.entry
    page.keep_here(row)
    assert not page._pending and page._doc.same_bindings(page._saved)


def test_backups_skip_existing_suffix_and_keep_each_version(tmp_path, monkeypatch):
    path = tmp_path / 'init.txt'
    stamp = '20261130-120000'
    occupied = path.with_name(f'{path.name}.{stamp}-2.bak')
    occupied.write_bytes(b'pre-existing')
    monkeypatch.setattr(windower.time, 'strftime', lambda *_args: stamp)

    for number, suffix in enumerate(('', '-3', '-4', '-5', '-6')):
        source = f'version {number}\n'.encode()
        path.write_bytes(source)
        expected = path.with_name(f'{path.name}.{stamp}{suffix}.bak')
        assert windower.backup_file(str(path)) == str(expected)
        assert expected.read_bytes() == source
    assert occupied.read_bytes() == b'pre-existing'
    assert path.with_name(f'{path.name}.{stamp}.bak').read_bytes() == b'version 0\n'
