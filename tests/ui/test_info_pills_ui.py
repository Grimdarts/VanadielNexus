"""UI tests for the Info Line card Separate pill checkboxes, live split preview, and update notice (S44)."""
from __future__ import annotations

from types import SimpleNamespace

from PySide6.QtCore import QSize
from PySide6.QtGui import QImage

from tests.ui.test_layout import ctx, win  # noqa: F401
from vanadiel_nexus.core import small_addons
from vanadiel_nexus.ui.pages.addons import AddonsPage


def _grab_bytes(widget) -> bytes:
    if widget.width() < 300 or widget.height() < 100:
        widget.resize(QSize(420, 140))
    img = widget.grab().toImage().convertToFormat(QImage.Format_ARGB32)
    ptr = img.constBits()
    return bytes(ptr[: img.sizeInBytes()])


def _connect_session(bridge, *, protocol: int | None):
    state = {"player_name": "Kaelen", "main_job": "DRG", "sub_job": "SAM", "server": 1}
    if protocol is not None:
        state["info_pills_protocol"] = protocol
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


def test_info_separate_defaults_greyed_out_when_off_and_saves_via_sync(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page.resize(1280, 900)
    page.show()
    page._nexus_bars["info_line"].set_expanded(True)
    qtbot.wait(10)

    # All readings and Separate checkboxes default off; Separate greyed out while reading is off
    for reading_cb, sep_cb in (
        (page._info_zone, page._info_sep_zone),
        (page._info_speed, page._info_sep_speed),
        (page._info_dist, page._info_sep_dist),
    ):
        assert reading_cb.isChecked() is False
        assert sep_cb.text() == "Separate"
        assert sep_cb.isChecked() is False
        assert not sep_cb.isEnabled()

    assert "own pill" in page._info_separate_note.text().lower()
    assert "drag" in page._info_separate_note.text().lower()

    synced: list[tuple[bool, ...]] = []
    orig_sync = ctx.sync_small_addons

    def _spy_sync():
        synced.append(small_addons.info_separate(ctx.settings))
        return orig_sync()

    ctx.sync_small_addons = _spy_sync

    # Enable Time in zone -> its Separate checkbox enables, others stay disabled
    page._info_zone.setChecked(True)
    assert page._info_sep_zone.isEnabled()
    assert not page._info_sep_speed.isEnabled()
    assert not page._info_sep_dist.isEnabled()

    page._info_sep_zone.setChecked(True)
    assert ctx.settings.get("info_separate_zone_time") is True
    assert synced[-1] == (True, False, False)

    # Turning the reading off greys out Separate again while preserving its saved setting
    page._info_zone.setChecked(False)
    assert not page._info_sep_zone.isEnabled()
    assert ctx.settings.get("info_separate_zone_time") is True

    # Speed and Distance also persist through _save_small -> ctx.sync_small_addons
    page._info_speed.setChecked(True)
    page._info_sep_speed.setChecked(True)
    assert ctx.settings.get("info_separate_speed") is True
    assert synced[-1] == (True, True, False)

    page._info_dist.setChecked(True)
    page._info_sep_dist.setChecked(True)
    assert ctx.settings.get("info_separate_distance") is True
    assert synced[-1] == (True, True, True)


def test_info_separate_ignores_non_boolean_saved_values(ctx, qtbot):
    ctx.settings.set("info_separate_zone_time", "true")
    ctx.settings.set("info_separate_speed", 1)
    ctx.settings.set("info_separate_distance", True)
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    assert page._info_sep_zone.isChecked() is False
    assert page._info_sep_speed.isChecked() is False
    assert page._info_sep_dist.isChecked() is True


def test_info_pills_update_note_tracks_protocol_version(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page._nexus_bars["info_line"].set_expanded(True)
    page.show()
    qtbot.wait(10)

    # Disconnected -> hidden
    assert page._info_pills_update_note.isHidden()

    # Connected without info_pills_protocol == 1 -> visible
    _connect_session(ctx.bridge, protocol=None)
    page._on_connection_changed()
    assert not page._info_pills_update_note.isHidden()

    # Connected with info_pills_protocol == 1 -> hidden
    _connect_session(ctx.bridge, protocol=1)
    page._on_live_addons_changed()
    assert page._info_pills_update_note.isHidden()

    # Disconnect -> hidden
    ctx.bridge.connected = False
    ctx.bridge._sessions = {}
    ctx.bridge.state = {}
    page._on_connection_changed()
    assert page._info_pills_update_note.isHidden()


def test_info_preview_shows_split_in_both_looks_and_every_size(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page.resize(1280, 900)
    page.show()
    page._nexus_bars["info_line"].set_expanded(True)
    page._info_zone.setChecked(True)
    page._info_speed.setChecked(True)
    page._info_dist.setChecked(True)
    qtbot.wait(10)

    preview = page._info_preview

    # Grouping structure checks: shared line omits separated readings, Distance keeps Target+Height+Pet together
    page._info_sep_zone.setChecked(False)
    page._info_sep_speed.setChecked(True)
    page._info_sep_dist.setChecked(False)
    shared, pills = preview._split_groups()
    assert [c[0] for c in shared] == ["Zone", "Dist", "Ht", "Pet"]
    assert [[c[0] for c in grp] for grp in pills] == [["Spd"]]

    # Separating all three omits the empty shared line and keeps Distance as one group
    page._info_sep_zone.setChecked(True)
    page._info_sep_dist.setChecked(True)
    shared, pills = preview._split_groups()
    assert shared == []
    assert [[c[0] for c in grp] for grp in pills] == [["Zone"], ["Spd"], ["Dist", "Ht", "Pet"]]

    # Both looks, every size: unsplit vs partial split vs all-separate all render distinct pixels
    for look_key in ("boxes", "strip"):
        page._info_look.setCurrentIndex(page._info_look.findData(look_key))
        for size_pct in (70, 100, 150):
            page._info_size_slider.setValue(size_pct)
            page._info_sep_zone.setChecked(False)
            page._info_sep_speed.setChecked(False)
            page._info_sep_dist.setChecked(False)
            qtbot.wait(5)
            combined_px = _grab_bytes(preview)

            page._info_sep_speed.setChecked(True)
            qtbot.wait(5)
            split_one_px = _grab_bytes(preview)
            assert split_one_px != combined_px, f"Split speed did not change preview ({look_key}, {size_pct}%)"

            page._info_sep_zone.setChecked(True)
            page._info_sep_dist.setChecked(True)
            qtbot.wait(5)
            all_sep_px = _grab_bytes(preview)
            assert all_sep_px != split_one_px, f"All-separate did not change preview ({look_key}, {size_pct}%)"


def test_own_size_sliders_use_overlay_sizes_and_apply_all_replaces_them(ctx, qtbot):
    from vanadiel_nexus.core import overlay_sizes

    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    sliders = {
        "info": page._info_size_slider,
        "player": page._pb_scale_slider,
        "party": page._party_size_slider,
    }
    page._refresh_all_previews()
    assert [s.value() for s in sliders.values()] == [100, 100, 100]
    assert all(ctx.settings.get(overlay_sizes.KEYS[k]) is None for k in sliders)

    # Moving one slider writes only its own overlay_sizes key
    page._info_size_slider.setValue(80)
    assert ctx.settings.get("overlay_size_info") == 80
    assert ctx.settings.get("overlay_size_player") is None
    assert ctx.settings.get("info_line_size") is None

    # Moving the shared "Set every overlay to" slider does not write until Apply is clicked
    page.defaults_strip.text_size.setValue(140)
    assert ctx.settings.get("overlay_size_info") == 80
    assert ctx.settings.get("overlay_size_player") is None

    page.defaults_strip.apply_all_sizes_btn.click()
    assert [s.value() for s in sliders.values()] == [140, 140, 140]
    assert all(ctx.settings.get(overlay_sizes.KEYS[k]) == 140 for k in overlay_sizes.KEYS)
    assert page._party_size_slider.readout.text() == "140%"
