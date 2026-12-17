"""LC-47 H2: keyboard layouts and the virtual keyboard widget."""
import pytest
from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QKeyEvent

from vanadiel_nexus.core import hotkey_profile as hp, keyboard_layouts as kl
from vanadiel_nexus.ui.virtual_keyboard import VirtualKeyboard, key_event_parts

MAIN_KEYS = set('abcdefghijklmnopqrstuvwxyz0123456789') | {'`', '-', '=', 'escape', 'tab', 'enter', 'space',
                                                            'backspace', 'ctrl', 'alt', 'shift', 'win'}
FKEYS = {f'f{n}' for n in range(1, 13)}
NUMPAD = {f'numpad{n}' for n in range(10)} | {'numpad.', 'numpad+', 'numpad-', 'numpad*', 'numpad/', 'numpadenter'}


@pytest.mark.parametrize('layout_id', list(kl.LAYOUTS))
def test_every_layout_has_main_block_and_f_keys(layout_id):
    names = kl.key_names(kl.LAYOUTS[layout_id])
    assert MAIN_KEYS <= names
    assert FKEYS <= names
    non_mod = [k.name for row in kl.LAYOUTS[layout_id].rows for k in row
               if k.name and k.name not in kl.MODIFIER_KEYS and k.name != 'fn']
    assert len(non_mod) == len(set(non_mod)), 'a key appears twice'


def test_numpad_only_on_full_and_96_and_fn_row_only_on_65_60():
    for lid, layout in kl.LAYOUTS.items():
        has_numpad = NUMPAD <= kl.key_names(layout)
        assert has_numpad == (lid in ('100', '96')), lid
        assert layout.fn_row == (lid in ('65', '60')), lid
    assert kl.get_layout('nope').id == kl.DEFAULT_LAYOUT


def test_sixty_percent_main_rows_line_up():
    assert {kl.row_width(row) for row in kl.LAYOUTS['60'].rows[1:]} == {15}


def test_key_names_are_windower_names_or_known_unbindables():
    known_unbindable = {'[', ']', '\\', ';', "'", ',', '.', '/', 'capslock', 'numlock', 'printscreen', 'scrolllock',
                        'pause', 'fn'}
    for layout in kl.LAYOUTS.values():
        for name in kl.key_names(layout) - kl.MODIFIER_KEYS:
            assert hp.key_supported(name) or name in known_unbindable, (layout.id, name)


@pytest.fixture
def board(qtbot):
    w = VirtualKeyboard('96')
    qtbot.addWidget(w)
    w.resize(900, 300)
    w.show()
    qtbot.waitExposed(w)
    return w


def _center(w, name):
    r = w.rect_of(name)
    assert r is not None, name
    return QPoint(int(r.center().x()), int(r.center().y()))


def test_click_reports_bindable_keys_and_modifiers_only(board, qtbot):
    with qtbot.waitSignal(board.key_clicked) as hit:
        qtbot.mouseClick(board, Qt.LeftButton, pos=_center(board, 'e'))
    assert hit.args == ['e']
    with qtbot.waitSignal(board.modifier_clicked) as mod:
        qtbot.mouseClick(board, Qt.LeftButton, pos=_center(board, 'ctrl'))
    assert mod.args == ['ctrl']
    with qtbot.assertNotEmitted(board.key_clicked):
        qtbot.mouseClick(board, Qt.LeftButton, pos=_center(board, '['))


def test_states_unusable_and_layout_switch(board):
    board.set_states({'e': 'mine', 'p': 'conflict', 'c': 'game', 'k': 'editing'})
    assert [board.state_of(n) for n in ('e', 'p', 'c', 'k', 'q', ';')] == [
        'mine', 'conflict', 'game', 'editing', 'free', 'unusable']
    board.set_layout('60')
    assert board.layout_id == '60' and board.rect_of('numpad5') is None and board.rect_of('f9') is not None
    board.set_layer({'ctrl'})
    assert board.layer() == {'ctrl'}
    board.grab()   # paints every state without error


