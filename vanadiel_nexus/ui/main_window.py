"""Main window: sidebar navigation, top bar (game, setup and update status) and the page stack.

    ┌──────────┬──────────────────────────────────────────────┐
    │ Sidebar  │ Top bar: title · game status · setup · update│
    │  Gear    ├──────────────────────────────────────────────┤
    │  ...     │ Page (stack)                                 │
    │ Settings │ status line                                  │
    └──────────┴──────────────────────────────────────────────┘
"""
import os

from PySide6.QtCore import QByteArray, QEvent, QObject, QRunnable, QSize, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QFileDialog, QFrame, QHBoxLayout, QMainWindow, QMenu, QMessageBox, QPushButton,
    QStackedWidget, QSystemTrayIcon, QVBoxLayout, QWidget,
)

from ..core import addon_panels, paths, setup_check, updater, windower
from . import framework_recovery, nav_icons, theme, update_dialog, widgets
from .pages.addon_panel import AddonPanelPage
from .pages.addons import AddonsPage
from .pages.gear import GearPage
from .pages.hotkeys import HotkeysPage
from .pages.guides import GuidesPage
from .pages.g13 import G13Page
from .pages.inventory import InventoryPage
from .pages.layout import LayoutPage
from .pages.parser import ParserPage
from .pages.sets import SetsPage, staged_text
from .pages.settings import SettingsPage
from .pages.skillchains import SkillchainsPage
from .pages.wishlist import WishlistPage
from .pages.world_map import WorldMapPage
from .layout_manager import LayoutManager
from .party_roster import PartyRoster
from .setup_dialog import SetupDialog

# Sidebar order (owner, 2026-11-29; Combat Parser added below Skillchain Calculator per CLAUDE-20261218-01 4A).
# Icons are keys into nav_icons.ICONS (our own line drawings, approved 2026-11-30).
NAV = [("swords", GearPage), ("chest", InventoryPage), ("scroll", WishlistPage), ("armor", SetsPage),
       ("bookup", GuidesPage), ("chain", SkillchainsPage), ("chart", ParserPage), ("map", WorldMapPage),
       ("plug", AddonsPage), ("layout", LayoutPage), ("keyh", HotkeysPage), ("g13", G13Page)]
SETTINGS_ICON = "gear"
PANEL_ICON = "panel"
COLLAPSE_BELOW = 1100
UPDATE_CHECK_MS = 6 * 60 * 60 * 1000   # Nexus can sit in the tray for days, so launch isn't the only check
NAV_ICON_PX = 20


class NavButton(QPushButton):
    """Sidebar entry: the icon is drawn at a fixed size, so every label starts at the same x (LC-9)."""

    def __init__(self, glyph: str, title: str, icon_path: str = ""):
        super().__init__(title.replace("&", "&&"))   # a lone & would be a shortcut marker on a button
        self.setObjectName("NavButton")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(title)
        self.glyph, self.title, self._hover = glyph, title, False
        self.icon_path = icon_path
        self.setIconSize(QSize(NAV_ICON_PX, NAV_ICON_PX))
        self.toggled.connect(lambda _on: self._refresh_icon())
        self._refresh_icon()

    def set_icon_path(self, icon_path: str) -> None:
        if icon_path != self.icon_path:
            self.icon_path = icon_path
            self._refresh_icon()

    def set_compact(self, compact: bool) -> None:
        self.setText("" if compact else self.title.replace("&", "&&"))

    def _refresh_theme(self) -> None:
        self._refresh_icon()

    def _refresh_icon(self) -> None:
        # The halo is the row background (matches #NavButton in theme.py), so the chain's gap blends in.
        if self.isChecked():
            color, halo = theme.ACCENT, theme.NAV_SELECTED_BG
        elif self._hover:
            color, halo = theme.TEXT, theme.SURFACE_2
        else:
            color, halo = theme.MUTED, theme.SURFACE
        ratio = self.devicePixelRatioF() or 1.0
        self.setIcon(QIcon(nav_icons.pixmap(self.glyph, color, NAV_ICON_PX, ratio, halo, self.icon_path)))

    def enterEvent(self, event):
        self._hover = True
        self._refresh_icon()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self._refresh_icon()
        super().leaveEvent(event)


