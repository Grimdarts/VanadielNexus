"""G13 key setup for framework 1.0.14+ (contract §11, Ownership; decision NOVA-20261123-02).

The framework never binds keys. On the player's request Nexus writes a Windower script with the 66 G-key aliases
and 3 M-page chords that point at `gs c ps key` / `gs c ps page`, and adds one `exec` line to init.txt. The player
owns both afterwards: Nexus only rewrites them when asked again, and always backs up first.
"""
import os
import re

from .windower import _read_lines, backup_file, init_txt_path

SCRIPT_NAME = 'nexus-g13.txt'
EXEC_LINE = f'exec {SCRIPT_NAME}'
PAGES = ('M1', 'M2', 'M3')

_ALIAS_DEF = re.compile(r"\balias\s+g13_", re.IGNORECASE)
_CHORD_DEF = re.compile(r"\bbind\s+([!^~]{3})f[1-3]\b", re.IGNORECASE)
_EXEC = re.compile(r'^\s*exec\s+' + re.escape(SCRIPT_NAME) + r'\s*;?\s*(//.*)?$', re.IGNORECASE)


def script_text() -> str:
    lines = ['// G13 keys for Vana\'diel Nexus (GearSwap PlayerSystem Controls).',
             '// Written by Vana\'diel Nexus at your request. You own this file; edit or delete it as you like.',
             '// The Logitech profile sends g13_m<page>g<key> for each G-key, and Ctrl+Alt+Shift+F1-F3 for M1-M3.']
    for n, page in enumerate(PAGES, start=1):
        lines.append(f'bind !^~f{n} gs c ps page {page}')
    for page in PAGES:
        for key in range(1, 23):
            lines.append(f'alias g13_{page.lower()}g{key} gs c ps key {page} {key}')
    return '\n'.join(lines) + '\n'


def script_path(windower_dir: str) -> str:
    return os.path.join(windower_dir, 'scripts', SCRIPT_NAME)


def _has_exec(windower_dir: str) -> bool:
    return any(_EXEC.match(line) for line in _read_lines(init_txt_path(windower_dir)))


def find_conflicts(windower_dir: str) -> list:
    """Other files that define the same aliases or chords. Known conflicts only; it doesn't prove ownership."""
    ours = os.path.normcase(os.path.abspath(script_path(windower_dir)))
    candidates = []
    scripts = os.path.join(windower_dir, 'scripts')
    if os.path.isdir(scripts):
        candidates += [os.path.join(scripts, n) for n in os.listdir(scripts) if n.lower().endswith('.txt')]
    addons = os.path.join(windower_dir, 'addons')
    if os.path.isdir(addons):
        for root, dirs, files in os.walk(addons):
            dirs[:] = [d for d in dirs if d != 'PlayerSystem' and not d.endswith('.backups')]
            candidates += [os.path.join(root, n) for n in files if n.lower().endswith('.lua')]
    found = []
    for path in sorted(candidates):
        if os.path.normcase(os.path.abspath(path)) == ours:
            continue
        try:
            with open(path, encoding='utf-8', errors='ignore') as f:
                text = f.read()
        except OSError:
            continue
        chord = any(set(m.group(1)) == {'!', '^', '~'} for m in _CHORD_DEF.finditer(text))
        if _ALIAS_DEF.search(text) or chord:
            found.append(os.path.relpath(path, windower_dir))
    return found


def status(windower_dir: str) -> dict:
    """state: 'missing' (no script), 'current' (our script, unchanged) or 'changed' (edited since)."""
    path = script_path(windower_dir)
    if not os.path.isfile(path):
        state = 'missing'
    else:
        with open(path, encoding='utf-8', errors='ignore', newline='') as f:
            state = 'current' if f.read().replace('\r\n', '\n') == script_text() else 'changed'
    return {'state': state, 'exec_line': _has_exec(windower_dir), 'conflicts': find_conflicts(windower_dir)}


def install(windower_dir: str) -> dict:
    """Write the script and the init.txt exec line, backing up anything replaced. Returns what changed."""
    if not windower_dir or not os.path.isdir(os.path.join(windower_dir, 'scripts')):
        raise ValueError("Windower's scripts folder wasn't found. Check the Windower folder in Settings.")
    path = script_path(windower_dir)
    backups, written = [], []
    if os.path.isfile(path):
        with open(path, encoding='utf-8', errors='ignore', newline='') as f:
            same = f.read().replace('\r\n', '\n') == script_text()
        if not same:
            backups.append(backup_file(path))
    else:
        same = False
    if not same:
        tmp = path + '.tmp'
        with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
            f.write(script_text())
        os.replace(tmp, path)
        written.append(path)
    if not _has_exec(windower_dir):
        init = init_txt_path(windower_dir)
        lines = _read_lines(init)
        if os.path.exists(init):
            backups.append(backup_file(init))
        lines.append(EXEC_LINE)
        tmp = init + '.tmp'
        with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(lines) + '\n')
        os.replace(tmp, init)
        written.append(init)
    return {'written': written, 'backups': backups}
