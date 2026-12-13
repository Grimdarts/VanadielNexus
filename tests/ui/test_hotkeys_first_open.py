"""Measure the first Hotkeys scan and each source tab's first draw."""

from collections import Counter
from dataclasses import replace
from functools import wraps
from pathlib import Path
from time import perf_counter

import pytest
from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QWidget

from tests.conftest import dispose_qobject
from tests.ui.test_hotkeys_page import _make_ctx, _reader
from tests.ui.test_hotkeys_redraw_reads import source_page  # noqa: F401
from vanadiel_nexus.core import controls_edit, hotkey_profile as hp, hotkey_sources as hs, hotkeys
from vanadiel_nexus.ui.pages.hotkeys import ActionRow, BindRow, CaptureButton, HotkeysPage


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
    ('Game', 112),
    ('Windower & addons', 101),
    ('Job files', 256),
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



def test_first_hotkeys_refresh_and_addon_filter_cost(qapp, tmp_path, monkeypatch):
    ctx, _ = _make_ctx(tmp_path, monkeypatch)
    page = HotkeysPage(ctx, reader=_reader)
    try:
        root = Path(ctx.windower_dir)
        _write_windower_tree(root)
        times, calls = Counter(), Counter()
        for owner, name in (
            (controls_edit, 'discover_profiles'),
            (hp, 'read_profile_hotkeys'),
            (HotkeysPage, '_profile_picked'),
            (HotkeysPage, '_rebuild'),
            (HotkeysPage, '_search_changed'),
            (HotkeysPage, '_paint_keyboard'),
            (ActionRow, '__init__'),
            (ActionRow, 'fill'),
        ):
            _measure(monkeypatch, owner, name, times, calls)
        original_capture_visibility = CaptureButton.setVisible

        def measure_capture_visibility(button, visible):
            parent = 'parented' if button.parentWidget() is not None else 'parentless'
            name = f'CaptureButton.setVisible ({parent})'
            start = perf_counter()
            try:
                return original_capture_visibility(button, visible)
            finally:
                times[name] += perf_counter() - start
                calls[name] += 1

        monkeypatch.setattr(CaptureButton, 'setVisible', measure_capture_visibility)
        scan_requests = []

        def request_scan():
            page._scanned = True
            scan_requests.append(root)

        monkeypatch.setattr(page, 'rescan', request_scan)
        start = perf_counter()
        page.on_shown()
        refresh = perf_counter() - start
        _print_phase('First synchronous on_shown refresh', refresh, times, calls)
        assert scan_requests == [root] and page.editable() and page._rows
        assert calls['_profile_picked'] == calls['_rebuild'] == 1

        rows = hotkeys.scan_all_hotkeys_and_conflicts(str(root))
        times.clear()
        calls.clear()
        start = perf_counter()
        page._scan_done(rows)
        _print_phase('First scan delivery only', perf_counter() - start, times, calls)

        times.clear()
        calls.clear()
        original_visible = QWidget.setVisible

        def measured_visible(widget, visible):
            name = f'{type(widget).__name__}.setVisible'
            start = perf_counter()
            try:
                return original_visible(widget, visible)
            finally:
                times[name] += perf_counter() - start
                calls[name] += 1

        original_filter = page._filter_sources

        def filter_with_visibility_timing():
            with monkeypatch.context() as scope:
                scope.setattr(QWidget, 'setVisible', measured_visible)
                original_filter()

        monkeypatch.setattr(page, '_filter_sources', filter_with_visibility_timing)
        _measure(monkeypatch, page, '_filter_sources', times, calls)
        _measure(monkeypatch, BindRow, 'search_text', times, calls)
        page.tab_buttons['Windower & addons'].setChecked(True)
        page.views.setCurrentIndex(1)
        page._rebuild_sources()
        _print_phase('Windower & addons first filter', times['_filter_sources'], times, calls,
                     f' ({len(page._bind_rows)} rows)')
        assert len(page._bind_rows) == 101 and calls['_filter_sources'] == 1
        assert calls['search_text'] == 0

        times.clear()
        calls.clear()
        # Drive the real search signal for a representative nonempty query.
        page.search.setText('cure')
        _print_phase('Windower & addons search filter', times['_filter_sources'], times, calls)
        assert calls['_filter_sources'] == 1
        assert calls['search_text'] == 101
        assert sum(not row.isHidden() for row in page._bind_rows) == 100
    finally:
        dispose_qobject(page)
        dispose_qobject(ctx)


class _PaintClock(QObject):
    def __init__(self):
        super().__init__()
        self.at = None

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Paint and self.at is None:
            self.at = perf_counter()
        return False


def test_visible_job_files_first_draw_through_paint(first_open_page, qapp, qtbot):
    """The first Job files rows paint within a second of the tab click; the rest follow without a click."""
    if qapp.platformName() != 'windows':
        pytest.skip('Measures layout and paint on the native Windows Qt platform')
    page, _, _ = first_open_page
    page.resize(1240, 850)
    page.show()
    qapp.processEvents()
    clock = _PaintClock()

    real_rebuild = page._rebuild_sources

    def rebuild_and_watch():
        real_rebuild()
        if page._bind_rows:
            page._bind_rows[0].installEventFilter(clock)

    page._rebuild_sources = rebuild_and_watch
    start = perf_counter()
    page.tab_buttons['Job files'].click()
    qtbot.waitUntil(lambda: clock.at is not None, timeout=5000)
    elapsed = clock.at - start
    print(f'Job files first row painted: {elapsed:.3f}s')

    assert page.views.currentIndex() == 1
    assert len(page._bind_rows) == 256
    assert page.count.text() == '256 keys shown'
    qtbot.waitUntil(lambda: all(row.isVisible() for row in page._bind_rows), timeout=10000)
    assert page.sources_settled()
    if elapsed > 1.0:
        raise JobFilesFirstDrawBudgetExceeded(f'{elapsed:.3f}s > 1.0s from the tab click to the first row painted')
