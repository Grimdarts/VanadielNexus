"""Renders every page of the app to PNGs using a throwaway copy of the data folder.

    py tools/screenshot_pages.py <output folder> [width] [height]

Optional environment variables:
    VN_TEXT_SCALE=0.9    text size (0.9 to 1.3), as the Settings option sets it
    VN_PAGES=sets        only these pages (comma-separated page keys)
    VN_SETS=RUN:sets.Utility.MDTTank[:head]   on the Sets page, open this job and set (and slot) first
"""
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def main():
    out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "screens")
    width = int(sys.argv[2]) if len(sys.argv) > 2 else 1280
    height = int(sys.argv[3]) if len(sys.argv) > 3 else 800
    os.makedirs(out, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="vn-shot-")
    src = os.path.join(ROOT, "data")
    for fn in ("ffxi_database.json", "inventory_snapshot.json"):
        if os.path.exists(os.path.join(src, fn)):
            shutil.copy2(os.path.join(src, fn), tmp)
    scale = float(os.environ.get("VN_TEXT_SCALE") or 1.0)
    with open(os.path.join(tmp, "settings.json"), "w") as f:
        f.write('{"setup_dismissed": true, "job_filter": "%s", "text_scale": %s}' % (os.environ.get("VN_JOB", ""),
                                                                                    scale))
    os.environ["VN_DATA_DIR"] = tmp

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from vanadiel_nexus import __version__
    from vanadiel_nexus.ui import theme
    from vanadiel_nexus.ui.context import AppContext
    from vanadiel_nexus.ui.main_window import MainWindow

    app = QApplication(sys.argv)
    from PySide6.QtGui import QFontDatabase
    from vanadiel_nexus.core import paths
    QFontDatabase.addApplicationFont(paths.resource_path('fonts', 'Cinzel.ttf'))
    ctx = AppContext(__version__)
    theme.apply(app, scale)
    win = MainWindow(ctx)
    win.resize(width, height)
    win.show()
    keys = [p.key for p in win.pages]
    wanted = [k for k in os.environ.get("VN_PAGES", "").split(",") if k]
    if wanted:
        keys = [k for k in keys if k in wanted]
    sets_target = os.environ.get("VN_SETS", "").split(":")

    def open_set():
        page = next(p for p in win.pages if p.key == "sets")
        job, path = sets_target[0], sets_target[1]
        if page._read_key is None or page._read_key[2] != job:
            page.job_combo.setCurrentIndex(page.job_combo.findData(job))
            page._manual_pick()
            QTimer.singleShot(400, open_set)
            return
        if page._busy or page.read is None:
            QTimer.singleShot(200, open_set)
            return
        page._select_path(path)
        if len(sets_target) > 2:
            page.grid.select(sets_target[2])
            page._cell_clicked(sets_target[2])

    def shoot(i=0):
        if i == len(keys):
            app.quit()
            return
        win.show_page(keys[i])
        if keys[i] == "sets" and len(sets_target) > 1:
            QTimer.singleShot(1200, open_set)
        QTimer.singleShot(4000 if keys[i] == "sets" and len(sets_target) > 1 else
                          1500 if keys[i] in ("hotkeys", "sets") else 400,
                          lambda: (win.grab().save(os.path.join(out, f"{i + 1}-{keys[i]}.png")), shoot(i + 1)))

    QTimer.singleShot(500, shoot)
    app.exec()
    shutil.rmtree(tmp, ignore_errors=True)
    print(out)


if __name__ == "__main__":
    main()
