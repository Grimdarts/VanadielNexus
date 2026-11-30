"""Regressions from Nova's batch 7 review of the hotkey writer (fixed after the review)."""
import pytest

from vanadiel_nexus.core.hotkeys import disable_bind, rebind, scan_all_hotkeys_and_conflicts


@pytest.fixture
def job_file(tmp_path):
    job = tmp_path / 'addons' / 'GearSwap' / 'data' / 'Waywatcher_RDM.lua'
    job.parent.mkdir(parents=True)
    return job


def lua_entries(windower):
    return [row for row in scan_all_hotkeys_and_conflicts(str(windower)) if row.get('gearswap')]


def test_long_string_does_not_hide_following_bind(job_file, tmp_path):
    job_file.write_text("local label = [=[-- marker]=]; send_command('bind ^f4 gs c Example')\n",
                        encoding='utf-8')
    assert [row['raw_key'] for row in lua_entries(tmp_path)] == ['^f4']


def test_multiline_comment_does_not_offer_its_bind_for_editing(job_file, tmp_path):
    job_file.write_text("--[=[\nsend_command('bind ^f3 gs c Disabled')\n]=]\n"
                        "send_command('bind ^f4 gs c Active')\n", encoding='utf-8')
    assert [row['raw_key'] for row in lua_entries(tmp_path)] == ['^f4']


def test_disable_declines_when_removing_call_would_break_lua_syntax(job_file, tmp_path):
    before = ("if send_command('bind ^f3 gs c First') then "
              "send_command('bind ^f4 gs c Second') end\n").encode()
    job_file.write_bytes(before)
    first = next(row for row in lua_entries(tmp_path) if row['raw_key'] == '^f3')
    assert not disable_bind(first)
    assert job_file.read_bytes() == before


def test_disable_keeps_log_string_and_the_other_bind(job_file, tmp_path):
    before = ("local example = \"send_command('bind ^f3 gs c Example')\"; "
              "send_command('bind ^f3 gs c First'); send_command('bind ^f4 gs c Second')\n")
    job_file.write_bytes(before.encode())
    first = next(row for row in lua_entries(tmp_path) if row['action'] == 'gs c First')
    assert disable_bind(first)
    assert job_file.read_text(encoding='utf-8').startswith(before.split(';')[0] + ';')
    assert [row['raw_key'] for row in lua_entries(tmp_path)] == ['^f4']


def test_rebind_edits_bind_and_preserves_preceding_unbind(job_file, tmp_path):
    job_file.write_bytes(b"send_command('unbind ^f3 '); send_command('bind ^f3 gs c First')\n")
    row = next(row for row in lua_entries(tmp_path) if row['action'] == 'gs c First')
    assert rebind(row, 'CTRL+F5')
    assert job_file.read_bytes() == b"send_command('unbind ^f3 '); send_command('bind ^f5 gs c First')\n"


def test_disable_leaves_bind_with_computed_key_on_same_line(job_file, tmp_path):
    dynamic = "local key = '^f3'; send_command('bind ' .. key .. ' gs c First');"
    before = dynamic + " send_command('bind ^f4 gs c Second')\n"
    job_file.write_bytes(before.encode())
    second, = lua_entries(tmp_path)
    assert second['raw_key'] == '^f4'
    assert disable_bind(second)
    assert job_file.read_text(encoding='utf-8').startswith(dynamic)
    assert lua_entries(tmp_path) == []


def test_archive_lua_backups_do_not_appear_as_editable_hotkeys(job_file, tmp_path):
    archive = job_file.parent / 'PlayerProfiles' / 'Waywatcher_28' / '.backups' / 'archive'
    archive.mkdir(parents=True)
    (archive / 'RDM.20261129T000000Z.lua').write_text("send_command('bind ^f3 gs c Archived')\n",
                                                     encoding='utf-8')
    assert lua_entries(tmp_path) == []
