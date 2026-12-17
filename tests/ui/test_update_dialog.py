"""LC-50: the Update available window shows the full notes as formatted text and has clear buttons."""
from vanadiel_nexus.core import updater
from vanadiel_nexus.ui.update_dialog import NO_NOTES, UpdateDialog

LONG_NOTES = "## What's new\n\n" + "\n".join(f"- **Fix {i}:** something that got better" for i in range(80))


def test_full_notes_render_as_formatted_text(qtbot):
    dlg = UpdateDialog({'version': '2.4.0', 'notes': LONG_NOTES, 'url': 'x'}, '2.3.0')
    qtbot.addWidget(dlg)
    text = dlg.notes.toPlainText()
    assert "What's new" in text and 'Fix 79' in text          # nothing cut off at 600 characters
    assert '##' not in text and '**' not in text              # Markdown marks are formatting, not text
    assert dlg.versions.text().replace(' ', '') == 'v2.3.0→v2.4.0'
    assert dlg.update_btn.text() == 'Update now' and dlg.later_btn.text() == 'Later'
    assert dlg.later_btn.isDefault()


def test_no_notes_staged_warning_and_github_link(qtbot):
    dlg = UpdateDialog({'version': '2.4.0', 'notes': '', 'url': 'x'}, '2.3.0', '3 staged swaps on 2 sets will be discarded.')
    qtbot.addWidget(dlg)
    assert dlg.notes.toPlainText() == NO_NOTES
    assert not dlg.staged.isHidden() and 'discarded' in dlg.staged.text()
    assert dlg.github_btn.isHidden()                           # no page given, no button
    dlg2 = UpdateDialog({'version': '2.4.0', 'notes': 'x', 'url': 'x',
                         'page': 'https://github.com/Grimdarts/VanadielNexus/releases/tag/v2.4.0'}, '2.3.0')
    qtbot.addWidget(dlg2)
    assert not dlg2.github_btn.isHidden() and dlg2.staged.isHidden()


def test_download_window_shows_progress_and_finishes(qtbot, monkeypatch):
    from vanadiel_nexus.ui.update_dialog import DownloadDialog
    dlg = DownloadDialog({'version': '2.11.0', 'url': 'u'}, 'C:/x/VN.exe', start=False)
    qtbot.addWidget(dlg)
    assert dlg.bar.maximum() == 0                              # busy until the size is known
    dlg.job.signals.progress.emit(5 * 1_048_576, 10 * 1_048_576)
    assert dlg.bar.value() == 500 and dlg.status.text() == '5.0 MB of 10.0 MB'
    dlg.job.signals.finished.emit('swap.cmd')
    from PySide6.QtWidgets import QDialog
    assert dlg.result() == QDialog.Accepted and dlg.script == 'swap.cmd'


def test_download_window_cancel_waits_for_the_download_to_stop(qtbot):
    from vanadiel_nexus.ui.update_dialog import DownloadDialog
    dlg = DownloadDialog({'version': '2.11.0', 'url': 'u'}, 'C:/x/VN.exe', start=False)
    qtbot.addWidget(dlg)
    dlg.show()
    dlg.reject()                                               # Esc / X
    assert dlg.job.stop.is_set() and dlg.isVisible() and not dlg.cancel_btn.isEnabled()
    dlg.job.signals.cancelled.emit()
    assert not dlg.isVisible() and dlg.script == '' and dlg.error == ''


def test_download_runs_off_the_window_thread(qtbot, monkeypatch):
    """The real job on the thread pool: the window keeps drawing while the exe comes in."""
    import threading
    from vanadiel_nexus.ui import update_dialog
    threads = []

    def fake(url, exe_path, progress=None, cancelled=None):
        threads.append(threading.current_thread())
        progress(1, 2)
        return 'swap.cmd'
    monkeypatch.setattr(updater, 'download_and_stage', fake)
    dlg = update_dialog.DownloadDialog({'version': '2.11.0', 'url': 'u'}, 'C:/x/VN.exe')
    qtbot.addWidget(dlg)
    qtbot.waitUntil(lambda: dlg.script == 'swap.cmd', timeout=5000)
    assert threads and threads[0] is not threading.main_thread()


def test_download_failure_is_raised_with_the_reason(qtbot, monkeypatch):
    from vanadiel_nexus.ui import update_dialog

    def boom(*a, **k):
        raise ConnectionResetError('connection dropped')
    monkeypatch.setattr(updater, 'download_and_stage', boom)
    import pytest
    with pytest.raises(RuntimeError, match='connection dropped'):
        update_dialog.download(None, {'version': '2.11.0', 'url': 'u'}, 'C:/x/VN.exe')


def test_check_returns_only_this_repos_release_page(monkeypatch):
    release = {'tag_name': 'v99.0.0', 'body': 'notes', 'assets': [{'name': updater.ASSET_NAME, 'browser_download_url': 'u'}],
               'html_url': 'https://github.com/Grimdarts/VanadielNexus/releases/tag/v99.0.0'}
    monkeypatch.setattr(updater, 'fetch_latest_release', lambda: dict(release))
    assert updater.check('2.3.0')['page'] == release['html_url']
    monkeypatch.setattr(updater, 'fetch_latest_release', lambda: dict(release, html_url='https://evil.example/x'))
    assert updater.check('2.3.0')['page'] == ''
