"""Fill from Guides dialogs (contract v1.2 §5): choices per slot, replace gate, Auto-Build ticks. Fictional gear."""
from vanadiel_nexus.core import guide_destinations as gd, guide_seeding as gs
from vanadiel_nexus.ui import guide_fill


def inv(item_id, name):
    return {'item_id': item_id, 'name': name, 'bag': 'Wardrobe', 'bag_id': 8, 'augments': '', 'count': 1}


COAT, QUIET = inv(5, 'Plainweave Coat'), inv(2, 'Quietglass Ring')
FREE = gd.MappedDestination('g:fc', 'Precast: Fast Cast', ('precast', 'FC'), 'sets.precast.FC')
TAKEN = gd.MappedDestination('g:cure', 'Midcast: Cure', ('midcast', 'Cure'), 'sets.midcast.Cure',
                             definition_id='cure')


def proposals(destination):
    rows = [gs.SlotProposal('body', 'Plainweave Coat', 5, 'owned', COAT, choice=gs.WRITE, choices=(gs.WRITE, gs.KEEP)),
            gs.SlotProposal('ring1', 'Menderglass Ring', 6, 'fallback', QUIET, 'Cure v1', choice=gs.KEEP,
                            choices=(gs.KEEP, gs.FALLBACK, gs.UNSET)),
            gs.SlotProposal('head', '', None, 'not_in_guide')]
    if not destination.occupied:
        gs.for_free_destination(rows)
    return {'label': 'Guide v2'}, ['Cure v1'], rows


def test_free_destination_fills_without_a_replace_tick(qtbot):
    dialog = guide_fill.FillFromGuideDialog('RDM', [FREE, TAKEN], proposals)
    qtbot.addWidget(dialog)
    assert dialog.picker.itemText(1) == 'midcast.Cure ← Midcast: Cure · has a set'
    assert not dialog.replace_box.isVisibleTo(dialog)
    assert dialog.apply_btn.isEnabled()
    assert dialog.table.rowCount() == 2          # a free set doesn't list slots the guide leaves out
    dialog._accept()
    assert dialog.fill.path == ('precast', 'FC') and dialog.fill.picks == [('body', COAT)]
    assert not dialog.fill.replace and dialog.fill.keep == ()


def test_occupied_destination_needs_the_replace_tick_and_keeps_chosen_slots(qtbot):
    dialog = guide_fill.FillFromGuideDialog('RDM', [FREE, TAKEN], proposals, guide_id='g:cure')
    qtbot.addWidget(dialog)
    assert dialog.current() is TAKEN and dialog.replace_box.isVisibleTo(dialog)
    assert not dialog.apply_btn.isEnabled()
    dialog.replace_box.setChecked(True)
    assert dialog.apply_btn.isEnabled()
    ring = dialog.combos['ring1']
    ring.setCurrentIndex(ring.findData(gs.FALLBACK))
    assert ring.currentText() == 'Use Quietglass Ring (fallback from Cure v1)'
    dialog._accept()
    assert dialog.fill.replace and sorted(dialog.fill.picks, key=lambda p: p[0]) == [('body', COAT), ('ring1', QUIET)]
    assert dialog.fill.keep == ('head',)


def test_wishlist_box_only_counts_with_leave_unset(qtbot):
    dialog = guide_fill.FillFromGuideDialog('RDM', [TAKEN], proposals)
    qtbot.addWidget(dialog)
    box = dialog.wish_boxes['ring1']
    assert not box.isEnabled()
    ring = dialog.combos['ring1']
    ring.setCurrentIndex(ring.findData(gs.UNSET))
    assert box.isEnabled()
    box.setChecked(True)
    dialog.replace_box.setChecked(True)
    dialog._accept()
    assert dialog.wishlist == [('ring1', 'Menderglass Ring', 6)]


def test_auto_build_counts_ticked_sets_and_returns_their_fills(qtbot):
    rows = [gd.AutoBuildRow(FREE, {}, proposals(FREE)[2], True, '', 1),
            gd.AutoBuildRow(TAKEN, {}, proposals(TAKEN)[2], False, 'Has a set · tick to replace it', 1)]
    dialog = guide_fill.AutoBuildDialog('RDM', rows)
    qtbot.addWidget(dialog)
    assert dialog.apply_btn.text() == 'Review and apply 1 set…'
    dialog.boxes[1].setChecked(True)
    assert dialog.apply_btn.text() == 'Review and apply 2 sets…'
    assert 'replace a set you already have' in dialog.apply_btn.toolTip()
    dialog._accept()
    assert [(f.path, f.replace) for f in dialog.fills] == [(('precast', 'FC'), False), (('midcast', 'Cure'), True)]


