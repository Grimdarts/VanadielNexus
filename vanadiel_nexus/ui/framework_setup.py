"""Install dialog for the GearSwap framework (Settings → GearSwap framework → Set up a character…).

The player picks a scanned character and the jobs to set up. Jobs that already have a GearSwap file are listed
with the reason and can't be ticked: Nexus never replaces a player's file. The install runs off the UI thread
(it reads the new profile back through the trusted reader) and every refusal is shown in the dialog.
"""
from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QGridLayout, QVBoxLayout

from ..core import framework_install, framework_setup
from . import framework_recovery, widgets

WARNING = "#F59E0B"
COLUMNS = 6


class _Signals(QObject):
    done = Signal(object, str)          # (InstallResult or None, error message)


class _Install(QRunnable):
    def __init__(self, run, kwargs):
        super().__init__()
        self.run_install, self.kwargs = run, kwargs
        self.signals = _Signals()

    def run(self):
        try:
            result = self.run_install(**self.kwargs)
        except framework_install.InstallError as error:
            self.signals.done.emit(None, str(error))
        except Exception as error:      # noqa: BLE001 - anything else is still shown, never swallowed
            self.signals.done.emit(None, f'The install stopped unexpectedly: {error}')
        else:
            self.signals.done.emit(result, '')


def _install(windower_dir, app_data_dir, **kwargs):
    return framework_install.install(windower_dir, app_data_dir, **kwargs)


