"""Shared lazy item sources and a reusable, keyboard-accessible FFXI-style detail card."""
from copy import deepcopy
import html
from pathlib import Path
import re

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QCursor, QGuiApplication, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QMenu, QPushButton,
    QScrollArea, QSizePolicy, QToolButton, QVBoxLayout, QWidget,
)

from ..core import equipment_effects as effects, item_res, item_text, set_manager
from ..core.equipment_analysis import name_index
from ..core.equipment_matching import identity
from ..core.guide_catalog import JOBS
from ..core.wiki import SITES
from . import item_icons as ui_item_icons, item_links, theme, widgets
from .equipment_preparation import EquipmentPreparation

ALL_JOBS_MASK = 0x7FFFFE  # bits 1..22 = all 22 FFXI jobs
MINUS = '−'
_RANK_RE = re.compile(r'^rank\s*[:=]?\s*(\d+)$', re.IGNORECASE)
_PATH_RE = re.compile(r'^path\s*[:=]?\s*([A-D])$', re.IGNORECASE)
_LEAD_STAT_RE = re.compile(r'^(DEF|DMG)\s*:', re.IGNORECASE)
_STAT_ORDER = (
    'defense', 'def', 'hp', 'mp', 'str', 'dex', 'vit', 'agi', 'int', 'mnd', 'chr',
    'accuracy', 'attack', 'ranged_accuracy', 'ranged_attack', 'evasion',
    'magic_accuracy', 'magic_attack', 'mab', 'magic_evasion', 'magic_defense', 'mdb',
    'haste', 'fast_cast', 'double_attack', 'triple_attack', 'quadruple_attack',
    'store_tp', 'weapon_skill_damage', 'dt', 'pdt', 'mdt', 'refresh', 'regen', 'enmity',
)
_STAT_NAMES = {
    'defense': 'DEF', 'def': 'DEF', 'hp': 'HP', 'mp': 'MP', 'str': 'STR', 'dex': 'DEX', 'vit': 'VIT',
    'agi': 'AGI', 'int': 'INT', 'mnd': 'MND', 'chr': 'CHR', 'mab': 'MAB', 'mdb': 'MDB',
    'dt': 'DT', 'pdt': 'PDT', 'mdt': 'MDT', 'stp': 'Store TP', 'store_tp': 'Store TP',
    'wsd': 'Weapon skill damage', 'weapon_skill_damage': 'Weapon skill damage',
    'magic_accuracy': 'Magic Accuracy', 'magic_attack': 'Magic Attack',
    'magic_evasion': 'Magic Evasion', 'magic_defense': 'Magic Defense',
    'fast_cast': 'Fast Cast', 'double_attack': 'Double Attack',
    'triple_attack': 'Triple Attack', 'quadruple_attack': 'Quadruple Attack',
}


def hover_popups_enabled(ctx) -> bool:
    """True when resting the mouse over an item should open the preview popup."""
    settings = getattr(ctx, 'settings', None)
    if settings is None:
        return True
    val = settings.get('hover_item_popups')
    return True if val is None else bool(val)


def text_scale(ctx) -> float:
    settings = getattr(ctx, 'settings', None)
    try:
        return float(settings.get('text_scale') or 1.0) if settings is not None else 1.0
    except (TypeError, ValueError):
        return 1.0


def normalize_bag_name(bag: str) -> str:
    """Normalize Windower's bag 8 'Wardrobe' to 'Wardrobe 1' for player readability."""
    text = str(bag or '').strip()
    if not text:
        return ''
    if text.casefold() == 'wardrobe':
        return 'Wardrobe 1'
    return text


def format_jobs(jobs_mask: int) -> str:
    if not jobs_mask:
        return ''
    if (jobs_mask & ALL_JOBS_MASK) == ALL_JOBS_MASK:
        return 'All Jobs'
    return ', '.join(j for i, j in enumerate(JOBS, 1) if jobs_mask & (1 << i))


def split_augment_lines(raw) -> list[str]:
    if not raw:
        return []
    if isinstance(raw, str):
        return [line.strip() for line in set_manager.split_augments(raw) if line.strip()]
    if isinstance(raw, (list, tuple)):
        out = []
        for entry in raw:
            if isinstance(entry, str):
                out.extend(line.strip() for line in set_manager.split_augments(entry) if line.strip())
        return out
    return []


def parse_augments_and_meta(raw_augments, rank=None, path=None) -> tuple[str, list[str]]:
    """Return (section header, clean augment lines) with rank/path lifted into the header."""
    lines = split_augment_lines(raw_augments)
    parsed_path = str(path).strip().upper() if path and str(path).strip().casefold() != 'unreported' else ''
    parsed_rank = None
    if isinstance(rank, int) and rank > 0:
        parsed_rank = rank
    elif isinstance(rank, str) and rank.strip().isdigit() and int(rank.strip()) > 0:
        parsed_rank = int(rank.strip())

    clean = []
    for line in lines:
        m_path = _PATH_RE.match(line)
        if m_path:
            if not parsed_path:
                parsed_path = m_path.group(1).upper()
            continue
        m_rank = _RANK_RE.match(line)
        if m_rank:
            if parsed_rank is None:
                parsed_rank = int(m_rank.group(1))
            continue
        clean.append(line)

    parts = ['Augments']
    if parsed_path:
        parts.append(f'Path {parsed_path}')
    if parsed_rank is not None:
        parts.append(f'Rank {parsed_rank}')
    header = ' · '.join(parts)
    if not clean and len(parts) == 1:
        return '', []
    return header, clean


def resolve_item_id(service, name: str, *, item_id=None, owned_ids=(), tier_hint: str = ''):
    """Resolve an item ID by direct ID or name, preferring owned IDs then highest iLvl/level."""
    source = getattr(service, 'source', None)
    if item_id is not None:
        if source is None or item_id in source.items:
            return item_id
    if source is None or not name:
        return item_id
    ids = service.names.get(identity(name), ())
    if not ids:
        return None
    if len(ids) == 1:
        return ids[0]
    owned_set = {i for i in owned_ids if isinstance(i, int)}
    pool = [i for i in ids if i in owned_set] or list(ids)

    def rank_key(i):
        item = source.items.get(i)
        ilvl = getattr(item, 'item_level', 0) if item else 0
        lvl = getattr(item, 'level', 0) if item else 0
        return (ilvl, lvl, i)

    if tier_hint and '119' in str(tier_hint):
        ilvl_pool = [i for i in pool if getattr(source.items.get(i), 'item_level', 0) >= 119]
        if ilvl_pool:
            pool = ilvl_pool
    return max(pool, key=rank_key)


def place_card(card_size: QSize, anchor_rect: QRect, available: QRect, *, avoid_right: bool = False) -> QPoint:
    """Place popup beside anchor_rect, flipping left when needed, clamped inside available."""
    w, h = card_size.width(), card_size.height()
    if avoid_right:
        left = anchor_rect.left() - w - 12
        if left < available.left() + 8 and anchor_rect.right() + 12 + w <= available.right() - 8:
            left = anchor_rect.right() + 12
    else:
        left = anchor_rect.right() + 12
        if left + w > available.right() - 8:
            left = anchor_rect.left() - w - 12
    max_left = max(available.left() + 8, available.right() - w - 8)
    left = max(available.left() + 8, min(left, max_left))

    top = anchor_rect.top() - 8
    max_top = max(available.top() + 8, available.bottom() - h - 8)
    top = max(available.top() + 8, min(top, max_top))
    return QPoint(left, top)


def _format_stat_name(recipient: str, stat: str) -> str:
    base = _STAT_NAMES.get(stat)
    if not base:
        pretty = stat.replace('_', ' ')
        base = pretty.upper() if len(pretty) <= 3 else pretty[:1].upper() + pretty[1:]
    return base if recipient == 'master' else f'{recipient.title()}: {base}'


def _signed_delta(value: int, unit: str) -> str:
    suffix = '%' if 'percent' in str(unit).casefold() or '%' in str(unit) else ''
    return f'+{value}{suffix}' if value > 0 else f'{MINUS}{-value}{suffix}'


def compute_stat_deltas(service, old_item_id, old_augments, new_item_id, new_augments, *, limit: int = 8) -> list[str]:
    """Return neutral signed stat delta strings (e.g. 'DEF −16', 'Attack +11'), or [] if unavailable."""
    source = getattr(service, 'source', None)
    if source is None or not old_item_id or not new_item_id:
        return []
    old_desc = source.descriptions.get(old_item_id)
    new_desc = source.descriptions.get(new_item_id)
    if not old_desc or not new_desc:
        return []

    def totals(item_id, desc, augs):
        interp = effects.interpret(item_id, desc, source.fingerprint, augments=tuple(split_augment_lines(augs)))
        sums = {}
        for eff in interp.effects:
            if eff.value is None or eff.recipient == 'none':
                continue
            key = (eff.recipient, eff.stat, eff.unit)
            sums[key] = sums.get(key, 0) + int(eff.value)
        return sums

    old_totals = totals(old_item_id, old_desc, old_augments)
    new_totals = totals(new_item_id, new_desc, new_augments)
    deltas = []
    for key in set(old_totals) | set(new_totals):
        diff = new_totals.get(key, 0) - old_totals.get(key, 0)
        if diff != 0:
            deltas.append((key, diff))

    def sort_key(entry):
        (recipient, stat, _unit), diff = entry
        try:
            idx = _STAT_ORDER.index(stat)
        except ValueError:
            idx = len(_STAT_ORDER)
        return (0 if recipient == 'master' else 1, idx, -abs(diff), stat)

    deltas.sort(key=sort_key)
    return [f'{_format_stat_name(r, s)} {_signed_delta(d, u)}' for (r, s, u), d in deltas[:limit]]


