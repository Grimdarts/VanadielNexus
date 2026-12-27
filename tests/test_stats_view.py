"""Lupa Lua 5.1 tests for nexus_overlay/stats_view.lua (S76)."""
import json
from pathlib import Path

import pytest

OVERLAY_ROOT = Path(__file__).resolve().parents[1] / "vanadiel_nexus" / "resources" / "nexus_overlay"

SPEC_STATS_BY_GROUP = {
    "offense": [
        "acc_main", "acc_sub", "acc_ranged", "att_main", "att_sub", "att_ranged",
        "double_attack", "triple_attack", "quad_attack", "crit_rate", "crit_damage",
        "ws_damage", "subtle_blow",
    ],
    "tempo": [
        "haste_total", "haste_gear", "haste_magic", "haste_ja", "dual_wield",
        "dw_needed", "martial_arts", "store_tp", "tp_per_hit", "hits_to_ws",
        "snapshot", "rapid_shot",
    ],
    "defense": [
        "defense", "evasion", "magic_evasion", "dt", "pdt", "mdt", "bdt", "enmity",
    ],
    "magic": [
        "magic_accuracy", "magic_attack", "magic_damage", "magic_burst",
        "fast_cast", "quick_cast", "cure_potency", "spell_interruption",
    ],
    "upkeep": ["regen", "refresh"],
    "pet": ["pet_acc", "pet_att", "pet_haste", "pet_dt", "pet_regen"],
}


def _sample_snapshot(partial=False):
    return {
        "job": "NIN",
        "sub": "WAR",
        "partial": partial,
        "stats": {
            "acc_main": {"value": 1284, "source": "game"},
            "acc_sub": {"value": None, "source": "game"},
            "att_main": {"value": 1460, "source": "game"},
            "haste_total": {"value": 68, "cap": 80, "source": "est", "capped": False},
            "haste_gear": {"value": 25, "cap": 25, "source": "gear", "capped": True},
            "dw_needed": {"value": 11, "source": "est", "capped": False},
            "store_tp": {"value": 58, "source": "gear"},
            "ws_damage": {"value": 42, "source": "gear"},
            "defense": {"value": 1142, "source": "game"},
            "dt": {"value": -50, "cap": -50, "source": "gear", "capped": True},
            "evasion": {"value": 1210, "source": "game"},
            "hits_to_ws": {"value": 7.5, "source": "est"},
            "regen": {"value": 0, "source": "gear"},
        },
    }


def _sample_cells():
    # 3x4 grid with an intentional empty cell at (col=3, row=2)
    return [
        {"id": "acc_main", "col": 1, "row": 1},
        {"id": "haste_total", "col": 2, "row": 1},
        {"id": "defense", "col": 3, "row": 1},
        {"id": "att_main", "col": 1, "row": 2},
        {"id": "haste_gear", "col": 2, "row": 2},
        # (col=3, row=2) intentionally left empty
        {"id": "acc_sub", "col": 1, "row": 3},
        {"id": "dw_needed", "col": 2, "row": 3},
        {"id": "dt", "col": 3, "row": 3},
        {"id": "ws_damage", "col": 1, "row": 4},
        {"id": "store_tp", "col": 2, "row": 4},
        {"id": "evasion", "col": 3, "row": 4},
    ]