class InstallDialog(QDialog):
    """`run_install(windower_dir, app_data_dir, **kwargs)` defaults to framework_install.install and `run_add` to
    framework_install.add_jobs (a character Nexus already set up gets the jobs added to its profile); tests replace
    them. `pool=None` runs the install inline (tests); the app passes the global thread pool."""

    def __init__(self, ctx, parent=None, run_install=None, pool=QThreadPool.globalInstance(), appdata=None,
                 run_add=None):
        super().__init__(parent)
        self.ctx = ctx
        self.run_install = run_install or _install
        self.run_add = run_add or framework_install.add_jobs
        self.pool = pool
        self.appdata = appdata
        self.result = None
        self.boxes = {}
        self.profile = None             # the character's Nexus profile, when it has one
        self.setWindowTitle('Set up GearSwap')
        self.setMinimumWidth(620)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 18, 20, 16)
        outer.setSpacing(12)
        self.heading = widgets.label('Set up GearSwap for a character', 'SectionTitle')
        outer.addWidget(self.heading)

        self.characters = framework_setup.characters(getattr(ctx, 'server_snapshots', None))
        self.character = QComboBox()
        for character in self.characters:
            self.character.addItem(character.name)
        self.no_characters = widgets.label('No character scanned yet. Log in, type //vn scan in game, then open '
                                           'this again.', wrap=True)
        self.no_characters.setStyleSheet(f'color: {WARNING};')
        self.no_characters.setVisible(not self.characters)
        outer.addLayout(widgets.hbox(widgets.label('Character', 'Caption'), self.character, None))
        outer.addWidget(self.no_characters)

        outer.addWidget(widgets.label('Jobs to set up', 'Caption'))
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(16)
        self.grid.setVerticalSpacing(8)
        outer.addLayout(self.grid)
        self.select_all = widgets.button('Select all', 'ghost', lambda: self._tick_all(True))
        self.clear = widgets.button('Clear', 'ghost', lambda: self._tick_all(False))
        outer.addLayout(widgets.hbox(self.select_all, self.clear, None))
        self.blocked = widgets.label('', 'Caption', wrap=True)
        outer.addWidget(self.blocked)

        outer.addWidget(widgets.label(
            "Nexus adds its own files to GearSwap's data folder: the PlayerSystem framework, a profile folder for "
            'this character with starter gear files, and one small file per job. It never changes, renames or '
            'deletes a GearSwap file you wrote.', 'Caption', wrap=True))
        self.error = widgets.label('', wrap=True)
        self.error.setStyleSheet(f'color: {WARNING};')
        self.error.hide()
        outer.addWidget(self.error)

        self.cancel_btn = widgets.button('Cancel', on_click=self.reject)
        self.install_btn = widgets.button('Install', 'primary', self._start)
        outer.addLayout(widgets.hbox(None, self.cancel_btn, self.install_btn))

        self.character.currentIndexChanged.connect(self.error.hide)
        self.character.currentIndexChanged.connect(lambda _i: self._load_jobs())
        bridge_state = getattr(getattr(ctx, 'bridge', None), 'state', None) or {}
        current = bridge_state.get('player_name') or ''
        index = self.character.findText(current) if current else -1
        self.character.setCurrentIndex(max(index, 0))
        self._load_jobs()

    # ---- jobs ---------------------------------------------------------------------------------------------------

    def _chosen(self):
        index = self.character.currentIndex()
        return self.characters[index] if 0 <= index < len(self.characters) else None

    def _load_jobs(self):
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().hide()            # deleteLater waits for the event loop; don't paint it meanwhile
                item.widget().deleteLater()
        self.boxes = {}
        chosen = self._chosen()
        self.profile = None
        if chosen is not None:
            self.profile = next((p for p in framework_setup.installed_profiles(self.ctx.data_dir,
                                                                               self.ctx.windower_dir)
                                 if p.character.casefold() == chosen.name.casefold()), None)
        if self.profile is not None:
            self.heading.setText(f"Add jobs to {chosen.name}'s GearSwap")
            self.install_btn.setText('Add jobs')
        else:
            self.heading.setText('Set up GearSwap for a character')
            self.install_btn.setText('Install')
        if chosen is None:
            self.blocked.setText('')
            self._update_buttons()
            return
        choices = framework_setup.job_choices(self.ctx.windower_dir, chosen.name, self.appdata,
                                              app_data_dir=self.ctx.data_dir)
        bridge_state = getattr(getattr(self.ctx, 'bridge', None), 'state', None) or {}
        live = (bridge_state.get('player_name') or '').casefold() == chosen.name.casefold()
        current_job = (bridge_state.get('main_job') if live else '') or getattr(self.ctx, 'job', '') or ''
        current_job = current_job.upper()
        position = 0
        for choice in choices:
            if not choice.ok:
                continue
            box = QCheckBox(choice.job)
            box.setChecked(choice.job == current_job)
            box.toggled.connect(lambda _on: self._update_buttons())
            self.grid.addWidget(box, position // COLUMNS, position % COLUMNS)
            self.boxes[choice.job] = box
            position += 1
        blocked = [choice.reason for choice in choices if not choice.ok]
        self.blocked.setText('Not offered:\n' + '\n'.join(blocked) if blocked else '')
        self.blocked.setVisible(bool(blocked))
        self._update_buttons()

    def _tick_all(self, on):
        for box in self.boxes.values():
            box.setChecked(on)

    def selected_jobs(self):
        return [job for job, box in self.boxes.items() if box.isChecked()]

    def _update_buttons(self):
        self.install_btn.setEnabled(bool(self.selected_jobs()) and self._chosen() is not None)
        self.select_all.setEnabled(bool(self.boxes))
        self.clear.setEnabled(bool(self.boxes))

    # ---- install ------------------------------------------------------------------------------------------------

    def _start(self):
        chosen = self._chosen()
        jobs = self.selected_jobs()
        if chosen is None or not jobs:
            return
        self.error.hide()
        if self.profile is not None:
            run = self.run_add
            kwargs = dict(windower_dir=self.ctx.windower_dir, app_data_dir=self.ctx.data_dir,
                          profile_id=self.profile.profile_id, jobs=tuple(jobs),
                          journal_dir=framework_recovery.journal_dir(self.ctx.data_dir))
        else:
            try:
                profile_id = framework_setup.suggest_profile_id(self.ctx.windower_dir, chosen.name)
            except framework_install.InstallError as error:
                self.error.setText(str(error))
                self.error.show()
                self.resize(self.width(), max(self.height(), self.heightForWidth(self.width())))
                return
            run = self.run_install
            kwargs = dict(windower_dir=self.ctx.windower_dir, app_data_dir=self.ctx.data_dir, profile_id=profile_id,
                          character=chosen.name, server=chosen.server, jobs=tuple(jobs))
        if self.appdata is not None:
            kwargs['appdata'] = self.appdata
        self._idle_text = self.install_btn.text()
        self.install_btn.setEnabled(False)
        self.install_btn.setText('Adding…' if self.profile is not None else 'Installing…')
        self.cancel_btn.setEnabled(False)
        self.character.setEnabled(False)
        job = _Install(run, kwargs)
        job.signals.done.connect(self._finished)
        self._job = job                 # keep the signals object alive until it fires
        if self.pool is None:
            job.run()
        else:
            self.pool.start(job)

    def _finished(self, result, error):
        self.install_btn.setText(self._idle_text)
        self.cancel_btn.setEnabled(True)
        self.character.setEnabled(True)
        if error:
            self.error.setText(f'{"Not added" if self.profile is not None else "Not installed"}. {error}')
            self.error.show()
            self._load_jobs()           # something may have changed on disk meanwhile
            return
        self.result = result
        self.accept()
