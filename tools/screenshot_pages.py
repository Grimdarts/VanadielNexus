"""Renders every page of the app to PNGs using a throwaway copy of the data folder.

    py tools/screenshot_pages.py <output folder> [width] [height]

Optional environment variables:
    VN_TEXT_SCALE=0.9    text size (0.9 to 1.3), as the Settings option sets it
    VN_MOVES_DEMO=1      capture Inventory moves with synthetic offline data
    VN_PAGES=sets        only these pages (comma-separated page keys)
    VN_SETS=RUN:sets.Utility.MDTTank[:head]   on the Sets page, open this job and set (and slot) first
    VN_GEAR_POPUP=1      capture the gear popup states (single, compare, long-name, no-scan)
"""
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def _stage_demo(tmp):
    from tests.guide_bundle_fixtures import public_resources

    fixture = Path(ROOT) / "tools" / "guide_demo"
    # The bundled guides still need public item metadata for validation.
    windower = public_resources(tmp)
    jobs = windower / "addons" / "GearSwap" / "data"
    jobs.mkdir(parents=True)
    for name in ("FieldNotes", "RouteLedger", "SupplyWatch"):
        folder = windower / "addons" / name
        folder.mkdir()
        (folder / f"{name}.lua").write_text(f'_addon = {{name = "{name}"}}\n', encoding="utf-8")
    scripts = windower / "scripts"
    scripts.mkdir()
    (scripts / "init.txt").write_text("lua load FieldNotes\n", encoding="utf-8")
    (tmp / "appdata").mkdir()
    (tmp / "MyAddons").mkdir()
    shutil.copyfile(fixture / "Adventurer_RDM.lua", jobs / "Adventurer_RDM.lua")
    resources = windower / "res" / "items.lua"
    public_items = resources.read_text(encoding="utf-8").removesuffix("}\n")
    _, demo_items = (fixture / "items.lua").read_text(encoding="utf-8").split("return {\n", 1)
    resources.write_text(public_items + demo_items, encoding="utf-8")
    shutil.copyfile(fixture / "item_descriptions.lua", windower / "res" / "item_descriptions.lua")
    for name in ("ffxi_database.json", "inventory_snapshot.json"):
        shutil.copyfile(fixture / name, tmp / name)
    os.environ["APPDATA"] = str(tmp / "appdata")  # GearSwap also looks for job files here
    os.environ["LOCALAPPDATA"] = str(tmp / "appdata")  # Logitech profile discovery
    os.chdir(tmp)
    return windower.name  # The setup checklist displays this path in the screenshot.


def _load_capture_fonts(app):
    from PySide6.QtGui import QFontDatabase
    from vanadiel_nexus.core import paths

    QFontDatabase.addApplicationFont(paths.resource_path('fonts', 'Cinzel.ttf'))
    if sys.platform == "win32" and app.platformName() == "offscreen":
        # The Windows offscreen plugin doesn't supply the desktop's font fallback.
        fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        for name in ("SegUIVar.ttf", "segoeui.ttf", "seguisb.ttf", "seguisym.ttf", "seguiemj.ttf"):
            QFontDatabase.addApplicationFont(str(fonts / name))


def _render_setup(widget, size):
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QColor, QImage, QPainter
    from vanadiel_nexus.ui import theme

    # Keep the dialog's native layout and fit it to the requested canvas.
    frame = QImage(size, QImage.Format_ARGB32_Premultiplied)
    frame.fill(QColor(theme.BG))
    scale = min(size.width() / widget.width(), size.height() / widget.height())
    painter = QPainter(frame)
    painter.translate((size.width() - scale * widget.width()) / 2,
                      (size.height() - scale * widget.height()) / 2)
    painter.scale(scale, scale)
    widget.render(painter, QPoint())
    painter.end()
    return frame


def _fit_guide_page(page):
    if page.key == "inventory":
        category = 3
        width = page.table.columnWidth(category)
        page.table.resizeColumnToContents(category)
        page.table.setColumnWidth(category, max(width, page.table.columnWidth(category)))
    elif page.key == "hotkeys":
        # Show a complete group of search results alongside the full keyboard.
        page.tab_buttons["Gear & modes"].click()
        page.search.setText("switch")
        page.list_scroll.verticalScrollBar().setValue(0)
        total = sum(page.splitter.sizes())
        action_space = total * 2 // 3
        page.splitter.setSizes([action_space, total - action_space])


