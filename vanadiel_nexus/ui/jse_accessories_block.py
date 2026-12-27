"""JSE Necklace & Sortie Earring block and detail panel for the JSE & PREMA page."""
from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QMenu, QProgressBar, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from ..core import item_icons, jse_accessories, materials
from ..core.equipment_matching import identity
from . import theme, widgets
from .equipment_details import normalize_bag_name
from .item_links import add_open_actions, open_item

TIER_LABELS = {'NQ': 'Normal', '+1': '+1', '+2': '+2'}
SLOT_BADGES = {'neck': 'NECK', 'earring': 'EAR'}
SLOT_TITLES = {'neck': 'JSE Neck', 'earring': 'Sortie Earring'}

_ICON_CACHE: dict[tuple[str, int], QPixmap | None] = {}


def clear_icon_cache() -> None:
    """Drop cached EquipViewer pixmaps (e.g. when the Windower folder changes)."""
    _ICON_CACHE.clear()


def item_icon_pixmap(windower_dir: str, item_id: int | None, size: int) -> QPixmap | None:
    """Load and scale an EquipViewer PNG for item_id, or return None if unavailable."""
    if not windower_dir or type(item_id) is not int:
        return None
    path = item_icons.icon_path(windower_dir, item_id, size)
    if path is None:
        return None
    key = (str(path), size)
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]
    pixmap = QPixmap(str(path))
    if pixmap.isNull():
        _ICON_CACHE[key] = None
        return None
    if pixmap.width() != size or pixmap.height() != size:
        pixmap = pixmap.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    _ICON_CACHE[key] = pixmap
    return pixmap


def tier_label(tier: str | None) -> str:
    if not tier:
        return 'Not owned'
    return TIER_LABELS.get(tier, str(tier))


def primary_copy(kind: str, group: dict | None) -> dict | None:
    """Pick the representative physical copy from the highest owned tier."""
    if not group:
        return None
    owned = group.get('owned_tier')
    if not owned:
        return None
    copies = (group.get('copies_by_tier') or {}).get(owned) or ()
    if not copies:
        return None
    if kind == 'neck':
        return max(
            copies,
            key=lambda c: (
                c.get('rank') is not None,
                c.get('rank') if isinstance(c.get('rank'), int) else -1,
                c.get('rp_to_cap') is not None,
                -(c.get('rp_to_cap') if isinstance(c.get('rp_to_cap'), int) else 10**9),
            ),
        )
    return next((c for c in copies if c.get('augment_lines')), copies[0])


def total_copy_count(group: dict | None) -> int:
    if not group:
        return 0
    return sum(len(copies) for copies in (group.get('copies_by_tier') or {}).values())


def display_item(job: str, kind: str, group: dict | None) -> dict:
    """Return {'item_id', 'name', 'bag', 'owned', 'tier', 'copy'} for the primary or NQ catalog item."""
    copy = primary_copy(kind, group)
    if copy is not None:
        return {
            'item_id': copy.get('item_id'),
            'name': copy.get('name', ''),
            'bag': copy.get('bag', ''),
            'owned': True,
            'tier': group.get('owned_tier'),
            'copy': copy,
        }
    catalog_entry = (jse_accessories.CATALOG.get(job, {}).get(kind, {}).get('NQ') or {})
    return {
        'item_id': catalog_entry.get('item_id'),
        'name': catalog_entry.get('name', ''),
        'bag': '',
        'owned': False,
        'tier': None,
        'copy': None,
    }