def _copy_label(row: dict) -> str:
    bag = normalize_bag_name(row.get('bag') or '') or 'Bag unknown'
    header, lines = parse_augments_and_meta(row.get('augments'), row.get('rank'), row.get('path'))
    extras = []
    if header and '·' in header:
        extras.append(header.split('·', 1)[1].strip())
    if lines:
        extras.append(', '.join(lines[:2]))
    detail = ' · '.join(extras) if extras else 'No augments'
    return f'{bag} — {detail}'


def _format_description_html(text: str) -> str:
    lines = text.splitlines()
    rendered = []
    for i, line in enumerate(lines):
        escaped = html.escape(line)
        if i == 0 and _LEAD_STAT_RE.match(line.strip()):
            rendered.append(f'<b>{escaped}</b>')
        else:
            rendered.append(escaped)
    return '<br>'.join(rendered)


_BASE_STAT_RE = re.compile(
    r'^(?:DEF|DMG|Delay|HP|MP|STR|DEX|VIT|AGI|INT|MND|CHR|All\s+Stats)$',
    re.IGNORECASE,
)
_MAGIC_KEY_RE = re.compile(
    r'(?:magic|mab|mdb|fast\s*cast|cure|enfeeb|enhanc|elemental|dark\s+magic|divine|healing|'
    r'singing|string|wind\s+instrument|ninjutsu|summoning|blue\s+magic|geomancy|handbell|'
    r'spell\s+interrupt|conserve\s+mp|blood\s+pact|avatar|automaton|pet\s*:|wyvern|int\b|mnd\b)',
    re.IGNORECASE,
)
_COMBAT_KEY_RE = re.compile(
    r'(?:accuracy|attack|ranged|evasion|haste|double\s+attack|triple\s+attack|quadruple\s+attack|'
    r'critical|store\s+tp|weapon\s+skill|dual\s+wield|subtle\s+blow|skill\b|parrying|guard|shield|'
    r'martial\s+arts|kick|snapshot|rapid\s+shot|zanshin|follow-up|counter|daken|savagery|'
    r'tp\s+bonus|occ\.\s*attacks|da\b|ta\b|qa\b|stp\b|wsd\b)',
    re.IGNORECASE,
)
# Tokenizes inline FFXI stat pairs like "DEF:157 HP+87 MP+91 STR+34" or '"Magic Atk. Bonus"+54'
_STAT_PAIR_RE = re.compile(
    r'(?:"([^"]+)"|([A-Za-z][A-Za-z0-9.\'\-/ ]*?))\s*(?:(:)\s*(\d+(?:\.\d+)?%?)|([+\-−]\d+(?:\.\d+)?%?))'
)


def _classify_stat(label: str) -> str:
    clean = label.strip().strip('"')
    if _BASE_STAT_RE.match(clean):
        return 'base'
    if _MAGIC_KEY_RE.search(clean):
        return 'magic'
    if _COMBAT_KEY_RE.search(clean):
        return 'combat'
    return 'utility'


def group_item_stats(readable_text: str) -> dict:
    """Group FFXI item description lines into 4 Look-A buckets (base/combat/magic/utility) + set_bonus."""
    groups = {'base': [], 'combat': [], 'magic': [], 'utility': [], 'set_bonus': []}
    if not readable_text or not readable_text.strip():
        return groups
    in_set_bonus = False
    for raw_line in readable_text.splitlines():
        line = raw_line.strip()
        if not line:
            in_set_bonus = False
            continue
        if line.lower().startswith('set:'):
            groups['set_bonus'].append(line)
            in_set_bonus = True
            continue
        matches = list(_STAT_PAIR_RE.finditer(line))
        if in_set_bonus and not matches:
            groups['set_bonus'][-1] = f"{groups['set_bonus'][-1]} {line}"
            continue
        in_set_bonus = False
        if matches and matches[0].start() == 0:
            last_end = 0
            for m in matches:
                if m.start() > last_end:
                    gap = line[last_end:m.start()].strip(' ,;·')
                    if gap:
                        groups[_classify_stat(gap)].append((gap, ''))
                name = (m.group(1) or m.group(2) or '').strip()
                val = m.group(4) if m.group(3) else (m.group(5) or '')
                if name:
                    groups[_classify_stat(name)].append((name, val))
                last_end = m.end()
            tail = line[last_end:].strip(' ,;·')
            if tail:
                groups[_classify_stat(tail)].append((tail, ''))
        else:
            groups[_classify_stat(line)].append((line, ''))
    return groups


def _slot_badge_text(item) -> str:
    if not item:
        return 'ITEM'
    label = (item_res.slot_label(item) or '').strip().lower()
    mapping = {
        'main': 'MAIN', 'sub': 'SUB', 'range': 'RNG', 'ranged': 'RNG', 'ammo': 'AMMO',
        'head': 'HEAD', 'body': 'BODY', 'hands': 'HANDS', 'legs': 'LEGS', 'feet': 'FEET',
        'neck': 'NECK', 'waist': 'WAIST', 'ear': 'EAR', 'ear1': 'EAR', 'ear2': 'EAR',
        'ring': 'RING', 'ring1': 'RING', 'ring2': 'RING', 'back': 'BACK',
    }
    for key, badge in mapping.items():
        if key in label:
            return badge
    return label[:5].upper() if label else 'ITEM'


class EquipmentService(QObject):
    changed = Signal()

    def __init__(self, ctx):
        super().__init__(ctx)
        self.ctx = ctx
        self.source = None
        self.names = {}
        self.bags = ()
        self.error = ''
        self._attempted_root = None
        self.cache = effects.EvaluationCache()
        self.preparation = EquipmentPreparation(self)
        self.preparation.ready.connect(self._ready)
        self.preparation.failed.connect(self._failed)
        self.preparation.loading_changed.connect(self._loading)
        ctx.windower_changed.connect(self._root_changed)

    def request(self, force=False):
        root = str(Path(self.ctx.windower_dir).resolve())
        if not force and self._attempted_root == root and self.error:
            return
        if force or self._attempted_root != root:
            self.source = None
            self.names = {}
            self.bags = ()
            self.cache.clear()
        self._attempted_root = root
        self.preparation.request(self.ctx.windower_dir, force=force)

    def _loading(self, loading):
        if loading:
            self.source = None
            self.names = {}
            self.bags = ()
            self.error = ''
            self.cache.clear()
        self.changed.emit()

    def _ready(self, source):
        if source is self.source:
            return
        self.source = source
        # Production snapshots already prepare the complete name index on the
        # worker. Only tiny explicitly injected test snapshots need a fallback.
        self.names = source.names if source.names is not None else name_index(source.items)
        self.bags = tuple(b for b in item_res.parse_rows(str(Path(source.root) / 'res' / 'bags.lua'))
                          if type(b.get('id')) is int and isinstance(b.get('en'), str))
        self.error = ''
        self.cache.clear()
        self.changed.emit()

    def _failed(self, error):
        self.source = None
        self.error = error
        self.changed.emit()

    def _root_changed(self, _root):
        self.source = None
        self.names = {}
        self.bags = ()
        self.cache.clear()
        ui_item_icons.clear_cache()
        self.error = 'Equipment source changed; refresh item data'
        self._attempted_root = None
        self.preparation.cancel()
        self.changed.emit()

    def close(self):
        self.preparation.close()
        self.source = None
        self.names = {}
        self.cache.clear()


def equipment_service(ctx):
    service = getattr(ctx, '_equipment_service', None)
    if service is None:
        service = ctx._equipment_service = EquipmentService(ctx)
    return service


class _WikiControl(QWidget):
    """Quiet cyan '<Default wiki> ↗' link + compact '▾' site picker menu."""

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self._row = {}
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        self.link_btn = QPushButton('BG-Wiki ↗')
        self.link_btn.setCursor(Qt.PointingHandCursor)
        self.link_btn.clicked.connect(self._open_default)
        self.menu_btn = QPushButton('▾')
        self.menu_btn.setCursor(Qt.PointingHandCursor)
        self.menu_btn.setAccessibleName('Choose wiki site')
        self.menu = QMenu(self)
        self.menu_btn.setMenu(self.menu)
        lay.addWidget(self.link_btn)
        lay.addWidget(self.menu_btn)
        self.apply_scale(text_scale(ctx))

    def apply_scale(self, scale: float):
        fs = theme.text_px(13, scale)
        style = (
            f'QPushButton {{ background: transparent; border: 1px solid transparent; border-radius: 6px; '
            f'color: {theme.ACCENT}; font-size: {fs}px; font-weight: 600; padding: 3px 6px; }}'
            f'QPushButton:hover {{ background: rgba(34, 211, 238, 0.10); }}'
            f'QPushButton:focus {{ border-color: {theme.ACCENT}; }}'
            f'QPushButton::menu-indicator {{ image: none; width: 0px; }}'
        )
        self.link_btn.setStyleSheet(style)
        self.menu_btn.setStyleSheet(style)

    def set_row(self, row: dict | None):
        self._row = dict(row or {})
        name = str(self._row.get('name') or '').strip()
        self.setVisible(bool(name))
        if not name or self.ctx is None:
            return
        site_key = item_links.default_site(self.ctx)
        site_label = dict(SITES).get(site_key, 'BG-Wiki')
        self.link_btn.setText(f'{site_label} ↗')
        self.menu.clear()
        item_links.add_open_actions(self.menu, self.ctx, self._row)

    def _open_default(self):
        if self.ctx is not None and self._row.get('name'):
            item_links.open_item(self.ctx, self._row)