@pytest.fixture
def stats_env():
    lupa = pytest.importorskip("lupa.lua51")
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    pieces = lua.execute((OVERLAY_ROOT / "pieces.lua").read_text(encoding="utf-8"))
    themes_raw = json.loads((OVERLAY_ROOT / "themes.json").read_text(encoding="utf-8"))
    themes_lua = lua.table()
    for key, tok in themes_raw.items():
        tbl = lua.table_from(tok, recursive=True)
        for col in ("panel", "header", "edge", "text", "muted", "outline", "track"):
            tbl[col] = pieces.color(tok[col])
        themes_lua[key] = tbl

    lua.globals().windower = None
    lua.globals().pieces = pieces
    lua.globals().themes = themes_lua
    lua.globals().root = OVERLAY_ROOT.as_posix() + "/"
    lua.execute("""
        now = 100
        images_created, texts_created, destroyed_count, mut_calls = 0, 0, 0, 0
        image_nodes, text_nodes = {}, {}
        local function make_node(kind)
            local obj = {
                kind=kind, shown=false, x=0, y=0, w=0, h=0, txt='',
                r=255, g=255, b=255, a=255, path_str='', sw=1, sa=220, is_bold=false, font_sz=10,
            }
            function obj:pos(x, y) self.x, self.y = x, y; mut_calls = mut_calls + 1 end
            function obj:size(a, b)
                mut_calls = mut_calls + 1
                if self.kind == 'image' then self.w, self.h = a, b else self.font_sz = a end
            end
            function obj:color(r, g, b) self.r, self.g, self.b = r, g, b; mut_calls = mut_calls + 1 end
            function obj:alpha(a) self.a = a; mut_calls = mut_calls + 1 end
            function obj:path(p) self.path_str = p; mut_calls = mut_calls + 1 end
            function obj:text(t) self.txt = t; mut_calls = mut_calls + 1 end
            function obj:font(f) self.font_name = f; mut_calls = mut_calls + 1 end
            function obj:bold(b) self.is_bold = b; mut_calls = mut_calls + 1 end
            function obj:italic(i) self.is_italic = i end
            function obj:stroke_width(w) self.sw = w; mut_calls = mut_calls + 1 end
            function obj:stroke_color(r, g, b) self.sr, self.sg, self.sb = r, g, b; mut_calls = mut_calls + 1 end
            function obj:stroke_alpha(a) self.sa = a; mut_calls = mut_calls + 1 end
            function obj:extents() return #self.txt * (self.font_sz * 0.62), self.font_sz * 1.4 end
            function obj:show() self.shown = true; mut_calls = mut_calls + 1 end
            function obj:hide() self.shown = false; mut_calls = mut_calls + 1 end
            function obj:destroy() self.shown = false; destroyed_count = destroyed_count + 1 end
            if kind == 'image' then
                images_created = images_created + 1
                image_nodes[#image_nodes + 1] = obj
            else
                texts_created = texts_created + 1
                text_nodes[#text_nodes + 1] = obj
            end
            return obj
        end
        images_lib = {new = function() return make_node('image') end}
        texts_lib = {new = function() return make_node('text') end}
        function visible_texts()
            local out = {}
            for _, n in ipairs(text_nodes) do
                if n.shown and n.txt ~= '' then out[#out + 1] = n end
            end
            return out
        end
        function visible_text_strings()
            local out = {}
            for _, n in ipairs(text_nodes) do
                if n.shown and n.txt ~= '' then out[#out + 1] = n.txt end
            end
            return out
        end
        function visible_images()
            local out = {}
            for _, n in ipairs(image_nodes) do
                if n.shown then out[#out + 1] = n end
            end
            return out
        end
    """)
    StatsView = lua.execute((OVERLAY_ROOT / "stats_view.lua").read_text(encoding="utf-8"))
    lua.globals().StatsView = StatsView
    lua.execute("""
        view = StatsView.new({
            root = root, pieces = pieces, images = images_lib, texts = texts_lib,
            themes = themes, clock = function() return now end, x = 40, y = 180,
        })
    """)
    return lua


def test_stats_view_has_zero_windower_references():
    src = (OVERLAY_ROOT / "stats_view.lua").read_text(encoding="utf-8")
    code_lines = [line for line in src.splitlines() if not line.lstrip().startswith("--")]
    assert "windower" not in "\n".join(code_lines)


def test_stats_view_covers_all_48_spec_stat_ids(stats_env):
    lua = stats_env
    meta = lua.globals().StatsView.STAT_META
    total = 0
    for group, ids in SPEC_STATS_BY_GROUP.items():
        for stat_id in ids:
            entry = meta[stat_id]
            assert entry is not None, f"Missing stat id: {stat_id}"
            assert entry["group"] == group
            assert entry["short"] and entry["full"]
            total += 1
    assert total == 48


