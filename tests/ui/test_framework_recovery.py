"""Startup / pre-Apply settling of half-finished Nexus profile edits (contract §5 crash recovery)."""
import hashlib
import json
import sys

import pytest

from vanadiel_nexus.ui import framework_recovery

pytestmark = pytest.mark.skipif(sys.platform != 'win32', reason='the writer is Windows-only')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def entry(tmp_path, current, preimage=b'old\n', new=b'new\n'):
    root = tmp_path / 'gs'
    root.mkdir()
    destination = root / 'RDM.lua'
    destination.write_bytes(current)
    backup = root / 'RDM.backup.lua'
    backup.write_bytes(preimage)
    journal = tmp_path / 'data' / 'framework-journal'
    journal.mkdir(parents=True)
    (journal / 'one.json').write_text(json.dumps({
        'version': 1, 'root': str(root), 'destination': str(destination), 'preimage_sha256': sha(preimage),
        'backup': str(backup), 'new_sha256': sha(new), 'created': '2026-11-11T00:00:00+00:00'}), encoding='utf-8')
    return tmp_path / 'data', journal, destination


def test_nothing_pending_is_silent(qtbot, tmp_path):
    assert framework_recovery.settle(None, str(tmp_path))


def test_a_finished_write_clears_without_asking(qtbot, tmp_path, monkeypatch):
    data, journal, destination = entry(tmp_path, b'new\n')
    monkeypatch.setattr(framework_recovery.QMessageBox, 'exec', lambda self: pytest.fail('asked the player'))
    assert framework_recovery.settle(None, str(data))
    assert list(journal.glob('*.json')) == [] and destination.read_bytes() == b'new\n'


@pytest.mark.parametrize('answer,expected', [('Restore backup', b'old\n'), ('Keep current file', b'partial')])
def test_neither_version_asks_and_applies_the_answer(qtbot, tmp_path, monkeypatch, answer, expected):
    data, journal, destination = entry(tmp_path, b'partial')
    shown = []

    def exec_(box):
        shown.append(box.text())
        box._picked = next(b for b in box.buttons() if b.text() == answer)

    monkeypatch.setattr(framework_recovery.QMessageBox, 'exec', exec_)
    monkeypatch.setattr(framework_recovery.QMessageBox, 'clickedButton', lambda box: box._picked)
    assert framework_recovery.settle(None, str(data))
    assert 'holds neither the old nor the new version' in shown[0]
    assert destination.read_bytes() == expected and list(journal.glob('*.json')) == []
