"""Lupa Lua 5.1 tests for nexus_overlay/bag_view.lua (S77)."""
import json
from pathlib import Path

import pytest

OVERLAY_ROOT = Path(__file__).resolve().parents[1] / "vanadiel_nexus" / "resources" / "nexus_overlay"


def _sample_snapshot(gil=14820450, bags=None):
    if bags is None:
        bags = [
            {"id": "inventory", "label": "Inventory", "used": 48, "max": 80},   # 32 free -> green
            {"id": "satchel", "label": "Satchel", "used": 74, "max": 80},       # 6 free  -> orange
            {"id": "sack", "label": "Sack", "used": 80, "max": 80},             # 0 free  -> red
            {"id": "wardrobe", "label": "Wardrobe 1", "used": 62, "max": 80},   # 18 free -> green
        ]
    return {"gil": gil, "bags": bags}


@pytest.fixture
def bag_env():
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
    BagView = lua.execute((OVERLAY_ROOT / "bag_view.lua").read_text(encoding="utf-8"))
    lua.globals().BagView = BagView
    lua.execute("""
        view = BagView.new({
            root = root, pieces = pieces, images = images_lib, texts = texts_lib,
            themes = themes, clock = function() return now end, x = 28, y = 540,
        })
    """)
    return lua


def test_bag_view_has_zero_windower_references():
    src = (OVERLAY_ROOT / "bag_view.lua").read_text(encoding="utf-8")
    code_lines = [line for line in src.splitlines() if not line.lstrip().startswith("--")]
    assert "windower" not in "\n".join(code_lines)


def test_bag_view_idle_zero_allocation_and_skips_unchanged_redraws(bag_env):
    lua = bag_env
    lua.globals().snap = lua.table_from(_sample_snapshot(), recursive=True)
    lua.globals().opts = lua.table_from({"layout": "row", "show": "both", "orange": 10, "red": 0, "gil": True}, recursive=True)

    assert lua.eval("view:update(nil, opts)") is False
    assert lua.eval("view:update(snap, {enabled = false})") is False
    assert lua.eval("view:update(snap, {hidden = true})") is False
    assert lua.eval("view:update({bags = {}}, {gil = false})") is False
    assert lua.globals().images_created == 0
    assert lua.globals().texts_created == 0
    assert lua.eval("view.visible") is False
    assert lua.eval("view:bounds()") is None

    # First draw allocates pool and returns true
    assert lua.eval("view:update(snap, opts)") is True
    assert lua.eval("view.visible") is True
    imgs_1 = lua.globals().images_created
    txts_1 = lua.globals().texts_created
    calls_1 = lua.globals().mut_calls

    # Unchanged call does zero work
    assert lua.eval("view:update(snap, opts)") is False
    assert lua.globals().mut_calls == calls_1

    # Updating a bag count redraws and reuses existing pool objects
    lua.execute("snap.bags[1].used = 55")
    assert lua.eval("view:update(snap, opts)") is True
    assert lua.globals().images_created == imgs_1
    assert lua.globals().texts_created == txts_1
    assert "55/80 (25)" in list(lua.eval("visible_text_strings()").values())

    # Hide & destroy
    lua.execute("view:hide()")
    assert lua.eval("view.visible") is False
    assert lua.eval("view:bounds()") is None
    assert len(list(lua.eval("visible_text_strings()").values())) == 0
    lua.execute("view:destroy()")
    assert lua.globals().destroyed_count > 0


def test_bag_view_row_column_formats_and_gil_separators(bag_env):
    lua = bag_env
    lua.globals().snap = lua.table_from(_sample_snapshot(gil=1234567), recursive=True)

    # Row layout, show='both'
    lua.globals().r_opts = lua.table_from({"layout": "row", "show": "both", "gil": True}, recursive=True)
    assert lua.eval("view:update(snap, r_opts)") is True
    rb = lua.eval("view:bounds()")
    assert rb["w"] > rb["h"]
    row_strs = list(lua.eval("visible_text_strings()").values())
    assert "Inv" in row_strs and "Satc" in row_strs and "W1" in row_strs
    assert "48/80 (32)" in row_strs
    assert "74/80 (6)" in row_strs
    assert "80/80 (0)" in row_strs
    assert "1,234,567 G" in row_strs

    # Column layout, show='used'
    lua.globals().c_opts = lua.table_from({"layout": "column", "show": "used", "gil": True}, recursive=True)
    assert lua.eval("view:update(snap, c_opts)") is True
    cb = lua.eval("view:bounds()")
    assert cb["h"] > rb["h"]
    col_strs = list(lua.eval("visible_text_strings()").values())
    assert "Inventory" in col_strs and "Wardrobe 1" in col_strs
    assert "48/80" in col_strs and "80/80" in col_strs
    assert "Gil" in col_strs and "1,234,567" in col_strs

    # show='free' + gil=false
    lua.globals().f_opts = lua.table_from({"layout": "column", "show": "free", "gil": False}, recursive=True)
    assert lua.eval("view:update(snap, f_opts)") is True
    free_strs = list(lua.eval("visible_text_strings()").values())
    assert "32 free" in free_strs and "6 free" in free_strs and "0 free" in free_strs
    assert "Gil" not in free_strs and "1,234,567" not in free_strs

    # Comma formatting edge cases
    assert lua.eval("BagView.comma_int(0)") == "0"
    assert lua.eval("BagView.comma_int(999)") == "999"
    assert lua.eval("BagView.comma_int(1000)") == "1,000"
    assert lua.eval("BagView.comma_int(999999999)") == "999,999,999"


