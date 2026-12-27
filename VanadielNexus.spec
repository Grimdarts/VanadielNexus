# -*- mode: python ; coding: utf-8 -*-
# Build with:  .\build.ps1   (or: py -m PyInstaller --noconfirm VanadielNexus.spec)

import sys
from pathlib import Path
sys.path.insert(0, str(Path(SPECPATH) / 'tools'))
from check_frozen import filter_windows_binaries

a = Analysis(
    ['vanadiel_nexus/__main__.py'],
    pathex=['.'],
    binaries=[],
    datas=[(str(p), 'vanadiel_nexus/resources/' + str(p.parent.relative_to('vanadiel_nexus/resources')))
           for p in Path('vanadiel_nexus/resources').rglob('*')
           if p.is_file() and p.name not in {'Mote_Nexus_Hook.lua'}]
         # B1: the framework payload the worker's managed_read loads (never the player's files)
         + [(str(p), str(p.parent)) for p in Path('gearswap/PlayerSystem').rglob('*.lua')]
         # B2: starter profile files the minimal install copies (contract §1: PlayerSystem + examples only)
         + [(str(p), str(p.parent)) for p in Path('gearswap/examples').rglob('*.lua')],
    # The Sets page runs GearSwap Lua in a spawned child: lupa's LuaJIT runtime and the child's entry module
    hiddenimports=['lupa.luajit21', 'vanadiel_nexus.core.gs_worker', 'vanadiel_nexus.core.framework_read'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # Not used by the app; keeps the exe smaller and startup faster
    excludes=['tkinter', 'unittest', 'pydoc', 'PySide6.QtQml', 'PySide6.QtQuick', 'PySide6.QtPdf',
              'PySide6.QtOpenGL', 'PySide6.QtSql', 'PySide6.QtTest', 'PySide6.QtConcurrent', 'PySide6.QtDBus',
              # Pillow only turns the game's item icons into PNGs; leave out what it would pull in
              'numpy', 'yaml', 'charset_normalizer', 'PIL._avif', 'PIL._webp', 'PIL._imagingcms'],
    noarchive=False,
    optimize=0,
)
# Qt6Core imports Windows' unversioned ICU ABI. Never shadow it with Poppler's
# icuuc.dll or collect API-set/CRT forwarding DLLs from an unrelated PATH entry.
a.binaries = filter_windows_binaries(a.binaries)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='VanadielNexus',
    icon='assets/VanadielNexus.ico',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,  # UPX-packed exes trip antivirus far more often
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