def test_stats_view_idle_allocates_nothing_and_skips_unchanged_redraws(stats_env):
    lua = stats_env
    lua.globals().snap = lua.table_from(_sample_snapshot(), recursive=True)
    lua.globals().opts = lua.table_from({
        "style": "plain", "columns": 3, "rows": 4, "cells": _sample_cells(), "box": False,
    }, recursive=True)

    # Disabled / hidden / nil snapshot does nothing and allocates zero objects
    assert lua.eval("view:update(nil, opts)") is False
    assert lua.eval("view:update(snap, {enabled = false, cells = opts.cells})") is False
    assert lua.eval("view:update(snap, {hidden = true, cells = opts.cells})") is False
    assert lua.globals().images_created == 0
    assert lua.globals().texts_created == 0
    assert lua.eval("view.visible") is False
    assert lua.eval("view:bounds()") is None

    # First real draw returns true
    assert lua.eval("view:update(snap, opts)") is True
    assert lua.eval("view.visible") is True
    img_count_1 = lua.globals().images_created
    txt_count_1 = lua.globals().texts_created
    calls_after_1 = lua.globals().mut_calls

    # Identical update returns false and makes zero mutations
    assert lua.eval("view:update(snap, opts)") is False
    assert lua.globals().mut_calls == calls_after_1

    # force=true redraws while reusing pooled objects
    lua.execute("opts.force = true")
    assert lua.eval("view:update(snap, opts)") is True
    assert lua.globals().images_created == img_count_1
    assert lua.globals().texts_created == txt_count_1
    lua.execute("opts.force = false")

    # Changing a stat value redraws and reuses existing pool objects
    lua.execute("snap.stats.acc_main.value = 1310")
    assert lua.eval("view:update(snap, opts)") is True
    assert lua.globals().images_created == img_count_1
    assert lua.globals().texts_created == txt_count_1
    assert "1310" in list(lua.eval("visible_text_strings()").values())

    # Hide & destroy lifecycle
    lua.execute("view:hide()")
    assert lua.eval("view.visible") is False
    assert lua.eval("view:bounds()") is None
    assert len(list(lua.eval("visible_text_strings()").values())) == 0
    lua.execute("view:destroy()")
    assert lua.globals().destroyed_count > 0


def test_stats_view_all_five_styles_empty_cells_and_box_off_contrast(stats_env):
    lua = stats_env
    lua.globals().snap = lua.table_from(_sample_snapshot(), recursive=True)
    cells = _sample_cells()

    # Plain default (box=false): 11 cells * 2 texts = 22 texts, 0 panel corners, 2px stroke outline
    lua.globals().opts = lua.table_from({"style": "plain", "columns": 3, "rows": 4, "cells": cells}, recursive=True)
    assert lua.eval("view:update(snap, opts)") is True
    texts = list(lua.eval("visible_texts()").values())
    assert len(texts) == 22  # 11 occupied cells, 1 empty cell draws nothing
    assert all(n["sw"] == 2 for n in texts)
    img_paths = [n["path_str"] for n in lua.eval("visible_images()").values()]
    assert not any("panel_tl.png" in p for p in img_paths)

    # Box ON adds panel corners
    lua.execute("opts.box = true")
    assert lua.eval("view:update(snap, opts)") is True
    img_paths = [n["path_str"] for n in lua.eval("visible_images()").values()]
    assert any("panel_tl.png" in p for p in img_paths)

    # Pills, Cards, Bars, Strip all render cleanly
    for style in ("pills", "cards", "bars", "strip"):
        lua.globals().s_opts = lua.table_from({
            "style": style, "columns": 3, "rows": 4, "cells": cells, "box": False,
        }, recursive=True)
        assert lua.eval("view:update(snap, s_opts)") is True
        bounds = lua.eval("view:bounds()")
        layout_b = lua.eval("view:layout_bounds(s_opts)")
        assert (bounds["w"], bounds["h"]) == (layout_b["w"], layout_b["h"])
        strs = list(lua.eval("visible_text_strings()").values())
        assert "1284" in strs
        assert "~68%" in strs
        assert "--" in strs
        assert "-50%" in strs
        # Must draw images (pills/cards/bars/strip rows)
        assert len(list(lua.eval("visible_images()").values())) > 0

    # Bars style draws capped bar (pill track+fill) for haste_total and a hairline for capless acc_main
    lua.globals().b_opts = lua.table_from({
        "style": "bars", "columns": 2, "rows": 1,
        "cells": [{"id": "acc_main", "col": 1, "row": 1}, {"id": "haste_total", "col": 2, "row": 1}],
        "box": True,
    }, recursive=True)
    assert lua.eval("view:update(snap, b_opts)") is True
    bar_imgs = list(lua.eval("visible_images()").values())
    assert any("cap_tl.png" in n["path_str"] for n in bar_imgs)


