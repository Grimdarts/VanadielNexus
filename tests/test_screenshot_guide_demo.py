"""Exercise the public screenshot entry point without opening any player data."""
import os
import struct
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
RUN_GUARDED = r"""
import json
import os
import runpy
import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication

root, output, inherited_data = map(Path, sys.argv[1:])
blocked = (
    root / 'data',
    root.parent / 'VN-app' / 'data',
    root.parent / 'VanadielNexus' / 'data',
    root.parent / 'Windower4',
    Path.home() / 'Documents' / 'VanadielNexus' / 'MyAddons',
    Path(os.environ['LOCALAPPDATA']) / 'Logitech',
    inherited_data,
)
blocked = tuple(os.path.normcase(os.path.abspath(path)) + os.sep for path in blocked)

def guard(event, args):
    if event in ('open', 'os.listdir', 'os.scandir', 'os.mkdir', 'os.remove', 'os.rename'):
        for target in args[:2 if event == 'os.rename' else 1]:
            if isinstance(target, (str, bytes, Path)):
                path = os.path.normcase(os.path.abspath(os.fsdecode(target))) + os.sep
                if path.startswith(blocked):
                    raise AssertionError(f'Screenshot tried to access {target}')

sys.addaudithook(guard)
sys.path.insert(0, str(root))
from vanadiel_nexus.core import item_icon_dat, my_addons, windower

def forbid_discovery(*_args):
    raise AssertionError('Screenshot tried to discover a player folder')

windower.candidate_dirs = forbid_discovery
my_addons.default_dir = forbid_discovery
item_icon_dat._install_candidates = lambda: ()
tools = root / 'tools'
sys.path.insert(0, str(tools))
import screenshot_pages

fit = screenshot_pages._fit_guide_page

def fit_and_check(page):
    fit(page)
    QApplication.processEvents()
    tables = {'gear': 'jse', 'inventory': 'table', 'wishlist': 'table', 'guides': 'table'}
    if page.key in tables:
        table = getattr(page, tables[page.key])
        assert table.horizontalScrollBar().maximum() == 0, page.key
        assert table.verticalScrollBar().maximum() == 0, page.key
        if page.key == 'inventory':
            assert table.columnWidth(3) >= table.sizeHintForColumn(3)
    if page.key == 'hotkeys':
        assert page.search.text() == 'switch'
        assert len([row for row in page._rows if row.isVisible()]) >= 3
        assert page.list_scroll.verticalScrollBar().maximum() == 0

screenshot_pages._fit_guide_page = fit_and_check
script = str(tools / 'screenshot_guide_demo.py')
sys.argv = [script, str(output)]
runpy.run_path(script, run_name='__main__')

profile = json.loads(Path('ffxi_database.json').read_text(encoding='utf-8'))
assert all(isinstance(row['mats'], str) and row['mats'] for row in profile['jse_by_job']['RDM'])
rows = windower.list_addons('fictional-windower')
assert [(row['name'], row['autoload'], row['autoload_sources']) for row in rows] == [
    ('FieldNotes', True, ['scripts/init.txt']),
    ('RouteLedger', False, []),
    ('SupplyWatch', False, []),
]
"""


@pytest.mark.parametrize('guide_set', [False, True], ids=['demo', 'guide-sizes'])
def test_demo_script_captures_pages_without_player_data(tmp_path, guide_set):
    pytest.importorskip('lupa.luajit21')
    output = tmp_path / 'screens'
    inherited_data = tmp_path / 'player-data'
    env = dict(os.environ, QT_QPA_PLATFORM='offscreen', QT_SCALE_FACTOR='2' if guide_set else '1',
               VN_GUIDE_SET='1' if guide_set else '0', VN_DATA_DIR=str(inherited_data),
               LOCALAPPDATA=os.environ.get('LOCALAPPDATA') or str(tmp_path / 'profile'),
               VN_PAGES='setup' if guide_set else 'gear,inventory,wishlist,sets,guides,addons,hotkeys,setup',
               VN_SETS='RDM:sets.Idle',
               VN_TEXT_SCALE='1.0', TEMP=str(tmp_path), TMP=str(tmp_path), TMPDIR=str(tmp_path))
    result = subprocess.run([sys.executable, '-c', RUN_GUARDED, str(ROOT), str(output), str(inherited_data)],
                            cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    pages = ('gear', 'inventory', 'wishlist', 'sets', 'guides', 'addons', 'hotkeys', 'setup')
    if guide_set:
        expected = {f'{page}.png': (1920, 1200) for page in pages}
        expected.update({'hotkeys.png': (1600, 1145), 'setup.png': (840, 642)})
    else:
        expected = {f'{i}-{page}.png': (1280, 800) for i, page in enumerate(pages, 1)}
    assert {path.name for path in output.iterdir()} == expected.keys()
    for filename, size in expected.items():
        png = (output / filename).read_bytes()
        assert png.startswith(b'\x89PNG\r\n\x1a\n')
        assert struct.unpack('>II', png[16:24]) == size, filename
    assert not inherited_data.exists()



@pytest.mark.skipif(sys.platform != 'win32', reason='Checks Windows offscreen font fallback.')
def test_offscreen_capture_draws_sidebar_icons_and_sets_glyphs():
    probe = """
from PySide6.QtGui import QFont, QTextLayout
from PySide6.QtWidgets import QApplication
from tools.screenshot_pages import _load_capture_fonts
from vanadiel_nexus.ui.main_window import NAV, SETTINGS_ICON, NavButton
from vanadiel_nexus.ui.theme import UI_FONT

app = QApplication([])
_load_capture_fonts(app)
for name in [icon for icon, _ in NAV] + [SETTINGS_ICON]:
    button = NavButton(name, name)
    for selected in (False, True):
        button.setChecked(selected)
        raster = button.icon().pixmap(button.iconSize()).toImage()
        assert not raster.isNull(), name
        assert any(raster.pixelColor(x, y).alpha()
                   for x in range(raster.width()) for y in range(raster.height())), name
for glyph in ['✓', '⟳']:
    layout = QTextLayout(glyph, QFont(UI_FONT))
    layout.beginLayout()
    layout.createLine()
    layout.endLayout()
    indices = [index for run in layout.glyphRuns() for index in run.glyphIndexes()]
    assert indices and all(indices), f'Missing glyph U+{ord(glyph):04X}'
"""
    env = dict(os.environ, QT_QPA_PLATFORM='offscreen')
    result = subprocess.run([sys.executable, '-c', probe], cwd=ROOT, env=env,
                            capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stdout + result.stderr



def test_guide_mode_refuses_output_inside_repo(tmp_path):
    # The runner must refuse the published image folder before staging a demo.
    output = ROOT / 'docs' / 'guide'
    script = ROOT / 'tools' / 'screenshot_guide_demo.py'
    env = dict(os.environ, VN_GUIDE_SET='1', TEMP=str(tmp_path), TMP=str(tmp_path), TMPDIR=str(tmp_path))
    result = subprocess.run([sys.executable, str(script), str(output)], cwd=ROOT, env=env,
                            capture_output=True, text=True, timeout=15)
    assert result.returncode != 0
    assert 'output folder under the system temporary directory' in result.stderr
