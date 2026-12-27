"""Settings, Addons and Layout through the app's normal entry points."""
from pathlib import Path

import pytest

from tests.test_bridge_multibox import join, update
from tests.ui.test_layout import ctx, game, win  # noqa: F401 (pytest fixtures)
from vanadiel_nexus.core import overlay_look, setup_check, windower
from vanadiel_nexus.core.settings import Settings
from vanadiel_nexus.ui.pages.addons import AddonsPage
from vanadiel_nexus.ui.pages.layout import LayoutPage
from vanadiel_nexus.ui.pages.settings import SettingsPage


def test_overlay_settings_default_save_and_send(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    ui = page.overlay_controls
    assert len(ui.theme_buttons.buttons()) == 9
    assert not ui.enabled.isChecked()
    assert ui.quiet.isChecked()
    assert not ui.skillchain.isChecked()
    seen = ctx.bridge.out = []
    ctx.bridge._send_port = lambda msg, port: seen.append((msg, port))
    session, port = "overlay-game", 50001
    nonce = join(ctx.bridge, session, "Smalls", port)
    assert not any(msg.startswith("OVERLAY_LOOK") for msg, _ in seen)
    ctx.bridge._handle_payload(update(session, 3, "Smalls", port, nonce, overlay_protocol=1))
    prefix = f"OVERLAY_LOOK|{session}|{nonce}|"
    assert seen[-1] == (prefix + "0|1|nexus|global|80|0|0", port)
    ui.enabled.click()
    next(button for button in ui.theme_buttons.buttons() if button.text() == "Crimson").click()
    ui.override.setCurrentIndex(ui.override.findData("parchment"))
    ui.text_size.setValue(125)
    assert ctx.settings.get("overlay_size_target") is None  # shared slider alone does not write
    ui.apply_all_sizes_btn.click()
    assert ctx.settings.get("overlay_size_target") == 125
    assert ctx.settings.get("overlay_text_size") is None
    ui.see_through.setValue(30)
    ui.key.setCurrentIndex(ui.key.findText("F12"))
    assert seen[-1] == (prefix + "1|1|crimson|parchment|88|30|88", port)
    saved = Settings(ctx.data_dir)
    assert overlay_look.wire_values(saved) == "1|1|crimson|parchment|88|30|88|0|global|1|0|92|panel|1|0|100"
    seen.clear()
    ui.skillchain.click()
    ui.skillchain_override.setCurrentIndex(ui.skillchain_override.findData("frost"))
    assert not seen  # Neither skillchain setting applies to a version 1 session.
    modern = "overlay-game-v2"
    nonce2 = join(ctx.bridge, modern, "Tiny", port + 1)
    ctx.bridge._handle_payload(update(modern, 3, "Tiny", port + 1, nonce2, overlay_protocol=2))
    assert seen[-1] == (f"OVERLAY_LOOK|{modern}|{nonce2}|1|1|crimson|parchment|88|30|88|1|frost", port + 1)
    newest = "overlay-game-v3"
    nonce3 = join(ctx.bridge, newest, "Third", port + 2)
    ctx.bridge._handle_payload(update(newest, 3, "Third", port + 2, nonce3, overlay_protocol=3))
    look = f"OVERLAY_LOOK|{newest}|{nonce3}|1|1|crimson|parchment|88|30|88|1|frost|"
    assert seen[-1] == (look + "1|0", port + 2)
    ui.everyone.click()
    ui.hide_in_menus.click()
    assert seen[-1] == (look + "0|1", port + 2)
    assert ui.preview.look["id"] == "parchment"


def test_burst_controls_save_and_send_only_to_supported_sessions(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    ui = page.overlay_controls
    assert ui.burst_glow.currentData() == "veil"
    assert ui.burst_motion.isChecked()
    assert not ui.burst_sound.isChecked() and not ui.go_sound.isChecked()
    assert ui.burst_glow_size.currentText() == "Normal"
    seen = ctx.bridge.out = []
    ctx.bridge._send_port = lambda msg, port: seen.append((msg, port))
    for session, name, port, protocols in (
        ("older", "Sample One", 50001, {"overlay_protocol": 3}),
        ("current", "Sample Two", 50002, {"overlay_protocol": 3, "burst_look_protocol": 2}),
    ):
        nonce = join(ctx.bridge, session, name, port)
        ctx.bridge._handle_payload(update(session, 3, name, port, nonce, **protocols))
    prefix = f"BURST_LOOK|current|{nonce}|"
    assert seen[-1] == (prefix + "veil|1|0|0|normal", 50002)
    seen.clear()
    ui.burst_glow.setCurrentIndex(ui.burst_glow.findData("lattice"))
    ui.burst_motion.click()
    ui.burst_sound.click()
    ui.go_sound.click()
    ui.burst_glow_size.setCurrentIndex(ui.burst_glow_size.findText("Small"))
    assert seen == [(prefix + payload, 50002) for payload in (
        "lattice|1|0|0|normal", "lattice|0|0|0|normal", "lattice|0|1|0|normal",
        "lattice|0|1|1|normal", "lattice|0|1|1|small",
    )]
    assert overlay_look.burst_wire_values(Settings(ctx.data_dir)) == "lattice|0|1|1|small"


def test_layout_target_box_per_job_through_existing_drag_path(ctx, qtbot):
    setup_check.install_addon(ctx.windower_dir)
    ctx.layouts.refresh()
    page = LayoutPage(ctx)
    qtbot.addWidget(page)
    game(ctx, "BLU")
    page.on_shown()
    assert "nexus.target" in page.scene.boxes
    assert "nexus.skillchain" in page.scene.boxes
    ctx.layouts.take_screen_positions({"nexus.target": [90, 170], "nexus.skillchain": [112, 320]})
    assert ctx.layouts.layout_for("BLU")["positions"]["nexus.target"] == [90, 170]
    game(ctx, "RDM")
    assert ctx.layouts.current_positions()["nexus.target"] == [24, 110]
    assert ctx.layouts.current_positions()["nexus.skillchain"] == [24, 280]
    game(ctx, "BLU")
    assert ctx.layouts.current_positions()["nexus.target"] == [90, 170]
    assert ctx.layouts.current_positions()["nexus.skillchain"] == [112, 320]
    assert not any(message.endswith("|VanadielNexus") for message in ctx.bridge.sent)


@pytest.mark.parametrize(("name", "setting", "label"), [
    ("EnemyHUD", "enemy_target_bar", "Enemy target bar"),
    ("Skillchains", "skillchain_box", "Skillchain box"),
])
def test_addons_row_offers_to_keep_files_and_stop_startup(ctx, qtbot, name, setting, label):
    root = Path(ctx.windower_dir)
    folder = root / f"addons/{name}"
    folder.mkdir()
    source = folder / f"{name}.lua"
    source.write_text("-- installed addon", encoding="utf-8")
    xml = root / "settings.xml"
    raw = f"<?xml version='1.0'?><settings><!-- keep --><autoload><addon>{name}</addon><addon>Parse</addon></autoload></settings>".encode()
    xml.write_bytes(raw)
    init = root / "scripts/init.txt"
    init.write_bytes(f'lua load {name}; lua load distance // keep\r\n'.encode())
    page = AddonsPage(ctx)
    qtbot.addWidget(page)

    def get_row():
        return next(row for row in page.table.model_.rows if row["name"] == name)

    assert not get_row()["description"].startswith("Nexus does this now")
    ctx.settings.set(setting, True)
    page.refresh()
    row = get_row()
    assert row["description"] == f"Nexus does this now: {label}"
    page.table.select_row(row)
    assert page.autoload_btn.isEnabled()
    page.autoload_btn.click()
    assert name.lower() not in windower.autoloads(str(root))["addons"]
    assert xml.read_bytes() == raw.replace(f"<addon>{name}</addon>".encode(), b"")
    assert next(root.glob("settings.xml.*.bak")).read_bytes() == raw
    assert init.read_bytes() == b' lua load distance // keep\r\n'
    assert source.read_text(encoding="utf-8") == "-- installed addon"


def test_setup_picks_up_missing_overlay_files_without_touching_data(tmp_path):
    assert setup_check.install_addon(str(tmp_path))
    addon = tmp_path / "addons/VanadielNexus"
    data = addon / "data"
    data.mkdir()
    saved = data / "overlay-look.txt"
    saved.write_bytes(b"saved settings")
    assert setup_check.run_checks(str(tmp_path))[1]["ok"]
    (addon / "nexus_overlay/skillchain_rules.lua").write_bytes(b"outdated")
    assert not setup_check.run_checks(str(tmp_path))[1]["ok"]
    assert setup_check.install_addon(str(tmp_path))
    assert saved.read_bytes() == b"saved settings"
    assert not setup_check.install_addon(str(tmp_path))


def test_enemy_bar_looks_box_and_always_red_ui_and_wire(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    ui = page.overlay_controls

    # Untouched install defaults: Original Nexus bar, Box ON, colour-shift HP (always-red OFF).
    assert ui.enemy_look.currentData() == "panel"
    assert ui.enemy_box.isChecked() is True
    assert ui.enemy_always_red.isChecked() is False
    assert ui.preview.enemy_look == "panel"
    assert ui.preview.show_box is True
    assert ui.preview.always_red is False

    # Switching looks never changes the "Show box behind enemy bar" setting.
    ui.enemy_box.setChecked(False)
    for look_key in ("ffxi", "ffxiv", "ffxiv-legacy", "framed", "same", "panel"):
        ui.enemy_look.setCurrentIndex(ui.enemy_look.findData(look_key))
        assert ui.enemy_box.isChecked() is False
        assert ctx.settings.get("enemy_overlay_box") is False
    ui.enemy_box.setChecked(True)
    for look_key in ("ffxi", "framed", "panel"):
        ui.enemy_look.setCurrentIndex(ui.enemy_look.findData(look_key))
        assert ui.enemy_box.isChecked() is True

    # Classic looks disable the theme override; Framed exposes the 3 material themes.
    ui.enemy_look.setCurrentIndex(ui.enemy_look.findData("ffxiv"))
    assert not ui.override.isEnabled()
    assert ui.preview.enemy_look == "ffxiv"

    ui.enemy_look.setCurrentIndex(ui.enemy_look.findData("framed"))
    assert ui.override.isEnabled()
    for mat in ("crystal", "brass", "runestone"):
        assert ui.override.findData(mat) >= 0
    ui.override.setCurrentIndex(ui.override.findData("brass"))
    ui.enemy_box.setChecked(False)
    ui.enemy_always_red.setChecked(True)
    assert ui.preview.enemy_look == "framed"
    assert ui.preview.material_mark == 2
    assert ui.preview.show_box is False
    assert ui.preview.always_red is True

    # Protocol v4 receives 12 fields with material safely mapped to global; v5 receives all 15 fields.
    seen = ctx.bridge.out = []
    ctx.bridge._send_port = lambda msg, port: seen.append((msg, port))
    n4 = join(ctx.bridge, "v4-box", "Smalls", 50011)
    ctx.bridge._handle_payload(update("v4-box", 3, "Smalls", 50011, n4, overlay_protocol=4))
    n5 = join(ctx.bridge, "v5-box", "Tiny", 50012)
    ctx.bridge._handle_payload(update("v5-box", 3, "Tiny", 50012, n5, overlay_protocol=5))
    v4_msg = next(m for m, p in seen if p == 50011 and m.startswith("OVERLAY_LOOK|"))
    v5_msg = next(m for m, p in seen if p == 50012 and m.startswith("OVERLAY_LOOK|"))
    assert v4_msg.split("|")[3:] == ["0", "1", "nexus", "global", "80", "0", "0", "0", "global", "1", "0", "81"]
    assert v5_msg.split("|")[3:] == [
        "0", "1", "nexus", "brass", "80", "0", "0", "0", "global", "1", "0", "81", "framed", "0", "1"
    ]

    # "Same as Player bar" resolves against player_bars_look.
    ui.enemy_look.setCurrentIndex(ui.enemy_look.findData("same"))
    page._pb_look.setCurrentIndex(page._pb_look.findData("ffxi"))
    assert overlay_look.resolve_enemy_look(ctx.settings) == "ffxi"
    assert ui.preview.enemy_look == "ffxi"
    assert not ui.override.isEnabled()


def test_enemy_hp_bar_length_saves_previews_and_sends_to_v6_only(ctx, qtbot):
    """S64: enemy HP bar length slider (60%-160%, default 100%) updates preview and wire v6."""
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    ui = page.overlay_controls

    assert ui.enemy_hp_bar_length.minimum() == 60
    assert ui.enemy_hp_bar_length.maximum() == 160
    assert ui.enemy_hp_bar_length.value() == 100
    assert ui.preview.hp_length_pct == 100

    seen = ctx.bridge.out = []
    ctx.bridge._send_port = lambda msg, port: seen.append((msg, port))
    n5 = join(ctx.bridge, "v5-box", "Smalls", 50021)
    ctx.bridge._handle_payload(update("v5-box", 3, "Smalls", 50021, n5, overlay_protocol=5))
    n6 = join(ctx.bridge, "v6-box", "Tiny", 50022)
    ctx.bridge._handle_payload(update("v6-box", 3, "Tiny", 50022, n6, overlay_protocol=6))

    seen.clear()
    ui.enemy_hp_bar_length.setValue(160)
    assert ctx.settings.get("enemy_hp_bar_length") == 160
    assert ui.preview.hp_length_pct == 160
    assert "HP 160%" in page._target_stage.meta_pill.text()
    v6_msgs = [m for m, p in seen if p == 50022 and m.startswith("OVERLAY_LOOK|")]
    v5_msgs = [m for m, p in seen if p == 50021 and m.startswith("OVERLAY_LOOK|")]
    assert v6_msgs and v6_msgs[-1].split("|")[3:][-1] == "160"
    assert len(v6_msgs[-1].split("|")[3:]) == 16
    assert not v5_msgs  # v5 payload is unchanged (15 fields), so nothing resent

    ui.enemy_hp_bar_length.setValue(60)
    assert ctx.settings.get("enemy_hp_bar_length") == 60
    assert ui.preview.hp_length_pct == 60
    assert overlay_look.read({"enemy_hp_bar_length": 10})["enemy_hp_bar_length"] == 60
    assert overlay_look.read({"enemy_hp_bar_length": 300})["enemy_hp_bar_length"] == 160
