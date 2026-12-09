"""Borderless, transparent crystal loading screen shown while Vana'diel Nexus starts (S12, I6).

Plays the pre-rendered transparent animated WebP (`resources/splash_crystal.webp`) centered on
the monitor where the main window will open, then smoothly fades out as soon as the main window
appears.

To keep the crystal animating smoothly while the main window imports and constructs its pages,
`start_splash_process()` runs the crystal in a dedicated child process (`--splash`). The child
listens on stdin for `finish` (smooth fade-out), exits immediately if stdin hits EOF or the
parent PID disappears (crash/kill), and enforces a hard safety timeout so it can never stay on
top of the game or outlive the app.
"""
import ctypes
from ctypes import wintypes
import json
import os
import subprocess
import sys
import threading
from typing import Optional

from PySide6.QtCore import QByteArray, QEasingCurve, QObject, QPropertyAnimation, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QMovie
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

from ..core import paths

DEFAULT_ART_NAME = "splash_crystal.webp"
DEFAULT_SIZE = QSize(320, 374)
DEFAULT_FADE_MS = 280
SAFETY_TIMEOUT_MS = 15_000
PARENT_POLL_MS = 250


def target_screen_for_app():
    """Return the QScreen where MainWindow will open (from saved window_geometry), or primaryScreen."""
    try:
        settings_path = os.path.join(paths.data_dir(), "settings.json")
        if os.path.isfile(settings_path):
            with open(settings_path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            geom_hex = raw.get("window_geometry") if isinstance(raw, dict) else None
            if isinstance(geom_hex, str) and geom_hex:
                probe = QWidget()
                if probe.restoreGeometry(QByteArray.fromHex(geom_hex.encode("ascii"))):
                    screen = QApplication.screenAt(probe.frameGeometry().center())
                    if screen is not None:
                        return screen
    except Exception:
        pass
    return QApplication.primaryScreen()


class CrystalSplash(QWidget):
    """Frameless, transparent window playing the floating spinning crystal animation."""

    closed = Signal()

    def __init__(self, art_path: Optional[str] = None, *, safety_timeout_ms: int = SAFETY_TIMEOUT_MS):
        super().__init__(
            None,
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.SplashScreen,
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setStyleSheet("background: transparent;")

        self._art_path = art_path or paths.resource_path(DEFAULT_ART_NAME)
        self._movie: Optional[QMovie] = None
        self._fade_anim: Optional[QPropertyAnimation] = None
        self._finishing = False
        self._valid = False

        self._label = QLabel(self)
        self._label.setAttribute(Qt.WA_TranslucentBackground, True)
        self._label.setStyleSheet("background: transparent;")
        self._label.setAlignment(Qt.AlignCenter)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._label)

        self._safety_timer = QTimer(self)
        self._safety_timer.setSingleShot(True)
        self._safety_timer.timeout.connect(self._cleanup_and_close)

        self._load_art()
        if self._valid and safety_timeout_ms > 0:
            self._safety_timer.start(safety_timeout_ms)

    @property
    def is_valid(self) -> bool:
        return self._valid

    def _load_art(self) -> None:
        if not self._art_path or not os.path.isfile(self._art_path):
            return
        try:
            movie = QMovie(self._art_path, parent=self)
            movie.setCacheMode(QMovie.CacheMode.CacheAll)
            if not movie.isValid():
                return
            if not movie.jumpToFrame(0):
                return
            frame_size = movie.currentPixmap().size()
            if frame_size.isEmpty():
                frame_size = DEFAULT_SIZE
            self._label.setFixedSize(frame_size)
            self.setFixedSize(frame_size)
            self._label.setMovie(movie)
            movie.start()
            self._movie = movie
            self._valid = True
        except Exception:
            self._valid = False

    def center_on_screen(self, screen=None) -> None:
        target = screen or target_screen_for_app()
        if target is None:
            return
        avail = target.availableGeometry()
        x = avail.x() + (avail.width() - self.width()) // 2
        y = avail.y() + (avail.height() - self.height()) // 2
        self.move(x, y)

    def finish(self, main_window=None, fade_ms: int = DEFAULT_FADE_MS) -> None:
        """Smoothly fade out and close once the main window is ready."""
        if self._finishing:
            return
        self._finishing = True
        self._safety_timer.stop()

        if main_window is not None:
            try:
                main_window.raise_()
            except Exception:
                pass

        if not self.isVisible() or fade_ms <= 0:
            self._cleanup_and_close()
            return

        anim = QPropertyAnimation(self, b"windowOpacity", self)
        anim.setDuration(fade_ms)
        anim.setStartValue(float(self.windowOpacity()))
        anim.setEndValue(0.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(self._cleanup_and_close)
        self._fade_anim = anim
        anim.start()

    def _cleanup_and_close(self) -> None:
        self._safety_timer.stop()
        if self._fade_anim is not None:
            self._fade_anim.stop()
            self._fade_anim = None
        if self._movie is not None:
            self._movie.stop()
            self._label.setMovie(None)
            self._movie = None
        self.hide()
        self.close()
        self.closed.emit()


def show_splash(art_path: Optional[str] = None) -> Optional[CrystalSplash]:
    """Create and display the crystal splash screen, failing quietly if anything goes wrong."""
    try:
        splash = CrystalSplash(art_path=art_path)
        if not splash.is_valid:
            splash.close()
            return None
        splash.center_on_screen()
        splash.show()
        QApplication.processEvents()
        return splash
    except Exception:
        return None


def _is_pid_alive(pid: int) -> bool:
    """Return True if a process with `pid` is still running."""
    if pid <= 0:
        return False
    if os.name == "nt":
        SYNCHRONIZE = 0x00100000
        WAIT_TIMEOUT = 0x00000102
        ERROR_ACCESS_DENIED = 5
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel32.WaitForSingleObject.restype = wintypes.DWORD
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        handle = kernel32.OpenProcess(SYNCHRONIZE, False, int(pid))
        if not handle:
            return ctypes.get_last_error() == ERROR_ACCESS_DENIED
        try:
            return kernel32.WaitForSingleObject(handle, 0) == WAIT_TIMEOUT
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


class _ControlBridge(QObject):
    """Cross-thread signal from the stdin reader thread to the Qt GUI thread."""
    finish_requested = Signal(int)


class SplashProcess:
    """Parent-side handle for the out-of-process crystal loading screen."""

    def __init__(self, proc: subprocess.Popen):
        self._proc = proc
        self._finished = False

    @property
    def pid(self) -> int:
        return self._proc.pid

    @property
    def is_running(self) -> bool:
        return self._proc.poll() is None

    def finish(self, main_window=None, fade_ms: int = DEFAULT_FADE_MS) -> None:
        """Ask the splash child to fade out cleanly and exit. Never blocks the main window."""
        if self._finished:
            return
        self._finished = True
        if main_window is not None:
            try:
                main_window.raise_()
            except Exception:
                pass
        pipe = self._proc.stdin
        if pipe is not None:
            try:
                pipe.write(f"finish:{max(0, int(fade_ms))}\n".encode("ascii"))
                pipe.flush()
            except Exception:
                pass
            try:
                pipe.close()
            except Exception:
                pass

    def wait(self, timeout: Optional[float] = None) -> Optional[int]:
        try:
            return self._proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return None

    def kill(self) -> None:
        self._finished = True
        if self._proc.stdin is not None:
            try:
                self._proc.stdin.close()
            except Exception:
                pass
        try:
            if self._proc.poll() is None:
                self._proc.kill()
        except Exception:
            pass


def _splash_command(art_path: Optional[str], parent_pid: int, safety_timeout_ms: int) -> list[str]:
    if getattr(sys, "frozen", False):
        cmd = [sys.executable, "--splash"]
    else:
        cmd = [sys.executable, "-m", "vanadiel_nexus", "--splash"]
    if art_path:
        cmd += ["--splash-art", art_path]
    if parent_pid > 0:
        cmd += ["--parent-pid", str(int(parent_pid))]
    if safety_timeout_ms != SAFETY_TIMEOUT_MS:
        cmd += ["--splash-timeout-ms", str(int(safety_timeout_ms))]
    return cmd


def start_splash_process(
    art_path: Optional[str] = None,
    *,
    parent_pid: Optional[int] = None,
    safety_timeout_ms: int = SAFETY_TIMEOUT_MS,
) -> Optional[SplashProcess]:
    """Launch the crystal loading screen in its own process. Returns None quietly on any failure."""
    try:
        resolved = art_path or paths.resource_path(DEFAULT_ART_NAME)
        if not resolved or not os.path.isfile(resolved):
            return None
        pid = os.getpid() if parent_pid is None else int(parent_pid)
        cmd = _splash_command(art_path, pid, safety_timeout_ms)
        kwargs = {
            "stdin": subprocess.PIPE,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
        }
        if os.name == "nt":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        proc = subprocess.Popen(cmd, **kwargs)
        return SplashProcess(proc)
    except Exception:
        return None


def _parse_splash_args(argv: list[str]) -> tuple[Optional[str], int, int]:
    art_path: Optional[str] = None
    parent_pid = 0
    timeout_ms = SAFETY_TIMEOUT_MS
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--splash-art" and i + 1 < len(argv):
            art_path = argv[i + 1]
            i += 2
        elif arg == "--parent-pid" and i + 1 < len(argv):
            try:
                parent_pid = int(argv[i + 1])
            except ValueError:
                parent_pid = 0
            i += 2
        elif arg == "--splash-timeout-ms" and i + 1 < len(argv):
            try:
                timeout_ms = int(argv[i + 1])
            except ValueError:
                timeout_ms = SAFETY_TIMEOUT_MS
            i += 2
        else:
            i += 1
    return art_path, parent_pid, timeout_ms


def run_splash_process(argv: Optional[list[str]] = None) -> int:
    """Entry point for the `--splash` child process."""
    art_path, parent_pid, timeout_ms = _parse_splash_args(list(argv or ()))
    if parent_pid > 0 and not _is_pid_alive(parent_pid):
        return 0

    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication([sys.argv[0]])
    app.setApplicationName("Vana'diel Nexus")
    app.setQuitOnLastWindowClosed(True)

    splash = CrystalSplash(art_path=art_path, safety_timeout_ms=timeout_ms)
    if not splash.is_valid:
        splash.close()
        return 0

    splash.closed.connect(app.quit)
    bridge = _ControlBridge(splash)
    bridge.finish_requested.connect(lambda ms: splash.finish(fade_ms=ms))

    def _watch_stdin() -> None:
        stream = getattr(sys.stdin, "buffer", None)
        if stream is None:
            return
        try:
            while True:
                line = stream.readline()
                if not line:
                    bridge.finish_requested.emit(0)
                    return
                text = line.decode("ascii", errors="ignore").strip()
                if text.startswith("finish"):
                    fade_ms = DEFAULT_FADE_MS
                    if ":" in text:
                        try:
                            fade_ms = max(0, int(text.split(":", 1)[1]))
                        except ValueError:
                            fade_ms = DEFAULT_FADE_MS
                    bridge.finish_requested.emit(fade_ms)
                    return
        except Exception:
            bridge.finish_requested.emit(0)

    watcher = threading.Thread(target=_watch_stdin, name="splash-stdin-watcher", daemon=True)
    watcher.start()

    if parent_pid > 0:
        parent_timer = QTimer(splash)
        parent_timer.setInterval(PARENT_POLL_MS)

        def _check_parent() -> None:
            if not _is_pid_alive(parent_pid):
                parent_timer.stop()
                splash.finish(fade_ms=0)

        parent_timer.timeout.connect(_check_parent)
        parent_timer.start()

    splash.center_on_screen()
    splash.show()
    rc = app.exec()
    watcher.join(timeout=0.05)
    if watcher.is_alive():
        # Stdin is still open (e.g. parent PID died or safety timeout fired): exit cleanly
        # without waiting on or tearing down a thread blocked in C stdin read.
        os._exit(rc)
    return rc
