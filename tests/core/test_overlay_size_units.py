import pytest

from vanadiel_nexus.core import overlay_sizes as sizes

OLD_KEYS = {"info": "info_line_size", "player": "player_bars_scale", "parser": "parser_board_scale",
            "stats": "stats_size", "bags": "bag_size", "panel": "status_panel_size", "g13": "g13_overlay_size"}


@pytest.mark.parametrize("kind", OLD_KEYS)
def test_every_old_size_is_drawn_exactly_as_before(kind):
    for old in range(70, 151):
        assert sizes.drawn(sizes.convert({OLD_KEYS[kind]: old}), kind) == old


def test_every_old_enemy_and_skillchain_size_is_drawn_as_before():
    for shared in range(80, 151):
        for box in range(50, 151):
            new = sizes.convert({"overlay_text_size": shared, "skillchain_box_size": box})
            assert sizes.drawn(new, "target") == shared
            assert abs(sizes.drawn(new, "skillchain") - shared * box / 100) <= 1


def test_unset_sizes_follow_the_shared_size_they_used_to():
    new = sizes.convert({"overlay_text_size": 120})
    assert {kind: sizes.drawn(new, kind) for kind in sizes.KEYS} == {
        "target": 120, "skillchain": 120, "info": 120, "player": 120, "party": 100, "parser": 120,
        "stats": 100, "bags": 100, "loot": 85, "panel": 120, "g13": 120}   # loot is new: nothing to carry over


def test_conversion_happens_once_and_leaves_the_old_settings_alone():
    stored = {"skillchain_box_size": 60, "info_line_size": 70, "bag_size": 70, "stats_size": 100}
    before = dict(stored)
    new = sizes.convert(stored)
    assert stored == before and not new.keys() & before.keys()
    assert [new[sizes.KEYS[kind]] for kind in ("skillchain", "info", "bags", "stats", "target")] == [92, 100, 82, 118, 143]
    stored.update(new)
    assert sizes.convert(stored) == {}
    stored["info_line_size"] = 150   # an older app changed its own setting
    assert sizes.convert(stored) == {} and sizes.size(stored, "info") == 100


@pytest.mark.parametrize(("old", "expected"), [
    ({"party_bars_size": 80, "party_bars_look": "game"}, 80),
    ({"party_bars_size": 130, "party_bars_look": "game"}, 100),
    ({"party_bars_size": 80, "party_bars_look": "deck"}, 100),
    ({"party_bars_size": 80, "party_bars_look": "stacked"}, 100),
    ({"party_bars_size": 80, "party_bars_look": "game", "party_bars_layout": "wide"}, 100),
    ({"party_bars_size": 80, "party_bars_layout": "numbers"}, 80),
])
def test_old_party_size_only_carries_over_to_the_numbers(old, expected):
    assert sizes.size(sizes.convert(old), "party") == expected


def test_new_player_starts_at_100_and_bad_values_are_safe():
    assert all(sizes.size({}, kind) == 100 for kind in sizes.KEYS)
    key = sizes.KEYS["info"]
    assert [sizes.size({key: value}, "info") for value in (10, 900, True, "80", None)] == [60, 350, 100, 100, 100]