def neck_rp_info(copy: dict) -> dict:
    """Compute honest rank & RP display strings for one neck copy. Unknown values stay None/'unknown'."""
    rank = copy.get('rank')
    cap = copy.get('rank_cap')
    path = copy.get('path')
    to_next = copy.get('rp_to_next')
    to_cap = copy.get('rp_to_cap')
    cap_total = jse_accessories.TOTAL_RP_AT_RANK.get(cap, 0) if isinstance(cap, int) else 0

    if rank is None:
        cap_note = f' (cap {cap})' if isinstance(cap, int) else ''
        return {
            'rank': None,
            'rank_cap': cap,
            'path': None,
            'capped': False,
            'pct': None,
            'rank_display': f'Rank unknown{cap_note}',
            'path_display': 'Path unknown',
            'rp_summary': 'Remaining RP: unknown',
            'short_rp': 'Path unknown · RP unknown',
        }

    path_display = f'Path {path}' if path else 'Path unknown'
    capped = isinstance(cap, int) and rank == cap
    if capped:
        return {
            'rank': rank,
            'rank_cap': cap,
            'path': path,
            'capped': True,
            'pct': 100,
            'rank_display': f'Rank {rank} / {cap}',
            'path_display': path_display,
            'rp_summary': f'{cap_total:,} / {cap_total:,} RP · Max rank (0 RP remaining)',
            'short_rp': f'{path_display} · Max rank (0 RP remaining)',
        }

    if isinstance(to_next, int) and isinstance(to_cap, int) and cap_total > 0:
        earned_total = max(0, cap_total - to_cap)
        pct = max(0, min(100, round(100 * earned_total / cap_total)))
        return {
            'rank': rank,
            'rank_cap': cap,
            'path': path,
            'capped': False,
            'pct': pct,
            'rank_display': f'Rank {rank} / {cap}',
            'path_display': path_display,
            'rp_summary': (
                f'{earned_total:,} / {cap_total:,} RP · '
                f'{to_next:,} RP to Rank {rank + 1} · {to_cap:,} RP to Rank {cap}'
            ),
            'short_rp': f'{path_display} · {to_next:,} RP to R{rank + 1} ({to_cap:,} to cap)',
        }

    return {
        'rank': rank,
        'rank_cap': cap,
        'path': path,
        'capped': False,
        'pct': None,
        'rank_display': f'Rank {rank} / {cap}',
        'path_display': path_display,
        'rp_summary': 'Remaining RP: unknown (rescan in game with Nexus 1.20.3+)',
        'short_rp': f'{path_display} · Remaining RP unknown',
    }


def _apply_icon(label: QLabel, pixmap: QPixmap | None, badge: str) -> bool:
    if pixmap is not None and not pixmap.isNull():
        label.setText('')
        label.setPixmap(pixmap)
        return True
    label.setPixmap(QPixmap())
    label.setText(badge)
    return False


def _character_material_counts(inventory, character: str) -> dict[str, int]:
    """Count inventory materials for the selected character (or empty when blank)."""
    owner = identity(character)
    if not owner:
        return {}
    mine = [row for row in inventory if identity(row.get('character')) == owner]
    return materials.inventory_totals(mine)


