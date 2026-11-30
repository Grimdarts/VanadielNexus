"""A26: picking a different suggestion refills the fields the app filled, never what the player typed."""
import os
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from vanadiel_nexus.ui.forms import Field, FormDialog  # noqa: E402

FIXTURE = str(Path(__file__).parents[1] / 'fixtures' / 'gearswap')
FIELDS = [Field('name', 'Item', required=True), Field('slot', 'Slot'), Field('notes', 'Notes', 'long')]


def dialog(qtbot, prefill):
    dlg = FormDialog(None, 'Add', FIELDS, completions=['A', 'B'], on_complete=prefill)
    qtbot.addWidget(dlg)
    return dlg


def test_a_new_pick_replaces_what_the_last_pick_filled(qtbot):
    table = {'Cape': {'slot': 'Back', 'notes': 'from catalog'}, 'Sword': {'slot': 'Main'}}
    dlg = dialog(qtbot, lambda name: table.get(name, {}))
    dlg.fill(table['Cape'])
    assert dlg.inputs['slot'].text() == 'Back'
    dlg.fill(table['Sword'])
    assert dlg.inputs['slot'].text() == 'Main'
    # The new pick says nothing about notes, so the old pick's auto-filled notes go too
    assert dlg.inputs['notes'].toPlainText() == ''


def test_a_pick_with_nothing_to_fill_clears_the_old_auto_fill(qtbot):
    dlg = dialog(qtbot, None)
    dlg.fill({'slot': 'Back'})
    dlg.fill({})  # e.g. a Potion: not equipment, so no slot
    assert dlg.inputs['slot'].text() == ''


def test_what_the_player_typed_is_never_replaced(qtbot):
    dlg = dialog(qtbot, None)
    dlg.inputs['slot'].setText('Ring 2')
    dlg.fill({'slot': 'Back'})
    assert dlg.inputs['slot'].text() == 'Ring 2'
    # An auto-filled value the player then edits becomes theirs
    dlg.inputs['slot'].setText('')
    dlg.fill({'slot': 'Back'})
    dlg.inputs['slot'].setText('Back (mine)')
    dlg.fill({'slot': 'Main'})
    assert dlg.inputs['slot'].text() == 'Back (mine)'
    dlg.fill({})
    assert dlg.inputs['slot'].text() == 'Back (mine)'


def test_wishlist_cape_then_sword_moves_the_slot(qtbot, tmp_path, monkeypatch):
    """The exact A26 case on the Wishlist page, with the game's own item list."""
    monkeypatch.setenv('VN_DATA_DIR', str(tmp_path / 'data'))
    from tests.conftest import register_for_disposal
    from vanadiel_nexus.ui.context import AppContext
    from vanadiel_nexus.ui.pages.wishlist import WishlistPage
    ctx = register_for_disposal(AppContext('test'))
    ctx.windower_dir = FIXTURE
    page = WishlistPage(ctx)
    qtbot.addWidget(page)
    from vanadiel_nexus.ui.pages import wishlist
    dlg = FormDialog(page, 'Add to wishlist', wishlist.FIELDS, {'job': 'All'},
                     completions=page._suggestions(), on_complete=page._catalog_prefill)
    qtbot.addWidget(dlg)
    name = dlg.inputs['name']
    name.setText("Rosmerta's Cape")
    dlg.fill(page._catalog_prefill("Rosmerta's Cape"))
    assert dlg.inputs['slot'].text() == 'Back'
    name.setText('Naegling')
    dlg.fill(page._catalog_prefill('Naegling'))
    assert dlg.inputs['slot'].text() == 'Main / Sub'  # a one-handed weapon fits either hand
    name.setText('Chocobo Bedding')
    dlg.fill(page._catalog_prefill('Chocobo Bedding'))
    assert dlg.inputs['slot'].text() == ''
