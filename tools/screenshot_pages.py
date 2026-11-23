"""Renders every page of the app to PNGs using a throwaway copy of the data folder.

    py tools/screenshot_pages.py <output folder> [width] [height]

Optional environment variables:
    VN_TEXT_SCALE=0.9    text size (0.9 to 1.3), as the Settings option sets it
    VN_PAGES=sets        only these pages (comma-separated page keys)
    VN_SETS=RUN:sets.Utility.MDTTank[:head]   on the Sets page, open this job and set (and slot) first
    VN_GEAR_POPUP=1      capture the gear popup states (single, compare, long-name, no-scan)
"""
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def main():
    out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "screens")
    width = int(sys.argv[2]) if len(sys.argv) > 2 else 1280
    height = int(sys.argv[3]) if len(sys.argv) > 3 else 800
    os.makedirs(out, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="vn-shot-")
    src = os.path.join(ROOT, "data")
    for fn in ("ffxi_database.json", "inventory_snapshot.json"):
        if os.path.exists(os.path.join(src, fn)):
            shutil.copy2(os.path.join(src, fn), tmp)
    scale = float(os.environ.get("VN_TEXT_SCALE") or 1.0)
    with open(os.path.join(tmp, "settings.json"), "w") as f:
        f.write('{"setup_dismissed": true, "job_filter": "%s", "text_scale": %s}' % (os.environ.get("VN_JOB", ""),
                                                                                    scale))
    os.environ["VN_DATA_DIR"] = tmp

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from vanadiel_nexus import __version__
    from vanadiel_nexus.ui import theme
    from vanadiel_nexus.ui.context import AppContext
    from vanadiel_nexus.ui.main_window import MainWindow

    app = QApplication(sys.argv)
    from PySide6.QtGui import QFontDatabase
    from vanadiel_nexus.core import paths
    QFontDatabase.addApplicationFont(paths.resource_path('fonts', 'Cinzel.ttf'))
    ctx = AppContext(__version__)
    theme.apply(app, scale)
    win = MainWindow(ctx)
    win.resize(width, height)
    win.show()
    if os.environ.get("VN_GEAR_POPUP"):
        _capture_gear_popup(app, win, ctx, out)
        shutil.rmtree(tmp, ignore_errors=True)
        print(out)
        return

    keys = [p.key for p in win.pages]
    wanted = [k for k in os.environ.get("VN_PAGES", "").split(",") if k]
    if wanted:
        keys = [k for k in keys if k in wanted]
    sets_target = os.environ.get("VN_SETS", "").split(":")

    def open_set():
        page = next(p for p in win.pages if p.key == "sets")
        job, path = sets_target[0], sets_target[1]
        if page._read_key is None or page._read_key[2] != job:
            page.job_combo.setCurrentIndex(page.job_combo.findData(job))
            page._manual_pick()
            QTimer.singleShot(400, open_set)
            return
        if page._busy or page.read is None:
            QTimer.singleShot(200, open_set)
            return
        page._select_path(path)
        if len(sets_target) > 2:
            page.grid.select(sets_target[2])
            page._cell_clicked(sets_target[2])

    def shoot(i=0):
        if i == len(keys):
            app.quit()
            return
        win.show_page(keys[i])
        if keys[i] == "sets" and len(sets_target) > 1:
            QTimer.singleShot(1200, open_set)
        QTimer.singleShot(4000 if keys[i] == "sets" and len(sets_target) > 1 else
                          1500 if keys[i] in ("hotkeys", "sets") else 400,
                          lambda: (win.grab().save(os.path.join(out, f"{i + 1}-{keys[i]}.png")), shoot(i + 1)))

    QTimer.singleShot(500, shoot)
    app.exec()
    shutil.rmtree(tmp, ignore_errors=True)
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
    main()