def test_bag_view_three_threshold_colors_and_box_off_and_scales(bag_env):
    lua = bag_env
    # Boundary test: orange=10, red=2
    # free=11 -> green, free=10 -> orange, free=3 -> orange, free=2 -> red, free=0 -> red
    bags = [
        {"id": "inventory", "label": "Inventory", "used": 69, "max": 80},  # 11 free -> green
        {"id": "satchel", "label": "Satchel", "used": 70, "max": 80},      # 10 free -> orange
        {"id": "sack", "label": "Sack", "used": 77, "max": 80},            # 3 free  -> orange
        {"id": "case", "label": "Case", "used": 78, "max": 80},            # 2 free  -> red
        {"id": "locker", "label": "Locker", "used": 80, "max": 80},        # 0 free  -> red
    ]
    lua.globals().snap = lua.table_from(_sample_snapshot(gil=50000, bags=bags), recursive=True)
    lua.globals().opts = lua.table_from({
        "layout": "column", "show": "used", "orange": 10, "red": 2, "gil": True, "box": False,
    }, recursive=True)

    assert lua.eval("view:update(snap, opts)") is True
    nodes = {n["txt"]: n for n in lua.eval("visible_texts()").values()}
    # Green, Orange, Red RGB checks on dark theme
    assert (nodes["69/80"]["r"], nodes["69/80"]["g"], nodes["69/80"]["b"]) == (74, 222, 128)
    assert (nodes["70/80"]["r"], nodes["70/80"]["g"], nodes["70/80"]["b"]) == (245, 158, 11)
    assert (nodes["77/80"]["r"], nodes["77/80"]["g"], nodes["77/80"]["b"]) == (245, 158, 11)
    assert (nodes["78/80"]["r"], nodes["78/80"]["g"], nodes["78/80"]["b"]) == (248, 113, 113)
    assert (nodes["80/80"]["r"], nodes["80/80"]["g"], nodes["80/80"]["b"]) == (248, 113, 113)
    # Box OFF omits panel corners and applies 2px stroke outline
    img_paths = [n["path_str"] for n in lua.eval("visible_images()").values()]
    assert not any("panel_tl.png" in p for p in img_paths)
    assert all(n["sw"] == 2 for n in nodes.values())

    # Light theme (Parchment) switches to darkened accessible green/orange/red
    lua.execute("opts.theme = 'parchment'; opts.box = true")
    assert lua.eval("view:update(snap, opts)") is True
    lnodes = {n["txt"]: n for n in lua.eval("visible_texts()").values()}
    assert (lnodes["69/80"]["r"], lnodes["69/80"]["g"], lnodes["69/80"]["b"]) == (21, 128, 61)
    assert (lnodes["70/80"]["r"], lnodes["70/80"]["g"], lnodes["70/80"]["b"]) == (180, 83, 9)
    assert (lnodes["78/80"]["r"], lnodes["78/80"]["g"], lnodes["78/80"]["b"]) == (185, 28, 28)

    # Scale 70%, 100%, 150% monotonic (both percent and multiplier)
    dims = {}
    for pct, mult in ((70, 0.7), (100, 1.0), (150, 1.5)):
        lua.globals().s_opts = lua.table_from({
            "layout": "row", "show": "both", "scale": pct, "box": True, "gil": True,
        }, recursive=True)
        assert lua.eval("view:update(snap, s_opts)") is True
        b1 = lua.eval("view:bounds()")
        f1 = max(n["font_sz"] for n in lua.eval("visible_texts()").values())

        lua.globals().m_opts = lua.table_from({
            "layout": "row", "show": "both", "scale": mult, "box": True, "gil": True, "force": True,
        }, recursive=True)
        assert lua.eval("view:update(snap, m_opts)") is True
        b2 = lua.eval("view:bounds()")
        assert (b1["w"], b1["h"]) == (b2["w"], b2["h"])
        dims[pct] = (b1["w"], b1["h"], f1)

    assert dims[70][0] < dims[100][0] < dims[150][0]
    assert dims[70][1] < dims[100][1] < dims[150][1]
    assert dims[70][2] < dims[100][2] < dims[150][2]

    # layout_bounds & set_position
    lb = lua.eval("view:layout_bounds({layout='column', show='both', scale=100, box=true, bag_count=4})")
    assert lb["w"] > 0 and lb["h"] > 0
    lua.execute("view:set_position(120, 410)")
    assert lua.eval("view:get_position()") == (120, 410)
    assert lua.eval("view:bounds().x") == 120


