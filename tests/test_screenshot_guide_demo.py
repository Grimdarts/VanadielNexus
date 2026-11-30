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
from vanadiel_nexus.core import my_addons, windower

def forbid_discovery(*_args):
    raise AssertionError('Screenshot tried to discover a player folder')

windower.candidate_dirs = forbid_discovery
my_addons.default_dir = forbid_discovery
tools = root / 'tools'
sys.path.insert(0, str(tools))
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


def test_demo_script_captures_pages_without_player_data(tmp_path):
    pytest.importorskip('lupa.luajit21')
    output = tmp_path / 'screens'
    inherited_data = tmp_path / 'player-data'
    env = dict(os.environ, QT_QPA_PLATFORM='offscreen', QT_SCALE_FACTOR='1', VN_DATA_DIR=str(inherited_data),
               LOCALAPPDATA=os.environ.get('LOCALAPPDATA') or str(tmp_path / 'profile'),
               VN_PAGES='gear,inventory,wishlist,sets,guides,addons,hotkeys,setup', VN_SETS='RDM:sets.Idle',
               VN_TEXT_SCALE='1.0', TEMP=str(tmp_path), TMP=str(tmp_path), TMPDIR=str(tmp_path))
    result = subprocess.run([sys.executable, '-c', RUN_GUARDED, str(ROOT), str(output), str(inherited_data)],
                            cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    assert sorted(path.name for path in output.iterdir()) == [
        '1-gear.png', '2-inventory.png', '3-wishlist.png', '4-sets.png', '5-guides.png',
        '6-addons.png', '7-hotkeys.png', '8-setup.png',
    ]
    for path in output.iterdir():
        png = path.read_bytes()
        assert png.startswith(b'\x89PNG\r\n\x1a\n')
        assert struct.unpack('>II', png[16:24]) == (1280, 800), path.name
    assert not inherited_data.exists()



@pytest.mark.skipif(sys.platform != 'win32', reason='Checks Windows offscreen font fallback.')
def test_offscreen_capture_fonts_supply_sidebar_and_sets_glyphs():
    probe = """
from PySide6.QtGui import QFont, QTextLayout
from PySide6.QtWidgets import QApplication
from tools.screenshot_pages import _load_capture_fonts
from vanadiel_nexus.ui.main_window import NAV
from vanadiel_nexus.ui.theme import UI_FONT

app = QApplication([])
_load_capture_fonts(app)
for glyph in [icon for icon, _ in NAV] + ['✓', '⟳']:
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
