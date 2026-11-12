"""Guides' "Compare in Sets" button (D25/D47) on the bundled v2 catalog with fictional resources."""
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from tests.ui.test_guide_production_v2 import page_context  # noqa: E402
from vanadiel_nexus.core import gear_workspace as ws  # noqa: E402


def test_compare_button_follows_the_selected_row_and_hands_over_the_guide_context(qtbot, tmp_path, monkeypatch):
    from vanadiel_nexus.ui.pages.guides import GuidesPage
    ctx = page_context(tmp_path, monkeypatch)
    page = GuidesPage(ctx, workspace=ws.WorkspaceStore(tmp_path / 'workspace.json'))
    qtbot.addWidget(page)
    page.job_combo.setCurrentText('RUN')
    assert not page.compare_button.isEnabled()                 # nothing picked yet
    rows = page.table.model_.rows
    selected = next(r for r in rows if r.get('state') == 'selected' and r.get('item_id'))
    omitted = next((r for r in rows if r.get('state') != 'selected'), None)
    calls = []
    monkeypatch.setattr(page, 'window', lambda: type('W', (), {'compare_in_sets': lambda self, *a: calls.append(a)})())
    page.table.select_row(selected)
    assert page.compare_button.isEnabled()
    page.compare_button.click()
    assert calls == [('Fictional', 'RUN', selected['canonical_slot'], selected['item_id'], selected['name'])]
    if omitted is not None:
        page.table.select_row(omitted)
        assert not page.compare_button.isEnabled()


def test_row_slot_reads_keys_and_labels():
    from vanadiel_nexus.ui.pages.guides import GuidesPage
    assert GuidesPage._row_slot({'canonical_slot': 'ring1', 'slot': 'Ring 1'}) == 'ring1'
    assert GuidesPage._row_slot({'slot': 'Ear 2'}) == 'ear2'
    assert GuidesPage._row_slot({'slot': 'Unassigned'}) == ''