def test_stats_view_group_colors_cap_color_labels_estimates_unknowns_and_partial(stats_env):
    lua = stats_env
    lua.globals().snap = lua.table_from(_sample_snapshot(partial=True), recursive=True)
    lua.globals().opts = lua.table_from({
        "style": "plain",
        "columns": 2,
        "rows": 3,
        "labels": "full",
        "colors": {
            "offense": [250, 100, 50],
            "tempo": "#10c0e0",
            "defense": [80, 140, 255],
        },
        "cap_color": [255, 220, 40],
        "cells": [
            ["acc_main", 1, 1],      # tuple cell format also supported
            ["haste_gear", 2, 1],    # capped = true -> cap_color
            ["acc_sub", 1, 2],       # value = nil -> '--' (never 0)
            ["hits_to_ws", 2, 2],    # decimal estimate -> '~7.5'
            ["regen", 1, 3],         # real zero -> '0' (not '--')
            ["dt", 2, 3],            # capped negative -> '-50%' in cap_color
        ],
    }, recursive=True)

    assert lua.eval("view:update(snap, opts)") is True
    nodes = list(lua.eval("visible_texts()").values())
    by_text = {n["txt"]: n for n in nodes}

    # Full labels
    assert "Accuracy" in by_text
    assert "Gear Haste" in by_text
    assert "Off-Hand Acc" in by_text
    assert "Hits to WS" in by_text
    assert "Damage Taken" in by_text

    # Group colors applied (RGB table and hex string)
    assert (by_text["Accuracy"]["r"], by_text["Accuracy"]["g"], by_text["Accuracy"]["b"]) == (250, 100, 50)
    assert (by_text["Gear Haste"]["r"], by_text["Gear Haste"]["g"], by_text["Gear Haste"]["b"]) == (16, 192, 224)

    # Capped values use cap_color
    assert (by_text["25%"]["r"], by_text["25%"]["g"], by_text["25%"]["b"]) == (255, 220, 40)
    assert (by_text["-50%"]["r"], by_text["-50%"]["g"], by_text["-50%"]["b"]) == (255, 220, 40)

    # Estimate prefix, unknown '--', real zero '0', and partial badge
    assert "~7.5" in by_text
    assert "--" in by_text
    assert "0" in by_text
    assert "~partial" in by_text

    h_with_partial = lua.eval("view:bounds().h")
    lua.execute("snap.partial = false")
    assert lua.eval("view:update(snap, opts)") is True
    assert "~partial" not in list(lua.eval("visible_text_strings()").values())
    assert lua.eval("view:bounds().h") < h_with_partial

    # Short labels switch
    lua.execute("opts.labels = 'short'")
    assert lua.eval("view:update(snap, opts)") is True
    short_strs = list(lua.eval("visible_text_strings()").values())
    assert "Acc" in short_strs and "G.Haste" in short_strs and "DT" in short_strs