def main(*, demo=False, guide_sizes=None, moves_demo=False):
    tmp = tempfile.mkdtemp(prefix="vn-guide-demo-" if demo else "vn-shot-")
    default_out = os.path.join(tmp, "screens") if demo else "screens"
    out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else default_out)
    if guide_sizes:
        guide_out = Path(out).resolve()
        temp_root = Path(tempfile.gettempdir()).resolve()
        if temp_root not in guide_out.parents or guide_out.is_relative_to(Path(ROOT).resolve()):
            raise SystemExit("Guide captures need an output folder under the system temporary directory.")
        out = str(guide_out)
    width = int(sys.argv[2]) if len(sys.argv) > 2 else 1280
    height = int(sys.argv[3]) if len(sys.argv) > 3 else 800
    os.makedirs(out, exist_ok=True)
    if demo:
        windower_dir = _stage_demo(Path(tmp))
    else:
        src = os.path.join(ROOT, "data")
        for fn in ("ffxi_database.json", "inventory_snapshot.json"):
            if os.path.exists(os.path.join(src, fn)):
                shutil.copy2(os.path.join(src, fn), tmp)
    scale = float(os.environ.get("VN_TEXT_SCALE") or 1.0)
    settings = {"setup_dismissed": True, "job_filter": os.environ.get("VN_JOB", ""), "text_scale": scale}
    if demo:
        settings.update(windower_dir=windower_dir, job_filter="RDM", my_addons_dir="MyAddons",
                        inventory_updated={"Adventurer": time.time()})
    with open(os.path.join(tmp, "settings.json"), "w", encoding="utf-8") as f:
        json.dump(settings, f)
    os.environ["VN_DATA_DIR"] = tmp

    from PySide6.QtCore import QSize, Qt, QTimer
    from PySide6.QtWidgets import QApplication

    from vanadiel_nexus import __version__
    from vanadiel_nexus.ui import theme
    from vanadiel_nexus.ui import context
    from vanadiel_nexus.ui.main_window import MainWindow

    app = QApplication(sys.argv)
    _load_capture_fonts(app)
    if demo:
        class DemoBridge(context.GameBridge):
            def __init__(self, parent):
                super().__init__(parent, listen_port=0)
                # Close the temporary endpoint while preserving the normal
                # disconnected display, which has no port-conflict warning.
                self._sock.close()
                self._sweep.stop()
                self.sent = []

            def _send_port(self, message, port):
                self.sent.append((message, port))  # No game connection.

        context.GameBridge = DemoBridge
    ctx = context.AppContext(__version__)
    theme.apply(app, scale)
    win = MainWindow(ctx)
    win.resize(width, height)
    win.show()
    if moves_demo:
        _capture_inventory_moves(app, win, ctx, Path(out), scale)
        return
    if not demo and os.environ.get("VN_GEAR_POPUP"):
        _capture_gear_popup(app, win, ctx, out)
        shutil.rmtree(tmp, ignore_errors=True)
        print(out)
        return

    keys = [p.key for p in win.pages]
    if demo:
        keys.append("setup")
    default_pages = "gear,inventory,wishlist,sets,guides,addons,hotkeys,setup" if demo else ""
    wanted = [k for k in os.environ.get("VN_PAGES", default_pages).split(",") if k]
    if guide_sizes:
        keys = list(guide_sizes)
    elif wanted:
        keys = [k for k in keys if k in wanted]
    sets_target = os.environ.get("VN_SETS", "RDM:sets.Idle" if demo else "").split(":")
    errors = []

    def open_set(index, deadline):
        page = next(p for p in win.pages if p.key == "sets")
        job, path = sets_target[0], sets_target[1]
        if time.monotonic() > deadline:
            errors.append(f"Timed out opening {job} {path}")
            app.quit()
            return
        if page._read_key is None or page._read_key[2] != job:
            if not page._busy:
                page.job_combo.setCurrentIndex(page.job_combo.findData(job))
                page._manual_pick()
        if page._busy or page.read is None or page._read_key is None or page._read_key[2] != job:
            QTimer.singleShot(200, lambda: open_set(index, deadline))
            return
        if page.read.error or not any(row.path == path for row in page.read.sets):
            errors.append(f"Could not open {job} {path}: {page.read.error_details or 'set unavailable'}")
            app.quit()
            return
        page._select_path(path)
        if len(sets_target) > 2:
            page.grid.select(sets_target[2])
            page._cell_clicked(sets_target[2])
        QTimer.singleShot(400, lambda: capture(index, win))

    def capture(index, widget):
        key = keys[index]
        filename = f"{key}.png" if guide_sizes else f"{index + 1}-{key}.png"
        shot = os.path.join(out, filename)
        target = QSize(*(guide_sizes[key] if guide_sizes else (width, height)))
        if demo and key == "setup":
            frame = _render_setup(widget, target)
        else:
            if guide_sizes and widget.size() != target:
                errors.append(f"Could not fit {key} at {guide_sizes[key]}")
                app.quit()
                return
            if demo and guide_sizes:
                _fit_guide_page(win.stack.currentWidget())
                app.processEvents()
            frame = widget.grab().toImage()
            if guide_sizes and frame.size() != target:
                frame = frame.scaled(target, mode=Qt.SmoothTransformation)
        if not frame.save(shot):
            errors.append(f"Could not save {shot}")
            app.quit()
            return
        if widget is not win:
            widget.close()
        shoot(index + 1)

    def shoot(i=0):
        if i == len(keys):
            app.quit()
            return
        key = keys[i]
        if demo and key == "guides":
            page = next(p for p in win.pages if p.key == key)
            if page.catalog_error or page.current_set is None:
                errors.append(f"Could not open demo guide: {page.catalog_error or 'set unavailable'}")
                app.quit()
                return
        if key == "setup":
            from vanadiel_nexus.ui.setup_dialog import SetupDialog

            dialog = SetupDialog(win)
            dialog.show()
            QTimer.singleShot(400, lambda: capture(i, dialog))
            return
        if guide_sizes:
            win.resize(*guide_sizes[key])
        win.show_page(key)
        if key == "sets" and len(sets_target) > 1:
            QTimer.singleShot(400, lambda: open_set(i, time.monotonic() + 10))
            return
        QTimer.singleShot(1500 if key in ("hotkeys", "sets") else 400, lambda: capture(i, win))

    QTimer.singleShot(500, shoot)
    app.exec()
    if not demo:
        shutil.rmtree(tmp, ignore_errors=True)
    if errors:
        raise SystemExit(errors[0])
    print(out)