class AccessorySlotCard(QFrame):
    """One clickable JSE Necklace or Sortie Earring card inside JseAccessoriesBlock."""

    clicked = Signal(str)
    context_requested = Signal(str, QPoint)

    def __init__(self, kind: str, parent=None):
        super().__init__(parent)
        self.kind = kind
        self._selected = False
        self.has_icon = False
        self._item_id = None
        self._name = ''
        self.setObjectName('AccessorySlotCard')
        self.setProperty('selected', 'false')
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        theme.set_style(self,
            f'#AccessorySlotCard {{ background: @INSET_BG@; border: 1px solid @BORDER@; border-radius: 8px; }}'
            f'#AccessorySlotCard:hover {{ border-color: @CONTROL_HOVER_BORDER@; background: @ACCESSORY_HOVER_BG@; }}'
            f'#AccessorySlotCard[selected="true"] {{ background: @ACCENT:0.08@; '
            f'border: 1.5px solid @ACCENT@; }}'
        )

        outer = QHBoxLayout(self)
        outer.setContentsMargins(12, 10, 12, 10)
        outer.setSpacing(10)

        self.icon_label = QLabel(SLOT_BADGES[kind])
        self.icon_label.setObjectName('AccessorySlotIcon')
        self.icon_label.setAlignment(Qt.AlignCenter)
        self.icon_label.setFixedSize(40, 40)
        theme.set_style(self.icon_label,
            f'#AccessorySlotIcon {{ background: @BG@; border: 1px solid @BORDER@; border-radius: 8px; '
            f'color: @MUTED@; font-size: 11px; font-weight: 700; }}'
        )
        outer.addWidget(self.icon_label, 0, Qt.AlignTop)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(4)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(6)
        self.name_label = QLabel('')
        self.name_label.setTextFormat(Qt.PlainText)
        self.name_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.copies_label = QLabel('')
        self.copies_label.setTextFormat(Qt.PlainText)
        theme.set_style(self.copies_label, f'color: @MUTED@; font-size: 12px;')
        self.copies_label.hide()
        top_row.addWidget(self.name_label, 1)
        top_row.addWidget(self.copies_label)
        text_col.addLayout(top_row)

        meta_row = QHBoxLayout()
        meta_row.setContentsMargins(0, 0, 0, 0)
        meta_row.setSpacing(8)
        self.status_pill = QLabel('')
        self.status_pill.setTextFormat(Qt.PlainText)
        self.location_label = QLabel('')
        self.location_label.setTextFormat(Qt.PlainText)
        theme.set_style(self.location_label, f'color: @MUTED@; font-size: 12px;')
        meta_row.addWidget(self.status_pill)
        meta_row.addWidget(self.location_label, 1)
        text_col.addLayout(meta_row)

        self.detail_label = QLabel('')
        self.detail_label.setTextFormat(Qt.PlainText)
        theme.set_style(self.detail_label, f'color: @MUTED@; font-size: 12px;')
        self.detail_label.setWordWrap(True)
        text_col.addWidget(self.detail_label)

        outer.addLayout(text_col, 1)

    def set_selected(self, selected: bool) -> None:
        if self._selected != selected:
            self._selected = selected
            self.setProperty('selected', 'true' if selected else 'false')
            self.style().unpolish(self)
            self.style().polish(self)
            self.update()

    def is_selected(self) -> bool:
        return self._selected

    def _style_pill(self, tone: str) -> None:
        styles = {
            'gold': (f'color: @GOLD@; background: @GOLD:0.14@; '
                     f'border: 1px solid @GOLD:0.42@;'),
            'accent': (f'color: @ACCENT@; background: @ACCENT:0.12@; '
                       f'border: 1px solid @ACCENT:0.42@;'),
            'warning': (f'color: @WARNING@; background: @WARNING:0.10@; '
                        f'border: 1px solid @WARNING:0.38@;'),
            'muted': (f'color: @MUTED@; background: @SURFACE_2@; '
                      f'border: 1px solid @BORDER@;'),
        }
        theme.set_style(self.status_pill,
            f'{styles.get(tone, styles["muted"])} border-radius: 5px; padding: 1px 7px; '
            f'font-size: 12px; font-weight: 600;'
        )

    def update_slot(self, job: str, group: dict | None, windower_dir: str) -> None:
        info = display_item(job, self.kind, group)
        self._item_id = info['item_id']
        self._name = info['name']
        owned = info['owned']
        copy = info['copy']
        tier = info['tier']

        pixmap = item_icon_pixmap(windower_dir, info['item_id'], 32)
        self.has_icon = _apply_icon(self.icon_label, pixmap, SLOT_BADGES[self.kind])

        self.name_label.setText(info['name'] or SLOT_TITLES[self.kind])
        theme.set_style(self.name_label,
            f'color: {"@GOLD@" if owned else "@MUTED@"}; font-size: 13px; font-weight: 600;'
        )

        copies_count = total_copy_count(group)
        if copies_count > 1:
            self.copies_label.setText(f'{copies_count} copies')
            self.copies_label.show()
        else:
            self.copies_label.hide()

        if not owned or copy is None:
            self.status_pill.setText('Not owned')
            self._style_pill('muted')
            self.location_label.setText('Not in scanned bags')
            next_step = (group or {}).get('next_step')
            if next_step:
                self.detail_label.setText(f"Next: {next_step['name']} ({tier_label(next_step['tier'])})")
                self.detail_label.show()
            else:
                self.detail_label.hide()
            self.setToolTip(f"{info['name']} — Not owned")
            self.setAccessibleName(f"{SLOT_TITLES[self.kind]}: {info['name']}, not owned")
            return

        bag = normalize_bag_name(copy.get('bag', '')) or 'Bag unknown'
        self.location_label.setText(bag)
        tier_txt = tier_label(tier)

        if self.kind == 'neck':
            rp = neck_rp_info(copy)
            if rp['rank'] is not None:
                badge = f"{tier_txt} · R{rp['rank']}/{rp['rank_cap']}"
                tone = 'gold' if (tier == '+2' and rp['capped']) else 'accent'
            else:
                badge = f'{tier_txt} · Rank unknown'
                tone = 'warning'
            self.status_pill.setText(badge)
            self._style_pill(tone)
            self.detail_label.setText(rp['short_rp'])
            self.detail_label.show()
            self.setToolTip(f"{info['name']} ({bag})\n{rp['rank_display']} · {rp['rp_summary']}")
            self.setAccessibleName(f"{SLOT_TITLES[self.kind]}: {info['name']}, {badge}, {bag}")
        else:
            lines = copy.get('augment_lines')
            tone = 'gold' if tier == '+2' else 'accent'
            self.status_pill.setText(tier_txt)
            self._style_pill(tone)
            if lines:
                preview = ' · '.join(lines[:2])
                if len(lines) > 2:
                    preview += f' (+{len(lines) - 2} more)'
                self.detail_label.setText(preview)
                tooltip_augs = '\n'.join(lines)
            else:
                self.detail_label.setText('Augments unknown')
                tooltip_augs = 'Augments: unknown'
            self.detail_label.show()
            self.setToolTip(f"{info['name']} ({bag})\n{tooltip_augs}")
            self.setAccessibleName(f"{SLOT_TITLES[self.kind]}: {info['name']}, {tier_txt}, {bag}")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.kind)
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.clicked.emit(self.kind)
            return
        super().keyPressEvent(event)

    def contextMenuEvent(self, event):
        self.context_requested.emit(self.kind, event.globalPos())
        event.accept()