def test_stats_view_scales_sharply_at_70_100_150_and_tracks_position(stats_env):
    lua = stats_env
    lua.globals().snap = lua.table_from(_sample_snapshot(), recursive=True)
    cells = _sample_cells()

    dims = {}
    for pct, mult in ((70, 0.7), (100, 1.0), (150, 1.5)):
        lua.globals().o_pct = lua.table_from({
            "style": "bars", "columns": 3, "rows": 4, "cells": cells, "scale": pct, "box": True,
        }, recursive=True)
        assert lua.eval("view:update(snap, o_pct)") is True
        b_pct = lua.eval("view:bounds()")
        f_pct = max(n["font_sz"] for n in lua.eval("visible_texts()").values())

        lua.globals().o_mult = lua.table_from({
            "style": "bars", "columns": 3, "rows": 4, "cells": cells, "scale": mult, "box": True, "force": True,
        }, recursive=True)
        assert lua.eval("view:update(snap, o_mult)") is True
        b_mult = lua.eval("view:bounds()")
        assert (b_pct["w"], b_pct["h"]) == (b_mult["w"], b_mult["h"])
        dims[pct] = (b_pct["w"], b_pct["h"], f_pct)

    assert dims[70][0] < dims[100][0] < dims[150][0]
    assert dims[70][1] < dims[100][1] < dims[150][1]
    assert dims[70][2] < dims[100][2] < dims[150][2]

    # Position moves cleanly
    lua.execute("view:set_position(210, 340)")
    assert lua.eval("view:get_position()") == (210, 340)
    assert lua.eval("view:bounds().x") == 210
    assert lua.eval("view:bounds().y") == 340


def test_stats_view_cards_fit_each_column_stably_and_trim_size(stats_env):
    lua = stats_env
    lua.globals().snap = lua.table_from(_sample_snapshot(), recursive=True)
    cells = _sample_cells()

    # Slimmer cards fit per column and are substantially narrower than the old 296px fixed grid
    lua.globals().c_opts = lua.table_from({
        "style": "cards", "columns": 3, "rows": 4, "cells": cells, "labels": "short", "scale": 100, "box": False,
    }, recursive=True)
    assert lua.eval("view:update(snap, c_opts)") is True
    b1 = lua.eval("view:bounds()")
    lb1 = lua.eval("view:layout_bounds(c_opts)")
    assert (b1["w"], b1["h"]) == (lb1["w"], lb1["h"])
    assert b1["w"] < 220  # was 296px with fixed 92px columns
    assert b1["h"] < 145  # was 159px with 34px rows

    # Changing combat numbers must NOT change card widths
    lua.execute("snap.stats.acc_main.value = 9; snap.stats.haste_total.value = 5; snap.stats.defense.value = 12")
    assert lua.eval("view:update(snap, c_opts)") is True
    b2 = lua.eval("view:bounds()")
    assert (b2["w"], b2["h"]) == (b1["w"], b1["h"])

    # Columns with narrower stats are narrower than columns with wider stats
    lua.globals().narrow_opts = lua.table_from({
        "style": "cards", "columns": 1, "rows": 1,
        "cells": [{"id": "dt", "col": 1, "row": 1}], "labels": "short", "scale": 100, "box": False,
    }, recursive=True)
    lua.globals().wide_opts = lua.table_from({
        "style": "cards", "columns": 1, "rows": 1,
        "cells": [{"id": "haste_magic", "col": 1, "row": 1}], "labels": "full", "scale": 100, "box": False,
    }, recursive=True)
    assert lua.eval("view:layout_bounds(narrow_opts).w") < lua.eval("view:layout_bounds(wide_opts).w")

    # Widest font (Georgia) expands column widths cleanly so nothing clips
    lua.globals().geo_opts = lua.table_from({
        "style": "cards", "columns": 3, "rows": 4, "cells": cells,
        "labels": "full", "scale": 100, "box": False, "font": "Georgia",
    }, recursive=True)
    lua.globals().seg_opts = lua.table_from({
        "style": "cards", "columns": 3, "rows": 4, "cells": cells,
        "labels": "full", "scale": 100, "box": False, "font": "Segoe UI",
    }, recursive=True)
    assert lua.eval("view:layout_bounds(geo_opts).w") > lua.eval("view:layout_bounds(seg_opts).w")