def _capture_inventory_moves(app, win, ctx, out, scale):
    """Exercise the normal Inventory views with a synthetic addon session."""
    from dataclasses import replace
    from PySide6.QtCore import Qt
    from vanadiel_nexus.core.planned_moves import Move, owner_key

    bridge = ctx.bridge
    items = [
        {"name": "Echo Drops", "item_id": 4151, "bag": "Mog Satchel", "count": 3, "move_stack": 12, "move_copy": "-"},
        {"name": "Silent Oil", "item_id": 4165, "bag": "Mog Sack", "count": 7, "move_stack": 12, "move_copy": "-"},
        {"name": "Remedy", "item_id": 4155, "bag": "Mog Case", "count": 5, "move_stack": 12, "move_copy": "-"},
        {"name": "Warp Ring", "item_id": 28540, "bag": "Mog Safe 1", "count": 1, "move_stack": 1,
         "move_copy": "da" * 24, "move_gear": True},
        {"name": "Aettir", "item_id": 20756, "bag": "Mog Safe 2", "count": 1, "move_stack": 1,
         "move_copy": "ad" * 24, "move_gear": True, "augments": "Rank 15"},
    ]
    for item in items:
        item["character"] = "Adventurer"
    owner = owner_key("Adventurer", 28)
    state = {"player_name": "Adventurer", "server": 28, "main_job": "RDM", "main_job_lvl": 99,
             "zone_name": "Lower Jeuno", "move_bags_loaded": True, "move_zone": 0, "move_protocol": 1,
             "move_last_job_id": 0, "mog_house_bags_open": False}
    packet = {"type": "STATE_UPDATE", "session_id": "capture", "listen_port": 55555, "challenge": "",
              "update_seq": 1, "state": state | {"snapshot_complete": False}}
    bridge._handle_payload(packet)
    challenge = bridge.sent[-1][0].split("|")[1]
    packet.update(challenge=challenge, update_seq=2,
                  state=state | {"snapshot_complete": True, "inventory": items})
    bridge._handle_payload(packet)

    win.show_page("inventory")
    page = next(p for p in win.pages if p.key == "inventory")
    suffix = f"{round(scale * 100)}"
    page.select_moves.setChecked(True)
    page.destination.setCurrentIndex(page.destination.findData(7))
    model = page.move_table.model_
    for index, row in enumerate(model.rows):
        if row["item_id"] in (4151, 4165):
            model.setData(model.index(index, 0), Qt.Checked.value, Qt.CheckStateRole)

    def capture(name):
        app.processEvents()
        filename = out / f"{name}-{suffix}.png"
        if not win.grab().save(str(filename)):
            raise SystemExit(f"Could not save {filename}")

    capture("choose-items")
    page.queue_moves.click()
    runner = page.runner
    runner.store.add(owner, [Move.from_inventory(items[3], 8), Move.from_inventory(items[4], 11)])
    runner.changed.emit()
    capture("planned-field")

    rows = runner.store.rows(owner)
    runner.store.save(owner, [
        replace(row, status="done") if row.item_id == 4151
        else replace(row, status="skipped", reason="Case is full.") if row.item_id == 4165
        else row for row in rows
    ])
    runner.reports[owner, "anywhere"] = "1 moved, 1 skipped: Case is full."
    bridge._handle_payload(packet | {"update_seq": 3, "state": state | {
        "snapshot_complete": False, "mog_house_bags_open": True, "zone_name": "Mog House",
    }})
    capture("planned-mog-house")
    win.close()
    print(out)


