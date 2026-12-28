import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QMenu

from tests.test_addon_panels import sample, write_panel
from tests.ui.test_smoke import window  # noqa: F401
from vanadiel_nexus.bridge.udp import _Session
from vanadiel_nexus.core import addon_panels
from vanadiel_nexus.core.settings import Settings
from vanadiel_nexus.ui.pages.addon_panel import AddonPanelPage, _columns, _Control, _PanelRow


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
    assert page.panel.character == "Luma"             # first one in game; one character at a time
    assert set(page.chips) == {"Luma", "Pippin"} and "running" not in page.chips["Pippin"].accessibleName()
    row = rows(page)["Automation"]
    qtbot.mouseClick(row.switch, Qt.LeftButton)
    assert [item for item in sent if item[0].startswith("CMD|")] == [("CMD|sample toggle", 5111)]
    assert bridge._active_id == "Pippin"

    example["sections"][0]["rows"][0]["on"] = False
    write_panel(root, example)
    qtbot.waitUntil(lambda: not row.switch.isChecked(), timeout=1100)   # updated in place, not rebuilt

    page.chips["Pippin"].click()
    assert page.panel.character == "Pippin" and "isn't running" in page.hero_detail.text()
    assert not rows(page)["Automation"].switch.isEnabled()

    luma.rename(luma.with_suffix(".old"))
    pippin.rename(pippin.with_suffix(".old"))
    qtbot.waitUntil(lambda: key not in window._addon_pages, timeout=3500)  # missing files get a short grace first
    assert window.stack.currentWidget().key == "gear"


def test_page_goes_after_every_character_unloads_the_addon(window, qtbot):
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


def shown_rows(page):
    return [row for card in page.cards for row in card.findChildren(_PanelRow)]


def rows(page):
    """The settings on screen now, by name."""
    return {row.item.row.label: row for row in shown_rows(page)}


def titles(page):
    return [card.title.text() for card in page.cards if hasattr(card, "title")]


def tabbed(character="Luma"):
    """An addon that lays its page out: a big switch, tabs, a heading with its own switch, and a table."""
    def switch(id_, label, click, on=True, **more):
        return {"id": id_, "kind": "switch", "label": label, "on": on, "tone": "on" if on else "off", "click": click, **more}

    return {**sample(character), "sections": [
        {"id": "lamp", "title": "Lamp", "tab": "Light", "rows": [
            switch("lantern", "Lantern", "toggle", on=False, value="Paused", role="main"),
            {"id": "s1", "kind": "section", "label": "CANDLE"},
            switch("wick", "Trim wick", "wick trim"),
            switch("colors", "COLORS", "colors", value="[ON ]", heading=True),
            switch("blue", "Blue", "color blue", value="[---]", tone="warn"),
            switch("green", "Green", "color green", on=False),
        ]},
        {"id": "news", "title": "News", "tab": "Light", "rows": [
            {"id": "oil", "kind": "button", "label": "Oil is low", "value": "[Refill]", "click": "refill", "role": "top"}]},
        {"id": "shelf", "title": "Lamp shelf", "tab": "Shelf", "rows": [
            {"id": "all", "kind": "button", "label": "Light them all", "click": "shelf light", "role": "head"},
            switch("f1", "Brass lamp lit", "shelf brass lit", cell=["Brass lamp", "Lit"]),
            switch("a1", "Brass lamp shade", "shelf brass shade", on=False, cell=["Brass lamp", "Shade"]),
        ]},
        {"id": "glow", "title": "Glow", "tab": "Glass", "rows": [
            {"id": "reach", "kind": "number", "label": "Glow reach", "value": "4 yalms", "minus": "reach down", "plus": "reach up"}]},
    ]}


class Game:
    """The bridge as this page sees it: who is in game, and what was sent."""
    def __init__(self, *names):
        self.names, self.sent = list(names), []

    def sessions(self):
        return [{"character": name, "server": 1} for name in self.names]

    def send_to(self, character, _server, message):
        self.sent.append(message)
        return True