class _UpdateSignals(QObject):
    found = Signal(object)
    failed = Signal(str)


class _UpdateCheck(QRunnable):
    def __init__(self, version):
        super().__init__()
        self.version = version
        self.signals = _UpdateSignals()

    def run(self):
        try:
            self.signals.found.emit(updater.check(self.version))
        except Exception as e:  # network errors are expected offline
            self.signals.failed.emit(str(e))


class MainWindow(QMainWindow):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.update_info = None
        self.setWindowTitle("Vana'diel Nexus")
        self.setWindowIcon(QIcon(paths.resource_path("VanadielNexus.ico")))
        self.setMinimumSize(900, 600)

        root = QWidget()
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        self.setCentralWidget(root)

        # Sidebar
        self.sidebar = QFrame()
        self.sidebar.setObjectName("Sidebar")
        sb = QVBoxLayout(self.sidebar)
        sb.setContentsMargins(10, 16, 10, 16)
        sb.setSpacing(2)
        self.brand = widgets.label("Vana'diel Nexus", "Brand")
        sb.addWidget(self.brand)
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons = []
        self.pages = []
        self.stack = QStackedWidget()
        ctx.layouts = LayoutManager(ctx)
        for entry in NAV + [None, (SETTINGS_ICON, SettingsPage)]:
            if entry is None:
                sep = QFrame()
                sep.setObjectName("NavSeparator")
                sep.setFixedHeight(1)
                sb.addWidget(sep)
                continue
            icon, cls = entry
            page = cls(ctx)
            self.pages.append(page)
            self.stack.addWidget(page)
            btn = NavButton(icon, page.title)
            btn.clicked.connect(lambda _c=False, p=page: self.show_page(p.key))
            self.nav_group.addButton(btn)
            self.nav_buttons.append(btn)
            sb.addWidget(btn)
        sb.addStretch(1)
        self._panel_catalog = addon_panels.PanelCatalog()
        self._addon_pages = {}
        h.addWidget(self.sidebar)

        # Right side: top bar + page + status line
        right = QWidget()
        right.setObjectName("Content")
        v = QVBoxLayout(right)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        top = QFrame()
        top.setObjectName("TopBar")
        top.setFixedHeight(54)
        t = QHBoxLayout(top)
        t.setContentsMargins(24, 0, 20, 0)
        t.setSpacing(10)
        self.page_title = widgets.label("", "PageTitle")
        self.page_title.setTextFormat(Qt.PlainText)
        self.game_pill = widgets.pill("Game not connected")
        self.setup_pill = widgets.pill("", "warning", clickable=True)
        self.setup_pill.clicked.connect(self.open_setup)
        self.update_pill = widgets.pill("", "accent", clickable=True)
        self.update_pill.clicked.connect(lambda: self._offer_update(self.update_info))
        self.update_pill.hide()
        t.addWidget(self.page_title)
        t.addStretch(1)
        for w in (self.game_pill, self.setup_pill, self.update_pill):
            t.addWidget(w)
        v.addWidget(top)
        self.party_roster = PartyRoster(ctx.bridge, settings=ctx.settings)
        v.addWidget(self.party_roster)
        v.addWidget(self.stack, 1)
        self.status_line = widgets.label("", "Caption")
        self.status_line.setContentsMargins(24, 0, 24, 8)
        v.addWidget(self.status_line)
        self._status_timer = QTimer(self, singleShot=True, interval=7000)
        self._status_timer.timeout.connect(lambda: self.status_line.setText(""))
        h.addWidget(right, 1)

        ctx.bridge.state_received.connect(self._on_game_state)
        ctx.bridge.connection_changed.connect(self._on_connection)
        ctx.bridge.sessions_changed.connect(self.refresh_setup_pill)  # another box may run an older addon
        ctx.bridge.notice.connect(self.show_status)
        ctx.windower_changed.connect(lambda _p: self.refresh_setup_pill())
        if not ctx.bridge.listening:
            self.show_status("Another program is using port 5017, so the game connection is off.")

        geometry = ctx.settings.get("window_geometry")
        if geometry:
            self.restoreGeometry(QByteArray.fromHex(geometry.encode()))
        else:
            self.resize(1180, 760)
        # Saved shortly after every resize or move too, not only on a normal close: an update restart, a rebuild or
        # Windows shutting down skips closeEvent, and the owner then had to resize the window every launch (S40 P3).
        self._geometry_timer = QTimer(self, singleShot=True, interval=800)
        self._geometry_timer.timeout.connect(self._save_geometry)
        self._refresh_addon_panels()
        self._panel_timer = QTimer(self, interval=500)
        self._panel_timer.timeout.connect(self._refresh_addon_panels)
        self._panel_timer.start()
        self.show_page(ctx.settings.get("last_page") or "gear")
        self.refresh_setup_pill()
        QTimer.singleShot(300, ctx.bridge.request_scan)
        # A Nexus profile edit a crash left half done is settled now, not only at the next Apply (contract §5)
        QTimer.singleShot(500, lambda: framework_recovery.settle(self, ctx.data_dir))
        if paths.IS_FROZEN:
            QTimer.singleShot(3000, self.check_for_updates)
            self._update_timer = QTimer(self, interval=UPDATE_CHECK_MS)
            self._update_timer.timeout.connect(lambda: self.check_for_updates())
            self._update_timer.start()
        done, total = self.setup_summary()
        if done < total and not ctx.settings.get("setup_dismissed"):
            QTimer.singleShot(400, self.open_setup)

    # --- system tray (S73) --------------------------------------------------
    tray = None
    _quitting = False

    def enable_tray(self) -> None:
        """Called by the real app at start. Without it (tests, the startup check, no tray) X closes for good."""
        app = QApplication.instance()
        if self.tray is not None or not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(QIcon(paths.resource_path("VanadielNexus.ico")), self)
        self.tray.setToolTip("Vana'diel Nexus")
        self._tray_menu = QMenu(self)
        self._tray_menu.addAction("Open Vana'diel Nexus", self.bring_to_front)
        self._tray_menu.addSeparator()
        self._tray_menu.addAction("Quit", self.quit_app)
        self.tray.setContextMenu(self._tray_menu)
        self.tray.activated.connect(self._tray_clicked)
        # Closing a side window while this one is hidden must not end the app; closeEvent quits it instead.
        app.setQuitOnLastWindowClosed(False)
        app.commitDataRequest.connect(self._session_ending)   # Windows is shutting down or signing out
        self.tray.show()

    def _session_ending(self, *_args) -> None:
        self._quitting = True

    def _tray_clicked(self, reason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.bring_to_front()

    def bring_to_front(self) -> None:
        self._set_refresh_paused(False)
        self.setWindowState(self.windowState() & ~Qt.WindowMinimized)   # keeps a maximized window maximized
        self.show()
        self.raise_()
        self.activateWindow()

    def quit_app(self) -> None:
        """Really close, from the tray menu. A question about unsaved changes needs the window behind it."""
        sets_page = self._sets_page()
        hotkeys_page = next((page for page in self.pages if page.key == 'hotkeys'), None)
        addons_page = next((page for page in self.pages if page.key == 'addons'), None)
        if ((sets_page is not None and sets_page.staged_summary()[0])
                or (hotkeys_page is not None and hotkeys_page.has_unsaved_changes())
                or (addons_page is not None and addons_page.has_unsaved_changes())):
            self.bring_to_front()
        self._quitting = True
        if not self.close():
            self._quitting = False   # "Keep editing": the next X goes to the tray again

    @staticmethod
    def _end_app() -> None:
        QTimer.singleShot(0, QApplication.instance().quit)

    def _hide_to_tray(self) -> None:
        self._save_geometry()
        self.hide()
        self._set_refresh_paused(True)
        if not self.ctx.settings.get("tray_note_shown"):
            self.ctx.settings.set("tray_note_shown", True)
            self.tray.showMessage("Nexus is still running",
                                  "Click its icon by the clock to open it, or right-click it to quit. "
                                  "You can change this in Settings.", self.tray.icon())

    def _set_refresh_paused(self, paused: bool) -> None:
        """Only screen refreshes stop while hidden. The game link, overlays, parser and hotkeys never do."""
        if paused:
            self._panel_timer.stop()
        elif not self._panel_timer.isActive():
            self._refresh_addon_panels()
            self._panel_timer.start()
        for page in self.pages:
            if hasattr(page, 'set_refresh_paused'):
                page.set_refresh_paused(paused)

    # --- window behaviour -------------------------------------------------
    def showEvent(self, event):
        theme.title_bar(self)
        super().showEvent(event)

    def resizeEvent(self, event):
        self._fit_sidebar()
        super().resizeEvent(event)
        if self.isVisible() and hasattr(self, '_geometry_timer'):
            self._geometry_timer.start()

    def _fit_sidebar(self) -> None:
        """Icon rail when narrow; otherwise 220px, or wider when large text needs it (I1: at 130% the brand
        and "Skillchain Calculator" were cut off)."""
        compact = self.width() < COLLAPSE_BELOW
        self.brand.setVisible(not compact)
        for b in self.nav_buttons:
            b.set_compact(compact)
        if compact:
            self.sidebar.setFixedWidth(64)
            return
        margins = self.sidebar.layout().contentsMargins()
        widest = max([self.brand.sizeHint().width()] + [b.sizeHint().width() for b in self.nav_buttons])
        self.sidebar.setFixedWidth(max(220, widest + margins.left() + margins.right()))

    def _refresh_addon_panels(self) -> None:
        groups = self._panel_catalog.scan(self.ctx.windower_dir)
        changed = False
        for addon_key in self._addon_pages.keys() - groups.keys():
            page, button = self._addon_pages.pop(addon_key)
            if self.stack.currentWidget() is page:
                self.show_page("gear")
            self.pages.remove(page)
            self.nav_buttons.remove(button)
            self.nav_group.removeButton(button)
            self.sidebar.layout().removeWidget(button)
            self.stack.removeWidget(page)
            button.hide()
            button.deleteLater()
            page.deleteLater()
            changed = True
        for addon_key, panels in groups.items():
            if addon_key in self._addon_pages:
                page, button = self._addon_pages[addon_key]
                page.set_panels(panels)
                button.set_icon_path(page.icon)
                if button.title != page.title:
                    button.title = page.title
                    button.setToolTip(page.title)
                    if self.stack.currentWidget() is page:
                        self.page_title.setText(page.title)
                    changed = True
            else:
                page = AddonPanelPage(self.ctx, addon_key)
                page.set_panels(panels)
                button = NavButton(PANEL_ICON, page.title, page.icon)
                button.clicked.connect(lambda _checked=False, p=page: self.show_page(p.key))
                self.nav_group.addButton(button)
                self.pages.append(page)
                self.nav_buttons.append(button)
                self.stack.addWidget(page)
                # Addon panels sit before the separator above Settings.
                sidebar = self.sidebar.layout()
                sidebar.insertWidget(sidebar.count() - 3, button)
                self._addon_pages[addon_key] = (page, button)
                changed = True
        if changed:
            self._fit_sidebar()

    def _sets_page(self):
        return next((page for page in self.pages if page.key == 'sets'), None)

    def closeEvent(self, event):
        if (self.tray is not None and not self._quitting and not getattr(self, '_closing_for_update', False)
                and self.ctx.settings.get("close_to_tray") is not False):   # on by default
            event.ignore()
            self._hide_to_tray()
            return
        # Staged swaps ask first (D11), except when an accepted update is closing the app (D45).
        # Every question is asked before anything is dropped, so "Keep editing" on a later one loses nothing.
        sets_page = self._sets_page()
        if not getattr(self, '_closing_for_update', False) and sets_page is not None                 and not sets_page.confirm_discard(discard=False):
            event.ignore()
            return
        hotkeys_page = next((page for page in self.pages if page.key == 'hotkeys'), None)
        if (not getattr(self, '_closing_for_update', False) and hotkeys_page is not None
                and not hotkeys_page.confirm_discard(discard=False)):
            self.show_page('hotkeys')
            event.ignore()
            return
        addons_page = next((page for page in self.pages if page.key == 'addons'), None)
        if (not getattr(self, '_closing_for_update', False) and addons_page is not None
                and not addons_page.confirm_discard(discard=False)):
            self.show_page('addons')
            addons_page.open_treasury_tab()
            event.ignore()
            return
        if sets_page is not None:
            sets_page.discard_sessions()
        service = getattr(self.ctx, '_equipment_service', None)
        if service is not None:
            service.close()
        self._panel_timer.stop()
        self._save_geometry()
        super().closeEvent(event)
        if self.tray is not None:
            self.tray.hide()
            self._end_app()

    def _save_geometry(self) -> None:
        self.ctx.settings.set("window_geometry", bytes(self.saveGeometry().toHex()).decode())

    def moveEvent(self, event):
        super().moveEvent(event)
        if self.isVisible() and hasattr(self, '_geometry_timer'):
            self._geometry_timer.start()

    def compare_in_sets(self, character: str, job: str, slot: str, item_id, name: str) -> bool:
        """Guides' "Compare in Sets": Sets takes the guide's character and job, then the app shows it (D47)."""
        sets_page = self._sets_page()
        if sets_page is None or not sets_page.compare_from_guide(character, job, slot, item_id, name):
            return False
        self.show_page('sets')
        return True

    def fill_from_guide(self, character: str, job: str, guide_id: str) -> bool:
        """Guides' "Fill GearSwap set…": opens the fill on Sets when Sets shows that character's job from a Nexus
        profile (contract v1.2 section 5); otherwise says what to open first."""
        sets_page = self._sets_page()
        read = getattr(sets_page, 'read', None) if sets_page is not None else None
        ready = (read is not None and read.framework is not None and read.job == job
                 and (not character or read.character.casefold() == character.casefold()))
        if not ready:
            who = f"{character}'s" if character else 'your'
            QMessageBox.information(self, 'Fill GearSwap set',
                                    f'Open {who} {job} on the Sets page first. It needs a Nexus GearSwap profile.')
            return False
        self.show_page('sets')
        return sets_page.open_fill_from_guide(guide_id)

    def show_page(self, key: str) -> None:
        for i, page in enumerate(self.pages):
            if page.key == key:
                self.stack.setCurrentWidget(page)
                self.nav_buttons[i].setChecked(True)
                self.page_title.setText(page.title)
                self.ctx.settings.set("last_page", key)
                page.on_shown()
                return
        self.show_page("gear")

    def show_status(self, text: str) -> None:
        self.status_line.setText(text)
        self._status_timer.start()

    def apply_text_scale(self, scale: float) -> None:
        self.ctx.settings.set("text_scale", scale)
        theme.set_text_scale(QApplication.instance(), scale)
        QTimer.singleShot(0, self._fit_sidebar)  # sizes are only right once the new style is applied

    # --- game, setup and Windower folder ----------------------------------
    def _on_game_state(self, state: dict) -> None:
        name, job, sub = state.get("player_name", ""), state.get("main_job", ""), state.get("sub_job", "")
        pairing = f"{job}/{sub}" if sub else job
        self.game_pill.setText(f"{name} · {pairing}" if name else "Game connected")
        widgets.set_tone(self.game_pill, "success")
        # The addon reports in when it (re)loads, e.g. after an update; the checks are a few small file reads.
        self.refresh_setup_pill()

    def _on_connection(self, connected: bool) -> None:
        if not connected:
            # Every multibox character closed (goodbye or no heartbeat for 30 s).
            self.game_pill.setText("Game not connected")
            widgets.set_tone(self.game_pill, "")

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.ActivationChange and self.isActiveWindow():
            self.refresh_setup_pill()  # back from updating the addon or init.txt by hand

    def setup_steps(self) -> list:
        return setup_check.run_checks(self.ctx.windower_dir, self.ctx.bridge.running_addons())

    def setup_summary(self) -> tuple:
        return setup_check.summary(self.setup_steps())

    def refresh_setup_pill(self) -> None:
        done, total = self.setup_summary()
        self.setup_pill.setText(f"Setup {done} of {total}")
        self.setup_pill.setVisible(done < total)

    def open_setup(self) -> None:
        SetupDialog(self).exec()
        self.ctx.settings.set("setup_dismissed", True)
        self.refresh_setup_pill()

    def choose_windower(self) -> None:
        start = self.ctx.windower_dir or os.path.expanduser("~")
        path = QFileDialog.getExistingDirectory(self, "Choose your Windower4 folder", start)
        if not path:
            return
        if not windower.is_windower_dir(path):
            QMessageBox.warning(self, "Not a Windower folder",
                                "That folder doesn't contain windower.exe or an addons folder.")
            return
        norm = os.path.normpath(path)
        current = os.path.normpath(self.ctx.windower_dir) if self.ctx.windower_dir else ""
        if os.path.normcase(norm) != os.path.normcase(current):
            addons_page = next((page for page in self.pages if page.key == 'addons'), None)
            if addons_page is not None and not addons_page.confirm_discard(discard=True):
                self.show_page('addons')
                addons_page.open_treasury_tab()
                return
        self.ctx.set_windower_dir(norm)
        self.show_status(f"Using Windower at {path}")

    # --- updates ----------------------------------------------------------
    def check_for_updates(self, manual: bool = False) -> None:
        job = _UpdateCheck(self.ctx.version)
        job.signals.found.connect(lambda info: self._update_result(info, manual))
        job.signals.failed.connect(lambda err: manual and QMessageBox.warning(
            self, "Update check failed", f"Couldn't reach GitHub:\n\n{err}"))
        self._update_job = job
        QThreadPool.globalInstance().start(job)

    def _update_result(self, info, manual: bool) -> None:
        self.update_info = info
        if info:
            self.update_pill.setText(f"v{info['version']} available")
            self.update_pill.show()
            if manual:
                self._offer_update(info)
        elif manual:
            QMessageBox.information(self, "Up to date", f"You're on the latest version (v{self.ctx.version}).")

    def _offer_update(self, info) -> None:
        if not info:
            return
        sets_page = self._sets_page()
        swaps, sets = sets_page.staged_summary() if sets_page is not None else (0, 0)
        staged = f"{staged_text(swaps, sets)} will be discarded." if swaps else ''
        hotkeys_page = next((page for page in self.pages if page.key == 'hotkeys'), None)
        if hotkeys_page is not None and hotkeys_page.has_unsaved_changes():
            n = hotkeys_page.change_count()
            lost = (f"{n} hotkey change{'s' if n != 1 else ''} you haven't applied "
                    f"will be discarded.")
            staged = f"{staged} {lost}".strip()
        addons_page = next((page for page in self.pages if page.key == 'addons'), None)
        if addons_page is not None and addons_page.has_unsaved_changes():
            n = addons_page.unsaved_change_count()
            lost = (f"{n} Treasury list{'s' if n != 1 else ''} with unsaved changes "
                    f"will be discarded.")
            staged = f"{staged} {lost}".strip()
        if not update_dialog.ask(self, info, self.ctx.version, staged):
            return
        try:
            script = update_dialog.download(self, info, os.path.abspath(os.sys.executable))
        except Exception as e:
            QMessageBox.critical(self, "Update failed",
                                 f"The update didn't download, so nothing changed.\n\n{e}\n\n"
                                 "Try again from the update button. Your data is not touched.")
            return
        if not script:
            self.show_status("Update cancelled.")
            return
        updater.launch_swap(script)
        if sets_page is not None:
            sets_page.discard_sessions()
        self._closing_for_update = True   # the update question already covered staged swaps (D45)
        self.close()
