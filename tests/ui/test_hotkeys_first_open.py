"""Measure the first Hotkeys scan and each source tab's first draw."""

from collections import Counter
from dataclasses import replace
from functools import wraps
from pathlib import Path
from time import perf_counter

import pytest

from tests.conftest import dispose_qobject
from tests.ui.test_hotkeys_page import _make_ctx, _reader
from tests.ui.test_hotkeys_redraw_reads import source_page  # noqa: F401
from vanadiel_nexus.core import hotkey_sources as hs, hotkeys
from vanadiel_nexus.ui.pages.hotkeys import BindRow, HotkeysPage


JOBS = ('WAR', 'MNK', 'WHM', 'BLM', 'RDM', 'THF', 'PLD', 'DRK', 'BST', 'BRD',
        'RNG', 'SAM', 'NIN', 'DRG', 'SMN', 'BLU', 'COR', 'PUP', 'DNC', 'SCH')


def _write_windower_tree(root):
    script = root / 'scripts' / 'init.txt'
    script.parent.mkdir(exist_ok=True)
    script.write_text(''.join(
        f'// Macro key\nbind ^f{1 + i % 12} input /ma Cure <t>\n// End key\n'
        for i in range(100)
    ), encoding='utf-8')
    gearswap = root / 'addons' / 'GearSwap'
    libs = gearswap / 'libs'
    libs.mkdir(exist_ok=True)
    job_rows = "".join(f"send_command('bind !f{i} input /ma Dia <t>')\n" for i in range(1, 5))
    lib_rows = "".join(f"send_command('bind ^!f{i} input /ma Haste <me>')\n" for i in range(1, 5))
    for i in range(60):
        # Strings, braces and comments exercise the Lua scanner along with realistic bind lines.
        gear = ''.join(f'  {{name = "Test piece {n}", augments = {{"Accuracy+10"}}}}, -- slot\n'
                       for n in range(2994 if i % 5 == 0 else 94))
        filename = f'Adventurer{i // len(JOBS)}_{JOBS[i % len(JOBS)]}.lua'
        (gearswap / 'data' / filename).write_text(
            'local gear = {\n' + gear + '}\n' + job_rows, encoding='utf-8')
    for i in range(4):
        (libs / f'TestLib{i}.lua').write_text(lib_rows, encoding='utf-8')


def _measure(monkeypatch, owner, name, times, calls):
    original = getattr(owner, name)

    @wraps(original)
    def measured(*args, **kwargs):
        start = perf_counter()
        try:
            return original(*args, **kwargs)
        finally:
            times[name] += perf_counter() - start
            calls[name] += 1

    monkeypatch.setattr(owner, name, measured)


def _print_phase(label, elapsed, times, calls, count=''):
    detail = ', '.join(f'{name} {seconds:.3f}s/{calls[name]} calls' for name, seconds in times.items())
    print(f'{label}{count}: {elapsed:.3f}s wall ({detail})')


class JobFilesFirstDrawBudgetExceeded(AssertionError):
    """Distinguish a slow redraw from a functional regression in the same test."""


@pytest.fixture
def first_open_page(qapp, tmp_path, monkeypatch):
    ctx, _ = _make_ctx(tmp_path, monkeypatch)
    page = HotkeysPage(ctx, reader=_reader)
    try:
        root = Path(ctx.windower_dir)
        _write_windower_tree(root)
        times, calls = Counter(), Counter()
        _measure(monkeypatch, hotkeys, '_lua_lex', times, calls)
        _measure(monkeypatch, hotkeys, '_lua_binds', times, calls)
        _measure(monkeypatch, hs, 'plan_move', times, calls)
        _measure(monkeypatch, BindRow, '__init__', times, calls)
        _measure(monkeypatch, HotkeysPage, '_bind_notes', times, calls)
        _measure(monkeypatch, HotkeysPage, '_build_summary', times, calls)
        _measure(monkeypatch, HotkeysPage, '_filter_sources', times, calls)

        def scan_and_deliver():
            # Keep the real first-open scan and delivery, without worker scheduling.
            page._scanned = True
            start = perf_counter()
            rows = hotkeys.scan_all_hotkeys_and_conflicts(str(root))
            _print_phase('First scan', perf_counter() - start, times, calls, f' ({len(rows)} rows)')
            page._scan_done(rows)

        monkeypatch.setattr(page, 'rescan', scan_and_deliver)
        start = perf_counter()
        page.on_shown()
        print(f'First refresh through scan delivery: {perf_counter() - start:.3f}s wall')
        assert page.editable()
        # Model a player with every fixture job managed, so every job row checks Move eligibility.
        page._profile = replace(page._profile, jobs=JOBS)
        yield page, times, calls
    finally:
        dispose_qobject(page)
        dispose_qobject(ctx)


@pytest.mark.parametrize(('tab', 'expected_rows'), [
    ('Game', 12),
    ('Windower & addons', 101),
    pytest.param(
        'Job files', 256,
        marks=pytest.mark.xfail(strict=True, raises=JobFilesFirstDrawBudgetExceeded,
                                reason='First Job files redraw repeatedly parses Lua and exceeds 5 seconds.'),
    ),
])
def test_hotkeys_first_source_draw_on_large_windower(first_open_page, tab, expected_rows):
    page, times, calls = first_open_page
    times.clear()
    calls.clear()
    page.tab_buttons[tab].setChecked(True)
    start = perf_counter()
    page._rebuild_sources()
    elapsed = perf_counter() - start
    rows = len(page._bind_rows)
    _print_phase(f'First {tab} redraw', elapsed, times, calls, f' ({rows} rows)')
    assert rows == expected_rows
    assert calls['plan_move'] == calls['__init__'] == rows
    if tab == 'Job files' and elapsed > 5.0:
        raise JobFilesFirstDrawBudgetExceeded(f'{elapsed:.3f}s > 5.0s')


def test_source_redraw_after_lua_file_goes_missing(source_page):
    page, _, lua = source_page
    page.tab_buttons['Job files'].setChecked(True)
    page._rebuild_sources()
    lua.rename(lua.with_suffix('.old'))
    page._rebuild_sources()
    missing = [row for row in page._bind_rows if row.entry.get('source_file') == str(lua)]
    assert len(missing) == 50
    assert all(hs.plan_move(row.entry, page._profile.jobs)[0] is None for row in missing)
