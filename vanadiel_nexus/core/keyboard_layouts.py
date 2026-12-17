"""Keyboard layouts for the Hotkeys page's virtual keyboard (LC-47 slice H2). Qt-free.

Each layout is a list of rows; each row is a list of `Key`s laid left to right in key units (1u = one letter key).
A `Key` with `name=None` is an empty gap. Names are Windower key names (`core/hotkey_profile.key_supported` decides
which can take a Nexus hotkey); modifier keys use 'ctrl', 'alt', 'shift', 'win', 'apps' and are never bindable keys.

Six sizes (owner, CLAUDE-20261129-01 Q9/Q13). '96' follows a 96% "1800" board like the Royal Kludge RK F99:
numpad kept, arrows tucked under the right Shift, nav keys in a column. 65% and 60% boards have no F-row; their F-keys
live on an Fn layer, so those layouts carry an extra row marked `fn_row` (the game still sees F9 as F9).
"""
from dataclasses import dataclass

MODIFIER_KEYS = frozenset({'ctrl', 'alt', 'shift', 'win', 'apps'})


@dataclass(frozen=True)
class Key:
    name: str | None          # Windower key name; None = gap
    label: str = ''
    width: float = 1.0
    rows: int = 1             # 2 = a tall key (numpad + and Enter); the row below holds a gap where it reaches


@dataclass(frozen=True)
class Layout:
    id: str
    title: str
    rows: tuple               # tuple of tuple[Key]
    fn_row: bool = False      # the first row is an Fn layer (65% / 60%)
    row_gap_after: int = -1   # index of the row followed by a small gap (the F-row)


def _k(name, label=None, width=1.0):
    return Key(name, label if label is not None else (name.upper() if len(name) == 1 else name), width)


def _gap(width):
    return Key(None, '', width)


def _f(n):
    return Key(f'f{n}', f'F{n}')


_DIGITS = [Key('`', '`')] + [Key(str(d), str(d)) for d in (1, 2, 3, 4, 5, 6, 7, 8, 9, 0)] + [Key('-', '-'), Key('=', '=')]
_QWERTY = [Key(c, c.upper()) for c in 'qwertyuiop'] + [Key('[', '['), Key(']', ']')]
_HOME = [Key(c, c.upper()) for c in 'asdfghjkl'] + [Key(';', ';'), Key("'", "'")]
_BOTTOM = [Key(c, c.upper()) for c in 'zxcvbnm'] + [Key(',', ','), Key('.', '.'), Key('/', '/')]

ESC = Key('escape', 'Esc')
TAB = Key('tab', 'Tab', 1.5)
CAPS = Key('capslock', 'Caps', 1.75)
BKSP = Key('backspace', 'Bksp', 2)
BSLASH = Key('\\', '\\', 1.5)
ENTER = Key('enter', 'Enter', 2.25)
LSHIFT = Key('shift', 'Shift', 2.25)
RSHIFT_FULL = Key('shift', 'Shift', 2.75)
INS, DEL, HOME, END = Key('insert', 'Ins'), Key('delete', 'Del'), Key('home', 'Home'), Key('end', 'End')
PGUP, PGDN = Key('pageup', 'PgUp'), Key('pagedown', 'PgDn')
UP, DOWN, LEFT, RIGHT = Key('up', '↑'), Key('down', '↓'), Key('left', '←'), Key('right', '→')
CTRL, WIN, ALT, FN, APPS = Key('ctrl', 'Ctrl', 1.25), Key('win', 'Win', 1.25), Key('alt', 'Alt', 1.25), \
    Key('fn', 'Fn', 1.25), Key('apps', 'Menu', 1.25)


def _num(name, label, width=1.0):
    return Key(name, label, width)


NUMLOCK = _num('numlock', 'Num')
NP = {d: _num(f'numpad{d}', str(d)) for d in range(10)}
NP_DIV, NP_MUL, NP_SUB = _num('numpad/', '/'), _num('numpad*', '*'), _num('numpad-', '−')
NP_ADD, NP_DOT, NP_ENT = Key('numpad+', '+', 1, 2), _num('numpad.', '.'), Key('numpadenter', 'Ent', 1, 2)

F_ROW_TKL = [ESC, _gap(1)] + [_f(n) for n in range(1, 5)] + [_gap(.5)] + [_f(n) for n in range(5, 9)] + [_gap(.5)] \
    + [_f(n) for n in range(9, 13)]
SPACE_ROW = [CTRL, WIN, ALT, Key('space', 'Space', 6.25), ALT, FN, APPS, CTRL]


def _full():
    return Layout('100', 'Full size (100%)', (
        tuple(F_ROW_TKL + [_gap(.25), Key('printscreen', 'PrtSc'), Key('scrolllock', 'ScrLk'), Key('pause', 'Pause')]),
        tuple(_DIGITS + [BKSP, _gap(.25), INS, HOME, PGUP, _gap(.25), NUMLOCK, NP_DIV, NP_MUL, NP_SUB]),
        tuple([TAB] + _QWERTY + [BSLASH, _gap(.25), DEL, END, PGDN, _gap(.25), NP[7], NP[8], NP[9], NP_ADD]),
        tuple([CAPS] + _HOME + [ENTER, _gap(3.5), NP[4], NP[5], NP[6]]),
        tuple([LSHIFT] + _BOTTOM + [RSHIFT_FULL, _gap(1.25), UP, _gap(1.25), NP[1], NP[2], NP[3], NP_ENT]),
        tuple(SPACE_ROW + [_gap(.25), LEFT, DOWN, RIGHT, _gap(.25), Key('numpad0', '0', 2), NP_DOT]),
    ), row_gap_after=0)