def test_add_to_wishlist_adds_each_piece_once():
    db = {'wishlist': []}
    assert gd.add_to_wishlist(db, 'RDM', 'g:cure', [('ring1', 'Menderglass Ring', 6)]) == 1
    assert gd.add_to_wishlist(db, 'RDM', 'g:cure', [('ring1', 'Menderglass Ring', 6)]) == 0
    assert db['wishlist'][0]['id'] == 'guide-RDM-g:cure-6'


def test_preview_values_read_as_plain_names():
    # Live check (c) 2026-11-22: the Fill preview showed GearSwap code ('Fotia Gorget', {ref = 'x'}, x = {...}).
    record = r"""{label = 'Added by Vana\'diel Nexus', name = 'Swiftspell Hood', augments = {'MP+10', '"Fast Cast"+3'}}"""
    assert guide_fill.record_plain(record) == 'Swiftspell Hood (MP+10, "Fast Cast"+3)'
    assert guide_fill.value_plain("'Plainweave Coat'") == 'Plainweave Coat'
    assert guide_fill.value_plain(r"'Hunter\'s Ring'") == "Hunter's Ring"
    assert guide_fill.value_plain("{ref = 'swiftHood'}", {'swiftHood': record}) == \
        'Swiftspell Hood (MP+10, "Fast Cast"+3), exact copy'
    assert guide_fill.value_plain("{ref = 'other'}") == 'the saved copy "other"'
    assert guide_fill.value_plain('empty') == 'empty'


def test_confirm_fill_keeps_apply_in_view_for_many_sets(qtbot):
    # Live check (d) 2026-11-22: 30 sets in a message box grew past the screen and hid Yes/No.
    from PySide6.QtCore import QPoint
    sections = [(f'New set s{i} · 10 pieces', [f'Slot {j}: Item {j}' for j in range(10)]) for i in range(30)]
    dialog = guide_fill.ConfirmFillDialog('Apply 30 sets?', '30 new sets', sections, 'Backups are kept.',
                                          'Apply 30 sets')
    qtbot.addWidget(dialog)
    dialog.show()
    assert dialog.height() <= dialog.screen().availableGeometry().height()
    assert dialog.tree.topLevelItemCount() == 30 and not dialog.tree.topLevelItem(0).isExpanded()
    assert dialog.tree.topLevelItem(0).childCount() == 10
    bottom = dialog.apply_btn.mapTo(dialog, QPoint(0, dialog.apply_btn.height())).y()
    assert dialog.apply_btn.isVisible() and bottom <= dialog.height()
    assert dialog.apply_btn.text() == 'Apply 30 sets' and dialog.cancel_btn.isDefault()


def test_confirm_fill_opens_a_short_list(qtbot):
    dialog = guide_fill.ConfirmFillDialog('Apply 1 set?', '1 new set', [('New set a · 2 pieces', ['Head: H', 'Body: B'])],
                                          'Backups are kept.')
    qtbot.addWidget(dialog)
    assert dialog.tree.topLevelItem(0).isExpanded()


def test_clicking_a_set_name_opens_and_closes_it(qtbot):
    # Live check (d) 2026-11-22: The owner wanted the name to open the row, not only the arrow.
    dialog = guide_fill.ConfirmFillDialog('t', 's', [(f'New set s{i}', ['Head: H']) for i in range(5)], 'f')
    qtbot.addWidget(dialog)
    top = dialog.tree.topLevelItem(0)
    assert not top.isExpanded()
    dialog.tree.itemClicked.emit(top, 0)
    assert top.isExpanded()
    dialog.tree.itemClicked.emit(top, 0)
    assert not top.isExpanded()
    dialog.tree.itemClicked.emit(top.child(0), 0)   # a piece line does nothing


def test_auto_build_reviews_an_empty_set_alongside_a_guide_fill(qtbot):
    town = gd.MappedDestination('', '', ('idle', 'Town'), 'sets.idle.Town')
    rows = [gd.AutoBuildRow(FREE, {}, proposals(FREE)[2], True, '', 1),
            gd.AutoBuildRow(town, {}, [], False, 'Add gear on the Sets page', empty=True)]
    dialog = guide_fill.AutoBuildDialog('RDM', rows)
    qtbot.addWidget(dialog)
    assert dialog.table.item(1, 2).text() == 'Create empty set'
    assert dialog.boxes[1].isEnabled() and not dialog.boxes[1].isChecked()
    dialog.boxes[1].setChecked(True)
    assert dialog.apply_btn.text() == 'Review and apply 2 sets…'
    dialog._accept()
    assert [(f.path, f.empty) for f in dialog.fills] == [(FREE.path, False), (town.path, True)]
