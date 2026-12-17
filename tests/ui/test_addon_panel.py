import time

from PySide6.QtCore import Qt

from tests.test_addon_panels import sample, write_panel
from tests.ui.test_smoke import window  # noqa: F401
from vanadiel_nexus.bridge.udp import _Session


def add_session(bridge, name, port, active=False):
    session = _Session(name, "sample-challenge", port, time.monotonic())
    session.key = (name.casefold(), 1)
    session.state = {"player_name": name, "main_job": "RDM", "sub_job": "NIN"}
    bridge._sessions[name] = session
    if active:
        bridge._active_id = name


def test_panel_appears_refreshes_and_sends_to_its_card(window, qtbot, monkeypatch):
    key = "samplepanel"
    assert all(not page.key.startswith("addon-panel:") for page in window.pages)
    from pathlib import Path
    root = Path(window.ctx.windower_dir)
    bridge = window.ctx.bridge
    sent = []
    monkeypatch.setattr(bridge, "_send_port", lambda message, port: sent.append((message, port)))
    add_session(bridge, "Luma", 5111)
    add_session(bridge, "Pippin", 5112, active=True)
    example = sample()
    luma = write_panel(root, example)
    pippin = write_panel(root, sample("Pippin", updated=int(time.time()) - 20))
    qtbot.waitUntil(lambda: key in window._addon_pages, timeout=1100)
    page, button = window._addon_pages[key]
    assert button.isVisible() and button.text() == "Sample Panel"
    qtbot.mouseClick(button, Qt.LeftButton)
    assert window.stack.currentWidget() is page
    live, offline = page.cards[luma], page.cards[pippin]
    assert live.status.text() == "Live"
    assert "Addon is offline" in offline.detail.text()
    live_switch = live.sections[0][1][0].switch
    offline_switch = offline.sections[0][1][0].switch
    assert not offline_switch.isEnabled()
    qtbot.mouseClick(live_switch, Qt.LeftButton)
    assert [item for item in sent if item[0].startswith("CMD|")] == [("CMD|sample toggle", 5111)]
    assert bridge._active_id == "Pippin"

    example["sections"][0]["rows"][0]["on"] = False
    write_panel(root, example)
    qtbot.waitUntil(lambda: not live_switch.isChecked(), timeout=1100)

    luma.rename(luma.with_suffix(".old"))
    pippin.rename(pippin.with_suffix(".old"))
    qtbot.waitUntil(lambda: key not in window._addon_pages, timeout=3500)  # missing files get a short grace first
    assert window.stack.currentWidget().key == "gear"


def test_page_goes_after_every_character_unloads_the_addon(window, qtbot):
    from pathlib import Path
    root, key = Path(window.ctx.windower_dir), "samplepanel"
    now = int(time.time())
    write_panel(root, sample())
    write_panel(root, sample("Pippin", updated=now - 60, running=False))
    qtbot.waitUntil(lambda: key in window._addon_pages, timeout=1100)     # one character still runs it
    page, button = window._addon_pages[key]
    qtbot.mouseClick(button, Qt.LeftButton)

    write_panel(root, sample(updated=now, running=False))                 # just unloaded: a reload keeps the page
    window._refresh_addon_panels()
    assert window.stack.currentWidget() is page

    write_panel(root, sample(updated=now - 60, running=False))
    window._refresh_addon_panels()
    assert key not in window._addon_pages and window.stack.currentWidget().key == "gear"

    write_panel(root, sample(updated=int(time.time())))                   # loaded again
    window._refresh_addon_panels()
    assert key in window._addon_pages

    write_panel(root, sample(updated=now - 3600))                         # old file from a crashed game
    window._refresh_addon_panels()
    assert key not in window._addon_pages


def test_an_addon_can_draw_its_own_sidebar_icon(window):
    from pathlib import Path
    root, key = Path(window.ctx.windower_dir), "samplepanel"
    look = lambda: button.icon().pixmap(20).toImage()  # noqa: E731

    write_panel(root, sample())
    window._refresh_addon_panels()
    _page, button = window._addon_pages[key]
    standard = look()

    write_panel(root, {**sample(), "icon": "M4 4L20 20M20 4L4 20"})
    window._refresh_addon_panels()
    assert button.icon_path and look() != standard

    # Anything but plain path data falls back to the standard icon; the page itself still works.
    for bad in ('M0 0"/><image href="x', "", "picture.png", 7, None, "M" + "1 " * 2000):
        write_panel(root, {**sample(), "icon": bad})
        window._refresh_addon_panels()
        assert key in window._addon_pages and button.icon_path == "" and look() == standard



def test_character_filters_fold_offline_cards_and_remember_pins(window):
    from pathlib import Path

    from vanadiel_nexus.core.settings import Settings
    from vanadiel_nexus.ui.pages.addon_panel import AddonPanelPage

    ctx = window.ctx
    root = Path(ctx.windower_dir)
    add_session(ctx.bridge, "Luma", 5111, active=True)
    luma = write_panel(root, sample())
    offline = int(time.time()) - 20
    pippin = write_panel(root, sample("Pippin", updated=offline))
    willow = write_panel(root, sample("Willow", updated=offline))

    window._refresh_addon_panels()
    page, _ = window._addon_pages["samplepanel"]
    assert page.order == (luma,)
    assert page.hidden_row.text() == "+2 hidden"
    page.hidden_row.click()
    assert set(page.order) == {luma, pippin, willow}
    page.cards[pippin].pin.click()
    assert page.order[:2] == (pippin, luma)
    page.hidden_row.click()
    assert page.order == (pippin, luma)
    page.show_all.click()
    assert page.order == (pippin, luma, willow)
    assert page.hidden_row.isHidden()

    ctx.settings = Settings(ctx.data_dir)
    reopened = AddonPanelPage(ctx, "samplepanel")
    reopened.set_panels(page.panels)
    assert reopened.show_all.isChecked() and reopened.cards[pippin].pin.isChecked()
    assert reopened.order == page.order
    reopened.show_all.click()
    assert reopened.order == (pippin, luma)
    add_session(ctx.bridge, "Willow", 5113)
    reopened.set_panels(page.panels)
    assert reopened.order == (pippin, luma, willow)
    from tests.conftest import dispose_qobject
    dispose_qobject(reopened)