def test_bag_view_row_wraps_17_bags_and_matches_layout_bounds(bag_env):
    lua = bag_env
    from vanadiel_nexus.core.bag_overlay import BAGS

    bags_17 = [
        {"id": bid, "label": lbl, "used": 40 + (i % 40), "max": 80}
        for i, (bid, lbl) in enumerate(BAGS.items())
    ]
    lua.globals().snap = lua.table_from({"gil": 14820450, "bags": bags_17}, recursive=True)
    lua.globals().r_opts = lua.table_from({
        "layout": "row", "show": "both", "gil": True, "box": True, "scale": 100,
    }, recursive=True)

    assert lua.eval("view:update(snap, r_opts)") is True
    b = lua.eval("view:bounds()")
    lb = lua.eval("view:layout_bounds(r_opts)")
    assert (b["w"], b["h"]) == (lb["w"], lb["h"])
    # 17 bags wrapped ~6 per line should stay below 900px wide with uncut text (was ~1,900px on 1 line)
    assert b["w"] < 900
    # 3 wrapped lines should be taller than a single line (~30px)
    assert b["h"] >= 60

    # Verify texts span 3 distinct y rows
    ys = sorted({int(n["y"]) for n in lua.eval("visible_texts()").values()})
    assert len(ys) == 3

    # Narrow bag short labels + 'used' format fit tightly and are narrower than 'both'
    lua.globals().u_opts = lua.table_from({
        "layout": "row", "show": "used", "gil": True, "box": True, "scale": 100,
    }, recursive=True)
    assert lua.eval("view:update(snap, u_opts)") is True
    bu = lua.eval("view:bounds()")
    assert bu["w"] < b["w"]
    lbu = lua.eval("view:layout_bounds(u_opts)")
    assert (bu["w"], bu["h"]) == (lbu["w"], lbu["h"])


def test_bag_view_unknown_counts_show_dashes_in_muted_color(bag_env):
    lua = bag_env
    bags = [
        {"id": "inventory", "label": "Inventory", "used": 48, "max": 80},
        {"id": "locker", "label": "Mog Locker", "used": None, "max": 80},
    ]
    lua.globals().snap = lua.table_from({"gil": 50000, "bags": bags}, recursive=True)
    for layout in ("row", "column"):
        lua.globals().opts = lua.table_from({
            "layout": layout, "show": "both", "orange": 10, "red": 0, "gil": True, "box": True,
        }, recursive=True)
        assert lua.eval("view:update(snap, opts)") is True
        nodes = {n["txt"]: n for n in lua.eval("visible_texts()").values()}
        assert "--" in nodes
        assert "0/80" not in nodes and "0/80 (80)" not in nodes
        # Muted nexus color = (184, 199, 221) — NOT green (74, 222, 128)
        assert (nodes["--"]["r"], nodes["--"]["g"], nodes["--"]["b"]) == (184, 199, 221)

    # Once used becomes readable (even 0), it redraws as 0/80 (80) in green
    lua.execute("snap.bags[2].used = 0")
    assert lua.eval("view:update(snap, opts)") is True
    nodes = {n["txt"]: n for n in lua.eval("visible_texts()").values()}
    assert "0/80 (80)" in nodes
    assert (nodes["0/80 (80)"]["r"], nodes["0/80 (80)"]["g"], nodes["0/80 (80)"]["b"]) == (74, 222, 128)


