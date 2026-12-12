"""Settle Nexus profile edits a crash left half done (contract §5 crash recovery), at app start and before Apply.

`framework_writer.recover_pending` clears entries whose file holds the old or the new bytes on its own; only a file
holding neither reaches the player, as "Restore backup" / "Keep current file".
"""
import os

from PySide6.QtWidgets import QMessageBox

from ..core import framework_writer
from . import theme


def journal_dir(data_dir: str) -> str:
    return os.path.join(data_dir, 'framework-journal')


def settle(parent, data_dir: str) -> bool:
    """True when nothing is left unsettled; False while the player still has to choose (or recovery failed)."""
    try:
        choices = framework_writer.recover_pending(journal_dir(data_dir))
    except Exception as error:  # noqa: BLE001 - recovery must never take the app down
        QMessageBox.information(parent, 'Unfinished edit', f'An unfinished edit could not be checked: {error}')
        return False
    for choice in choices:
        name = choice.destination.name if choice.destination else 'a file'
        box = QMessageBox(parent)
        box.setWindowTitle('Unfinished edit')
        box.setText(choice.problem or f'Nexus was writing {name} when it stopped. The file now holds neither the '
                                      'old nor the new version.')
        box.setInformativeText(f'Backup: {choice.backup}' if choice.backup else '')
        buttons = {box.addButton(option, QMessageBox.AcceptRole): option for option in choice.options}
        theme.fit_buttons(box)
        box.exec()
        option = buttons.get(box.clickedButton())
        if option is None:
            return False
        try:
            framework_writer.resolve_recovery(choice, option)
        except (framework_writer.WriterRefused, framework_writer.WriteFailed) as error:
            QMessageBox.information(parent, 'Unfinished edit', str(error))
            return False
    return True
