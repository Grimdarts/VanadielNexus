
"""Report-only regressions and controls for the batch 8 writer review."""
import io
import json
import os

import pytest

from tests.core.test_framework_writer import NEW, NOW, OLD, _fake_backups, env, sha  # noqa: F401
from vanadiel_nexus.core import framework_writer as fw
from vanadiel_nexus.core.hotkeys import (
    _line_starts, disable_bind, rebind, scan_all_hotkeys_and_conflicts,
)


@pytest.fixture
def lua():
    return pytest.importorskip('lupa.luajit21').LuaRuntime()


@pytest.fixture
def job(tmp_path):
    path = tmp_path / 'addons' / 'GearSwap' / 'data' / 'Adventurer_RDM.lua'
    path.parent.mkdir(parents=True)
    return path


def binds(tmp_path):
    return [row for row in scan_all_hotkeys_and_conflicts(str(tmp_path)) if row.get('gearswap')]


@pytest.mark.parametrize('eol', ['\n', '\r\n', '\r'])
def test_line_numbers_match_readlines_and_rebind_preserves_eol(job, tmp_path, lua, eol):
    source = eol.join([
        '--[==[ nested-looking [=[ text ]=] and [[ text ]]',
        "send_command('bind ^f2 Commented')",
        ']==]',
        'local t, a, b = {}, {}, {1}',
        'local x, y = t[ [[x]] ], a[b[1]]',
        "send_command('bind ^f3 Active')",
        '--[==[ unfinished comment',
        "send_command('bind ^f5 Hidden')",
    ])
    # LuaJIT rejects the unfinished comment, so validate the well-formed prefix separately.
    assert lua.compile(source.split('--[==[ unfinished')[0])
    with pytest.raises(lua_error()):
        lua.compile(source)
    lines = io.StringIO(source, newline='').readlines()
    assert _line_starts(source) == [sum(map(len, lines[:i])) for i in range(len(lines))]
    job.write_bytes(source.encode())
    row, = binds(tmp_path)
    assert (row['raw_key'], row['line_num']) == ('^f3', 6)
    assert rebind(row, 'CTRL+F4')
    assert job.read_bytes() == source.replace('^f3 Active', '^f4 Active').encode()


def lua_error():
    return pytest.importorskip('lupa.luajit21').LuaSyntaxError


@pytest.mark.parametrize('escape', [
    pytest.param('\\\n', id='escaped-LF'),
    pytest.param('\\\r', id='escaped-CR'),
    pytest.param('\\\r\n', id='escaped-CRLF',
                 marks=pytest.mark.xfail(strict=True, raises=AssertionError,
                                         reason='Lexer consumes only the CR of an escaped CRLF.')),
    pytest.param('\\z\n', id='z-whitespace',
                 marks=pytest.mark.xfail(strict=True, raises=AssertionError,
                                         reason='Lexer treats whitespace after a LuaJIT z escape as code.')),
])
def test_continued_string_does_not_offer_a_nested_example(job, tmp_path, lua, escape):
    source = f"""local sample = "sample{escape}   'bind ^f2 Sample'"
send_command('bind ^f3 Active')
"""
    assert lua.compile(source)
    job.write_bytes(source.encode())
    assert [row['raw_key'] for row in binds(tmp_path)] == ['^f3']


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason='An unfinished short quote is offered as a complete bind string.')
def test_unfinished_quote_is_not_a_bind(job, tmp_path):
    job.write_bytes(b"send_command('bind ^f2 Unfinished\nsend_command('bind ^f3 Active')\n")
    assert [row['raw_key'] for row in binds(tmp_path)] == ['^f3']


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason='Line comment hides a trailing long-comment opener and leaves its body as code.')
def test_disable_keeps_trailing_multiline_comment(job, tmp_path, lua):
    source = b"send_command('bind ^f3 Active') --[=[\njust prose\n]=]\nlocal done = true\n"
    assert lua.compile(source.decode())
    job.write_bytes(source)
    row, = binds(tmp_path)
    assert disable_bind(row)
    rewritten = job.read_text(encoding='utf-8')
    try:
        lua.compile(rewritten)
    except lua_error() as error:
        raise AssertionError(str(error)) from error
    assert binds(tmp_path) == []


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason='Statement check treats a following independent do block as part of the call.')
def test_disable_standalone_call_before_do_block(job, tmp_path, lua):
    source = "send_command('bind ^f3 Active')\ndo return 42 end\n"
    assert lua.compile(source)
    job.write_bytes(source.encode())
    row, = binds(tmp_path)
    assert disable_bind(row)
    assert lua.execute(job.read_text(encoding='utf-8')) == 42


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason='Lua decimal escape in a live bind key is scanned as literal digits.')
def test_decimal_escape_in_live_bind_key(job, tmp_path, lua):
    source = r"send_command('bind \094f3 Active')"
    assert lua.eval(r"'bind \094f3 Active'") == 'bind ^f3 Active'
    assert lua.compile(source)
    job.write_bytes(source.encode())
    row, = binds(tmp_path)
    assert row['raw_key'] == '^f3'


def prune(env):
    return fw.prune_backups(env.root, env.backups, env.dest, env.journal, keep=1)


def write_entry(env, name, content):
    env.journal.mkdir(parents=True, exist_ok=True)
    (env.journal / name).write_text(json.dumps(content), encoding='utf-8')


@pytest.mark.skipif(os.name != 'nt', reason='Tests Windows backup path matching.')
def test_prune_honors_case_and_dotdot_in_last_of_many_journals(env):
    case, dotdot, movable, newest = _fake_backups(env, 4)
    backups = [str(env.backups / f'Other.{i}.lua') for i in range(512)]
    backups.extend((str(env.backups / case).swapcase(),
                    str(env.backups / '..' / env.backups.name / dotdot)))
    for index, backup in enumerate(backups):
        write_entry(env, f'{index:04d}.json', {
            'version': fw.JOURNAL_VERSION,
            'root': str(env.root),
            'destination': str(env.dest),
            'preimage_sha256': sha(OLD),
            'backup': backup,
            'new_sha256': sha(NEW),
            'created': NOW.isoformat(),
        })
    assert prune(env) == [env.backups / 'archive' / movable]
    assert all((env.backups / name).is_file() for name in (case, dotdot, newest))


@pytest.mark.skipif(os.name != 'nt', reason='Tests Windows backup archival.')
@pytest.mark.parametrize('malformed', [{'files': []}, {'files': [{}]}, {'backup': ''}])
@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason='Invalid journal with no backup reference does not stop pruning.')
def test_prune_fails_closed_on_journal_missing_backup(env, malformed):
    old, _newest = _fake_backups(env, 2)
    write_entry(env, 'pending.json', malformed)
    assert prune(env) == []
    assert (env.backups / old).is_file()


@pytest.mark.skipif(os.name != 'nt', reason='Tests Windows backup archival.')
def test_prune_preserves_existing_archive_name_from_another_sweep(env):
    collision, movable, newest = _fake_backups(env, 3)
    archive = env.backups / 'archive'
    archive.mkdir()
    archived = archive / collision
    archived.write_bytes(b'previous archive copy')
    assert prune(env) == [archive / movable]
    assert archived.read_bytes() == b'previous archive copy'
    assert (env.backups / collision).read_bytes() == b'old copy 0'
    assert (env.backups / newest).is_file()