def _ninety_six():
    # 1800-style, laid out from the owner's RK F99 (2026-12-05): Esc and F1-F12 side by side, PrtSc, Del over Backspace,
    # then Home (over Num), Ins, PgUp, PgDn. Arrows under the right Shift with the numpad shifted one key; numpad + and
    # Ent are two rows tall. End has no key of its own on this board.
    return Layout('96', '96% compact (like the RK F99)', (
        tuple([ESC] + [_f(n) for n in range(1, 13)] + [Key('printscreen', 'PrtSc'), DEL, _gap(.25),
                                                        HOME, INS, PGUP, PGDN]),
        tuple(_DIGITS + [BKSP, _gap(.25), NUMLOCK, NP_DIV, NP_MUL, NP_SUB]),
        tuple([TAB] + _QWERTY + [BSLASH, _gap(.25), NP[7], NP[8], NP[9], NP_ADD]),
        tuple([CAPS] + _HOME + [ENTER, _gap(.25), NP[4], NP[5], NP[6], _gap(1)]),
        tuple([LSHIFT] + _BOTTOM + [Key('shift', 'Shift', 1.75), _gap(.25), UP, NP[1], NP[2], NP[3], NP_ENT]),
        tuple([CTRL, WIN, ALT, Key('space', 'Space', 6.25), Key('alt', 'Alt'), Key('fn', 'Fn'), Key('ctrl', 'Ctrl'),
               _gap(.25), LEFT, DOWN, RIGHT, NP[0], NP_DOT, _gap(1)]),
    ), row_gap_after=0)


def _tkl():
    return Layout('87', 'Tenkeyless (87%, no numpad)', (
        tuple(F_ROW_TKL + [_gap(.25), Key('printscreen', 'PrtSc'), Key('scrolllock', 'ScrLk'), Key('pause', 'Pause')]),
        tuple(_DIGITS + [BKSP, _gap(.25), INS, HOME, PGUP]),
        tuple([TAB] + _QWERTY + [BSLASH, _gap(.25), DEL, END, PGDN]),
        tuple([CAPS] + _HOME + [ENTER]),
        tuple([LSHIFT] + _BOTTOM + [RSHIFT_FULL, _gap(1.25), UP]),
        tuple(SPACE_ROW + [_gap(.25), LEFT, DOWN, RIGHT]),
    ), row_gap_after=0)


def _seventy_five():
    return Layout('75', '75% (F-row, no numpad)', (
        tuple([ESC] + [_f(n) for n in range(1, 13)] + [Key('printscreen', 'PrtSc'), DEL]),
        tuple(_DIGITS + [BKSP, HOME]),
        tuple([TAB] + _QWERTY + [BSLASH, PGUP]),
        tuple([CAPS] + _HOME + [ENTER, PGDN]),
        tuple([LSHIFT] + _BOTTOM + [Key('shift', 'Shift', 1.75), UP, END]),
        tuple([CTRL, WIN, ALT, Key('space', 'Space', 6.25), Key('alt', 'Alt'), Key('fn', 'Fn'), Key('ctrl', 'Ctrl'),
               LEFT, DOWN, RIGHT]),
    ))


_FN_ROW = tuple([Key('fn', 'Fn', 1.5), _gap(.5)] + [_f(n) for n in range(1, 13)])


def _sixty_five():
    return Layout('65', '65% (no F-row: F-keys on Fn)', (
        _FN_ROW,
        tuple([ESC] + _DIGITS[1:] + [BKSP, Key('`', '`')]),
        tuple([TAB] + _QWERTY + [BSLASH, DEL]),
        tuple([CAPS] + _HOME + [ENTER, PGUP]),
        tuple([LSHIFT] + _BOTTOM + [Key('shift', 'Shift', 1.75), UP, PGDN]),
        tuple([CTRL, WIN, ALT, Key('space', 'Space', 6.25), Key('alt', 'Alt'), Key('fn', 'Fn'), Key('ctrl', 'Ctrl'),
               LEFT, DOWN, RIGHT]),
    ), fn_row=True, row_gap_after=0)


def _sixty():
    return Layout('60', '60% (no F-row or arrows: on Fn)', (
        _FN_ROW + (_gap(.5), Key('`', '`')),
        tuple([ESC] + _DIGITS[1:] + [BKSP]),
        tuple([TAB] + _QWERTY + [BSLASH]),
        tuple([CAPS] + _HOME + [ENTER]),
        tuple([LSHIFT] + _BOTTOM + [RSHIFT_FULL]),
        tuple(SPACE_ROW),
    ), fn_row=True, row_gap_after=0)


LAYOUTS = {layout.id: layout for layout in (_full(), _ninety_six(), _tkl(), _seventy_five(), _sixty_five(), _sixty())}
DEFAULT_LAYOUT = '100'


def get_layout(layout_id: str) -> Layout:
    return LAYOUTS.get(layout_id) or LAYOUTS[DEFAULT_LAYOUT]


def row_width(row) -> float:
    return sum(k.width for k in row)


def layout_width(layout: Layout) -> float:
    return max(row_width(r) for r in layout.rows)


def key_names(layout: Layout) -> set:
    return {k.name for row in layout.rows for k in row if k.name}
