"""Full-size zone map window for the World Map: floor and source tabs, wheel to zoom, drag to pan.

Wiki maps load in the background on first open and are cached locally. Remapster maps are read from
the player's ZIP files.
"""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QGraphicsPixmapItem,
    QGraphicsScene,
    QGraphicsView,
    QHBoxLayout,
    QLabel,
    QTabBar,
    QVBoxLayout,
)

from ..core import zone_maps
from . import widgets

MIN_ZOOM, MAX_ZOOM = 0.1, 6.0


class _LoadSignals(QObject):
    done = Signal(object, str, str)  # ref, path, error message


class _Load(QRunnable):
    def __init__(self, cache: zone_maps.MapCache, ref: zone_maps.ZoneMapRef, signals: _LoadSignals):
        super().__init__()
        self.cache, self.ref, self.signals = cache, ref, signals

    def run(self):
        try:
            path, error = self.cache.get(self.ref), ""
        except zone_maps.MapUnavailable as exc:
            path, error = "", str(exc)
        except Exception:  # never let a worker thread take the app down
            path, error = "", "Couldn't load the map."
        self.signals.done.emit(self.ref, path, error)


def load_pixmap(path: str) -> QPixmap | None:
    pix = QPixmap(path)
    return None if pix.isNull() else pix


class _MapView(QGraphicsView):
    def __init__(self, scene: QGraphicsScene, parent=None):
        super().__init__(scene, parent)
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        # Drag to pan instead of scroll bars, so Fit always shows the whole map the same way
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

    def zoom(self) -> float:
        return self.transform().m11()

    def wheelEvent(self, event):
        step = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        target = max(MIN_ZOOM, min(MAX_ZOOM, self.zoom() * step))
        factor = target / self.zoom()
        self.scale(factor, factor)
        self.fitted = False
        event.accept()

    def fit(self) -> None:
        rect = self.scene().itemsBoundingRect()
        if rect.isValid() and not rect.isEmpty():
            self.fitInView(rect, Qt.KeepAspectRatio)
        self.fitted = True

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if getattr(self, "fitted", True):
            self.fit()  # keep the whole map in view until the player zooms