class _ItemColumn(QFrame):
    """One item's Zones 1–4 (+ optional per-column banner & wiki link for Compare mode)."""
    copy_changed = Signal()

    def __init__(self, service, *, show_wiki: bool = False, parent=None):
        super().__init__(parent)
        self.service = service
        self.ctx = getattr(service, 'ctx', None)
        self._payload = None
        self._resolved_id = None
        self._active_augments = ()
        self._plain_stats = ''
        self._show_wiki = show_wiki

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Optional compare banner (e.g. IN THE SET NOW / SWAPPING IN)
        self.banner_wrap = QWidget()
        self.banner_layout = QHBoxLayout(self.banner_wrap)
        self.banner_layout.setContentsMargins(14, 8, 14, 0)
        self.banner_layout.setSpacing(6)
        self.banner = QLabel('')
        self.banner.setTextFormat(Qt.PlainText)
        self.banner_layout.addWidget(self.banner, 1)
        self.banner_wrap.hide()
        root.addWidget(self.banner_wrap)

        # Zone 1: Header (fixed) with plain slot icon placeholder (P1; equipviewer icons arrive in P6)
        self.header_frame = QFrame()
        self.header_frame.setObjectName('ItemCardHeader')
        header_outer = QHBoxLayout(self.header_frame)
        header_outer.setContentsMargins(14, 10, 14, 10)
        header_outer.setSpacing(10)

        self.icon_box = QLabel('ITEM')
        self.icon_box.setObjectName('ItemCardIcon')
        self.icon_box.setAlignment(Qt.AlignCenter)
        self.icon_box.setFixedSize(44, 44)
        header_outer.addWidget(self.icon_box, 0, Qt.AlignTop)

        header_lay = QVBoxLayout()
        header_lay.setContentsMargins(0, 0, 0, 0)
        header_lay.setSpacing(6)

        self.title_row = QHBoxLayout()
        self.title_row.setContentsMargins(0, 0, 0, 0)
        self.title_row.setSpacing(8)
        self.name = QLabel('')
        self.name.setTextFormat(Qt.PlainText)
        self.name.setWordWrap(True)
        self.name.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.title_row.addWidget(self.name, 1)
        header_lay.addLayout(self.title_row)

        self.tags_wrap = QWidget()
        self.tags_flow = widgets.FlowLayout(self.tags_wrap, spacing=6)
        header_lay.addWidget(self.tags_wrap)

        self.meta = QLabel('')
        self.meta.setTextFormat(Qt.PlainText)
        self.meta.setWordWrap(True)
        header_lay.addWidget(self.meta)
        header_outer.addLayout(header_lay, 1)
        root.addWidget(self.header_frame)

        # Scrollable Body: Zones 2–4
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.body_widget = QWidget()
        body = QVBoxLayout(self.body_widget)
        body.setContentsMargins(14, 10, 14, 12)
        body.setSpacing(10)

        # Zone 2: Look A 2x2 stat grid (Base / Combat / Magic / Utility) + gold Set Bonus strip
        self.stat_grid_wrap = QWidget()
        self.stat_grid = QGridLayout(self.stat_grid_wrap)
        self.stat_grid.setContentsMargins(0, 0, 0, 0)
        self.stat_grid.setHorizontalSpacing(10)
        self.stat_grid.setVerticalSpacing(10)
        self.stat_grid.setColumnStretch(0, 1)
        self.stat_grid.setColumnStretch(1, 1)
        self.stat_cards: dict[str, QFrame] = {}
        self.stat_grid_wrap.hide()
        body.addWidget(self.stat_grid_wrap)

        self.set_bonus_box = QFrame()
        self.set_bonus_box.setObjectName('ItemCardSetBonus')
        sb_lay = QVBoxLayout(self.set_bonus_box)
        sb_lay.setContentsMargins(10, 8, 10, 8)
        sb_lay.setSpacing(3)
        self.set_bonus_title = QLabel('SET BONUS')
        self.set_bonus_title.setTextFormat(Qt.PlainText)
        self.set_bonus_body = QLabel('')
        self.set_bonus_body.setTextFormat(Qt.PlainText)
        self.set_bonus_body.setWordWrap(True)
        sb_lay.addWidget(self.set_bonus_title)
        sb_lay.addWidget(self.set_bonus_body)
        self.set_bonus_box.hide()
        body.addWidget(self.set_bonus_box)

        # Fallback text label for empty/loading/error states
        self.text = QLabel('')
        self.text.setWordWrap(True)
        self.text.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        self.text.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        body.addWidget(self.text)

        self.retry_btn = widgets.button('Retry', on_click=lambda: self.service.request(force=True))
        self.retry_btn.hide()
        body.addWidget(self.retry_btn, 0, Qt.AlignLeft)

        # Zone 3: Augments / Rank / Path inset (conditional)
        self.aug_box = QFrame()
        self.aug_box.setObjectName('ItemCardAugments')
        aug_lay = QVBoxLayout(self.aug_box)
        aug_lay.setContentsMargins(10, 8, 10, 8)
        aug_lay.setSpacing(4)
        self.aug_title = QLabel('')
        self.aug_title.setTextFormat(Qt.PlainText)
        self.aug_body = QLabel('')
        self.aug_body.setTextFormat(Qt.PlainText)
        self.aug_body.setWordWrap(True)
        self.aug_body.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        aug_lay.addWidget(self.aug_title)
        aug_lay.addWidget(self.aug_body)
        self.aug_box.hide()
        body.addWidget(self.aug_box)

        # Zone 4: Ownership, copy picker & context notes
        self.own_frame = QFrame()
        self.own_frame.setObjectName('ItemCardOwnership')
        own_lay = QVBoxLayout(self.own_frame)
        own_lay.setContentsMargins(0, 10, 0, 0)
        own_lay.setSpacing(8)

        own_row = QHBoxLayout()
        own_row.setContentsMargins(0, 0, 0, 0)
        own_row.setSpacing(8)
        self.own_dot = QLabel('●')
        self.own_dot.setTextFormat(Qt.PlainText)
        self.own_dot.setFixedWidth(12)
        self.own_label = QLabel('')
        self.own_label.setTextFormat(Qt.PlainText)
        self.own_label.setWordWrap(True)
        own_row.addWidget(self.own_dot, 0, Qt.AlignTop)
        own_row.addWidget(self.own_label, 1)
        own_lay.addLayout(own_row)

        self.copies_wrap = QWidget()
        cp_lay = QVBoxLayout(self.copies_wrap)
        cp_lay.setContentsMargins(0, 0, 0, 0)
        cp_lay.setSpacing(4)
        self.copies_label = QLabel('')
        self.copies_label.setTextFormat(Qt.PlainText)
        self.copies = QComboBox()
        self.copies.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.copies.setMinimumContentsLength(14)
        self.copies.setAccessibleName('Inspect one of your owned copies; does not change your set')
        self.copies.currentIndexChanged.connect(self._on_copy_changed)
        cp_lay.addWidget(self.copies_label)
        # LC-2: the picker scrolls with the wheel, but the app's combos draw no arrow; show the switch.
        cp_row = QHBoxLayout()
        cp_row.setContentsMargins(0, 0, 0, 0)
        cp_row.setSpacing(6)
        cp_row.addWidget(self.copies, 1)
        self.copies_switch = QToolButton()
        self.copies_switch.setText('▾')
        self.copies_switch.setCursor(Qt.PointingHandCursor)
        self.copies_switch.setToolTip('Show your other copies (or scroll the box)')
        self.copies_switch.setAccessibleName('Show your other copies')
        self.copies_switch.clicked.connect(self.copies.showPopup)
        cp_row.addWidget(self.copies_switch)
        cp_lay.addLayout(cp_row)
        self.copies_wrap.hide()
        own_lay.addWidget(self.copies_wrap)

        self.notes_wrap = QWidget()
        self.notes_lay = QVBoxLayout(self.notes_wrap)
        self.notes_lay.setContentsMargins(0, 0, 0, 0)
        self.notes_lay.setSpacing(6)
        self.notes_wrap.hide()
        own_lay.addWidget(self.notes_wrap)

        body.addWidget(self.own_frame)
        body.addStretch(1)
        self.scroll.setWidget(self.body_widget)
        root.addWidget(self.scroll, 1)

        self.wiki = _WikiControl(self.ctx, self)
        self.wiki_wrap = QWidget(self)
        wl = QHBoxLayout(self.wiki_wrap)
        wl.setContentsMargins(10, 4, 10, 8)
        wl.addWidget(self.wiki, 0, Qt.AlignLeft)
        wl.addStretch(1)
        root.addWidget(self.wiki_wrap)
        self.wiki_wrap.setVisible(show_wiki)

        self.apply_scale(text_scale(self.ctx))

    def apply_scale(self, scale: float):
        fs12 = theme.text_px(12, scale)
        fs13 = theme.text_px(13, scale)
        fs14 = theme.text_px(14, scale)
        fs16 = theme.text_px(16, scale)
        self.name.setStyleSheet(f'font-size: {fs16}px; font-weight: 600; color: {theme.TEXT};')
        self.icon_box.setStyleSheet(
            f'#ItemCardIcon {{ background: #0E1528; border: 1px solid {theme.BORDER}; border-radius: 8px; '
            f'color: {theme.MUTED}; font-size: {fs12}px; font-weight: 600; }}'
        )
        self.meta.setStyleSheet(f'font-size: {fs12}px; color: {theme.MUTED};')
        self.text.setStyleSheet(f'font-size: {fs14}px; color: {theme.TEXT};')
        self.set_bonus_box.setStyleSheet(
            f'#ItemCardSetBonus {{ background: rgba(224, 176, 74, 0.08); border: 1px solid rgba(224, 176, 74, 0.42); '
            f'border-radius: 8px; }}'
        )
        self.set_bonus_title.setStyleSheet(f'font-size: {fs12}px; font-weight: 700; color: {theme.GOLD}; letter-spacing: 0.6px;')
        self.set_bonus_body.setStyleSheet(f'font-size: {fs13}px; color: {theme.TEXT};')
        self.aug_box.setStyleSheet(
            f'#ItemCardAugments {{ background: {theme.SURFACE_2}; border: 1px solid {theme.BORDER}; '
            f'border-left: 3px solid {theme.GOLD}; border-radius: 6px; }}'
        )
        self.aug_title.setStyleSheet(f'font-size: {fs12}px; font-weight: 600; color: {theme.GOLD};')
        self.aug_body.setStyleSheet(f'font-size: {fs14}px; color: {theme.TEXT};')
        self.own_frame.setStyleSheet(f'#ItemCardOwnership {{ border-top: 1px solid {theme.BORDER}; }}')
        self.own_label.setStyleSheet(f'font-size: {fs13}px; font-weight: 500; color: {theme.TEXT};')
        self.copies_label.setStyleSheet(f'font-size: {fs12}px; color: {theme.MUTED};')
        self.copies.setStyleSheet(f'font-size: {fs13}px;')
        self.copies_switch.setStyleSheet(
            f'QToolButton {{ background: {theme.SURFACE_2}; border: 1px solid {theme.BORDER}; border-radius: 6px; '
            f'color: {theme.ACCENT}; font-size: {fs13}px; padding: 4px 9px; }} '
            f'QToolButton:hover {{ border-color: {theme.ACCENT}; }}')
        self.header_frame.setStyleSheet(f'#ItemCardHeader {{ border-bottom: 1px solid {theme.BORDER}; }}')
        self.wiki.apply_scale(scale)

    def set_banner(self, text: str, tone: str = 'muted', *, planned: bool = False):
        if not text:
            self.banner_wrap.hide()
            self.setStyleSheet('')
            return
        scale = text_scale(self.ctx)
        fs12 = theme.text_px(12, scale)
        color = {'muted': theme.MUTED, 'accent': theme.ACCENT, 'gold': theme.GOLD}.get(tone, theme.MUTED)
        self.banner.setText(text.upper())
        self.banner.setStyleSheet(f'font-size: {fs12}px; font-weight: 700; color: {color}; letter-spacing: 1px;')
        self.banner_wrap.show()
        if planned:
            self.setStyleSheet(
                f'_ItemColumn {{ border: 1px dashed {theme.ACCENT}; border-radius: 6px; '
                f'background: rgba(34, 211, 238, 0.03); }}'
            )
        else:
            self.setStyleSheet('')

    def _clear_tags(self):
        while self.tags_flow.count():
            item = self.tags_flow.takeAt(0)
            if item.widget() is not None:
                w = item.widget()
                w.hide()
                w.setParent(None)
                w.deleteLater()

    def _add_tag(self, text: str, kind: str, scale: float):
        fs12 = theme.text_px(12, scale)
        styles = {
            'rare': f'color: {theme.GOLD}; background: rgba(224, 176, 74, 0.14); border: 1px solid rgba(224, 176, 74, 0.42);',
            'ex': f'color: {theme.TEXT}; background: {theme.SURFACE_2}; border: 1px solid {theme.BORDER};',
            'ilvl': f'color: {theme.TEXT}; background: {theme.SURFACE_2}; border: 1px solid {theme.BORDER};',
            'sup': f'color: {theme.WARNING}; background: rgba(245, 158, 11, 0.12); border: 1px solid rgba(245, 158, 11, 0.40);',
            'unknown': f'color: {theme.DANGER}; background: rgba(248, 113, 113, 0.12); border: 1px solid rgba(248, 113, 113, 0.38);',
        }
        tag = QLabel(text)
        tag.setTextFormat(Qt.PlainText)
        tag.setStyleSheet(
            f'{styles.get(kind, styles["ex"])} border-radius: 4px; padding: 2px 7px; '
            f'font-size: {fs12}px; font-weight: 600;'
        )
        self.tags_flow.addWidget(tag)

    def _clear_notes(self):
        while self.notes_lay.count():
            item = self.notes_lay.takeAt(0)
            if item.widget() is not None:
                w = item.widget()
                w.hide()
                w.setParent(None)
                w.deleteLater()

    def _add_note(self, text: str, tone: str, scale: float):
        fs13 = theme.text_px(13, scale)
        styles = {
            'warning': f'color: {theme.WARNING}; background: rgba(245, 158, 11, 0.08); border: 1px solid rgba(245, 158, 11, 0.35);',
            'danger': f'color: {theme.DANGER}; background: rgba(248, 113, 113, 0.08); border: 1px solid rgba(248, 113, 113, 0.35);',
            'info': f'color: {theme.MUTED}; background: rgba(24, 34, 58, 0.70); border: 1px solid {theme.BORDER};',
        }
        box = QLabel(text)
        box.setTextFormat(Qt.PlainText)
        box.setWordWrap(True)
        box.setStyleSheet(f'{styles.get(tone, styles["info"])} border-radius: 6px; padding: 6px 10px; font-size: {fs13}px;')
        self.notes_lay.addWidget(box)

    def set_payload(self, payload: dict | None):
        self._payload = deepcopy(payload) if payload else None
        self.copies.blockSignals(True)
        self.copies.clear()
        obs = list((self._payload or {}).get('observations') or ())
        observed = (self._payload or {}).get('observed')
        if len(obs) > 1:
            selected_idx = 0
            for i, row in enumerate(obs):
                self.copies.addItem(_copy_label(row), row)
                if observed and row == observed:
                    selected_idx = i
            self.copies.setCurrentIndex(selected_idx)
            self._label_copies()
            self.copies_wrap.show()
        else:
            self.copies_wrap.hide()
        self.copies.blockSignals(False)
        self.render()

    def _label_copies(self):
        count = self.copies.count()
        self.copies_label.setText(f'Your copies ({count}) · showing {self.copies.currentIndex() + 1} of {count}'
                                  ' · scroll or ▾ to switch')

    def _on_copy_changed(self, *_args):
        self._label_copies()
        self.render()
        self.copy_changed.emit()

    def active_copy(self) -> dict | None:
        if self.copies_wrap.isVisible() and self.copies.count() > 0:
            data = self.copies.currentData()
            if data is not None:
                return data
        payload = self._payload or {}
        if payload.get('observed'):
            return payload['observed']
        obs = payload.get('observations') or ()
        return obs[0] if len(obs) == 1 else None

    def resolved_item_id(self):
        return self._resolved_id

    def active_augments(self):
        return self._active_augments

    def _clear_stat_grid(self):
        while self.stat_grid.count():
            item = self.stat_grid.takeAt(0)
            if item.widget() is not None:
                w = item.widget()
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self.stat_cards.clear()

    def _populate_stat_grid(self, readable: str, scale: float) -> bool:
        self._clear_stat_grid()
        groups = group_item_stats(readable)
        categories = [
            ('base', 'BASE', theme.ACCENT),
            ('combat', 'COMBAT', theme.GOLD),
            ('magic', 'MAGIC', '#A78BFA'),
            ('utility', 'UTILITY', theme.SUCCESS),
        ]
        active = [(k, title, col, groups[k]) for k, title, col in categories if groups[k]]
        has_set = bool(groups['set_bonus'])
        if not active and not has_set:
            self.stat_grid_wrap.hide()
            self.set_bonus_box.hide()
            return False

        fs12 = theme.text_px(12, scale)
        fs13 = theme.text_px(13, scale)
        for idx, (key, title, accent_color, entries) in enumerate(active):
            card = QFrame()
            card.setObjectName(f'StatCard_{key}')
            card.setStyleSheet(
                f'QFrame#StatCard_{key} {{ background: #0E1528; border: 1px solid {theme.BORDER}; border-radius: 8px; }}'
            )
            cl = QVBoxLayout(card)
            cl.setContentsMargins(10, 8, 10, 8)
            cl.setSpacing(5)
            hdr = QLabel(title)
            hdr.setTextFormat(Qt.PlainText)
            hdr.setStyleSheet(f'font-size: {fs12}px; font-weight: 700; color: {accent_color}; letter-spacing: 0.6px; background: transparent;')
            cl.addWidget(hdr)

            # Compact 2-pair grid for Base when there are 4+ short stats (matches Look A)
            if key == 'base' and len(entries) >= 4 and all(v for _k, v in entries):
                grid = QGridLayout()
                grid.setContentsMargins(0, 0, 0, 0)
                grid.setHorizontalSpacing(10)
                grid.setVerticalSpacing(3)
                for e_idx, (sname, sval) in enumerate(entries):
                    r, pair_col = divmod(e_idx, 2)
                    c0 = pair_col * 2
                    nl = QLabel(sname)
                    nl.setTextFormat(Qt.PlainText)
                    nl.setStyleSheet(f'font-size: {fs12}px; color: {theme.MUTED}; background: transparent;')
                    vl = QLabel(sval)
                    vl.setTextFormat(Qt.PlainText)
                    vl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    vl.setStyleSheet(f'font-size: {fs13}px; font-weight: 600; color: {theme.TEXT}; background: transparent;')
                    grid.addWidget(nl, r, c0)
                    grid.addWidget(vl, r, c0 + 1)
                grid.setColumnStretch(0, 1)
                grid.setColumnStretch(2, 1)
                cl.addLayout(grid)
            else:
                for sname, sval in entries:
                    if sval:
                        row = QHBoxLayout()
                        row.setContentsMargins(0, 0, 0, 0)
                        row.setSpacing(8)
                        nl = QLabel(sname)
                        nl.setTextFormat(Qt.PlainText)
                        nl.setWordWrap(True)
                        nl.setStyleSheet(f'font-size: {fs12}px; color: {theme.MUTED}; background: transparent;')
                        vl = QLabel(sval)
                        vl.setTextFormat(Qt.PlainText)
                        vl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
                        vl.setStyleSheet(f'font-size: {fs13}px; font-weight: 600; color: {theme.TEXT}; background: transparent;')
                        row.addWidget(nl, 1)
                        row.addWidget(vl, 0)
                        cl.addLayout(row)
                    else:
                        nl = QLabel(sname)
                        nl.setTextFormat(Qt.PlainText)
                        nl.setWordWrap(True)
                        nl.setStyleSheet(f'font-size: {fs12}px; color: {theme.TEXT}; background: transparent;')
                        cl.addWidget(nl)
            cl.addStretch(1)
            row_idx, col_idx = divmod(idx, 2)
            span = 2 if (len(active) == 1) else 1
            self.stat_grid.addWidget(card, row_idx, col_idx, 1, span)
            self.stat_cards[key] = card

        self.stat_grid_wrap.setVisible(bool(active))
        if has_set:
            self.set_bonus_body.setText('\n'.join(groups['set_bonus']))
            self.set_bonus_box.show()
        else:
            self.set_bonus_box.hide()
        return True

    def render(self):
        scale = text_scale(self.ctx)
        self.apply_scale(scale)
        payload = self._payload
        self._clear_tags()
        self._clear_notes()
        self._clear_stat_grid()
        self.stat_grid_wrap.hide()
        self.set_bonus_box.hide()
        self.retry_btn.hide()
        if not payload:
            self._resolved_id = None
            self._active_augments = ()
            self._plain_stats = ''
            self.icon_box.setPixmap(QPixmap())
            self.icon_box.hide()
            self.name.setText('')
            self.meta.setText('')
            self.text.setText('')
            self.text.show()
            self.aug_box.hide()
            self.own_frame.hide()
            self.wiki.set_row(None)
            return

        if payload.get('empty_slot'):
            self._resolved_id = None
            self._active_augments = ()
            self.icon_box.setPixmap(QPixmap())
            self.icon_box.hide()
            msg = payload.get('empty_message') or 'Nothing in this slot'
            self.name.setText(msg)
            self.tags_wrap.hide()
            self.meta.hide()
            self.text.show()
            self.text.setTextFormat(Qt.PlainText)
            self.text.setText('This slot has no piece equipped in the current set.')
            self.text.setStyleSheet(f'font-size: {theme.text_px(13, scale)}px; color: {theme.MUTED};')
            self._plain_stats = self.text.text()
            self.aug_box.hide()
            self.own_frame.hide()
            self.wiki.set_row(None)
            return

        service = self.service
        obs = list(payload.get('observations') or ())
        observed = payload.get('observed')
        owned_ids = [r.get('item_id') for r in obs if isinstance(r.get('item_id'), int)]
        if observed and isinstance(observed.get('item_id'), int):
            owned_ids.insert(0, observed['item_id'])
        item_id = resolve_item_id(service, payload.get('name') or '', item_id=payload.get('item_id'),
                                  owned_ids=owned_ids, tier_hint=payload.get('tier_hint') or '')
        self._resolved_id = item_id
        item = service.source.items.get(item_id) if (service.source and item_id is not None) else None

        display_name = item.en if item else (payload.get('name') or 'Unknown item')
        self.name.setText(display_name)
        windower_dir = getattr(self.ctx, 'windower_dir', '') or ''
        pm = ui_item_icons.item_pixmap(windower_dir, item_id, 40)
        if pm is not None:
            self.icon_box.setText('')
            self.icon_box.setPixmap(pm)
        else:
            self.icon_box.setPixmap(QPixmap())
            self.icon_box.setText(_slot_badge_text(item))
        self.icon_box.show()

        # Tags & Meta
        has_tags = False
        if item:
            if item.rare:
                self._add_tag('Rare', 'rare', scale)
                has_tags = True
            if item.ex:
                self._add_tag('Ex', 'ex', scale)
                has_tags = True
            if item.item_level > 0:
                self._add_tag(f'iLvl {item.item_level}', 'ilvl', scale)
                has_tags = True
            if item.superior_level > 0:
                self._add_tag(f'Superior {item.superior_level}', 'sup', scale)
                has_tags = True
            meta_parts = []
            slot_word = item_res.slot_label(item)
            if slot_word:
                meta_parts.append(slot_word)
            if item.level:
                meta_parts.append(f'Lv {item.level}')
            jobs_str = format_jobs(item.jobs)
            if jobs_str:
                meta_parts.append(jobs_str)
            self.meta.setText(' · '.join(meta_parts))
            self.meta.setVisible(bool(meta_parts))
        else:
            if service.source and not service.preparation.loading and not service.error:
                self._add_tag('Unknown item', 'unknown', scale)
                has_tags = True
            self.meta.setText('')
            self.meta.hide()
        self.tags_wrap.setVisible(has_tags)

        # Zone 2: Base stats (2x2 stat grid when parsed, fallback to text label otherwise)
        description = service.source.descriptions.get(item_id) if (service.source and item_id is not None) else None
        if description:
            readable = item_text.readable(description)
            self._plain_stats = readable
            if self._populate_stat_grid(readable, scale):
                self.text.hide()
            else:
                self.text.show()
                self.text.setTextFormat(Qt.RichText)
                self.text.setText(_format_description_html(readable))
                self.text.setStyleSheet(f'font-size: {theme.text_px(14, scale)}px; color: {theme.TEXT};')
        elif service.preparation.loading:
            self.text.show()
            self._plain_stats = 'Loading item stats…'
            self.text.setTextFormat(Qt.PlainText)
            self.text.setText(self._plain_stats)
            self.text.setStyleSheet(f'font-size: {theme.text_px(14, scale)}px; color: {theme.MUTED};')
        elif service.error:
            self.text.show()
            self._plain_stats = "Item descriptions aren't available — check your Windower folder in Settings."
            self.text.setTextFormat(Qt.PlainText)
            self.text.setText(self._plain_stats)
            self.text.setStyleSheet(f'font-size: {theme.text_px(13, scale)}px; color: {theme.WARNING};')
            self.retry_btn.show()
        elif service.source and item is None:
            self.text.show()
            self._plain_stats = 'Not found in game item data — check the spelling in your GearSwap file.'
            self.text.setTextFormat(Qt.PlainText)
            self.text.setText(self._plain_stats)
            self.text.setStyleSheet(f'font-size: {theme.text_px(13, scale)}px; color: {theme.DANGER};')
        else:
            self.text.show()
            self._plain_stats = 'No item description available.'
            self.text.setTextFormat(Qt.PlainText)
            self.text.setText(self._plain_stats)
            self.text.setStyleSheet(f'font-size: {theme.text_px(13, scale)}px; color: {theme.MUTED};')

        # Zone 3: Augments / Rank / Path
        copy = self.active_copy()
        if copy:
            aug_header, aug_lines = parse_augments_and_meta(
                copy.get('augments'), copy.get('rank'), copy.get('path'))
            self._active_augments = tuple(aug_lines)
        else:
            aug_header, aug_lines = parse_augments_and_meta(
                payload.get('target_augments'), payload.get('target_rank'), payload.get('target_path'))
            self._active_augments = tuple(aug_lines)
            if aug_header:
                aug_header = aug_header.replace('Augments', 'Requested augments', 1)

        if aug_header:
            self.aug_title.setText(aug_header)
            self.aug_body.setText('\n'.join(aug_lines))
            self.aug_body.setVisible(bool(aug_lines))
            self.aug_box.show()
        else:
            self.aug_box.hide()

        # Zone 4: Ownership & Context
        self.own_frame.show()
        snapshot_available = payload.get('snapshot_available', True)
        other_char = payload.get('other_character')
        if not snapshot_available and not copy:
            self.own_dot.setStyleSheet(f'color: {theme.FAINT}; font-size: {theme.text_px(12, scale)}px;')
            self.own_label.setText('No inventory scan yet — run //vn scan in game to check your bags.')
            self.own_label.setStyleSheet(f'font-size: {theme.text_px(13, scale)}px; color: {theme.MUTED};')
        elif copy:
            bag = normalize_bag_name(copy.get('bag') or '')
            if bag and set_manager.reachable(bag):
                self.own_dot.setStyleSheet(f'color: {theme.SUCCESS}; font-size: {theme.text_px(12, scale)}px;')
                self.own_label.setText(f'Owned · {bag}')
                self.own_label.setStyleSheet(f'font-size: {theme.text_px(13, scale)}px; font-weight: 600; color: {theme.TEXT};')
            elif bag:
                self.own_dot.setStyleSheet(f'color: {theme.GOLD}; font-size: {theme.text_px(12, scale)}px;')
                self.own_label.setText(f'Stored · {bag}')
                self.own_label.setStyleSheet(f'font-size: {theme.text_px(13, scale)}px; font-weight: 600; color: {theme.WARNING};')
            else:
                self.own_dot.setStyleSheet(f'color: {theme.SUCCESS}; font-size: {theme.text_px(12, scale)}px;')
                self.own_label.setText('Owned')
                self.own_label.setStyleSheet(f'font-size: {theme.text_px(13, scale)}px; font-weight: 600; color: {theme.TEXT};')
        elif other_char:
            ch, bg = other_char
            bg_norm = normalize_bag_name(bg)
            self.own_dot.setStyleSheet(f'color: {theme.FAINT}; font-size: {theme.text_px(12, scale)}px;')
            self.own_label.setText(f'On {ch} · {bg_norm}' if bg_norm else f'On {ch}')
            self.own_label.setStyleSheet(f'font-size: {theme.text_px(13, scale)}px; color: {theme.MUTED};')
        else:
            self.own_dot.setStyleSheet(f'color: {theme.FAINT}; font-size: {theme.text_px(12, scale)}px;')
            self.own_label.setText('Not owned')
            self.own_label.setStyleSheet(f'font-size: {theme.text_px(13, scale)}px; color: {theme.MUTED};')

        notes = list(payload.get('notes') or ())
        if item and item.superior_level > 0:
            sup_text = f'Needs Superior {item.superior_level} — check in game.'
            if not any(sup_text in (n[1] if isinstance(n, tuple) else str(n)) for n in notes):
                notes.append(('warning', sup_text))
        for note in notes:
            if isinstance(note, (list, tuple)) and len(note) == 2:
                tone, msg = note
            else:
                tone, msg = 'info', str(note)
            if msg:
                self._add_note(msg, tone, scale)
        self.notes_wrap.setVisible(self.notes_lay.count() > 0)

        wiki_row = {'name': display_name, 'item_id': item_id, 'wikiUrl': payload.get('wikiUrl', '')}
        self.wiki.set_row(wiki_row)

    def plain_text(self) -> str:
        parts = [self.banner.text(), self.name.text(), self.meta.text(), self._plain_stats]
        if self.aug_box.isVisible():
            parts += [self.aug_title.text(), self.aug_body.text()]
        if self.own_frame.isVisible():
            parts.append(self.own_label.text())
        for i in range(self.notes_lay.count()):
            w = self.notes_lay.itemAt(i).widget()
            if w is not None and isinstance(w, QLabel):
                parts.append(w.text())
        return '\n'.join(p for p in parts if p)