class JseAccessoriesBlock(QFrame):
    """Top block on the JSE Armor & Accessories tab showing the job's JSE Necklace & Earring."""

    accessory_selected = Signal(str)
    context_requested = Signal(str, QPoint)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('Panel')
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._selected = ''
        self._job = ''
        self._character = ''
        self._accessories = {}

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(10)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)
        self.title_label = widgets.label('JSE Necklace & Earring', 'SectionTitle')
        self.title_label.setTextFormat(Qt.PlainText)
        self.subtitle_label = widgets.label('Tracks Normal / +1 / +2 and Augment Rank', 'Caption')
        self.subtitle_label.setTextFormat(Qt.PlainText)
        header.addWidget(self.title_label)
        header.addStretch(1)
        header.addWidget(self.subtitle_label)
        lay.addLayout(header)

        self.empty_hint = widgets.label(
            'Pick a job above to view its JSE Necklace & Sortie Earring (Normal / +1 / +2 and augment rank).',
            'Caption', wrap=True,
        )
        self.empty_hint.setTextFormat(Qt.PlainText)
        lay.addWidget(self.empty_hint)

        self.char_hint = widgets.label(
            'No character scan selected yet: scan your inventory in game (//vn scan) to see owned tiers and augments.',
            'Caption', wrap=True,
        )
        self.char_hint.setTextFormat(Qt.PlainText)
        self.char_hint.hide()
        lay.addWidget(self.char_hint)

        self.cards_wrap = QWidget()
        cards_row = QHBoxLayout(self.cards_wrap)
        cards_row.setContentsMargins(0, 0, 0, 0)
        cards_row.setSpacing(12)
        self.neck_card = AccessorySlotCard('neck')
        self.earring_card = AccessorySlotCard('earring')
        for card in (self.neck_card, self.earring_card):
            card.clicked.connect(self._on_card_clicked)
            card.context_requested.connect(self.context_requested.emit)
            cards_row.addWidget(card, 1)
        lay.addWidget(self.cards_wrap)

    def _on_card_clicked(self, kind: str) -> None:
        self.select(kind)
        self.accessory_selected.emit(kind)

    def select(self, kind: str) -> None:
        self._selected = kind if kind in ('neck', 'earring') else ''
        self.neck_card.set_selected(self._selected == 'neck')
        self.earring_card.set_selected(self._selected == 'earring')

    def selected_kind(self) -> str:
        return self._selected

    def update_data(self, job: str, character: str, accessories: dict, windower_dir: str) -> None:
        self._job = job or ''
        self._character = character or ''
        self._accessories = accessories or {}
        has_job = bool(self._job and self._accessories)

        if has_job:
            who = f' · {self._character}' if self._character else ''
            self.title_label.setText(f'{self._job} · JSE Necklace & Earring{who}')
        else:
            self.title_label.setText('JSE Necklace & Earring')

        self.empty_hint.setVisible(not has_job)
        self.cards_wrap.setVisible(has_job)
        self.char_hint.setVisible(has_job and not self._character)

        if has_job:
            self.neck_card.update_slot(self._job, self._accessories.get('neck'), windower_dir)
            self.earring_card.update_slot(self._job, self._accessories.get('earring'), windower_dir)
        else:
            self.select('')