def test_stats_view_bars_fill_negative_reductions_and_keep_increases_empty(stats_env):
    lua = stats_env
    # Reduction stats arrive with negative value and positive cap (-50 / 50 for DT, -102 / 102 for SIRD)
    lua.globals().snap = lua.table_from({
        "job": "PLD", "sub": "WAR", "partial": False,
        "stats": {
            "dt": {"value": -50, "cap": 50, "source": "gear"},
            "pdt": {"value": -25, "cap": 50, "source": "gear"},
            "mdt": {"value": 10, "cap": 50, "source": "gear"},
            "spell_interruption": {"value": -102, "cap": 102, "source": "gear"},
        },
    }, recursive=True)

    def bar_fill_widths(stat_id):
        lua.globals().o = lua.table_from({
            "style": "bars", "columns": 1, "rows": 1,
            "cells": [{"id": stat_id, "col": 1, "row": 1}], "box": True, "force": True,
        }, recursive=True)
        assert lua.eval("view:update(snap, o)") is True
        # Bar fills use cap_tl/mid/tr or fill.png colored with group/cap color at y > 15
        imgs = [n for n in lua.eval("visible_images()").values() if n["y"] >= 180 + 18]
        # Track + fill pills each draw corner/mid rects; find max width of non-track colored fills
        track_rgb = (53, 68, 92)
        panel_rgb = (17, 25, 41)
        edge_rgb = (39, 204, 226)
        fill_nodes = [
            n for n in imgs
            if (n["r"], n["g"], n["b"]) not in (track_rgb, panel_rgb, edge_rgb) and n["w"] > 0
        ]
        return max((n["w"] for n in fill_nodes), default=0)

    w_dt_full = bar_fill_widths("dt")
    w_pdt_half = bar_fill_widths("pdt")
    w_mdt_inc = bar_fill_widths("mdt")
    w_sird_full = bar_fill_widths("spell_interruption")

    assert w_dt_full > 40
    assert 10 < w_pdt_half < w_dt_full
    assert w_mdt_inc == 0
    assert w_sird_full == w_dt_full

    # Also verify cap color is used for -50 with positive cap 50 and -102 with positive cap 102
    lua.globals().cap_opts = lua.table_from({
        "style": "bars", "columns": 2, "rows": 1,
        "cells": [{"id": "dt", "col": 1, "row": 1}, {"id": "spell_interruption", "col": 2, "row": 1}],
        "cap_color": [255, 220, 40], "force": True,
    }, recursive=True)
    assert lua.eval("view:update(snap, cap_opts)") is True
    by_txt = {n["txt"]: n for n in lua.eval("visible_texts()").values()}
    assert (by_txt["-50%"]["r"], by_txt["-50%"]["g"], by_txt["-50%"]["b"]) == (255, 220, 40)
    assert (by_txt["-102%"]["r"], by_txt["-102%"]["g"], by_txt["-102%"]["b"]) == (255, 220, 40)


def test_cards_leave_room_for_long_real_values(stats_env):
    """Found 17: "~17.58%" and "DW Need" were cut on Cards."""
    lua = stats_env
    lua.globals().opts = lua.table_from({
        "style": "cards", "columns": 1, "rows": 1, "cells": [{"id": "haste_total", "col": 1, "row": 1}],
        "labels": "short", "scale": 100, "box": False}, recursive=True)
    # "~68.75%" in bold Segoe UI at 11 points is 60 wide with Windower's own blank ends
    assert lua.eval("view:layout_bounds(opts).w") >= 62
