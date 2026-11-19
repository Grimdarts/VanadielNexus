import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QFont, QFontMetrics  # noqa: E402

from vanadiel_nexus.ui.equip_grid import STATES, CellData, EquipGrid, describe, elide_two_lines  # noqa: E402


@pytest.mark.parametrize('scale', [0.9, 1.0, 1.3])
def test_a_card_has_room_for_every_line_at_any_text_size(qtbot, monkeypatch, scale):
    """I-38: at 90% the name, bag and source lines overlapped because the card shrank but 12px text didn't.
    Offscreen fonts are short enough to fit a card sized by the scale alone, so the lines are made 20px tall here:
    a card that ignored its line heights would be 115px at 90% and fail."""
    from vanadiel_nexus.ui import equip_grid
    from vanadiel_nexus.ui.equip_grid import CELL_H

    class TallMetrics(QFontMetrics):
        def height(self):
            return 20

    monkeypatch.setattr(equip_grid, 'QFontMetrics', TallMetrics)
    monkeypatch.setattr(equip_grid, '_NEEDED_HEIGHT', {})
    grid = EquipGrid(scale)
    qtbot.addWidget(grid)
    grid.set_cells({'head': CellData('head', 'Staunch Tathlum +1 Long Name', 'owned', caption='Wardrobe 2',
                                     origin='From Idle.Standard')})
    grid.show()
    cell = grid.cells['head']
    tile_and_padding = (6 + 16 + 32 + 8) * scale
    assert cell.height() >= tile_and_padding + 2 * 20 + 2 * 20
    assert cell.height() >= round(CELL_H * scale)


@pytest.fixture
def grid(qtbot):
    widget = EquipGrid()
    qtbot.addWidget(widget)
    widget.show()
    return widget


def test_sixteen_cells_in_game_order(grid):
    assert list(grid.cells) == ['main', 'sub', 'range', 'ammo', 'head', 'neck', 'ear1', 'ear2',
                                'body', 'hands', 'ring1', 'ring2', 'back', 'waist', 'legs', 'feet']
    positions = [grid.grid.getItemPosition(grid.grid.indexOf(cell))[:2] for cell in grid.cells.values()]
    assert positions == [(i // 4, i % 4) for i in range(16)]


def test_missing_slots_render_not_set_and_every_state_reads_in_words(grid):
    grid.set_cells({'head': CellData('head', 'Hashishin Kavuk +2', 'owned', 'Wardrobe 3', badge='↑')})
    assert grid.cell('body').state == 'not_set'
    assert grid.cells['body'].accessibleName() == 'Body: not specified'
    assert grid.cells['head'].accessibleName() == 'Head: Hashishin Kavuk +2, owned, Wardrobe 3, upgrade available'
    for state in STATES:
        grid.set_cells({'neck': CellData('neck', 'Fotia Gorget', state, 'word')})
        grid.cells['neck'].grab()  # paints without error
        assert grid.cell('neck').state == state
    assert describe(CellData('ring2', 'Sroda Ring', 'unreachable', '⚠ Mog Safe 1')) == \
        'Ring 2: Sroda Ring, unreachable, Mog Safe 1'
    assert describe(CellData('feet', state='empty')) == 'Feet: unequip'
    grid.set_cells({'neck': CellData('neck', 'x', 'bogus')})
    assert grid.cell('neck').state == 'not_set'


def test_click_selects_and_emits(grid, qtbot):
    with qtbot.waitSignal(grid.cell_clicked) as signal:
        qtbot.mouseClick(grid.cells['ring2'], Qt.LeftButton)
    assert signal.args == ['ring2'] and grid.selected() == 'ring2'
    assert grid.cells['ring2'].selected and not grid.cells['ring2'].focused  # selection ≠ focus
    grid.select('head')
    assert grid.cells['head'].selected and not grid.cells['ring2'].selected


def test_arrow_keys_move_focus_in_grid_order_and_enter_opens(grid, qtbot):
    grid.setFocus(Qt.TabFocusReason)
    qtbot.keyClick(grid, Qt.Key_Right)
    qtbot.keyClick(grid, Qt.Key_Down)
    assert grid.focused_slot() == 'neck'
    assert grid.cells['neck'].focused and not grid.cells['neck'].selected
    qtbot.keyClick(grid, Qt.Key_Down)
    qtbot.keyClick(grid, Qt.Key_Down)
    qtbot.keyClick(grid, Qt.Key_Down)  # clamps at the last row
    assert grid.focused_slot() == 'waist'
    with qtbot.waitSignal(grid.cell_clicked) as signal:
        qtbot.keyClick(grid, Qt.Key_Return)
    assert signal.args == ['waist'] and grid.selected() == 'waist'
    assert grid.accessibleName().startswith('Waist:')


def test_names_keep_their_tier_suffix_when_elided():
    font = QFont()
    font.setPixelSize(13)
    metrics = QFontMetrics(font)
    width = metrics.horizontalAdvance("Chasseur's Culottes")
    lines = elide_two_lines("Chasseur's Culottes Extraordinaire Magnifique +3", metrics, width)
    assert lines[0] == "Chasseur's Culottes" and lines[1].endswith('+3') and '…' in lines[1]
    assert elide_two_lines('Sroda Ring', metrics, metrics.horizontalAdvance('Sroda Ring')) == ['Sroda Ring']


def test_cells_grow_with_text_scale(grid):
    assert grid.cells['main'].width() == 112
    grid.set_scale(1.3)
    assert grid.cells['main'].width() == round(112 * 1.3) and grid.cells['main'].height() == round(128 * 1.3)
    grid.cells['main'].grab()


def test_keyboard_context_menu_uses_the_focused_cell(grid, qtbot):
    grid.select('head')
    with qtbot.waitSignal(grid.cell_context_requested) as signal:
        qtbot.keyClick(grid, Qt.Key_Menu)
    assert signal.args[0] == 'head'
    assert grid.selected() == 'head'
    assert grid._keyboard


def test_staged_planned_problem_and_origin_cards_paint_and_read_in_words(grid):
    """DT4/D13: Staged/Planned word, struck baseline, problem text and origin line all paint without error."""
    cells = {
        'head': CellData('head', 'Hashishin Kavuk +3', 'owned', 'Wardrobe 3', origin='Set here', staged='staged',
                         baseline_name='Hashishin Kavuk +2', note='x', badge='↑'),
        'body': CellData('body', 'Nyame Mail', 'missing', origin='From SavageBlade.Attack', staged='planned',
                         baseline_name='Not specified'),
        'ring1': CellData('ring1', 'Sroda Ring', 'missing', origin='Set here', staged='staged',
                          baseline_name='Chirich Ring +1', problem='Copy no longer found'),
        'feet': CellData('feet', state='empty', origin='Removes gear'),
        'neck': CellData('neck', 'Fotia Gorget', 'owned', 'Wardrobe 2', origin='From ' + 'Very.Long.Set.Path' * 4),
    }
    grid.set_cells(cells)
    for slot in cells:
        grid.cells[slot].grab()
    grid.set_dimmed(True)
    grid.cells['head'].grab()
    assert grid.cells['head'].accessibleName() == \
        'Head: Hashishin Kavuk +3, staged, replacing Hashishin Kavuk +2, Wardrobe 3'
    assert grid.cells['body'].accessibleName() == 'Body: Nyame Mail, planned, replacing Not specified'
    assert grid.cells['ring1'].accessibleName() == \
        'Ring 1: Sroda Ring, staged, replacing Chirich Ring +1, Copy no longer found'