def test_scales_down_to_fit_narrow_window(board):
    board.resize(500, 200)
    rects = board.key_rects()
    assert max(r.right() for r, _k in rects) <= 500
    assert board.heightForWidth(500) < board.heightForWidth(1200)


def _key(key, mods=Qt.NoModifier, vk=0, text=''):
    return QKeyEvent(QEvent.KeyPress, key, mods, 0, vk, 0, text)


@pytest.mark.parametrize('event,expected', [
    (_key(Qt.Key_E, Qt.ControlModifier, 0x45), ({'ctrl'}, 'e')),
    (_key(Qt.Key_Exclam, Qt.ShiftModifier, 0x31), ({'shift'}, '1')),         # Shift+1 is still "1"
    (_key(Qt.Key_5, Qt.KeypadModifier, 0x65), (set(), 'numpad5')),
    (_key(Qt.Key_Enter, Qt.KeypadModifier, 0x0D), (set(), 'numpadenter')),
    (_key(Qt.Key_F12, Qt.AltModifier, 0x7B), ({'alt'}, 'f12')),
    (_key(Qt.Key_QuoteLeft, Qt.ControlModifier, 0xC0), ({'ctrl'}, '`')),
    (_key(Qt.Key_K, Qt.MetaModifier, 0x4B), ({'win'}, 'k')),
    
    (_key(Qt.Key_F9), (set(), 'f9')),                                         # no native code: Qt key fallback
    (_key(Qt.Key_Plus, Qt.KeypadModifier), (set(), 'numpad+')),
])
def test_key_event_parts(event, expected):
    mods, name = key_event_parts(event)
    assert (set(mods), name) == expected


def test_lone_modifier_press_has_no_key():
    assert key_event_parts(_key(Qt.Key_Control, Qt.ControlModifier, 0x11))[1] is None


def _at(layout_id):
    """Windower key name -> (row, x) of its left edge in key units."""
    out = {}
    for r, row in enumerate(kl.get_layout(layout_id).rows):
        x = 0.0
        for key in row:
            if key.name and key.name not in out:
                out[key.name] = (r, x)
            x += key.width
    return out


def test_96_matches_owners_rk_f99():
    # the owner's 2026-12-05 live test: F-keys beside Esc, PrtSc, Del over Backspace, Home over Num, then Ins/PgUp/PgDn.
    at = _at('96')
    top = [name for name, (row, _x) in sorted(at.items(), key=lambda kv: kv[1]) if row == 0]
    assert top == ['escape'] + [f'f{n}' for n in range(1, 13)] + ['printscreen', 'delete', 'home', 'insert',
                                                                  'pageup', 'pagedown']
    assert at['home'][1] == at['numlock'][1]
    assert at['backspace'][1] < at['delete'][1] < at['backspace'][1] + 2
    # Arrows line up; the numpad bottom row sits one key right of the arrows.
    assert at['up'][1] == at['down'][1]
    assert at['right'][1] == at['numpad1'][1] and at['numpad0'][1] == at['numpad2'][1]
    assert at['numpad.'][1] == at['numpad3'][1]


@pytest.mark.parametrize('layout_id', ['100', '96'])
def test_numpad_plus_and_enter_are_two_rows_tall(layout_id, qtbot):
    w = VirtualKeyboard(layout_id)
    qtbot.addWidget(w)
    w.resize(1200, 400)
    for tall, beside in (('numpad+', 'numpad9'), ('numpadenter', 'numpad3')):
        t, b = w.rect_of(tall), w.rect_of(beside)
        assert t.top() == b.top() and t.height() > 1.9 * b.height(), (layout_id, tall)
    # Nothing else is drawn under the tall keys.
    for rect, key in w.key_rects():
        if key.name not in ('numpad+', 'numpadenter'):
            assert not rect.intersects(w.rect_of('numpad+')) and not rect.intersects(w.rect_of('numpadenter')), key