class ZoneMapDialog(QDialog):
    def __init__(self, zone_name: str, refs: list[zone_maps.MapTab], cache: zone_maps.MapCache,
                 open_url: Callable[[str], None], parent=None, pool: QThreadPool | None = None, settings=None,
                 initial_index: int = 0, zone_id: int | None = None,
                 on_default_changed: Callable[[], None] | None = None):
        super().__init__(parent)
        self.zone_id = zone_id
        self._on_default_changed = on_default_changed
        self.refs = list(refs)
        self.cache = cache
        self.open_url = open_url
        self.pool = pool or QThreadPool.globalInstance()
        self._settings = settings
        self.current_index = -1
        self._signals = _LoadSignals()
        self._signals.done.connect(self._on_loaded)

        self.setWindowTitle(f"{zone_name} map")
        saved = settings.get("zone_map_dialog_size") if settings is not None else None
        if isinstance(saved, (list, tuple)) and len(saved) == 2 and all(isinstance(v, (int, float)) for v in saved):
            self.resize(max(640, int(saved[0])), max(480, int(saved[1])))
        else:
            self.resize(1080, 820)
        layout = QVBoxLayout(self)

        self.tabs = QTabBar(self)
        for ref in self.refs:
            self.tabs.addTab(ref.label)
        self.tabs.setVisible(len(self.refs) > 1 or any(isinstance(ref, zone_maps.HDMap) for ref in self.refs))
        self.tabs.setCurrentIndex(initial_index)
        self.tabs.currentChanged.connect(self.show_map)
        layout.addWidget(self.tabs)

        self.scene = QGraphicsScene(self)
        self.view = _MapView(self.scene, self)
        self.pixmap_item: QGraphicsPixmapItem | None = None
        layout.addWidget(self.view, 1)

        self.message_label = widgets.label("", "Caption", wrap=True)
        self.message_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.message_label)

        bottom = QHBoxLayout()
        self.credit_label = widgets.label("", "Caption")
        bottom.addWidget(self.credit_label)
        bottom.addStretch(1)
        # S20 (owner, 2026-12-12): this tab is the zone's World Map preview and opens first next time.
        self.default_box = QCheckBox("Default map", self)
        self.default_box.setToolTip("Show this map in the World Map preview and open the map window on it")
        self.default_box.setVisible(settings is not None and zone_id is not None)
        self.default_box.toggled.connect(self._default_toggled)
        bottom.addWidget(self.default_box)
        bottom.addWidget(QLabel("Scroll to zoom · drag to move"))
        self.fit_btn = widgets.button("Fit", kind="ghost", on_click=self.view.fit, tooltip="Show the whole map")
        bottom.addWidget(self.fit_btn)
        self.source_btn = widgets.button("Open on wiki ↗", kind="ghost", on_click=self._open_source)
        bottom.addWidget(self.source_btn)
        layout.addLayout(bottom)

        if self.refs:
            self.show_map(initial_index)

    @property
    def current_ref(self) -> zone_maps.MapTab | None:
        return self.refs[self.current_index] if 0 <= self.current_index < len(self.refs) else None

    def show_map(self, index: int) -> None:
        if not 0 <= index < len(self.refs):
            return
        if self.tabs.currentIndex() != index:
            self.tabs.setCurrentIndex(index)
            return
        self.current_index = index
        ref = self.refs[index]
        self._sync_default_box()
        self.credit_label.setText(f"Map from {ref.source_name}")
        self.source_btn.setText(f"Open on {ref.source_name} ↗")
        self._set_pixmap(None)
        if isinstance(ref, zone_maps.HDMap):
            pix = QPixmap()
            if pix.loadFromData(ref.png, "PNG"):
                self._show_pixmap(pix)
            else:
                self.message_label.setText("Couldn't open this map.")
                self.message_label.show()
            return
        cached = self.cache.cached_path(ref)
        if cached:
            self._on_loaded(ref, cached, "")
            return
        self.message_label.setText("Loading map…")
        self.message_label.show()
        self.pool.start(_Load(self.cache, ref, self._signals))

    def _on_loaded(self, ref, path: str, error: str) -> None:
        if ref != self.current_ref:
            return  # the player switched floors while this one was loading
        pix = load_pixmap(path) if path else None
        if pix is None:
            self.message_label.setText(error or f"Couldn't open this map. Open it on {ref.source_name} instead.")
            self.message_label.show()
            return
        self._show_pixmap(pix)

    def _show_pixmap(self, pix: QPixmap) -> None:
        self.message_label.hide()
        self._set_pixmap(pix)
        self.view.fit()

    def _set_pixmap(self, pix: QPixmap | None) -> None:
        self.scene.clear()
        self.pixmap_item = None
        if pix is not None:
            self.pixmap_item = self.scene.addPixmap(pix)
            self.scene.setSceneRect(self.pixmap_item.boundingRect())

    def _sync_default_box(self) -> None:
        ref = self.current_ref
        chosen = zone_maps.default_map_key(self._settings, self.zone_id) if self.zone_id is not None else None
        self.default_box.blockSignals(True)
        self.default_box.setChecked(ref is not None and chosen == zone_maps.tab_key(ref))
        self.default_box.blockSignals(False)

    def _default_toggled(self, checked: bool) -> None:
        ref = self.current_ref
        if ref is None or self._settings is None or self.zone_id is None:
            return
        zone_maps.set_default_map(self._settings, self.zone_id, zone_maps.tab_key(ref) if checked else None)
        if self._on_default_changed is not None:
            self._on_default_changed()

    def _open_source(self) -> None:
        ref = self.current_ref
        if ref is not None:
            self.open_url(ref.page_url)

    def showEvent(self, event):
        super().showEvent(event)
        self.view.fit()

    def closeEvent(self, event):
        if self._settings is not None:
            self._settings.set("zone_map_dialog_size", [self.width(), self.height()])
        super().closeEvent(event)