@pytest.fixture
def ctx(tmp_path):
    return SimpleNamespace(settings=Settings(str(tmp_path)), data_dir=str(tmp_path), windower_dir=str(tmp_path),
                           bridge=Game("Luma"))


def open_page(ctx):
    page = AddonPanelPage(ctx, "samplepanel")
    page.resize(1100, 800)
    page.set_panels(read_panels(ctx))
    page.show()
    return page


def read_panels(ctx):
    return addon_panels.PanelCatalog().scan(ctx.windower_dir)["samplepanel"]


@pytest.fixture
def tabbed_page(ctx, qtbot):
    write_panel(Path(ctx.windower_dir), tabbed())
    page = open_page(ctx)
    qtbot.addWidget(page)
    return page


def test_tabs_groups_and_the_big_switch(tabbed_page, ctx):
    page = tabbed_page
    assert [page.tabs.tabText(i) for i in range(page.tabs.count())] == ["Light", "Shelf", "Glass"]
    assert page.hero_title.text() == "Lantern is paused" and "paused" in page.chips["Luma"].accessibleName()
    assert sorted(titles(page)) == ["Candle", "Colors"]
    assert set(rows(page)) == {"Trim wick", "Blue", "Green"}
    assert rows(page)["Blue"].switch.warn and not rows(page)["Trim wick"].switch.warn
    refill = next(control for (_section, row), control in page.hero_controls if row == "oil")
    assert refill.main_button.text() == "Oil is low: Refill"
    for control in (page.hero_controls[0][1].switch, refill.main_button):
        control.click()
    colors = next(card for card in page.cards if getattr(card, "title", None) and card.title.text() == "Colors")
    assert colors.count.text() == "1 of 2 on"
    colors.bound[0][1].switch.click()                     # the heading's own switch
    page.tabs.setCurrentIndex(1)
    for _key, control in page.cards[0].bound:
        (control.switch or control.main_button).click()
    assert ctx.bridge.sent == [
        "CMD|sample toggle", "CMD|sample refill", "CMD|sample colors",
        "CMD|sample shelf light", "CMD|sample shelf brass lit", "CMD|sample shelf brass shade"]


def test_every_control_has_a_place(tabbed_page):
    """Nothing an addon sends may be left off the page, whichever tab it lands in."""
    page, reached = tabbed_page, set()
    for index in range(page.tabs.count()):
        page.tabs.setCurrentIndex(index)
        for control in page.findChildren(_Control):
            row = control.item.row
            if control.controls:
                reached |= {row.click, row.minus, row.plus}
    wanted = {row.get(k) for s in tabbed()["sections"] for row in s["rows"] for k in ("click", "minus", "plus")}
    assert reached == wanted


def test_search_covers_every_tab(tabbed_page, qtbot):
    page = tabbed_page
    page.search.setText("REACH")
    assert titles(page) == ["Glass · Glow"] and set(rows(page)) == {"Glow reach"}
    page.search.setText("brass")
    assert titles(page) == ["Shelf · Lamp shelf"]
    page.search.setText("nothing like it")
    assert not page.cards
    page.search.setText("reach")
    qtbot.mouseClick(page.tabs, Qt.LeftButton, pos=page.tabs.tabRect(0).center())   # the tab it was already on
    assert page.search.text() == "" and "Trim wick" in rows(page)


def test_favorites_and_tab_are_remembered(tabbed_page, ctx, qtbot):
    page = tabbed_page
    rows(page)["Blue"].star.click()
    names = [row.item.row.label for row in shown_rows(page)]
    assert names.count("Blue") == 2                     # in Your favorites and still in its group
    page.tabs.setCurrentIndex(2)

    ctx.settings = Settings(ctx.data_dir)
    reopened = open_page(ctx)
    qtbot.addWidget(reopened)
    assert reopened.tabs.currentIndex() == 2
    reopened.tabs.setCurrentIndex(0)
    # Turned off, moved and reworded: still the same setting.
    payload = tabbed()
    payload["sections"][0]["rows"][4].update(id="moved", label="Deep blue", on=False, tone="off")
    write_panel(Path(ctx.windower_dir), payload)
    reopened.set_panels(read_panels(ctx))
    assert rows(reopened)["Deep blue"].star.isChecked()
    rows(reopened)["Deep blue"].star.click()
    assert not reopened.favorites


