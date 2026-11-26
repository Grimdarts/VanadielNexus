"""Public repo hygiene (contract v1.4 §1): the shipped app and framework never name the private automation pack.

The Private Automation Pack lives in its own private repository and Windower addon folder. Nothing the public repo
ships (`vanadiel_nexus/`, `gearswap/`) may mention it, so a private name can't leak into a release or tie the public
app to private code. The private addon's final name is PlayerAuto.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCANNED = ('vanadiel_nexus', 'gearswap')
TEXT_SUFFIXES = {'.py', '.lua', '.json', '.md', '.txt', '.xml', '.cfg', '.ini', '.toml', '.yaml', '.yml', '.html',
                 '.css', '.js', '.qss', '.spec', '.ps1', '.bat', '.csv'}
# Case-insensitive. The repository name, the pack's name, its addon name and its private design documents.
FORBIDDEN = (
    r'VN[-_ ]?gearswap[-_ ]?private',
    r'gearswap[-_]private',
    r'private[-_ ]automation[-_ ]pack',
    r'PRIVATE[-_]AUTOMATION[-_]ARCHITECTURE',
    r'SHARED[-_]PLAY[-_]WORKFLOW',
    r'PlayerAuto',
)
_PATTERN = re.compile('|'.join(f'(?:{p})' for p in FORBIDDEN), re.IGNORECASE)


def _shipped_text_files():
    for top in SCANNED:
        for path in (ROOT / top).rglob('*'):
            if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES and '__pycache__' not in path.parts:
                yield path


def test_shipped_code_never_names_the_private_automation_pack():
    hits = []
    for path in _shipped_text_files():
        text = path.read_bytes().decode('utf-8', errors='replace')
        for number, line in enumerate(text.splitlines(), 1):
            if _PATTERN.search(line):
                hits.append(f'{path.relative_to(ROOT)}:{number}: {line.strip()[:120]}')
    assert not hits, 'Private automation names in the public repo:\n' + '\n'.join(hits)


def test_the_hygiene_pattern_catches_the_private_names():
    for sample in ('see VN-gearswap-private/README', 'vn_gearswap_private', 'Private Automation Pack',
                   'PRIVATE-AUTOMATION-ARCHITECTURE.md', 'GEARSWAP-SHARED-PLAY-WORKFLOW-DRAFT.md',
                   'addons/PlayerAuto/PlayerAuto.lua', 'playerauto'):
        assert _PATTERN.search(sample), sample
    for sample in ('PlayerSystem', 'private_key = nil', 'automation', 'gearswap/PlayerSystem/core'):
        assert not _PATTERN.search(sample), sample
    assert any(True for _ in _shipped_text_files())
