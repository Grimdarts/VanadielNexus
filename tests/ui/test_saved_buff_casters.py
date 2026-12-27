"""UI tests for the Saved players' buff gear section on the Stats Overlay card."""
import os
from string import ascii_lowercase
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.ui.test_layout import ctx, win  # noqa: E402, F401
from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QWheelEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QPushButton  # noqa: E402
from vanadiel_nexus.bridge.udp import _Session  # noqa: E402
from vanadiel_nexus.core import buff_casters  # noqa: E402
from vanadiel_nexus.ui import keys, theme  # noqa: E402
from vanadiel_nexus.ui.pages.addons import AddonsPage  # noqa: E402
from vanadiel_nexus.ui.saved_buff_casters import summarize_entry  # noqa: E402


def _open_section(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page._nexus_bars["stats_overlay"].set_expanded(True)
    return page, page._saved_buff_casters


def test_empty_state_plain_wording_and_no_internal_leaks(ctx, qtbot):
    page, sec = _open_section(ctx, qtbot)

    assert not sec.empty_lbl.isHidden()
    assert sec.list_scroll.isHidden()
    assert sec.filter_row.isHidden()
    assert sec.editor_frame.isHidden()
    assert sec.update_note.isHidden()

    # Limits are shown in plain English; no setting keys or job numbers appear on screen
    limits_txt = sec.limits_lbl.text().lower()
    assert "entrust" in limits_txt and "bolster" in limits_txt
    all_text = " ".join(w.text() for w in sec.findChildren(QLabel))
    for forbidden in ("buff_casters", "stats_overlay", "S81", "job 55", "job 50"):
        assert forbidden not in all_text


def test_add_player_connected_picker_gear_choices_song_sum_and_strengths_preview(ctx, qtbot, monkeypatch):
    sent_datagrams = []
    monkeypatch.setattr(ctx.bridge, "_send_port", lambda msg, port: sent_datagrams.append((msg, port)))
    s1 = _Session("s1", "ch1", 51001, 0.0)
    s1.key = ("kaelen", None)
    s1.state = {"player_name": "Kaelen", "buff_casters_protocol": 1}
    s2 = _Session("s2", "ch2", 51002, 0.0)
    s2.key = ("lyra", None)
    s2.state = {"player_name": "Lyra", "buff_casters_protocol": 1}
    ctx.bridge.connected = True
    ctx.bridge._sessions = {"s1": s1, "s2": s2}
    page, sec = _open_section(ctx, qtbot)

    sec.add_btn.click()
    assert not sec.editor_frame.isHidden()

    # Connected characters offered in dropdown; manual typing still works
    offered = [sec.name_combo.itemText(i) for i in range(sec.name_combo.count())]
    assert offered == ["Kaelen", "Lyra"]

    # Gear choices come directly from buff_casters.gear_choices()
    geo_items = [sec.geo_combo.itemText(i) for i in range(sec.geo_combo.count())]
    for label, bonus in buff_casters.gear_choices("geomancy"):
        assert f"{label} (+{bonus})" in geo_items

    roll_items = [sec.roll_combo.itemText(i) for i in range(sec.roll_combo.count())]
    for label, bonus in buff_casters.gear_choices("roll"):
        assert f"{label} (+{bonus})" in roll_items

    song_labels = [lbl for _cb, lbl, _b in sec.song_checks]
    assert song_labels == [lbl for lbl, _b in buff_casters.gear_choices("song")]

    # Typing a brand-new player and picking Idris (+10)
    sec.name_combo.setCurrentText("Zephora")
    idris_idx = sec.geo_combo.findData(10)
    assert idris_idx >= 0
    sec.geo_combo.setCurrentIndex(idris_idx)
    assert sec.geo_edit.text() == "10"

    expected_geo = buff_casters.strengths({"geomancy": 10})
    assert f"{expected_geo['geo']:.1f}%" in sec.result_lbl.text()
    assert f"{expected_geo['slow']:.1f}%" in sec.result_lbl.text()

    # Song+: ticking multiple pieces adds up and stays editable
    by_song_label = {lbl: cb for cb, lbl, _b in sec.song_checks}
    by_song_label["Fili Manchettes"].setChecked(True)
    assert sec.song_edit.text() == "1"
    by_song_label["Moonbow Whistle +1"].setChecked(True)
    assert sec.song_edit.text() == "4"
    by_song_label["Gjallarhorn (final)"].setChecked(True)
    assert sec.song_edit.text() == "8"

    # Total is still directly editable
    sec.song_edit.setText("6")
    expected_song = buff_casters.strengths({"song": 6})
    assert f"{expected_song['victory']:.1f}%" in sec.result_lbl.text()
    assert f"{expected_song['honor']:.1f}%" in sec.result_lbl.text()

    # Corsair: single highest piece
    rostam_idx = sec.roll_combo.findData(8)
    assert rostam_idx >= 0
    sec.roll_combo.setCurrentIndex(rostam_idx)
    assert sec.roll_edit.text() == "8"
    expected_roll = buff_casters.strengths({"roll": 8})
    assert f"+{expected_roll['samurai']} STP" in sec.result_lbl.text()
    assert f"+{expected_roll['blitzer']}%" in sec.result_lbl.text()

    # Save writes a fresh dict and shows row with preserved spelling
    before_ref = ctx.settings.get("buff_casters")
    sec.save_btn.click()
    after_ref = ctx.settings.get("buff_casters")
    assert after_ref is not before_ref
    assert after_ref == {"Zephora": {"geomancy": 10, "song": 6, "roll": 8}}
    assert sec.editor_frame.isHidden()
    assert "zephora" in sec._row_widgets
    row = sec._row_widgets["zephora"]
    assert row.name_lbl.text() == "Zephora"
    assert "Idris, Geo-Haste 40.7%" in row.summary_lbl.text()
    caster_msgs = [msg for msg, _port in sent_datagrams if msg.startswith("BUFF_CASTERS|")]
    assert any("zephora,10,6,8,-,-,-,-" in msg for msg in caster_msgs)


def test_untouched_is_not_zero_and_only_filled_parts_are_saved(ctx, qtbot):
    page, sec = _open_section(ctx, qtbot)

    # 1) Filling nothing refuses to save with an inline message (never drops quietly)
    sec.open_add()
    sec.name_combo.setCurrentText("Fennora")
    sec.save_btn.click()
    assert not sec.form_error.isHidden()
    assert ctx.settings.get("buff_casters") in (None, {})

    # 2) Explicit 0 for Geomancer saves ONLY geomancy: 0 (song, roll, haste untouched)
    none_idx = sec.geo_combo.findData(0)
    assert none_idx > 0  # index 0 is "Not set" (None)
    sec.geo_combo.setCurrentIndex(none_idx)
    assert sec.geo_edit.text() == "0"
    sec.save_btn.click()
    saved = ctx.settings.get("buff_casters")
    assert saved == {"Fennora": {"geomancy": 0}}
    assert buff_casters.read(ctx.settings) == {"fennora": {"geomancy": 0}}

    # 3) Explicit Song+ 0 via checkbox saves ONLY song: 0
    sec.open_add()
    sec.name_combo.setCurrentText("Virelyn")
    by_song_label = {lbl: cb for cb, lbl, _b in sec.song_checks}
    by_song_label["None"].setChecked(True)
    assert sec.song_edit.text() == "0"
    sec.save_btn.click()
    assert ctx.settings.get("buff_casters")["Virelyn"] == {"song": 0}


def test_exact_haste_disclosure_wins_over_gear_and_roundtrips(ctx, qtbot):
    page, sec = _open_section(ctx, qtbot)
    sec.open_add()
    assert sec.exact_panel.isHidden()

    sec.name_combo.setCurrentText("Talenor")
    sec.geo_edit.setText("10")
    assert "40.7%" in sec.result_lbl.text()

    # Open "Set exact haste" and enter exact Geo-Haste & Victory March
    sec.exact_toggle.click()
    assert not sec.exact_panel.isHidden()
    sec.exact_edits["geo"].setText("41.25")
    sec.exact_edits["victory"].setText("27.5")
    assert "41.25% (exact)" in sec.result_lbl.text()
    assert "27.5% (exact)" in sec.result_lbl.text()
    assert sec.exact_badge.text() == "2 set"

    sec.save_btn.click()
    assert ctx.settings.get("buff_casters")["Talenor"] == {
        "geomancy": 10,
        "haste": {"geo": 41.25, "victory": 27.5},
    }

    # Re-opening Edit auto-expands "Set exact haste" with saved values
    sec.open_edit("Talenor")
    assert not sec.exact_panel.isHidden()
    assert sec.exact_edits["geo"].text() == "41.25"
    assert sec.exact_edits["victory"].text() == "27.5"

    # Clearing exact fields removes "haste" on save while keeping geomancy
    sec.exact_edits["geo"].clear()
    sec.exact_edits["victory"].clear()
    sec.save_btn.click()
    assert ctx.settings.get("buff_casters")["Talenor"] == {"geomancy": 10}


def test_bad_names_and_numbers_show_inline_errors_and_never_drop(ctx, qtbot):
    ctx.settings.set("buff_casters", {"Zephora": {"geomancy": 10}})
    page, sec = _open_section(ctx, qtbot)

    sec.open_add()
    # Bad names
    for bad_name in ("", "Bad Name", "Ca|ster", "Câster", "A" * 17, "Name123"):
        sec.name_combo.setCurrentText(bad_name)
        sec.geo_edit.setText("5")
        sec.save_btn.click()
        assert not sec.name_error.isHidden(), f"Expected error for {bad_name!r}"
        assert set(ctx.settings.get("buff_casters").keys()) == {"Zephora"}

    # Valid name, bad numbers
    sec.name_combo.setCurrentText("Seraphis")
    for bad_geo in ("-1", "11", "5.5", "abc"):
        sec.geo_edit.setText(bad_geo)
        sec.save_btn.click()
        assert not sec.geo_error.isHidden(), f"Expected geo error for {bad_geo!r}"
        assert "Seraphis" not in ctx.settings.get("buff_casters")
    sec.geo_edit.clear()

    # Ticking too many song pieces sums to 10 (> 8) -> shows error, never silently clamps
    by_song = {lbl: cb for cb, lbl, _b in sec.song_checks}
    by_song["Langeleik"].setChecked(True)
    by_song["Moonbow Whistle +1"].setChecked(True)
    by_song["Gjallarhorn (final)"].setChecked(True)
    assert sec.song_edit.text() == "10"
    assert not sec.song_error.isHidden()
    sec.save_btn.click()
    assert "Seraphis" not in ctx.settings.get("buff_casters")
    sec.song_edit.clear()

    # Bad roll number
    sec.roll_edit.setText("9")
    assert not sec.roll_error.isHidden()
    sec.save_btn.click()
    assert "Seraphis" not in ctx.settings.get("buff_casters")
    sec.roll_edit.clear()

    # Bad exact haste numbers
    sec.exact_toggle.setChecked(True)
    for bad_pct in ("-1", "101", "nan", "inf", "nope"):
        sec.exact_edits["geo"].setText(bad_pct)
        assert not sec.exact_errors["geo"].isHidden(), f"Expected exact error for {bad_pct!r}"
        sec.save_btn.click()
        assert "Seraphis" not in ctx.settings.get("buff_casters")


def test_duplicate_name_opens_existing_entry_and_case_spelling_preserved(ctx, qtbot):
    ctx.settings.set("buff_casters", {"Zeph": {"geomancy": 5}, "Zephora": {"geomancy": 10}})
    page, sec = _open_section(ctx, qtbot)

    # Typing "Zeph" while intending to add "ZephoraNew" does NOT hijack keystrokes
    sec.open_add()
    sec.name_combo.setCurrentText("Zeph")
    assert not sec.open_existing_btn.isHidden()
    assert sec._editing_original_key is None
    sec.name_combo.setCurrentText("Zephoran")
    assert sec.open_existing_btn.isHidden()

    # Typing an already-saved name in different case and saving opens that entry instead of duplicating
    sec.name_combo.setCurrentText("zephora")
    assert not sec.open_existing_btn.isHidden()
    sec.save_btn.click()
    assert sec._editing_original_key == "Zephora"
    assert sec.geo_edit.text() == "10"
    assert len(ctx.settings.get("buff_casters")) == 2

    # Updating capitalization of the same player keeps one entry with the newly typed spelling
    sec.name_combo.setCurrentText("ZEPHORA")
    sec.save_btn.click()
    saved = ctx.settings.get("buff_casters")
    assert "ZEPHORA" in saved and "Zephora" not in saved
    assert len(saved) == 2


def test_unknown_fields_survive_edit_and_other_players_untouched_and_fresh_mapping(ctx, qtbot):
    initial = {
        "Zephora": {"geomancy": 5, "custom_note": "static geo", "haste": {"geo": 36, "future_flag": True}},
        "Kyrella": {"song": 7, "extra_meta": {"tier": 2}},
    }
    ctx.settings.set("buff_casters", initial)
    page, sec = _open_section(ctx, qtbot)

    before_map = ctx.settings.get("buff_casters")
    before_kyrella = dict(before_map["Kyrella"])

    sec.open_edit("Zephora")
    sec.geo_edit.setText("10")
    sec.exact_edits["geo"].clear()
    sec.save_btn.click()

    after_map = ctx.settings.get("buff_casters")
    assert after_map is not before_map
    assert after_map["Zephora"] == {"geomancy": 10, "custom_note": "static geo", "haste": {"future_flag": True}}
    assert after_map["Kyrella"] == before_kyrella


def test_remove_requires_confirm_and_cancel_keeps_entry(ctx, qtbot):
    ctx.settings.set("buff_casters", {"Zephora": {"geomancy": 10}, "Kyrella": {"song": 7}})
    page, sec = _open_section(ctx, qtbot)

    row = sec._row_widgets["zephora"]
    assert row.confirm_btn.isHidden()

    # First click asks for confirmation; entry is NOT removed yet
    row.remove_btn.click()
    assert not row.confirm_btn.isHidden()
    assert "Zephora" in ctx.settings.get("buff_casters")

    # Cancel restores normal buttons and keeps both players
    row.cancel_confirm_btn.click()
    assert row.confirm_btn.isHidden()
    assert set(ctx.settings.get("buff_casters").keys()) == {"Zephora", "Kyrella"}

    # Confirm removes ONLY Zephora with a fresh mapping
    before_map = ctx.settings.get("buff_casters")
    row.remove_btn.click()
    row.confirm_btn.click()
    after_map = ctx.settings.get("buff_casters")
    assert after_map is not before_map
    assert after_map == {"Kyrella": {"song": 7}}


def test_sixty_players_and_filter_and_summary_helper(ctx, qtbot):
    names = ["Fictional" + a + b for a in "abc" for b in ascii_lowercase[:20]]
    assert len(names) == 60
    rows = {
        name: ({"geomancy": 10} if idx % 3 == 0 else {"song": 7} if idx % 3 == 1 else {"roll": 8})
        for idx, name in enumerate(names)
    }
    ctx.settings.set("buff_casters", rows)
    page, sec = _open_section(ctx, qtbot)

    assert len(sec._row_widgets) == 60
    assert not sec.filter_row.isHidden()
    assert "60" in sec.filter_count_lbl.text()

    # Filter by name
    sec.filter_edit.setText("fictionalca")
    assert len(sec._row_widgets) == 1
    assert "fictionalca" in sec._row_widgets
    assert "1 of 60" in sec.filter_count_lbl.text()

    # Filter by gear summary
    sec.filter_edit.setText("Idris")
    assert len(sec._row_widgets) == 20

    # Clear filter restores all 60
    sec.filter_edit.clear()
    assert len(sec._row_widgets) == 60

    # Summary helper matches expected Idris text
    assert summarize_entry({"geomancy": 10}) == "Idris, Geo-Haste 40.7%"


def test_buff_casters_protocol_update_note(ctx, qtbot):
    page, sec = _open_section(ctx, qtbot)

    # Disconnected -> hidden
    assert sec.update_note.isHidden()

    # Connected with stats_overlays_protocol=1 but WITHOUT buff_casters_protocol -> Saved players note visible
    ctx.bridge.connected = True
    ctx.bridge._sessions = {
        "s1": SimpleNamespace(
            session_id="s1",
            key=("kaelen", None),
            state={"player_name": "Kaelen", "stats_overlays_protocol": 1},
        ),
    }
    page._on_connection_changed()
    assert page._stats_update_note.isHidden()
    assert not sec.update_note.isHidden()

    # Connected WITH buff_casters_protocol=1 -> hidden
    ctx.bridge._sessions["s1"].state["buff_casters_protocol"] = 1
    page._on_connection_changed()
    assert sec.update_note.isHidden()


def test_saved_players_themes_130_text_keyboard_and_scroll_protection(ctx, qtbot):
    app = QApplication.instance()
    keys.install(app)
    ctx.settings.set("buff_casters", {
        "Zephora": {"geomancy": 10},
        "Kyrella": {"song": 7, "haste": {"victory": 27.5}},
        "Verulon": {"roll": 8},
    })
    page, sec = _open_section(ctx, qtbot)
    sec.open_edit("Kyrella")

    # Scroll protection: unfocused wheel over gear/name combos must not change them
    wheel = lambda: QWheelEvent(
        QPointF(4, 4), QPointF(4, 4), QPoint(0, 0), QPoint(0, 120),
        Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False,
    )
    for combo in (sec.name_combo, sec.geo_combo, sec.roll_combo):
        combo.clearFocus()
        before = combo.currentIndex()
        app.sendEvent(combo, wheel())
        assert combo.currentIndex() == before

    # Esc closes editor cleanly
    qtbot.keyClick(sec.geo_edit, Qt.Key_Escape)
    assert sec.editor_frame.isHidden()

    # Render across all 9 themes at 1280x800 and 1920x1080 with 130% text
    sec.open_edit("Zephora")
    for theme_id in theme.THEMES:
        theme.apply(app, scale=1.3, name=theme_id)
        for w, h in ((1280, 800), (1920, 1080)):
            page.resize(w, h)
            pix = sec.grab()
            assert pix.width() > 0 and pix.height() > 0

    theme.apply(app, scale=1.0, name=theme.DEFAULT_THEME)