def test_favorites_stay_at_the_top_of_every_tab(tabbed_page, ctx):
    page = tabbed_page
    page.tabs.setCurrentIndex(1)
    assert not shown_rows(page)                         # nothing starred: other tabs don't carry an empty box
    page.tabs.setCurrentIndex(0)
    rows(page)["Blue"].star.click()
    for at in range(page.tabs.count()):
        page.tabs.setCurrentIndex(at)
        assert page.body.itemAt(0).widget().objectName() == "AddonPanelFavorites"
        rows(page)["Blue"].switch.click()
    assert ctx.bridge.sent == ["CMD|sample color blue"] * 3
    page.search.setText("reach")
    assert set(rows(page)) == {"Glow reach"}            # a search shows only what it found


def test_clicking_a_name_works_its_control(tabbed_page, ctx, qtbot):
    page = tabbed_page
    qtbot.mouseClick(rows(page)["Blue"].label, Qt.LeftButton)
    assert ctx.bridge.sent == ["CMD|sample color blue"]
    assert rows(page)["Blue"].switch.isChecked()        # still waits for the game's answer
    page.tabs.setCurrentIndex(2)
    qtbot.mouseClick(rows(page)["Glow reach"].label, Qt.LeftButton)     # - and + have no single meaning
    ctx.bridge.names.clear()
    page._show()
    page.tabs.setCurrentIndex(0)
    qtbot.mouseClick(rows(page)["Blue"].label, Qt.LeftButton)           # not connected
    assert ctx.bridge.sent == ["CMD|sample color blue"]


def test_a_drop_down_beside_the_switch(ctx, qtbot):
    def panel(value="Oak", on=True):
        return {**sample(), "sections": [{"id": "s", "title": "Wood", "rows": [
            {"id": "wood", "kind": "switch", "label": "Wood", "value": value, "on": on, "tone": "warn" if on else "off",
             "click": f"wood {'off' if on else 'on'}", "choices": [["Oak", "wood Oak"], ["Ash", "wood Ash"]]}]}]}

    root = Path(ctx.windower_dir)
    write_panel(root, panel())
    page = open_page(ctx)
    qtbot.addWidget(page)
    row = rows(page)["Wood"]
    assert row.choice.text().startswith("Oak") and row.switch.isChecked() and not row.control.value.isVisible()
    qtbot.mouseClick(row.label, Qt.LeftButton)              # the name opens the list; it doesn't flip the switch
    menu = row.findChild(QMenu)
    assert [(a.text(), a.isChecked()) for a in menu.actions()] == [("Oak", True), ("Ash", False)]
    menu.actions()[1].trigger()
    menu.close()
    row.switch.click()
    assert ctx.bridge.sent == ["CMD|sample wood Ash", "CMD|sample wood off"]
    row.star.click()
    write_panel(root, panel("Ash", on=False))
    page.set_panels(read_panels(ctx))
    assert all(r.choice.text().startswith("Ash") and not r.switch.isChecked() and r.star.isChecked()
               for r in shown_rows(page)) and len(shown_rows(page)) == 2


def test_a_group_that_folds_open_stays_in_its_column(ctx, qtbot):
    def panel(open_):
        sizes = {"One": 4, "Two": 3, "Three": 2 + 4 * open_, "Four": 2}
        return {**sample(), "sections": [
            {"id": name, "title": name, "rows": [
                {"id": f"{name}{at}", "kind": "button", "label": f"{name} {at}", "value": "x", "click": f"{name} {at}"}
                for at in range(size)]} for name, size in sizes.items()]}

    def places(page):
        across = next(page.body.itemAt(i).layout() for i in range(page.body.count()) if page.body.itemAt(i).layout())
        return [[stack.itemAt(i).widget().title.text() for i in range(stack.count())]
                for stack in (across.itemAt(at).layout() for at in range(across.count()))]

    root = Path(ctx.windower_dir)
    write_panel(root, panel(False))
    page = open_page(ctx)
    qtbot.addWidget(page)
    before = places(page)
    assert len(before) > 1
    write_panel(root, panel(True))
    page.set_panels(read_panels(ctx))
    assert "Three 5" in rows(page) and places(page) == before