class ItemCard(QDialog):
    """Five-zone floating item popup (Single or Side-by-Side Compare), anchored beside the item."""

    def __init__(self, owner, service):
        super().__init__(owner, Qt.Tool | Qt.FramelessWindowHint)
        self.owner = owner
        self.service = service
        self.ctx = getattr(service, 'ctx', None)
        self.payload = None
        self.compare_payloads = None
        self.invoker = None
        self.pinned = False
        self._anchor_rect = None
        self._avoid_right = False
        self._drag_offset = None
        self._blocker = ''
        self._staged = False
        self._planned = False

        self.setWindowTitle('Item details')
        self.setModal(False)
        self.setObjectName('ItemCard')

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Main card frame (gives crisp 1px border and rounded look)
        self.shell = QFrame(self)
        self.shell.setObjectName('ItemCardShell')
        shell_lay = QVBoxLayout(self.shell)
        shell_lay.setContentsMargins(0, 0, 0, 0)
        shell_lay.setSpacing(0)
        outer.addWidget(self.shell)

        # Header controls (Pin & Close), placed in top-right of single header or compare right banner
        self.pin = QPushButton('Pin')
        self.pin.setCheckable(True)
        self.pin.setFixedHeight(26)
        self.pin.setCursor(Qt.PointingHandCursor)
        self.pin.setToolTip('Pin window (Alt+I)')
        self.pin.setAccessibleName('Pin item details window')
        self.pin.clicked.connect(self._toggle_pin)

        self.close_btn = QPushButton('×')
        self.close_btn.setFixedSize(26, 26)
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.setToolTip('Close (Esc)')
        self.close_btn.setAccessibleName('Close item details')
        self.close_btn.clicked.connect(self.dismiss)

        self._controls_wrap = QWidget()
        ctrl_lay = QHBoxLayout(self._controls_wrap)
        ctrl_lay.setContentsMargins(0, 0, 0, 0)
        ctrl_lay.setSpacing(4)
        ctrl_lay.addWidget(self.pin)
        ctrl_lay.addWidget(self.close_btn)

        # Columns container (switches between 1 column in Single mode and 2 columns in Compare mode)
        self.cols_wrap = QWidget()
        self.cols_layout = QHBoxLayout(self.cols_wrap)
        self.cols_layout.setContentsMargins(0, 0, 0, 0)
        self.cols_layout.setSpacing(0)

        self.left_col = _ItemColumn(service, show_wiki=False)
        self.divider = QFrame()
        self.divider.setFixedWidth(1)
        self.right_col = _ItemColumn(service, show_wiki=True)
        self.right_col.hide()
        self.divider.hide()

        self.cols_layout.addWidget(self.left_col, 1)
        self.cols_layout.addWidget(self.divider)
        self.cols_layout.addWidget(self.right_col, 1)
        self.left_col.copy_changed.connect(self._update_deltas)
        self.right_col.copy_changed.connect(self._update_deltas)
        shell_lay.addWidget(self.cols_wrap, 1)

        # Compare mode: Key stat changes strip (neutral colors only)
        self.delta_strip = QFrame()
        self.delta_strip.setObjectName('ItemCardDeltas')
        delta_lay = QHBoxLayout(self.delta_strip)
        delta_lay.setContentsMargins(14, 8, 14, 8)
        delta_lay.setSpacing(10)
        self.delta_label = QLabel('Key stat changes')
        self.delta_label.setTextFormat(Qt.PlainText)
        self.delta_values = QLabel('')
        self.delta_values.setTextFormat(Qt.PlainText)
        self.delta_values.setWordWrap(True)
        delta_lay.addWidget(self.delta_label, 0, Qt.AlignTop)
        delta_lay.addWidget(self.delta_values, 1)
        self.delta_strip.hide()
        shell_lay.addWidget(self.delta_strip)

        # Compare mode: Optional blocker strip (amber)
        self.blocker_strip = QLabel('')
        self.blocker_strip.setTextFormat(Qt.PlainText)
        self.blocker_strip.setWordWrap(True)
        self.blocker_strip.hide()
        shell_lay.addWidget(self.blocker_strip)

        # Zone 5: Fixed Footer
        self.footer = QFrame()
        self.footer.setObjectName('ItemCardFooter')
        foot_lay = QHBoxLayout(self.footer)
        foot_lay.setContentsMargins(12, 7, 14, 7)
        foot_lay.setSpacing(8)
        self.footer_wiki = _WikiControl(self.ctx, self.footer)
        self.hint = QLabel('Alt+I to keep open')
        self.hint.setTextFormat(Qt.PlainText)
        foot_lay.addWidget(self.footer_wiki, 0, Qt.AlignLeft)
        foot_lay.addStretch(1)
        foot_lay.addWidget(self.hint, 0, Qt.AlignRight)
        shell_lay.addWidget(self.footer)

        # Place controls into single-mode header by default
        self.left_col.title_row.addWidget(self._controls_wrap, 0, Qt.AlignTop)

        # Compatibility references for primary column
        self.name = self.left_col.name
        self.copies = self.left_col.copies
        self.text = self.left_col.text

        self.leave_timer = QTimer(self, singleShot=True, interval=250)
        self.leave_timer.timeout.connect(self._leave_check)
        self.service.changed.connect(self._on_service_changed)
        esc = QShortcut(QKeySequence('Escape'), self, activated=self.dismiss)
        esc.setContext(Qt.WidgetWithChildrenShortcut)
        pin_sc = QShortcut(QKeySequence('Alt+I'), self, activated=self._pin_from_shortcut)
        pin_sc.setContext(Qt.WidgetWithChildrenShortcut)
        page_sc = QShortcut(QKeySequence(Qt.Key_F6), self, activated=self.focus_page)
        page_sc.setContext(Qt.WidgetWithChildrenShortcut)
        self._apply_chrome_style()

    def _apply_chrome_style(self):
        scale = text_scale(self.ctx)
        fs12 = theme.text_px(12, scale)
        fs13 = theme.text_px(13, scale)
        self.shell.setStyleSheet(
            f'#ItemCardShell {{ background: {theme.SURFACE}; border: 1px solid {theme.BORDER}; border-radius: 10px; }}'
        )
        self.divider.setStyleSheet(f'background: {theme.BORDER};')
        self.delta_strip.setStyleSheet(
            f'#ItemCardDeltas {{ background: #151E34; border-top: 1px solid {theme.BORDER}; }}'
        )
        self.delta_label.setStyleSheet(f'font-size: {fs12}px; font-weight: 600; color: {theme.MUTED};')
        # Neutral text color only — never red or green (DESIGN.md)
        self.delta_values.setStyleSheet(f'font-size: {fs13}px; font-weight: 600; color: {theme.TEXT};')
        self.blocker_strip.setStyleSheet(
            f'background: rgba(245, 158, 11, 0.08); color: {theme.WARNING}; '
            f'border-top: 1px solid rgba(245, 158, 11, 0.35); padding: 7px 14px; font-size: {fs13}px;'
        )
        self.footer.setStyleSheet(
            f'#ItemCardFooter {{ background: {theme.SURFACE}; border-top: 1px solid {theme.BORDER}; }}'
        )
        self.hint.setStyleSheet(f'font-size: {fs12}px; color: {theme.MUTED};')
        self.footer_wiki.apply_scale(scale)
        self._style_controls()

    def _style_controls(self):
        scale = text_scale(self.ctx)
        fs12 = theme.text_px(12, scale)
        pin_border = theme.ACCENT if self.pinned else theme.BORDER
        pin_bg = 'rgba(34, 211, 238, 0.14)' if self.pinned else 'transparent'
        pin_color = theme.ACCENT if self.pinned else theme.MUTED
        self.pin.setStyleSheet(
            f'QPushButton {{ background: {pin_bg}; border: 1px solid {pin_border}; border-radius: 6px; '
            f'color: {pin_color}; padding: 0px 8px; font-size: {fs12}px; font-weight: 600; }}'
            f'QPushButton:hover {{ background: {theme.SURFACE_2}; color: {theme.TEXT}; }}'
            f'QPushButton:focus {{ border-color: {theme.ACCENT}; }}'
        )
        self.close_btn.setStyleSheet(
            f'QPushButton {{ background: transparent; border: 1px solid transparent; border-radius: 6px; '
            f'color: {theme.MUTED}; padding: 0px; font-size: {theme.text_px(16, scale)}px; font-weight: 600; }}'
            f'QPushButton:hover {{ background: {theme.SURFACE_2}; color: {theme.TEXT}; }}'
            f'QPushButton:focus {{ border-color: {theme.ACCENT}; }}'
        )

    def _set_pinned_state(self, pinned: bool):
        self.pinned = bool(pinned)
        self.pin.blockSignals(True)
        self.pin.setChecked(self.pinned)
        self.pin.setText('Pinned' if self.pinned else 'Pin')
        self.pin.blockSignals(False)
        self.hint.setText('Esc to close · F6 to switch' if self.pinned else 'Alt+I to keep open')
        self._style_controls()
        if self.pinned:
            self.leave_timer.stop()

    def _toggle_pin(self):
        self._set_pinned_state(self.pin.isChecked())
        if not self.pinned:
            self.leave_timer.start()

    def _pin_from_shortcut(self):
        if self.isVisible() and not self.pinned:
            self._set_pinned_state(True)
            self.raise_()
            self.activateWindow()
            self.pin.setFocus(Qt.OtherFocusReason)

    def pin_if_showing(self) -> bool:
        """Alt+I on a page pins the popup on screen, not the row or slot with keyboard focus (LC-3)."""
        if self.isVisible() and not self.pinned:
            self._pin_from_shortcut()
            return True
        return False

    def focus_page(self):
        """F6 in a pinned popup: back to the page, popup stays open (LC-4)."""
        invoker = self.invoker
        if invoker is not None and invoker.isVisible():
            invoker.window().activateWindow()
            invoker.setFocus(Qt.OtherFocusReason)

    def focus_card(self) -> bool:
        """F6 on a page: into the pinned popup, if there is one (LC-4)."""
        if self.isVisible() and self.pinned:
            self.raise_()
            self.activateWindow()
            self.pin.setFocus(Qt.OtherFocusReason)
            return True
        return False

    def close_if_unpinned(self):
        """Page refreshes close a hover popup; a pinned one stays until x or Esc (LC-5)."""
        if not self.pinned:
            self.invalidate()

    def _mount_controls(self, compare: bool):
        self._controls_wrap.setParent(None)
        if compare:
            self.right_col.banner_layout.addWidget(self._controls_wrap, 0, Qt.AlignRight)
        else:
            self.left_col.title_row.addWidget(self._controls_wrap, 0, Qt.AlignTop)

    def _resolve_anchor(self, invoker, anchor_rect) -> QRect:
        if anchor_rect is not None and not anchor_rect.isNull():
            return anchor_rect
        if invoker is not None:
            top_left = invoker.mapToGlobal(QPoint(0, 0))
            return QRect(top_left, invoker.size())
        pos = QCursor.pos()
        return QRect(pos.x(), pos.y(), 1, 1)

    def _screen_available(self, anchor_rect: QRect) -> QRect:
        screen = QGuiApplication.screenAt(anchor_rect.center())
        if screen is None and self.invoker is not None:
            screen = self.invoker.screen()
        if screen is None and self.owner is not None:
            screen = self.owner.window().screen()
        if screen is None:
            screen = QGuiApplication.primaryScreen()
        return screen.availableGeometry() if screen is not None else QRect(0, 0, 1280, 800)

    def _resize_and_place(self, *, compare: bool):
        anchor = self._resolve_anchor(self.invoker, self._anchor_rect)
        available = self._screen_available(anchor)
        scale = text_scale(self.ctx)
        if compare:
            stacked = available.width() < 600
            self.cols_layout.setDirection(QHBoxLayout.TopToBottom if stacked else QHBoxLayout.LeftToRight)
            self.divider.setFixedWidth(available.width() if stacked else 1)
            self.divider.setFixedHeight(1 if stacked else 16777215)
            target_w = min(860, max(620, round(780 * scale))) if not stacked else min(510, max(360, available.width() - 24))
        else:
            self.cols_layout.setDirection(QHBoxLayout.LeftToRight)
            target_w = min(560, max(460, round(510 * scale)))
        target_w = min(target_w, max(280, available.width() - 16))
        max_h = min(540, max(220, available.height() - 48))

        self.setFixedWidth(target_w)
        # Measure actual inner scroll content height so short/medium cards never hide Zone 3/4 behind a scrollbar.
        col_w = (target_w // 2 - 2) if (compare and available.width() >= 600) else (target_w - 2)
        body_h = 0
        header_h = 0
        for col in (self.left_col, self.right_col):
            if col.isHidden():
                continue
            col.body_widget.setFixedWidth(max(120, col_w - 14))
            col.body_widget.layout().activate()
            body_h = max(body_h, col.body_widget.sizeHint().height())
            h_col = col.header_frame.sizeHint().height()
            if not col.banner_wrap.isHidden():
                h_col += col.banner_wrap.sizeHint().height()
            if not col.wiki_wrap.isHidden():
                h_col += col.wiki_wrap.sizeHint().height()
            header_h = max(header_h, h_col)
        extra_h = self.footer.sizeHint().height() + 10
        if not self.delta_strip.isHidden():
            extra_h += self.delta_strip.sizeHint().height()
        if not self.blocker_strip.isHidden():
            extra_h += self.blocker_strip.sizeHint().height()
        hint_h = header_h + body_h + extra_h
        target_h = min(max_h, max(200, hint_h))
        self.resize(target_w, target_h)

        pos = place_card(QSize(target_w, target_h), anchor, available, avoid_right=self._avoid_right)
        self.move(pos)

    def present(self, payload, invoker, *, transient=False, anchor_rect=None, avoid_right=False):
        self.payload = deepcopy(payload)
        self.compare_payloads = None
        self.invoker = invoker
        self._anchor_rect = anchor_rect
        self._avoid_right = avoid_right
        self._blocker = ''
        self._staged = False
        self._planned = False

        self._apply_chrome_style()
        self._set_pinned_state(not transient)
        self._mount_controls(compare=False)
        self.left_col.set_banner('')
        self.left_col.wiki_wrap.hide()
        self.right_col.hide()
        self.divider.hide()
        self.delta_strip.hide()
        self.blocker_strip.hide()

        self.left_col.set_payload(self.payload)
        self.footer_wiki.set_row({
            'name': self.left_col.name.text(),
            'item_id': self.left_col.resolved_item_id(),
            'wikiUrl': self.payload.get('wikiUrl', ''),
        })
        self.footer_wiki.setVisible(bool(self.left_col.name.text()) and not self.payload.get('empty_slot'))

        self._resize_and_place(compare=False)
        self.setAttribute(Qt.WA_ShowWithoutActivating, transient)
        self.show()
        if not transient:
            self.raise_()
            self.activateWindow()
            (self.left_col.copies if self.left_col.copies_wrap.isVisible() else self.pin).setFocus(Qt.OtherFocusReason)
        else:
            self.leave_timer.start()

    def present_compare(self, now_payload, swap_payload, invoker, *, transient=False, anchor_rect=None,
                        avoid_right=True, blocker='', staged=False, planned=False):
        self.payload = deepcopy(swap_payload)
        self.compare_payloads = (deepcopy(now_payload), deepcopy(swap_payload))
        self.invoker = invoker
        self._anchor_rect = anchor_rect
        self._avoid_right = avoid_right
        self._blocker = str(blocker or '')
        self._staged = bool(staged)
        self._planned = bool(planned)

        self._apply_chrome_style()
        self._set_pinned_state(not transient)
        self._mount_controls(compare=True)

        self.left_col.set_banner('In the set now', 'muted', planned=False)
        self.left_col.wiki_wrap.show()
        right_label = ('Swapping in · Planned' if self._planned else
                       'Swapping in · Staged' if self._staged else 'Swapping in')
        right_tone = 'gold' if (self._staged and not self._planned) else 'accent'
        self.right_col.set_banner(right_label, right_tone, planned=self._planned)
        self.right_col.wiki_wrap.show()
        self.right_col.show()
        self.divider.show()
        self.footer_wiki.hide()

        self.left_col.set_payload(self.compare_payloads[0])
        self.right_col.set_payload(self.compare_payloads[1])
        self._update_deltas()

        if self._blocker:
            self.blocker_strip.setText(self._blocker)
            self.blocker_strip.show()
        else:
            self.blocker_strip.hide()

        self._resize_and_place(compare=True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, transient)
        self.show()
        if not transient:
            self.raise_()
            self.activateWindow()
            (self.right_col.copies if self.right_col.copies_wrap.isVisible() else self.pin).setFocus(Qt.OtherFocusReason)
        else:
            self.leave_timer.start()

    def _update_deltas(self):
        if not self.compare_payloads:
            self.delta_strip.hide()
            return
        now_p, _swap_p = self.compare_payloads
        if now_p.get('empty_slot'):
            self.delta_strip.hide()
            return
        deltas = compute_stat_deltas(
            self.service,
            self.left_col.resolved_item_id(), self.left_col.active_augments(),
            self.right_col.resolved_item_id(), self.right_col.active_augments(),
        )
        if deltas:
            self.delta_values.setText('  ·  '.join(deltas))
            self.delta_strip.show()
        else:
            self.delta_strip.hide()

    def _on_service_changed(self):
        if not self.isVisible():
            return
        if self.compare_payloads:
            self.left_col.render()
            self.right_col.render()
            self._update_deltas()
        elif self.payload:
            self.left_col.render()
            self.footer_wiki.set_row({
                'name': self.left_col.name.text(),
                'item_id': self.left_col.resolved_item_id(),
                'wikiUrl': self.payload.get('wikiUrl', ''),
            })

    def plain_text(self) -> str:
        parts = [self.left_col.plain_text()]
        if self.right_col.isVisible():
            parts.append(self.right_col.plain_text())
        if self.delta_strip.isVisible():
            parts.append(f'{self.delta_label.text()}: {self.delta_values.text()}')
        if self.blocker_strip.isVisible():
            parts.append(self.blocker_strip.text())
        return '\n'.join(p for p in parts if p)

    def invalidate(self):
        self.leave_timer.stop()
        self.payload = None
        self.compare_payloads = None
        self._drag_offset = None
        self.hide()

    def dismiss(self):
        invoker = self.invoker
        self.invalidate()
        if invoker is not None and invoker.isVisible():
            invoker.setFocus(Qt.OtherFocusReason)

    def reject(self):
        self.dismiss()

    def enterEvent(self, event):
        self.leave_timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if not self.pinned:
            self.leave_timer.start()
        super().leaveEvent(event)

    def _leave_check(self):
        if self.pinned or not self.isVisible():
            return
        point = QCursor.pos()
        over_card = self.frameGeometry().contains(point)
        over_invoker = (self.invoker is not None and self.invoker.isVisible()
                        and self.invoker.rect().contains(self.invoker.mapFromGlobal(point)))
        over_anchor = self._anchor_rect is not None and self._anchor_rect.contains(point)
        if over_card or over_invoker or over_anchor:
            self.leave_timer.start()
        else:
            self.invalidate()

    # Draggable by Zone 1 header when pinned
    def _in_drag_zone(self, local_pos: QPoint) -> bool:
        for col in (self.left_col, self.right_col):
            if not col.isVisible():
                continue
            for hdr in (col.header_frame, col.banner_wrap):
                if hdr.isVisible():
                    rect = QRect(hdr.mapTo(self, QPoint(0, 0)), hdr.size())
                    if rect.contains(local_pos):
                        return True
        return False

    def mousePressEvent(self, event):
        if self.pinned and event.button() == Qt.LeftButton and self._in_drag_zone(event.position().toPoint()):
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and (event.buttons() & Qt.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._drag_offset is not None:
            self._drag_offset = None
            event.accept()
            return
        super().mouseReleaseEvent(event)


class TableItemDetails(QObject):
    """Adds explicit details plus optional hover without changing activation/edit gestures."""

    def __init__(self, owner, ctx, tables, *, payload_builder=None, avoid_right: bool = False):
        super().__init__(owner)
        self.owner = owner
        self.ctx = ctx
        self.service = equipment_service(ctx)
        self.card = ItemCard(owner, self.service)
        self.tables = tables
        self.payload_builder = payload_builder
        self.avoid_right = avoid_right
        self.pending = None
        self.timer = QTimer(self, singleShot=True, interval=350)
        self.timer.timeout.connect(self._hover)
        owner.installEventFilter(self)
        for table in tables:
            table.setMouseTracking(True)
            table.viewport().installEventFilter(self)
            table.model_.modelReset.connect(self._refreshed)
            table.selectionModel().selectionChanged.connect(self._selection_changed)
            QShortcut(QKeySequence('Alt+I'), table, activated=lambda t=table: self.alt_i(t))
        f6 = QShortcut(QKeySequence(Qt.Key_F6), owner, activated=self.card.focus_card)
        f6.setContext(Qt.WidgetWithChildrenShortcut)
        ctx.windower_changed.connect(self._refreshed)
        ctx.inventory_changed.connect(self._inventory_changed)

    def _selection_changed(self, *_args):
        if self.card.isVisible() and not self.card.pinned:
            self.invalidate()

    def _inventory_changed(self, *_args):
        if self.card.isVisible() and not self.card.pinned:
            self.invalidate()

    def invalidate(self, *_args):
        self.timer.stop()
        self.pending = None
        self.card.invalidate()

    def _refreshed(self, *_args):
        self.timer.stop()
        self.pending = None
        self.card.close_if_unpinned()

    def alt_i(self, table):
        if not self.card.pin_if_showing():
            self.show(table)

    def activate(self):
        self.service.request()

    def _row_anchor(self, table, index=None, cursor_global=None) -> QRect | None:
        vp = table.viewport()
        if index is not None and index.isValid():
            rect = table.visualRect(index)
            if not rect.isNull():
                rect = rect.intersected(vp.rect())
                top_left = vp.mapToGlobal(rect.topLeft())
                if cursor_global is not None:
                    return QRect(cursor_global.x(), top_left.y(), 2, rect.height())
                return QRect(top_left, rect.size())
        sel = table.selectionModel().currentIndex() if table.selectionModel() else None
        if sel is not None and sel.isValid():
            rect = table.visualRect(sel).intersected(vp.rect())
            if not rect.isNull():
                return QRect(vp.mapToGlobal(rect.topLeft()), rect.size())
        return None

    def _build_payload(self, table, row) -> dict | None:
        if not row:
            return None
        if self.payload_builder is not None:
            return self.payload_builder(table, row)
        if not (row.get('item_id') or row.get('name')):
            return None
        return {'item_id': row.get('item_id'), 'name': row.get('name'), 'wikiUrl': row.get('wikiUrl', '')}

    def show(self, table, row=None, *, transient=False, anchor_rect=None):
        row = row if row is not None else table.selected_row()
        payload = self._build_payload(table, row)
        if not payload:
            return
        if self.service.source is None:
            self.service.request()
        anchor = anchor_rect or self._row_anchor(table)
        self.card.present(payload, table, transient=transient, anchor_rect=anchor, avoid_right=self.avoid_right)

    def eventFilter(self, obj, event):
        if obj is self.owner:
            if event.type() == QEvent.Hide:
                self.invalidate()
            return False
        if event.type() == QEvent.ToolTip:
            # LC-1: the plain tooltip opened on top of the item popup. With popups on, item rows skip it.
            table = next((t for t in self.tables if t.viewport() is obj), None)
            if table is None or not hover_popups_enabled(self.ctx):
                return False
            index = table.indexAt(event.pos())
            row = table._row_at(index) if index.isValid() else None
            return bool(row) and self._build_payload(table, row) is not None
        if event.type() == QEvent.MouseMove:
            if not hover_popups_enabled(self.ctx):
                self.timer.stop()
                self.pending = None
                return False
            table = next((t for t in self.tables if t.viewport() is obj), None)
            if table is None:
                return False
            pos = event.position().toPoint()
            index = table.indexAt(pos)
            row = table._row_at(index) if index.isValid() else None
            if row is not None and self.payload_builder is not None and self.payload_builder(table, row) is None:
                row = None
            pending = (table, row)
            if self.pending != pending:
                self.timer.stop()
                self.pending = pending
                if row is None:
                    if self.card.isVisible() and not self.card.pinned:
                        self.card.invalidate()
                elif not (self.card.isVisible() and self.card.pinned):
                    self._pending_index = index
                    self._pending_cursor = obj.mapToGlobal(pos)
                    self.timer.setInterval(120 if self.card.isVisible() else 350)
                    self.timer.start()
        elif event.type() in (QEvent.Leave, QEvent.Hide):
            self.timer.stop()
            self.pending = None
            if event.type() == QEvent.Hide:
                self.card.invalidate()
        return False

    def _hover(self):
        if not hover_popups_enabled(self.ctx):
            return
        if self.pending:
            table, row = self.pending
            anchor = self._row_anchor(table, getattr(self, '_pending_index', None),
                                      getattr(self, '_pending_cursor', None))
            self.show(table, row, transient=True, anchor_rect=anchor)
