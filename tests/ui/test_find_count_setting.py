"""S51: the Find results setting sits under "Find items in chat" and saves the player's count."""
from tests.ui.test_layout import ctx, win  # noqa: F401 (pytest fixtures)
from vanadiel_nexus.ui.pages.addons import AddonsPage


def test_find_results_spinbox_defaults_to_8_and_saves(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    spin = page._find_count
    assert spin.accessibleName() == "Find results to show"
    assert (spin.minimum(), spin.maximum(), spin.value()) == (3, 20, 8)
    spin.setValue(14)
    assert ctx.settings.get("find_result_count") == 14
