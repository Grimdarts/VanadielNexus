"""File reads during Hotkeys redraw and the fresh recheck at Apply."""

import builtins
import os
from collections import Counter
from pathlib import Path
from time import perf_counter

import pytest

from tests.conftest import dispose_qobject
from tests.ui.test_hotkeys_page import _make_ctx, _reader
from vanadiel_nexus.core import hotkey_sources as hs, hotkeys
from vanadiel_nexus.ui.pages.hotkeys import HotkeysPage


@pytest.fixture
def source_page(qtbot, tmp_path, monkeypatch):
    ctx, _ = _make_ctx(tmp_path, monkeypatch)
    root = Path(ctx.windower_dir)
    script = root / 'scripts' / 'init.txt'
    script.parent.mkdir(exist_ok=True)
    script.write_text(''.join(
        f'// note\nbind ^f{1 + i % 12} input /ma Cure <t>\n// another note\n'
        for i in range(100)
    ), encoding='utf-8')
    lua = root / 'addons' / 'GearSwap' / 'data' / 'RDM.lua'
    lua.write_text(''.join(
        f"send_command('bind !f{1 + i % 12} input /ma Dia <t>')\n" for i in range(50)
    ), encoding='utf-8')
    page = HotkeysPage(ctx, reader=_reader)
    qtbot.addWidget(page)
    try:
        # Deliver the real scan synchronously so its worker cannot overlap the measured redraw.
        monkeypatch.setattr(page, 'rescan',
                            lambda: page._scan_done(hotkeys.scan_all_hotkeys_and_conflicts(str(root))))
        page.refresh()
        assert page.editable()
        yield page, script, lua
    finally:
        dispose_qobject(page)
        dispose_qobject(ctx)


def _count_opens(monkeypatch, paths):
    counts = Counter()
    wanted = {str(path): path.name for path in paths}
    real_open = builtins.open

    def counted(file, *args, **kwargs):
        name = wanted.get(str(file))
        if name:
            counts[name] += 1
        return real_open(file, *args, **kwargs)

    monkeypatch.setattr(hotkeys, 'open', counted, raising=False)
    return counts


@pytest.mark.parametrize(('tab', 'name', 'row_count'), [
    ('Windower & addons', 'init.txt', 100),
    ('Job files', 'RDM.lua', 50),
])
@pytest.mark.xfail(strict=True, raises=AssertionError, reason='A warmed redraw still opens the file for each bind.')
def test_hotkeys_redraw_opens_each_file_at_most_once(source_page, monkeypatch, tab, name, row_count):
    page, script, lua = source_page
    page.tab_buttons[tab].setChecked(True)
    page._rebuild_sources()
    assert sum(row.entry.get('source_file', '').endswith(name) for row in page._bind_rows) == row_count

    counts = _count_opens(monkeypatch, (script, lua))
    start = perf_counter()
    page._rebuild_sources()
    elapsed = perf_counter() - start
    print(f'{tab} warmed redraw: {dict(counts)} in {elapsed * 1000:.1f} ms')
    assert all(count <= 1 for count in counts.values()), dict(counts)


def test_apply_fresh_recheck_reopens_each_staged_file(source_page, monkeypatch):
    page, script, lua = source_page
    entries = [next(row for row in page.entries if row.get('source_file') == str(path))
               for path in (script, lua)]
    monkeypatch.setattr(page, 'confirm', lambda *_args: True)
    monkeypatch.setattr(page, '_confirm_clash', lambda *_args: True)
    notices = []
    monkeypatch.setattr(page, 'info', lambda title, message: notices.append((title, message)))
    for row in entries:
        page.move_to_nexus(row)
    assert set(page._pending) == {hs.entry_id(row) for row in entries}

    for path, before, after in ((script, b'Cure', b'Doom'), (lua, b'Dia', b'Bio')):
        metadata = path.stat()
        path.write_bytes(path.read_bytes().replace(before, after, 1))
        os.utime(path, ns=(metadata.st_atime_ns, metadata.st_mtime_ns))
    counts = _count_opens(monkeypatch, (script, lua))
    actual_check = hotkeys.can_disable_bind
    fresh_reads = {}

    def observe(row, fresh=False):
        if not fresh:
            return actual_check(row)
        name = Path(row['source_file']).name
        before = counts[name]
        start = perf_counter()
        allowed = actual_check(row, fresh=True)
        elapsed = perf_counter() - start
        fresh_reads[name] = counts[name] - before
        print(f'{name} Apply recheck: {fresh_reads[name]} opens in {elapsed * 1000:.1f} ms')
        return allowed

    monkeypatch.setattr(hotkeys, 'can_disable_bind', observe)
    page.apply()
    assert fresh_reads.keys() == {script.name, lua.name}
    assert all(reads >= 1 for reads in fresh_reads.values())
    assert not page._pending and page._doc.same_bindings(page._saved)
    assert notices[0][0] == 'Hotkeys not saved'
