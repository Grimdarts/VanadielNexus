"""Settings, Addons and Layout through the app's normal entry points."""
from pathlib import Path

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
    assert overlay_look.wire_values(saved) == "1|1|crimson|parchment|125|30|88"
    assert ui.preview.look["id"] == "parchment"


def test_layout_target_box_per_job_through_existing_drag_path(ctx, qtbot):
    setup_check.install_addon(ctx.windower_dir)
    ctx.layouts.refresh()
    page = LayoutPage(ctx)
    qtbot.addWidget(page)
    game(ctx, "BLU")
    page.on_shown()
    assert "nexus.target" in page.scene.boxes
    ctx.layouts.take_screen_positions({"nexus.target": [90, 170]})
    assert ctx.layouts.layout_for("BLU")["positions"]["nexus.target"] == [90, 170]
    game(ctx, "RDM")
    assert ctx.layouts.current_positions()["nexus.target"] == [24, 110]
    game(ctx, "BLU")
    assert ctx.layouts.current_positions()["nexus.target"] == [90, 170]
    assert not any(message.endswith("|VanadielNexus") for message in ctx.bridge.sent)


def test_addons_row_offers_to_keep_files_and_stop_startup(ctx, qtbot):
    root = Path(ctx.windower_dir)
    folder = root / "addons/EnemyHUD"
    folder.mkdir()
    source = folder / "EnemyHUD.lua"
    source.write_text("-- installed addon", encoding="utf-8")
    xml = root / "settings.xml"
    raw = b"<?xml version='1.0'?><settings><!-- keep --><autoload><addon>EnemyHUD</addon><addon>Parse</addon></autoload></settings>"
    xml.write_bytes(raw)
    init = root / "scripts/init.txt"
    init.write_bytes(b'lua load EnemyHUD; lua load distance // keep\r\n')
    page = AddonsPage(ctx)
    qtbot.addWidget(page)

    def get_row():
        return next(row for row in page.table.model_.rows if row["name"] == "EnemyHUD")

    assert not get_row()["description"].startswith("Nexus does this now")
    ctx.settings.set("enemy_target_bar", True)
    page.refresh()
    row = get_row()
    assert row["description"] == "Nexus does this now: Enemy target bar"
    page.table.select_row(row)
    assert page.autoload_btn.isEnabled()
    page.autoload_btn.click()
    assert "enemyhud" not in windower.autoloads(str(root))["addons"]
    assert xml.read_bytes() == raw.replace(b"<addon>EnemyHUD</addon>", b"")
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
    (addon / "nexus_overlay/pieces.lua").write_bytes(b"outdated")
    assert not setup_check.run_checks(str(tmp_path))[1]["ok"]
    assert setup_check.install_addon(str(tmp_path))
    assert saved.read_bytes() == b"saved settings"
    assert not setup_check.install_addon(str(tmp_path))