def test_offline_characters_fold_away(ctx, qtbot):
    root = Path(ctx.windower_dir)
    write_panel(root, sample())
    write_panel(root, sample("Pippin", updated=int(time.time()) - 20))
    page = open_page(ctx)
    qtbot.addWidget(page)
    assert list(page.chips) == ["Luma"] and page.offline_button.text() == "+1 offline"
    page.offline_button.click()
    page.chips["Pippin"].click()
    assert page.panel.character == "Pippin"

    ctx.settings = Settings(ctx.data_dir)
    reopened = open_page(ctx)
    qtbot.addWidget(reopened)
    assert list(reopened.chips) == ["Luma", "Pippin"]
    assert reopened.panel.character == "Luma"            # the remembered one isn't in game: open on one that is
    ctx.bridge.names.append("Pippin")
    reopened.set_panels(page.panels)
    assert reopened.panel.character == "Pippin"


def test_columns_end_near_the_same_height():
    sizes = [3, 6, 7, 4, 13, 3, 7]
    columns = _columns(sizes, 3)
    assert max(sum(sizes[i] for i in column) for column in columns) <= 16
    assert columns[0][0] == 0 and all(column == sorted(column) for column in columns)
    assert sorted(sum(_columns([1] * 5, 2), [])) == list(range(5)) and _columns([], 1) == [[]]


def test_settings_never_flash_up_as_their_own_windows(window, qapp):
    """Every name used to show for an instant as a small window, which also made the page slow to open."""
    root = Path(window.ctx.windower_dir)
    add_session(window.ctx.bridge, "Luma", 5111)
    add_session(window.ctx.bridge, "Pippin", 5112)
    write_panel(root, sample())
    write_panel(root, tabbed("Pippin"))

    class Watch(QObject):
        shown = []

        def eventFilter(self, obj, event):
            if event.type() == QEvent.Show and obj.isWidgetType() and obj.isWindow():
                self.shown.append(type(obj).__name__)
            return False

    watch = Watch()
    qapp.installEventFilter(watch)
    try:
        window._refresh_addon_panels()
        page = window._addon_pages["samplepanel"][0]
        window.show_page(page.key)
        for name in ("Pippin", "Luma", "Pippin"):
            page.pick(name)
            for at in range(page.tabs.count()):
                page.tabs.setCurrentIndex(at)
            qapp.processEvents()
        page.search.setText("lamp")
        qapp.processEvents()
    finally:
        qapp.removeEventFilter(watch)
    assert watch.shown == []


def test_the_leader_has_a_star_while_connected(window):
    root = Path(window.ctx.windower_dir)
    add_session(window.ctx.bridge, "Luma", 5111)
    add_session(window.ctx.bridge, "Pippin", 5112)
    write_panel(root, {**sample(), "leader": True})
    write_panel(root, {**sample("Pippin"), "leader": "yes"})        # only a plain true counts
    window._refresh_addon_panels()
    page = window._addon_pages["samplepanel"][0]
    luma, pippin = page.chips["Luma"], page.chips["Pippin"]
    assert luma.text().startswith("★ Luma") and "leader" in luma.accessibleName()
    assert pippin.text().startswith("Pippin") and "leader" not in pippin.accessibleName()

    write_panel(root, sample())                                     # someone else leads now
    write_panel(root, {**sample("Pippin"), "leader": True})
    window._refresh_addon_panels()
    assert luma.text().startswith("Luma") and pippin.text().startswith("★ Pippin")

    write_panel(root, {**sample("Pippin", running=False), "leader": True})
    window._refresh_addon_panels()
    assert pippin.text().startswith("Pippin")
