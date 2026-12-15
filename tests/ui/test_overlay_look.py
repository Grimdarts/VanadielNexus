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
    page = SettingsPage(ctx)
    qtbot.addWidget(page)
    ui = page.overlay_controls
    assert len(ui.theme_buttons.buttons()) == 9
    assert not ui.enabled.isChecked()
    assert ui.quiet.isChecked()
    assert ui.skillchain.text() == "Skillchain box"
    assert not ui.skillchain.isChecked()
    seen = ctx.bridge.out = []
    ctx.bridge._send_port = lambda msg, port: seen.append((msg, port))
    session, port = "overlay-game", 50001
    nonce = join(ctx.bridge, session, "Smalls", port)
    assert not any(msg.startswith("OVERLAY_LOOK") for msg, _ in seen)
    ctx.bridge._handle_payload(update(session, 3, "Smalls", port, nonce, overlay_protocol=1))
    prefix = f"OVERLAY_LOOK|{session}|{nonce}|"
    assert seen[-1] == (prefix + "0|1|nexus|global|100|0|0", port)
    ui.enabled.click()
    next(button for button in ui.theme_buttons.buttons() if button.text() == "Crimson").click()
    ui.override.setCurrentIndex(ui.override.findData("parchment"))
    ui.text_size.setValue(125)
    ui.see_through.setValue(30)
    ui.key.setCurrentIndex(ui.key.findText("F12"))
    assert seen[-1] == (prefix + "1|1|crimson|parchment|125|30|88", port)
    saved = Settings(ctx.data_dir)
    assert overlay_look.wire_values(saved) == "1|1|crimson|parchment|125|30|88|0|global|1|0|100"
    seen.clear()
    ui.skillchain.click()
    ui.skillchain_override.setCurrentIndex(ui.skillchain_override.findData("frost"))
    assert not seen  # Neither skillchain setting applies to a version 1 session.
    modern = "overlay-game-v2"
    nonce2 = join(ctx.bridge, modern, "Tiny", port + 1)
    ctx.bridge._handle_payload(update(modern, 3, "Tiny", port + 1, nonce2, overlay_protocol=2))
    assert seen[-1] == (f"OVERLAY_LOOK|{modern}|{nonce2}|1|1|crimson|parchment|125|30|88|1|frost", port + 1)
    newest = "overlay-game-v3"
    nonce3 = join(ctx.bridge, newest, "Third", port + 2)
    ctx.bridge._handle_payload(update(newest, 3, "Third", port + 2, nonce3, overlay_protocol=3))
    look = f"OVERLAY_LOOK|{newest}|{nonce3}|1|1|crimson|parchment|125|30|88|1|frost|"
    assert seen[-1] == (look + "1|0", port + 2)
    ui.everyone.click()
    ui.hide_in_menus.click()
    assert seen[-1] == (look + "0|1", port + 2)
    assert ui.preview.look["id"] == "parchment"


def test_burst_controls_save_and_send_only_to_supported_sessions(ctx, qtbot):
    page = SettingsPage(ctx)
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