class JseAccessoryDetailPanel(QFrame):
    """Right-hand Look-A inspector when a JSE Necklace or Sortie Earring card is selected."""

    item_details_requested = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self._job = ''
        self._character = ''
        self._kind = ''
        self._group = None
        self._display = None
        self.has_icon = False

        self.setObjectName('Panel')
        self.setMinimumWidth(280)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 14)
        outer.setSpacing(10)

        # Header with icon + item name + subtitle
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(10)
        self.icon_label = QLabel('NECK')
        self.icon_label.setObjectName('AccessoryDetailIcon')
        self.icon_label.setAlignment(Qt.AlignCenter)
        self.icon_label.setFixedSize(44, 44)
        theme.set_style(self.icon_label,
            f'#AccessoryDetailIcon {{ background: @BG@; border: 1px solid @BORDER@; border-radius: 8px; '
            f'color: @MUTED@; font-size: 11px; font-weight: 700; }}'
        )
        header.addWidget(self.icon_label, 0, Qt.AlignTop)

        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(2)
        self.title_label = widgets.label('', 'SectionTitle', wrap=True)
        self.title_label.setTextFormat(Qt.PlainText)
        self.subtitle_label = widgets.label('', 'Caption', wrap=True)
        self.subtitle_label.setTextFormat(Qt.PlainText)
        title_col.addWidget(self.title_label)
        title_col.addWidget(self.subtitle_label)
        header.addLayout(title_col, 1)
        outer.addLayout(header)

        # Tier pills row: Normal | +1 | +2
        tier_row = QHBoxLayout()
        tier_row.setContentsMargins(0, 0, 0, 0)
        tier_row.setSpacing(6)
        self.tier_pills: dict[str, QLabel] = {}
        for tier in jse_accessories.TIERS:
            pill = QLabel(tier_label(tier))
            pill.setTextFormat(Qt.PlainText)
            pill.setAlignment(Qt.AlignCenter)
            self.tier_pills[tier] = pill
            tier_row.addWidget(pill)
        tier_row.addStretch(1)
        outer.addLayout(tier_row)

        # Scrollable detail body
        self.body = QWidget()
        self.body_lay = QVBoxLayout(self.body)
        self.body_lay.setContentsMargins(0, 0, 4, 0)
        self.body_lay.setSpacing(10)
        scroll = QScrollArea()
        scroll.setWidget(self.body)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet('background: transparent;')
        self.body.setStyleSheet('background: transparent;')
        outer.addWidget(scroll, 1)

        # Footer buttons
        self.item_details_btn = widgets.button('Item details', on_click=self.item_details_requested.emit)
        self.wiki_btn = widgets.button('Wiki ↗', 'ghost', self._open_wiki)
        outer.addLayout(widgets.hbox(self.item_details_btn, None, self.wiki_btn))

    def _clear_body(self) -> None:
        while self.body_lay.count():
            item = self.body_lay.takeAt(0)
            if item.widget() is not None:
                w = item.widget()
                w.hide()
                w.setParent(None)
                w.deleteLater()

    def _style_tier_pill(self, pill: QLabel, state: str) -> None:
        if state == 'highest':
            theme.set_style(pill,
                f'color: @GOLD@; background: @GOLD:0.14@; '
                f'border: 1px solid @GOLD:0.45@; border-radius: 10px; '
                f'padding: 2px 10px; font-size: 12px; font-weight: 600;'
            )
        elif state == 'owned':
            theme.set_style(pill,
                f'color: @ACCENT@; background: @ACCENT:0.10@; '
                f'border: 1px solid @ACCENT:0.40@; border-radius: 10px; '
                f'padding: 2px 10px; font-size: 12px; font-weight: 500;'
            )
        else:
            theme.set_style(pill,
                f'color: @MUTED@; background: @SURFACE_2@; '
                f'border: 1px solid @BORDER@; border-radius: 10px; '
                f'padding: 2px 10px; font-size: 12px;'
            )

    def _add_inset_card(self, title: str, lines: list[str], *, gold_accent: bool = False) -> None:
        card = QFrame()
        card.setObjectName('AccessoryInsetCard')
        left = f'border-left: 3px solid @GOLD@;' if gold_accent else ''
        theme.set_style(card,
            f'#AccessoryInsetCard {{ background: @SURFACE_2@; border: 1px solid @BORDER@; '
            f'{left} border-radius: 8px; }}'
        )
        lay = QVBoxLayout(card)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(4)
        if title:
            t = QLabel(title)
            t.setTextFormat(Qt.PlainText)
            t.setWordWrap(True)
            theme.set_style(t,
                f'color: {"@GOLD@" if gold_accent else "@TEXT@"}; font-size: 12px; font-weight: 600;'
            )
            lay.addWidget(t)
        for text in lines:
            lab = QLabel(text)
            lab.setTextFormat(Qt.PlainText)
            lab.setWordWrap(True)
            lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
            theme.set_style(lab, f'color: @TEXT@; font-size: 13px;')
            lay.addWidget(lab)
        self.body_lay.addWidget(card)

    def _add_neck_progress_card(self, copy: dict) -> None:
        rp = neck_rp_info(copy)
        card = QFrame()
        card.setObjectName('AccessoryProgressCard')
        theme.set_style(card,
            f'#AccessoryProgressCard {{ background: @INSET_BG@; border: 1px solid @BORDER@; border-radius: 8px; }}'
        )
        lay = QVBoxLayout(card)
        lay.setContentsMargins(10, 9, 10, 9)
        lay.setSpacing(6)

        hdr = QHBoxLayout()
        hdr.setContentsMargins(0, 0, 0, 0)
        left = QLabel('Augment Rank Progress')
        left.setTextFormat(Qt.PlainText)
        theme.set_style(left, f'color: @TEXT@; font-size: 12px; font-weight: 600;')
        right = QLabel(rp['rank_display'])
        right.setTextFormat(Qt.PlainText)
        right_color = '@GOLD@' if rp['rank'] is not None else '@WARNING@'
        theme.set_style(right, f'color: {right_color}; font-size: 12px; font-weight: 700;')
        hdr.addWidget(left)
        hdr.addStretch(1)
        hdr.addWidget(right)
        lay.addLayout(hdr)

        if rp['pct'] is not None:
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(rp['pct'])
            bar.setTextVisible(False)
            lay.addWidget(bar)

        detail = QLabel(f"{rp['path_display']} · {rp['rp_summary']}")
        detail.setTextFormat(Qt.PlainText)
        detail.setWordWrap(True)
        detail.setTextInteractionFlags(Qt.TextSelectableByMouse)
        theme.set_style(detail, f'color: @MUTED@; font-size: 12px;')
        lay.addWidget(detail)

        self.body_lay.addWidget(card)

    def _add_neck_rp_materials(self, copy: dict, inventory, character: str) -> None:
        rp = neck_rp_info(copy)
        if rp['capped']:
            return
        counts = _character_material_counts(inventory, character)
        crystals = counts.get(identity('Heroism Crystal'), 0)
        aggregates = counts.get(identity('Heroism Aggregate'), 0)

        heading = widgets.label('RP & Augment Materials', 'Caption')
        self.body_lay.addWidget(heading)

        rows = [
            ('Heroism Crystal (10 RP)', f'{crystals:,} owned', crystals > 0),
            ('Heroism Aggregate (50 RP)', f'{aggregates:,} owned', aggregates > 0),
            ('Dynamis - Divergence RP', 'Oboro augment', False),
        ]
        for name, value, highlight in rows:
            box = QFrame()
            box.setObjectName('AccessoryMatRow')
            theme.set_style(box,
                f'#AccessoryMatRow {{ background: @SURFACE_2@; border: 1px solid @BORDER@; '
                f'border-radius: 6px; }}'
            )
            hl = QHBoxLayout(box)
            hl.setContentsMargins(10, 6, 10, 6)
            hl.setSpacing(8)
            n = QLabel(name)
            n.setTextFormat(Qt.PlainText)
            theme.set_style(n, f'color: @TEXT@; font-size: 13px;')
            v = QLabel(value)
            v.setTextFormat(Qt.PlainText)
            theme.set_style(v, f'color: {"@GOLD@" if highlight else "@MUTED@"}; font-size: 12px; font-weight: 600;')
            hl.addWidget(n, 1)
            hl.addWidget(v)
            self.body_lay.addWidget(box)

        if rp['rank'] is None:
            self._add_inset_card('Unlock Augment Path A', [jse_accessories.NECK_AUGMENT_UNLOCK])
        self._add_inset_card('How to earn RP', list(jse_accessories.NECK_RP_METHODS))

    def _add_owned_copies(self, kind: str, group: dict) -> None:
        by_tier = group.get('copies_by_tier') or {}
        if not by_tier:
            return
        heading = widgets.label('Owned Copies' if kind == 'neck' else 'Owned Copies & Augments', 'Caption')
        self.body_lay.addWidget(heading)
        for tier in reversed(jse_accessories.TIERS):
            copies = by_tier.get(tier) or ()
            for copy in copies:
                bag = normalize_bag_name(copy.get('bag', '')) or 'Bag unknown'
                title = f"{copy['name']} ({tier_label(tier)}) · {bag}"
                if kind == 'neck':
                    rp = neck_rp_info(copy)
                    lines = [f"{rp['path_display']} · {rp['rank_display']}", rp['rp_summary']]
                else:
                    aug_lines = copy.get('augment_lines')
                    lines = list(aug_lines) if aug_lines else ['Augments: unknown']
                self._add_inset_card(title, lines, gold_accent=(tier == group.get('owned_tier')))

    def show_accessory(self, job: str, character: str, kind: str, group: dict | None,
                       inventory, windower_dir: str) -> None:
        self._job = job or ''
        self._character = character or ''
        self._kind = kind or ''
        self._group = group
        self._clear_body()

        if not self._job or not self._kind or group is None:
            self.title_label.setText('JSE Accessory')
            self.subtitle_label.setText('Select a necklace or earring to see tier, augment and upgrade details.')
            self.has_icon = _apply_icon(self.icon_label, None, 'ITEM')
            for tier, pill in self.tier_pills.items():
                pill.setText(tier_label(tier))
                self._style_tier_pill(pill, 'unowned')
            self.body_lay.addStretch(1)
            return

        info = display_item(self._job, self._kind, group)
        self._display = info
        owned = info['owned']
        owned_tier = group.get('owned_tier')
        by_tier = group.get('copies_by_tier') or {}

        pixmap = item_icon_pixmap(windower_dir, info['item_id'], 36)
        self.has_icon = _apply_icon(self.icon_label, pixmap, SLOT_BADGES[self._kind])

        self.title_label.setText(info['name'])
        theme.set_style(self.title_label, f'color: {"@GOLD@" if owned else "@TEXT@"};')
        bag = normalize_bag_name(info['bag']) or ('Bag unknown' if owned else 'Not owned')
        who = f' ({self._character})' if self._character else ''
        self.subtitle_label.setText(f"{self._job} {SLOT_TITLES[self._kind]} · {bag}{who}")

        for tier, pill in self.tier_pills.items():
            base = tier_label(tier)
            if tier == owned_tier:
                pill.setText(f'{base} (Owned)')
                self._style_tier_pill(pill, 'highest')
            elif tier in by_tier:
                pill.setText(f'{base} ✓')
                self._style_tier_pill(pill, 'owned')
            else:
                pill.setText(base)
                self._style_tier_pill(pill, 'unowned')

        if owned and info['copy'] is not None:
            if self._kind == 'neck':
                self._add_neck_progress_card(info['copy'])
                self._add_neck_rp_materials(info['copy'], inventory, self._character)
                if total_copy_count(group) > 1 or len(by_tier) > 1:
                    self._add_owned_copies('neck', group)
            else:
                self._add_owned_copies('earring', group)
        else:
            who_msg = f'Not owned on {self._character}.' if self._character else 'No character scan selected.'
            self._add_inset_card('Ownership', [who_msg])

        next_step = group.get('next_step')
        if next_step:
            next_title = f"Next Tier · {next_step['name']} ({tier_label(next_step['tier'])})"
            self._add_inset_card(next_title, [next_step['instructions']])
        else:
            self._add_inset_card('Tier Complete', ['Highest tier (+2) owned.'], gold_accent=True)

        self.body_lay.addStretch(1)

    def current_item_row(self) -> dict | None:
        if not self._display or not self._display.get('name'):
            return None
        return {
            'item_id': self._display.get('item_id'),
            'name': self._display.get('name'),
            'tier': tier_label(self._display.get('tier')),
            'owned': self._display.get('owned', False),
            'kind': self._kind,
            'job': self._job,
        }

    def _open_wiki(self) -> None:
        row = self.current_item_row()
        if row:
            open_item(self.ctx, row)