def _capture_gear_popup(app, win, ctx, out):
    """Capture the redesigned ItemCard across Gear, Guides, Sets, Compare, long-name, and no-scan states."""
    from types import MappingProxyType
    from PySide6.QtCore import QPoint, QRect, QTimer
    from PySide6.QtGui import QPainter
    from vanadiel_nexus.core.equipment_analysis import name_index
    from vanadiel_nexus.core.equipment_effects import SourceSnapshot
    from vanadiel_nexus.core.item_res import EX_FLAG, Item, RARE_FLAG
    from vanadiel_nexus.ui.equipment_details import ALL_JOBS_MASK, equipment_service

    service = equipment_service(ctx)
    service.request()

    def ensure_source():
        if service.source is not None:
            return
        items = {
            21142: Item(21142, 'Nirvana', slots=1, jobs=1 << 15, level=99, flags=RARE_FLAG | EX_FLAG, item_level=119),
            20780: Item(20780, 'Aettir', slots=1, jobs=1 << 22, level=99, flags=RARE_FLAG | EX_FLAG, item_level=119),
            23055: Item(23055, "Assimilator's Keffiyeh +2", slots=16, jobs=1 << 16, level=99, flags=RARE_FLAG | EX_FLAG, item_level=119),
            27488: Item(27488, 'Turms Leggings +1', slots=256, jobs=(1 << 6) | (1 << 19) | (1 << 22), level=99, superior_level=3, item_level=119),
            27496: Item(27496, 'Herculean Boots', slots=256, jobs=ALL_JOBS_MASK, level=99, flags=EX_FLAG, item_level=119),
            28631: Item(28631, "Campestres's Cape", slots=32768, jobs=1 << 15, level=99, flags=RARE_FLAG | EX_FLAG, item_level=0),
        }
        descs = {
            21142: 'DMG:217 Delay:402\nINT+12 MND+12\nMagic Accuracy skill +242\nAvatar: Lv.119\nBlood Pact damage +40',
            20780: 'DMG:263 Delay:480\nGreat Sword skill +242\nParrying skill +242\nEnmity+10 "Lunge"+10\nPhysical damage taken II -5%',
            23055: 'DEF:128 HP+56 MP+57 STR+22 DEX+23\nVIT+22 AGI+23 INT+29 MND+26 CHR+25\nAccuracy+38 Magic Accuracy+38\nBlue Magic skill +19\n"Refresh"+2',
            27488: 'DEF:95 HP+76 STR+14 DEX+39\nVIT+12 AGI+53 MND+12 CHR+38\nAccuracy+48 Evasion+119\nMagic Evasion+147\n"Magic Def. Bonus"+7\nHaste+3% "Regen"+5',
            27496: 'DEF:79 HP+9 STR+16 DEX+24 VIT+10\nAGI+43 MND+11 CHR+26\nAccuracy+10 Attack+10\nEvasion+72 Magic Evasion+69\nHaste+2%',
            28631: 'DEF:16\nAvatar: Lv.119',
        }
        service.source = SourceSnapshot(ctx.windower_dir or '', (), 'screenshot-snapshot',
                                        MappingProxyType(items), MappingProxyType(descs))
        service.names = name_index(service.source.items)

    def grab_with_card(card, filename):
        app.processEvents()
        win_pm = win.grab()
        if card.isVisible():
            card_pm = card.grab()
            painter = QPainter(win_pm)
            rel = card.frameGeometry().topLeft() - win.frameGeometry().topLeft()
            x = max(8, min(rel.x(), win_pm.width() - card_pm.width() - 8))
            y = max(8, min(rel.y(), win_pm.height() - card_pm.height() - 8))
            painter.drawPixmap(x, y, card_pm)
            painter.end()
        win_pm.save(os.path.join(out, filename))

    def find_id(name, fallback):
        ids = service.names.get(name.casefold(), ())
        if ids:
            return max(ids, key=lambda i: (getattr(service.source.items.get(i), 'item_level', 0),
                                           getattr(service.source.items.get(i), 'level', 0), i))
        return fallback

    def run_shots():
        ensure_source()
        gear = next(p for p in win.pages if p.key == 'gear')
        guides = next(p for p in win.pages if p.key == 'guides')
        sets_page = next(p for p in win.pages if p.key == 'sets')

        anchor_mid = QRect(win.mapToGlobal(QPoint(360, 180)), win.size() * 0)
        anchor_mid.setSize(QRect(0, 0, 140, 32).size())
        anchor_right = QRect(win.mapToGlobal(QPoint(980, 160)), QRect(0, 0, 160, 32).size())

        nirvana_id = find_id('Nirvana', 21142)
        aettir_id = find_id('Aettir', 20780)
        turms_id = find_id('Turms Leggings +1', 27488)
        herc_id = find_id('Herculean Boots', 27496)
        keff_id = find_id("Assimilator's Keffiyeh +2", 23055)
        cape_id = find_id("Campestres's Cape", 28631)

        # 1. Single card on Gear (REMA Nirvana with augments & stage note)
        win.show_page('gear')
        app.processEvents()
        gear.item_details.card.present({
            'item_id': nirvana_id, 'name': 'Nirvana',
            'observed': {'item_id': nirvana_id, 'bag': 'Wardrobe', 'augments': 'Rank: 15, Accuracy+40, Magic Accuracy+40'},
            'observations': [{'item_id': nirvana_id, 'bag': 'Wardrobe', 'augments': 'Rank: 15, Accuracy+40, Magic Accuracy+40'}],
            'snapshot_available': True,
            'notes': [('info', 'Stage: iLvl 119 III · 100%')],
        }, gear.weapons, transient=False, anchor_rect=anchor_mid)
        grab_with_card(gear.item_details.card, '1-gear-single.png')
        gear.item_details.card.invalidate()

        # 2. Single card on Guides (multi-copy dropdown + guide note)
        win.show_page('guides')
        app.processEvents()
        c1 = {'item_id': cape_id, 'bag': 'Wardrobe 4', 'augments': 'Pet: Acc.+20 R.Acc.+20, Pet: Atk.+20 R.Atk.+20, Pet: Haste+10'}
        c2 = {'item_id': cape_id, 'bag': 'Wardrobe 4', 'augments': 'Pet: M.Acc.+20 M.Dmg.+20, Fast Cast+10%'}
        guides.item_details.card.present({
            'item_id': cape_id, 'name': "Campestres's Cape",
            'observed': c1, 'observations': [c1, c2], 'snapshot_available': True,
            'notes': [('warning', 'Check augments or rank in game')],
        }, guides.table, transient=False, anchor_rect=anchor_mid)
        grab_with_card(guides.item_details.card, '2-guides-single.png')
        guides.item_details.card.invalidate()

        # 3. Single card on Sets (wait briefly for Sets initial read to settle so it won't invalidate)
        win.show_page('sets')
        for _ in range(40):
            app.processEvents()
            if not sets_page._busy:
                break
            import time
            time.sleep(0.05)
        card = sets_page.analyzer.card
        card.present({
            'item_id': aettir_id, 'name': 'Aettir',
            'observed': {'item_id': aettir_id, 'bag': 'Wardrobe 1', 'augments': 'Rank: 15, Accuracy+70, Mag. Evasion+50, Weapon skill damage +10%'},
            'observations': [{'item_id': aettir_id, 'bag': 'Wardrobe 1', 'augments': 'Rank: 15, Accuracy+70, Mag. Evasion+50, Weapon skill damage +10%'}],
            'snapshot_available': True,
            'notes': [('info', 'From Idle.Standard')],
        }, sets_page.grid, transient=False, anchor_rect=anchor_mid)
        grab_with_card(card, '3-sets-single.png')

        # 4. Compare on Sets — owned swap (flipped left of inspector)
        now_p = {'item_id': turms_id, 'name': 'Turms Leggings +1',
                 'observed': {'item_id': turms_id, 'bag': 'Wardrobe 8'}, 'observations': [], 'snapshot_available': True}
        swap_p = {'item_id': herc_id, 'name': 'Herculean Boots',
                  'observed': {'item_id': herc_id, 'bag': 'Wardrobe 8', 'augments': 'Attack+1, Weapon skill damage +4%, STR+10, Accuracy+6'},
                  'observations': [], 'snapshot_available': True}
        card.present_compare(now_p, swap_p, sets_page.replacement_list, transient=False,
                             anchor_rect=anchor_right, avoid_right=True)
        grab_with_card(card, '4-sets-compare-owned.png')

        # 5. Compare on Sets — planned piece (dashed border)
        plan_p = {'item_id': herc_id, 'name': 'Herculean Boots', 'observed': None, 'observations': [],
                  'snapshot_available': True,
                  'notes': [('info', "Planned — you don't own this yet. Counts its listed stats without augments.")]}
        card.present_compare(now_p, plan_p, sets_page.replacement_list, transient=False,
                             anchor_rect=anchor_right, avoid_right=True, planned=True)
        grab_with_card(card, '5-sets-compare-planned.png')

        # 6. Compare on Sets — empty current slot
        card.present_compare({'empty_slot': True, 'empty_message': 'Nothing in this slot'}, swap_p,
                             sets_page.replacement_list, transient=False, anchor_rect=anchor_right, avoid_right=True)
        grab_with_card(card, '6-sets-compare-empty.png')

        # 7. Long-name item
        card.present({
            'item_id': keff_id, 'name': "Assimilator's Keffiyeh +2",
            'observed': {'item_id': keff_id, 'bag': 'Wardrobe 3'},
            'observations': [{'item_id': keff_id, 'bag': 'Wardrobe 3'}],
            'snapshot_available': True,
            'notes': [('info', 'Tracker: +2 · Next: Need P. BLU Cards (Omen) for +3')],
        }, sets_page.grid, transient=False, anchor_rect=anchor_mid)
        grab_with_card(card, '7-long-name.png')

        # 8. No-scan state
        card.present({
            'item_id': herc_id, 'name': 'Herculean Boots',
            'observed': None, 'observations': [], 'snapshot_available': False,
        }, sets_page.grid, transient=False, anchor_rect=anchor_mid)
        grab_with_card(card, '8-no-scan.png')

        card.invalidate()
        app.quit()

    QTimer.singleShot(1800, run_shots)
    app.exec()


if __name__ == "__main__":
    moves_demo = os.environ.get("VN_MOVES_DEMO") == "1"
    main(demo=moves_demo, moves_demo=moves_demo)