def test_row_text_has_room_for_the_width_windows_draws(bag_env):
    # Padded bold Segoe UI widths measured with GDI+ at 96 DPI (12-25: the game cut every count short).
    measured = {"Inv": 24.5, "Sack": 33.8, "W8": 26.1, "80/80 (80)": 79.0, "13,472,083 G": 97.5}
    lua = bag_env
    lua.execute("""
        limits = {}
        local text = pieces.text
        pieces.text = function(self, x, y, value, size, rgb, bold, max_width, ...)
            limits[value] = max_width
            return text(self, x, y, value, size, rgb, bold, max_width, ...)
        end
    """)
    bags = [{"id": bid, "label": bid, "used": 80, "max": 160} for bid in ("inventory", "sack", "wardrobe8")]
    bags.append({"id": "safe", "label": "Safe", "used": 80, "max": 80})
    lua.globals().snap = lua.table_from({"gil": 13472083, "bags": bags}, recursive=True)
    lua.globals().fit_opts = lua.table_from({"layout": "row", "show": "both", "gil": True, "scale": 100})
    assert lua.eval("view:update(snap, fit_opts)") is True
    limits = dict(lua.globals().limits.items())
    for value, width in measured.items():
        if value in limits:
            assert limits[value] >= width, value
    assert {"Inv", "Sack", "W8", "13,472,083 G"} <= set(limits)
    assert limits["80/80 (0)"] >= 79.0 - 8.5


def test_column_shows_every_wardrobe_number(bag_env):
    """Found 16: all eight read "Mog Wardr…"."""
    lua = bag_env
    lua.execute("""
        limits = {}
        local text = pieces.text
        pieces.text = function(self, x, y, value, size, rgb, bold, max_width, ...)
            limits[value] = max_width
            return text(self, x, y, value, size, rgb, bold, max_width, ...)
        end
    """)
    bags = [{"id": "wardrobe" + (str(n) if n > 1 else ""), "label": f"Mog Wardrobe {n}", "used": 80, "max": 80}
            for n in range(1, 9)]
    bags.append({"id": "satchel", "label": "Mog Satchel", "used": 80, "max": 80})
    lua.globals().snap = lua.table_from({"gil": 13472083, "bags": bags}, recursive=True)
    lua.globals().opts = lua.table_from({"layout": "column", "show": "both", "gil": True, "scale": 100})
    assert lua.eval("view:update(snap, opts)") is True
    limits = dict(lua.globals().limits.items())
    for n in range(1, 9):
        assert limits[f"Wardrobe {n}"] >= 80      # bold Segoe UI at 10 points needs about 77
    assert limits["Mog Satchel"] >= 95           # Found 38: needs about 85, and the game cut it at 87
    assert lua.eval("view:bounds().w") == lua.eval("view:layout_bounds(opts).w")


@pytest.mark.parametrize("layout", ["row", "column"])
@pytest.mark.parametrize("scale", [54, 70, 77, 100, 150])
def test_dots_sit_beside_the_middle_of_the_letters(bag_env, layout, scale):
    """Found 38: the dots sat too high."""
    lua = bag_env
    lua.execute("""
        dots, words, lines = {}, {}, {}
        local text, pill, image = pieces.text, pieces.pill, pieces.image
        pieces.text = function(self, x, y, value, ...) words[value] = y; return text(self, x, y, value, ...) end
        pieces.pill = function(self, x, y, w, h, ...) dots[#dots + 1] = y + h / 2; return pill(self, x, y, w, h, ...) end
        pieces.image = function(self, x, y, w, h, rgb, alpha, ...)
            lines[#lines + 1] = {y = y, h = h, alpha = alpha}
            return image(self, x, y, w, h, rgb, alpha, ...)
        end
    """)
    lua.globals().snap = lua.table_from(
        {"gil": 5, "bags": [{"id": "satchel", "label": "Mog Satchel", "used": 63, "max": 80}]}, recursive=True)
    lua.globals().opts = lua.table_from({"layout": layout, "show": "both", "gil": True, "scale": scale, "box": False})
    assert lua.eval("view:update(snap, opts)") is True
    word = lua.eval("words['Mog Satchel'] or words['Satc']")
    middle = word + int(9.5 * scale / 100 + .5) * 1.31
    assert abs(lua.eval("dots[1]") - middle) <= .5
    if layout == "column":   # the line above Gil has a dark backing, so it shows on bright ground
        back, line = lua.eval("lines[#lines - 1]"), lua.eval("lines[#lines]")
        assert (back["h"], line["h"], line["alpha"]) == (3, 1, 230) and back["y"] == line["y"] - 1
