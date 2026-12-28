"""End-to-end reads against a synthetic, on-disk legacy job and include."""

import gc
import hashlib
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

if os.environ.get('VN_LUA_RUNTIME'):
    sys.path.insert(0, os.environ['VN_LUA_RUNTIME'])

pytest.importorskip('lupa.luajit21', reason='GearSwap sandbox requires lupa')

from vanadiel_nexus.core import gearswap_reader as reader  # noqa: E402


FRESH_APP = 'VN_TEST_FRESH_APP'


@pytest.fixture
def windower(tmp_path):
    fixture = Path(__file__).parent / 'fixtures' / 'legacy_gearswap'
    root = tmp_path / 'Windower'
    shutil.copytree(fixture, root / 'addons' / 'GearSwap' / 'data')
    return root


def test_legacy_job_read_is_complete_cached_and_read_only(windower):
    def hashes():
        return {path: hashlib.sha256(path.read_bytes()).digest()
                for path in windower.rglob('*') if path.is_file()}

    def read(**kwargs):
        return reader.read_job(str(windower), 'Alice', 'BLU',
                               appdata=str(windower.parent / 'appdata'), **kwargs)

    before = hashes()
    started = time.monotonic()
    result = read(force=True)
    cold = time.monotonic() - started
    started = time.monotonic()
    cached = read()
    warm = time.monotonic() - started

    assert not result.error, result.error_details
    assert not result.partial
    assert [Path(path).name for path in result.includes] == ['example-sets.lua']
    sets = {entry.path: entry for entry in result.sets}
    assert set(sets) == {
        'sets.naked', 'sets.idle', 'sets.idle.Town',
        "sets.precast.WS['Savage Blade']", "sets.precast.WS['Savage Blade'].Attack",
    }
    assert 'sets.travel' in sets['sets.idle'].aliases
    assert sets['sets.idle.Town'].empty_in_file
    assert sets["sets.precast.WS['Savage Blade'].Attack"].pieces['neck'].name == 'Fotia Gorget'
    assert hashes() == before
    assert cached is result
    assert cold <= 5.0 and warm <= 0.2, (cold, warm)


def test_sets_page_construction_is_fast(tmp_path):
    # Timed in its own process: UI tests that run first leave the app style, style sheet and key filter on the
    # shared QApplication, and those make every new widget several times slower.
    run = subprocess.run(
        [sys.executable, '-m', 'pytest', '-q', '-p', 'no:faulthandler', '-p', 'no:cacheprovider', '--tb=short',
         '--basetemp', str(tmp_path / 'fresh'), f'{Path(__file__)}::test_sets_page_construction_in_a_fresh_app'],
        cwd=Path(__file__).parents[1], env={**os.environ, FRESH_APP: '1'}, capture_output=True, text=True, timeout=60)
    assert run.returncode == 0 and '1 passed' in run.stdout, run.stdout + run.stderr


@pytest.mark.skipif(FRESH_APP not in os.environ, reason='run by test_sets_page_construction_is_fast')
def test_sets_page_construction_in_a_fresh_app(qtbot, windower, monkeypatch):
    monkeypatch.setenv('VN_DATA_DIR', str(windower.parent / 'data'))
    from tests.conftest import register_for_disposal
    from vanadiel_nexus import __version__
    from vanadiel_nexus.core import windower as windower_paths
    from vanadiel_nexus.ui.context import AppContext
    from vanadiel_nexus.ui.pages.sets import SetsPage

    monkeypatch.setattr(windower_paths, 'find_windower_dir', lambda *_: str(windower))
    ctx = register_for_disposal(AppContext(__version__))
    # Best of three: a slow page fails every time, one busy moment on a shared CPU doesn't.
    timings = []
    for _ in range(3):
        gc.collect()  # Keep collection of earlier Lua runtimes outside the measurement.
        started = time.perf_counter()
        page = SetsPage(ctx)
        timings.append(time.perf_counter() - started)
        qtbot.addWidget(page)
    assert min(timings) <= 0.05, timings
