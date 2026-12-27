"""UI tests for the Party Bars card job headpieces, box theme, buffs controls, preview, and update notice (S78)."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter

from tests.ui.test_layout import ctx, win  # noqa: F401
from vanadiel_nexus.core import overlay_look, party_extras
from vanadiel_nexus.ui.addon_bar import _headpiece_box_colors, _scaled_icon_pixmap
from vanadiel_nexus.ui.pages.addons import AddonsPage


def _grab_bytes(widget) -> bytes:
    if widget.width() < 300 or widget.height() < 100:
        widget.resize(QSize(420, 148))
    img = widget.grab().toImage().convertToFormat(QImage.Format_ARGB32)
    ptr = img.constBits()
    return bytes(ptr[: img.sizeInBytes()])


def _make_headpiece_png(folder: Path, job: str, icon_set: str) -> Path:
    """Generate a synthetic 32x32 transparent PNG in tmp_path (no game art)."""
    out = folder / f"{icon_set}_{job}.png"
    if out.is_file():
        return out
    img = QImage(32, 32, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    set_colors = {
        "empyrean": QColor(64, 210, 240, 255),
        "artifact": QColor(235, 185, 65, 255),
        "relic": QColor(235, 110, 175, 255),
    }
    p.setPen(Qt.NoPen)
    p.setBrush(set_colors.get(icon_set, QColor(220, 220, 220, 255)))
    if icon_set == "empyrean":
        p.drawEllipse(6, 5, 20, 22)
    elif icon_set == "artifact":
        p.drawRect(7, 7, 18, 18)
    else:
        p.drawRoundedRect(5, 8, 22, 16, 4, 4)
    # Job-specific small dot inside the shape so jobs differ visually too
    dot = {"DRG": (10, 10), "RDM": (16, 12), "WHM": (13, 18)}.get(job, (14, 14))
    p.setBrush(QColor(255, 255, 255, 255))
    p.drawRect(dot[0], dot[1], 4, 4)
    p.end()
    img.save(str(out))
    return out


def _connect_session(bridge, *, protocol: int | None):
    state = {"player_name": "Kaelen", "main_job": "DRG", "sub_job": "SAM", "server": 1}
    if protocol is not None:
        state["party_extras_protocol"] = protocol
    bridge._sessions = {
        "s1": SimpleNamespace(
            session_id="s1",
            _session_challenge="c1",
            port=50101,
            key=("kaelen", 1),
            connected_at=0.0,
            addon_state={},
            state=state,
        )
    }
    bridge._active_id = "s1"
    bridge.state = state
    bridge.connected = True


def test_party_bars_extras_defaults_conditional_visibility_and_saving(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page.resize(1280, 900)
    page.show()
    page._nexus_bars["party_bars"].set_expanded(True)
    qtbot.wait(10)

    # Defaults: both switches off, job-icon and buff sub-controls hidden, plain party-only line shown
    assert page._party_job_icons_cb.isChecked() is False
    assert page._party_job_icon_set_row.isHidden()
    assert page._party_job_icon_tile_row.isHidden()
    assert page._party_job_icon_theme_row.isHidden()
    assert [page._party_job_icon_set.itemData(i) for i in range(page._party_job_icon_set.count())] == [
        "empyrean", "artifact", "relic",
    ]
    assert page._party_job_icon_set.currentData() == "empyrean"
    assert page._party_job_icon_tile_cb.isChecked() is True
    assert page._party_job_icon_theme.itemText(0) == "Follow Party bars"
    assert page._party_job_icon_theme.itemData(0) == "party"
    expected_theme_keys = ["party", *overlay_look.themes().keys()]
    assert [page._party_job_icon_theme.itemData(i) for i in range(page._party_job_icon_theme.count())] == (
        expected_theme_keys
    )

    assert page._party_buffs_cb.isChecked() is False
    assert page._party_buffs_max_row.isHidden()
    assert page._party_buffs_side_row.isHidden()
    assert page._party_buffs_max_spin.minimum() == 4
    assert page._party_buffs_max_spin.maximum() == 32
    assert page._party_buffs_max_spin.value() == 12
    assert page._party_buffs_side.currentData() == "auto"
    assert "own party only" in page._party_buffs_note.text().lower()
    assert not page._party_buffs_note.isHidden()

    # Spy on ctx.sync_small_addons
    sync_calls = []
    orig_sync = ctx.sync_small_addons

    def _spy_sync():
        sync_calls.append(party_extras.read(ctx.settings))
        return orig_sync()

    ctx.sync_small_addons = _spy_sync

    # Turn on Job icons -> reveals Headpiece, Box behind icons (on), Box theme (enabled)
    page._party_job_icons_cb.setChecked(True)
    assert ctx.settings.get("party_job_icons") is True
    assert sync_calls[-1]["party_job_icons"] is True
    assert not page._party_job_icon_set_row.isHidden()
    assert not page._party_job_icon_tile_row.isHidden()
    assert not page._party_job_icon_theme_row.isHidden()
    assert page._party_job_icon_theme.isEnabled()

    # Pick Headpiece set and Box theme -> saves and syncs
    page._party_job_icon_set.setCurrentIndex(page._party_job_icon_set.findData("relic"))
    assert ctx.settings.get("party_job_icon_set") == "relic"
    assert sync_calls[-1]["party_job_icon_set"] == "relic"

    page._party_job_icon_theme.setCurrentIndex(page._party_job_icon_theme.findData("crimson"))
    assert ctx.settings.get("party_job_icon_theme") == "crimson"
    assert sync_calls[-1]["party_job_icon_theme"] == "crimson"

    # Turn Box behind icons off -> greys out Box theme without losing its saved value
    page._party_job_icon_tile_cb.setChecked(False)
    assert ctx.settings.get("party_job_icon_tile") is False
    assert sync_calls[-1]["party_job_icon_tile"] is False
    assert not page._party_job_icon_theme.isEnabled()
    assert ctx.settings.get("party_job_icon_theme") == "crimson"

    # Turn Box behind icons back on -> re-enables Box theme
    page._party_job_icon_tile_cb.setChecked(True)
    assert page._party_job_icon_theme.isEnabled()

    # Turn Job icons off -> hides sub-controls without losing saved values
    page._party_job_icons_cb.setChecked(False)
    assert page._party_job_icon_set_row.isHidden()
    assert page._party_job_icon_tile_row.isHidden()
    assert page._party_job_icon_theme_row.isHidden()
    assert ctx.settings.get("party_job_icon_set") == "relic"
    assert ctx.settings.get("party_job_icon_theme") == "crimson"

    # Turn on Buffs -> reveals max & side controls, saves party_buffs and syncs
    # Unsnap first so Buff side is enabled (while snapped, Buff side is greyed out and chat2 is enabled)
    page._party_snap_cb.setChecked(False)
    page._party_buffs_cb.setChecked(True)
    assert not page._party_buffs_max_row.isHidden()
    assert not page._party_buffs_side_row.isHidden()
    assert not page._party_chat2_row.isHidden()
    assert ctx.settings.get("party_buffs") is True
    assert sync_calls[-1]["party_buffs"] is True

    # Change max and side -> saves and syncs
    page._party_buffs_max_spin.setValue(6)
    assert ctx.settings.get("party_buffs_max") == 6
    assert sync_calls[-1]["party_buffs_max"] == 6

    page._party_buffs_side.setCurrentIndex(page._party_buffs_side.findData("right"))
    assert ctx.settings.get("party_buffs_side") == "right"
    assert sync_calls[-1]["party_buffs_side"] == "right"

    # Turn Buffs off -> hides max & side again without losing their saved values
    page._party_buffs_cb.setChecked(False)
    assert page._party_buffs_max_row.isHidden()
    assert page._party_buffs_side_row.isHidden()
    assert ctx.settings.get("party_buffs_max") == 6
    assert ctx.settings.get("party_buffs_side") == "right"


def test_party_extras_update_note_tracks_protocol_version(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page._nexus_bars["party_bars"].set_expanded(True)
    page.show()
    qtbot.wait(10)

    # Disconnected: hidden
    assert page._party_extras_update_note.isHidden()

    # Connected without party_extras_protocol == 1: visible
    _connect_session(ctx.bridge, protocol=None)
    page._on_connection_changed()
    assert not page._party_extras_update_note.isHidden()

    # Connected with party_extras_protocol == 1: hidden
    _connect_session(ctx.bridge, protocol=1)
    page._on_live_addons_changed()
    assert page._party_extras_update_note.isHidden()

    # Disconnect: hidden
    ctx.bridge.connected = False
    ctx.bridge._sessions = {}
    ctx.bridge.state = {}
    page._on_connection_changed()
    assert page._party_extras_update_note.isHidden()


def test_headpiece_box_colors_match_nova_spec_for_dark_and_light_themes():
    themes = overlay_look.themes()
    for tkey, look in themes.items():
        fill, edge = _headpiece_box_colors(look)
        expected_edge = QColor("#" + look["edge"])
        assert (edge.red(), edge.green(), edge.blue(), edge.alpha()) == (
            expected_edge.red(), expected_edge.green(), expected_edge.blue(), 255,
        ), tkey
        hdr = QColor("#" + look["header"])
        if look["light"]:
            expected = (hdr.red(), hdr.green(), hdr.blue())
        else:
            txt = QColor("#" + look["text"])
            expected = (
                int(hdr.red() * 0.78 + txt.red() * 0.22 + 0.5),
                int(hdr.green() * 0.78 + txt.green() * 0.22 + 0.5),
                int(hdr.blue() * 0.78 + txt.blue() * 0.22 + 0.5),
            )
        assert (fill.red(), fill.green(), fill.blue(), fill.alpha()) == (*expected, 255), tkey


def test_party_preview_only_calls_headpiece_path_when_enabled_and_falls_back_when_none(
    ctx, qtbot, monkeypatch, tmp_path,
):
    calls: list[tuple[str, str]] = []
    return_real = [True]

    def _fake_headpiece(job: str, icon_set: str = "empyrean"):
        calls.append((job, icon_set))
        if not return_real[0]:
            return None
        return _make_headpiece_png(tmp_path, job, icon_set)

    monkeypatch.setattr(party_extras, "headpiece_path", _fake_headpiece)

    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page.resize(1280, 900)
    page.show()
    page._nexus_bars["party_bars"].set_expanded(True)
    qtbot.wait(10)

    preview = page._party_preview
    _grab_bytes(preview)
    # Job icons is off -> headpiece_path must NEVER be called
    assert calls == []

    # Turn Job icons on -> calls headpiece_path with the selected set
    page._party_job_icons_cb.setChecked(True)
    qtbot.wait(5)
    emp_px = _grab_bytes(preview)
    assert calls and all(s == "empyrean" for _j, s in calls)

    # Switch Headpiece set -> preview renders different synthetic headpiece
    calls.clear()
    page._party_job_icon_set.setCurrentIndex(page._party_job_icon_set.findData("artifact"))
    qtbot.wait(5)
    art_px = _grab_bytes(preview)
    assert calls and all(s == "artifact" for _j, s in calls)
    assert art_px != emp_px

    # Toggle Box behind icons off -> removes box around headpiece
    page._party_job_icon_tile_cb.setChecked(False)
    qtbot.wait(5)
    no_box_px = _grab_bytes(preview)
    assert no_box_px != art_px

    # Turn Box back on and switch Box theme -> box changes color
    page._party_job_icon_tile_cb.setChecked(True)
    page._party_job_icon_theme.setCurrentIndex(page._party_job_icon_theme.findData("frost"))
    qtbot.wait(5)
    frost_box_px = _grab_bytes(preview)
    assert frost_box_px != art_px

    # Return None from headpiece_path -> falls back to drawn job tiles (distinct from synthetic headpiece)
    return_real[0] = False
    preview.update()
    qtbot.wait(5)
    fallback_px = _grab_bytes(preview)
    assert fallback_px != frost_box_px
    assert fallback_px != art_px


def test_party_preview_renders_headpieces_and_buffs_in_every_look_size_theme_and_hidpi(
    ctx, qtbot, monkeypatch, tmp_path,
):
    monkeypatch.setattr(
        party_extras, "headpiece_path",
        lambda job, icon_set="empyrean": _make_headpiece_png(tmp_path, job, icon_set),
    )
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page.resize(1280, 900)
    page.show()
    page._nexus_bars["party_bars"].set_expanded(True)
    qtbot.wait(10)

    preview = page._party_preview
    page._party_snap_cb.setChecked(False)
    for layout_key in ("numbers", "stacked", "wide"):
        page._party_layout.setCurrentIndex(page._party_layout.findData(layout_key))
        for size_pct in (70, 100, 150):
            page._party_size_slider.setValue(size_pct)
            page._party_job_icons_cb.setChecked(False)
            page._party_buffs_cb.setChecked(False)
            qtbot.wait(5)
            base_px = _grab_bytes(preview)

            page._party_job_icons_cb.setChecked(True)
            qtbot.wait(5)
            jobs_px = _grab_bytes(preview)
            assert jobs_px != base_px, f"Job headpieces did not change preview for layout={layout_key} size={size_pct}"

            page._party_buffs_cb.setChecked(True)
            page._party_buffs_max_spin.setValue(12)
            page._party_buffs_side.setCurrentIndex(page._party_buffs_side.findData("auto"))
            qtbot.wait(5)
            buffs_auto_px = _grab_bytes(preview)
            assert buffs_auto_px != jobs_px, f"Buffs did not change preview for layout={layout_key} size={size_pct}"

            page._party_buffs_side.setCurrentIndex(page._party_buffs_side.findData("right"))
            qtbot.wait(5)
            buffs_right_px = _grab_bytes(preview)
            assert buffs_right_px != buffs_auto_px, f"Right side did not change preview for layout={layout_key} size={size_pct}"

            page._party_buffs_side.setCurrentIndex(page._party_buffs_side.findData("left"))
            qtbot.wait(5)
            buffs_left_px = _grab_bytes(preview)
            assert buffs_left_px != buffs_right_px, f"Left side did not change preview for layout={layout_key} size={size_pct}"

            page._party_buffs_max_spin.setValue(4)
            qtbot.wait(5)
            buffs_max4_px = _grab_bytes(preview)
            assert buffs_max4_px != buffs_left_px, f"Max=4 did not change preview for layout={layout_key} size={size_pct}"

    # Verify themes (Nexus, Crimson, Parchment, Frost) all update the preview
    page._party_buffs_cb.setChecked(False)
    page._party_job_icons_cb.setChecked(True)
    page._party_job_icon_tile_cb.setChecked(True)
    page._party_job_icon_theme.setCurrentIndex(page._party_job_icon_theme.findData("party"))
    theme_snaps = {}
    for tkey in ("nexus", "crimson", "parchment", "frost"):
        page._party_theme.setCurrentIndex(page._party_theme.findData(tkey))
        qtbot.wait(5)
        theme_snaps[tkey] = _grab_bytes(preview)
    assert len(set(theme_snaps.values())) == 4

    # High-DPI sharpness check: 16 logical px at 2x DPR produces a 32x32 physical pixmap with DPR=2.0
    sample_png = _make_headpiece_png(tmp_path, "DRG", "empyrean")
    pix_1x = _scaled_icon_pixmap(sample_png, 16.0, 1.0)
    pix_2x = _scaled_icon_pixmap(sample_png, 16.0, 2.0)
    assert (pix_1x.width(), pix_1x.height()) == (16, 16)
    assert (pix_2x.width(), pix_2x.height()) == (32, 32)
    assert pix_2x.devicePixelRatio() == 2.0
