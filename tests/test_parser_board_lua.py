"""Lupa Lua 5.1 tests for nexus_overlay/parser_board.lua (P26 in-game board)."""
import json
from pathlib import Path

import pytest

OVERLAY_ROOT = Path(__file__).resolve().parents[1] / "vanadiel_nexus" / "resources" / "nexus_overlay"


def _sample_snapshot(mode="running", players=None, active_seconds=374, run_id=1):
    if players is None:
        players = [
            {
                "id": 10, "name": "Smalls", "total_damage": 2283580, "dps": 6106,
                "hits": 412, "misses": 19, "crits": 98, "melee_rounds": 184,
                "damage": {
                    "melee": 568220, "ranged": 0, "weapon_skills": 1382400,
                    "spells": 0, "abilities": 48300, "skillchains": 284660, "magic_bursts": 0,
                },
                "abilities": {
                    "weapon_skills": [{"id": 42, "count": 36, "total": 1094400, "average": 30400, "min": 18410, "max": 44980}],
                    "spells": [],
                },
            },
            {
                "id": 11, "name": "Tiny", "total_damage": 1540865, "dps": 4120,
                "hits": 340, "misses": 21, "crits": 62, "melee_rounds": 170,
                "damage": {
                    "melee": 380000, "ranged": 220000, "weapon_skills": 740865,
                    "spells": 0, "abilities": 40000, "skillchains": 160000, "magic_bursts": 0,
                },
                "abilities": {
                    "weapon_skills": [{"id": 216, "count": 24, "total": 740865, "average": 30869, "min": 20000, "max": 41000}],
                    "spells": [],
                },
            },
            {
                "id": 12, "name": "Aelira", "total_damage": 1103005, "dps": 2949,
                "hits": 51, "misses": 1, "crits": 6, "melee_rounds": 0,
                "damage": {
                    "melee": 0, "ranged": 0, "weapon_skills": 0,
                    "spells": 380005, "abilities": 0, "skillchains": 0, "magic_bursts": 723000,
                },
                "abilities": {
                    "weapon_skills": [],
                    "spells": [{"id": 168, "count": 14, "total": 492800, "average": 35200, "min": 24100, "max": 52400}],
                },
            },
            {
                "id": 13, "name": "Valaineral", "total_damage": 371360, "dps": 993,
                "hits": 160, "misses": 15, "crits": 18, "melee_rounds": 121,
                "damage": {
                    "melee": 210000, "ranged": 0, "weapon_skills": 141360,
                    "spells": 0, "abilities": 20000, "skillchains": 0, "magic_bursts": 0,
                },
                "abilities": {
                    "weapon_skills": [{"id": 34, "count": 14, "total": 141360, "average": 10097, "min": 7200, "max": 13800}],
                    "spells": [],
                },
            },
            {
                "id": 14, "name": "Sylvie", "total_damage": 149650, "dps": 400,
                "hits": 62, "misses": 8, "crits": 4, "melee_rounds": 58,
                "damage": {
                    "melee": 95000, "ranged": 0, "weapon_skills": 54650,
                    "spells": 0, "abilities": 0, "skillchains": 0, "magic_bursts": 0,
                },
                "abilities": {"weapon_skills": [], "spells": []},
            },
            {
                "id": 15, "name": "Koru-Moru", "total_damage": 94220, "dps": 252,
                "hits": 46, "misses": 4, "crits": 2, "melee_rounds": 46,
                "damage": {
                    "melee": 54220, "ranged": 0, "weapon_skills": 0,
                    "spells": 40000, "abilities": 0, "skillchains": 0, "magic_bursts": 0,
                },
                "abilities": {"weapon_skills": [], "spells": []},
            },
        ]
    return {
        "version": 1, "run_id": run_id, "mode": mode, "state": mode,
        "active_seconds": active_seconds, "players": players,
    }


@pytest.fixture
def board_env():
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

    lua.globals().pieces = pieces
    lua.globals().themes = themes_lua
    lua.globals().root = OVERLAY_ROOT.as_posix() + "/"
    lua.execute("""
        now = 100
        images_created, texts_created, destroyed_count = 0, 0, 0
        image_nodes, text_nodes = {}, {}
        local function make_node(kind)
            local obj = {
                kind=kind, shown=false, x=0, y=0, w=0, h=0, txt='',
                r=255, g=255, b=255, a=255, path_str='', sw=1, sa=220, is_bold=false, font_sz=10,
            }
            function obj:pos(x, y) self.x, self.y = x, y end
            function obj:size(a, b)
                if self.kind == 'image' then self.w, self.h = a, b else self.font_sz = a end
            end
            function obj:color(r, g, b) self.r, self.g, self.b = r, g, b end
            function obj:alpha(a) self.a = a end
            function obj:path(p) self.path_str = p end
            function obj:text(t) self.txt = t end
            function obj:font(f) self.font_name = f end
            function obj:bold(b) self.is_bold = b end
            function obj:italic(i) self.is_italic = i end
            function obj:stroke_width(w) self.sw = w end
            function obj:stroke_color(r, g, b) self.sr, self.sg, self.sb = r, g, b end
            function obj:stroke_alpha(a) self.sa = a end
            function obj:extents() return #self.txt * (self.font_sz * 0.62), self.font_sz * 1.4 end
            function obj:show() self.shown = true end
            function obj:hide() self.shown = false end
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
        resources = {
            weapon_skills = {[42]={en='Savage Blade'}, [216]={en='Leaden Salute'}, [34]={en='Uriel Blade'}},
            spells = {[168]={en='Thunder VI'}},
        }
        function visible_texts()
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
    Board = lua.execute((OVERLAY_ROOT / "parser_board.lua").read_text(encoding="utf-8"))
    lua.globals().Board = Board
    lua.execute("""
        board = Board.new({
            root = root, pieces = pieces, images = images_lib, texts = texts_lib,
            themes = themes, clock = function() return now end, resources = resources,
            x = 32, y = 120,
        })
    """)
    return lua


def test_board_does_nothing_when_hidden_or_disabled_on_alts(board_env):
    lua = board_env
    disabled_snap = lua.table_from(_sample_snapshot(mode="disabled"), recursive=True)
    lua.globals().snap = disabled_snap

    assert lua.eval("board:update(snap, {enabled = true})") is False
    assert lua.eval("board:update(nil, {enabled = true})") is False
    lua.globals().snap = lua.table_from(_sample_snapshot(), recursive=True)
    assert lua.eval("board:update(snap, {enabled = false})") is False
    assert lua.eval("board:update(snap, {hidden = true})") is False
    # Zero Windower pieces allocated when never shown (alt / hidden stays 100% idle).
    assert lua.globals().images_created == 0
    assert lua.globals().texts_created == 0
    assert lua.eval("board:bounds()") is None


def test_board_throttles_to_once_per_second_and_owns_single_position(board_env):
    lua = board_env
    lua.globals().snap = lua.table_from(_sample_snapshot(), recursive=True)
    opts = lua.table_from({"size": "medium", "look": "framed", "collector": "Smalls", "player_id": 10})
    lua.globals().opts = opts

    assert lua.eval("board:update(snap, opts)") is True
    assert lua.eval("board:get_position()") == (32, 120)
    bounds = lua.eval("board:bounds()")
    assert (bounds["x"], bounds["y"], bounds["w"]) == (32, 120, 348)

    # Within 1 second: throttled
    lua.execute("now = now + 0.4")
    assert lua.eval("board:update(snap, opts)") is False

    # Position change forces redraw and updates single authoritative x/y
    lua.execute("board:set_position(140, 220)")
    assert lua.eval("board:get_position()") == (140, 220)
    assert lua.eval("board:update(snap, opts)") is True
    assert lua.eval("board:bounds().x") == 140

    # After 1 second: redraws cleanly
    lua.execute("now = now + 1.05")
    assert lua.eval("board:update(snap, opts)") is True

    # Hide clears all pieces and bounds
    lua.execute("board:hide()")
    assert lua.eval("board:bounds()") is None
    assert len(list(lua.eval("visible_texts()").values())) == 0
    assert len(list(lua.eval("visible_images()").values())) == 0


def test_board_renders_all_three_sizes_with_fake_snapshot(board_env):
    lua = board_env
    lua.globals().snap = lua.table_from(_sample_snapshot(), recursive=True)

    # Small (248 px): compact header + top 5 + "+1 more" footer
    lua.execute("now = 10; assert(board:update(snap, {size='small', look='panel', collector='Smalls', player_id=10}))")
    assert lua.eval("board.width") == 248
    small_texts = list(lua.eval("visible_texts()").values())
    assert any("1. Smalls" in t for t in small_texts)
    assert any("+1 more" in t for t in small_texts)
    assert not any("Savage Blade" in t for t in small_texts)

    # Medium (348 px default): PLAYER / TOTAL / SHARE / DPS + calm rank bars
    lua.execute("now = 20; assert(board:update(snap, {size='medium', look='framed', collector='Smalls', player_id=10}))")
    assert lua.eval("board.width") == 348
    med_texts = list(lua.eval("visible_texts()").values())
    assert "PLAYER" in med_texts and "DPS" in med_texts
    assert any("Smalls" in t for t in med_texts)
    assert any("Alli 14,820/s" in t or "14,820" in t for t in med_texts)

    # Detailed (524 px): Hit%, Crit%, resolved Top Ability + stacked source bars
    lua.execute("now = 30; assert(board:update(snap, {size='detailed', look='framed', collector='Smalls', player_id=10}))")
    assert lua.eval("board.width") == 524
    det_texts = list(lua.eval("visible_texts()").values())
    assert "HIT%" in det_texts and "CRIT%" in det_texts and "TOP ABILITY" in det_texts
    assert any("Savage Blade" in t for t in det_texts)
    assert any("Thunder VI" in t for t in det_texts)
    assert any("SC+MB" in t for t in det_texts)


def test_board_supports_all_five_looks_same_materials_box_off_and_states(board_env):
    lua = board_env
    lua.globals().snap = lua.table_from(_sample_snapshot(), recursive=True)

    # Classic looks reuse existing art/classic/<look>/ textures (zero new art)
    for look in ("ffxi", "ffxiv", "ffxiv-legacy"):
        lua.execute(f"now = now + 2; assert(board:update(snap, {{size='medium', look='{look}', collector='Smalls'}}))")
        paths = [n["path_str"] for n in lua.eval("visible_images()").values()]
        assert any(f"art/classic/{look}/cap_l.png" in p for p in paths)
        assert any(f"art/classic/{look}/bar_fill.png" in p for p in paths)

    # "same" resolves to player_look AND player_theme when framed
    lua.execute("now = now + 2; assert(board:update(snap, {size='medium', look='same', player_look='ffxiv', collector='Smalls'}))")
    paths = [n["path_str"] for n in lua.eval("visible_images()").values()]
    assert any("art/classic/ffxiv/cap_l.png" in p for p in paths)

    lua.execute("now = now + 2; assert(board:update(snap, {size='medium', look='same', player_look='framed', player_theme='runestone', theme='crystal', collector='Smalls'}))")
    paths = [n["path_str"] for n in lua.eval("visible_images()").values()]
    assert any("material_rune.png" in p for p in paths)
    assert not any("material_crystal.png" in p for p in paths)

    # font_override applies chosen font to drawn text; Segoe UI leaves font untouched
    lua.execute("now = now + 2; assert(board:update(snap, {size='medium', look='framed', font='Georgia', font_override='Georgia', collector='Smalls'}))")
    assert any(n["font_name"] == "Georgia" for n in lua.globals().text_nodes.values() if n["shown"])

    # Bespoke material marks on Framed
    lua.execute("now = now + 2; assert(board:update(snap, {size='medium', look='framed', theme='crystal', collector='Smalls'}))")
    paths = [n["path_str"] for n in lua.eval("visible_images()").values()]
    assert any("material_crystal.png" in p for p in paths)

    lua.execute("now = now + 2; assert(board:update(snap, {size='medium', look='framed', theme='runestone', collector='Smalls'}))")
    paths = [n["path_str"] for n in lua.eval("visible_images()").values()]
    assert any("material_rune.png" in p for p in paths)

    # Box OFF omits panel corners and boosts text stroke width to 2 for bright snow
    lua.execute("now = now + 2; assert(board:update(snap, {size='medium', look='panel', box=false, collector='Smalls'}))")
    paths = [n["path_str"] for n in lua.eval("visible_images()").values()]
    assert not any("panel_tl.png" in p for p in paths)
    assert any(n["sw"] == 2 for n in lua.globals().text_nodes.values() if n["shown"])

    # Ready / Waiting state when players list is empty
    lua.globals().empty_snap = lua.table_from(_sample_snapshot(mode="stopped", players=[], active_seconds=0), recursive=True)
    lua.execute("now = now + 2; assert(board:update(empty_snap, {size='medium', look='framed', collector='Smalls'}))")
    ready_texts = list(lua.eval("visible_texts()").values())
    assert any("Press Start" in t for t in ready_texts)   # S72: stopped means it won't count until Start
    lua.execute("now = now + 2; empty_snap.mode = 'auto_paused'; assert(board:update(empty_snap, {size='medium', look='framed', collector='Smalls'}))")
    ready_texts = list(lua.eval("visible_texts()").values())
    assert any("Waiting for combat" in t for t in ready_texts)
    assert any("Listening on Smalls" in t for t in ready_texts)

    # Alliance cap pins local player when outside Top N
    lua.execute("now = now + 2; assert(board:update(snap, {size='medium', look='framed', max_rows=3, player_id=15, collector='Koru-Moru'}))")
    capped_texts = list(lua.eval("visible_texts()").values())
    assert any("Koru-Moru" in t for t in capped_texts)

    lua.execute("board:destroy()")
    assert lua.globals().destroyed_count > 0


def test_dock_tab_draws_shapes_not_missing_glyphs_and_shrinks_open_handle(board_env, tmp_path):
    """T6: arrow and status dot draw as shapes in every look/font; open handle shrinks slim on board edge."""
    lua = board_env
    Dock = lua.execute((OVERLAY_ROOT / "dock.lua").read_text(encoding="utf-8"))
    lua.globals().Dock = Dock
    lua.globals().dock_dir = tmp_path.as_posix() + "/"
    lua.globals().snap = lua.table_from(_sample_snapshot(mode="running", active_seconds=374), recursive=True)
    lua.execute("""
        local fake_windower = {
            dir_exists = function() return true end,
            create_dir = function() end,
            get_windower_settings = function() return {ui_x_res = 1920, ui_y_res = 1080} end,
        }
        local layer = pieces.new(root, images_lib, texts_lib)
        local dock = Dock.new({
            windower = fake_windower, clock = function() return now end,
            label = 'Parser', layer = layer, dir = dock_dir, path = dock_dir .. 'dock.txt',
        })
        dock.config = assert(Dock.decode('1,right,live,instant,0'))
        dock.scale = 1.0
        dock.see = 0

        -- Readout must never emit Unicode dot glyphs (● / ○) that break in Georgia/Segoe UI.
        local r_run = board:dock_readout(snap)
        assert(not r_run:find('●', 1, true) and not r_run:find('○', 1, true), r_run)
        local idle_snap = {mode='auto_paused', active_seconds=374, players=snap.players}
        local r_idle = board:dock_readout(idle_snap)
        assert(not r_idle:find('●', 1, true) and not r_idle:find('○', 1, true), r_idle)

        -- Check all 5 looks, 3 materials, Same as Player bar, box on/off, Segoe UI and Georgia.
        local combos = {
            {look='panel', theme='nexus', font='Segoe UI', box=true},
            {look='framed', theme='nexus', font='Segoe UI', box=true},
            {look='framed', theme='crystal', font='Georgia', box=true},
            {look='framed', theme='brass', font='Georgia', box=false},
            {look='framed', theme='runestone', font='Segoe UI', box=true},
            {look='ffxi', theme='global', font='Segoe UI', box=true},
            {look='ffxiv', theme='global', font='Georgia', box=true},
            {look='ffxiv-legacy', theme='global', font='Georgia', box=false},
            {look='same', player_look='framed', player_theme='crystal', font='Georgia', box=true},
        }
        for _, mode in ipairs{'running', 'auto_paused', 'paused', 'stopped'} do
            for _, c in ipairs(combos) do
                dock.theme = board:dock_style(c)
                dock.font = c.font
                dock.box = c.box
                dock.combat_mode = mode
                dock.readout = r_run
                dock:geometry(348, 220)
                dock:draw()
                assert(dock.hit.w <= 80 and dock.hit.h <= 26, 'docked tab should be compact')
                assert(dock.hit.y >= 24 and dock.hit.y + dock.hit.h <= 1080 - 24, 'clear of corners')
                for _, n in ipairs(text_nodes) do
                    if n.shown then
                        for _, bad in ipairs{'◀', '▶', '▲', '▼', '●', '○'} do
                            assert(not n.txt:find(bad, 1, true), 'found forbidden glyph: ' .. bad)
                        end
                    end
                end
                assert(layer.used.image >= 12, 'arrow and pill shapes must draw via image primitives')
            end
        end

        -- Open state shrinks tab into a slim tuck handle flush against the board edge.
        local docked_w = dock.hit.w
        dock:toggle('open')
        local px, py = dock:geometry(348, 220)
        dock:draw()
        assert(dock.hit.w == 18 and dock.hit.w < docked_w / 3, 'open handle must be slim')
        assert(dock.hit.x + dock.hit.w == px, 'handle sits flush on board left edge')
        assert(dock.hit.y >= py and dock.hit.y + dock.hit.h <= py + 220)
        assert(dock.hit.y >= 24 and dock.hit.y + dock.hit.h <= 1080 - 24)
        -- Clicking the open tuck handle swallows mouse and toggles back to docked.
        assert(dock:mouse(1, dock.hit.x + 5, dock.hit.y + 10, false) == true)
        assert(dock:mouse(2, dock.hit.x + 5, dock.hit.y + 10, false) == true)
        local _, clicked = dock:input()
        assert(clicked == true)
        dock:toggle()
        assert(dock.docked == true)

        -- Horizontal edge (bottom) shrinks to slim 48x18 handle while open.
        dock.config = assert(Dock.decode('1,bottom,live,instant,0'))
        dock:toggle('open')
        local bpx, bpy = dock:geometry(524, 240)
        dock:draw()
        assert(dock.hit.w == 48 and dock.hit.h == 18)
        assert(dock.hit.y + dock.hit.h == bpy)
        assert(dock.hit.x >= 24 and dock.hit.x + dock.hit.w <= 1920 - 24)
    """)


def test_reset_button_two_step_guard_timeout_and_confirm(board_env):
    """T9: Reset pill appears in all sizes/states, requires two clicks within 3s, and disarms on timeout/hide."""
    lua = board_env
    lua.globals().snap = lua.table_from(_sample_snapshot(), recursive=True)
    lua.execute("""
        local resets = 0
        local function on_reset() resets = resets + 1 end

        -- Appears across small, medium, detailed and waiting states
        for _, sz in ipairs{'small', 'medium', 'detailed'} do
            now = now + 2
            assert(board:update(snap, {size=sz, look='framed', collector='Dawn', player_id=10, draggable=false}))
            assert(board.reset_hit ~= nil)
            local found_reset = false
            for _, t in ipairs(visible_texts()) do
                if t == 'Reset' then found_reset = true end
            end
            assert(found_reset, 'missing Reset label on ' .. sz)
        end

        -- Stray single click arms "Sure?" without calling on_reset
        local r = board.reset_hit
        assert(board:mouse(1, r.x + 4, r.y + 4, false) == true)
        assert(board:mouse(2, r.x + 4, r.y + 4, false) == true)
        local changed, confirmed = board:input(on_reset)
        assert(changed == true and confirmed == false and resets == 0)
        assert(board:is_reset_armed(now) == true)
        -- Redraws immediately even within 1s throttle window
        assert(board:update(snap, {size='detailed', look='framed', collector='Dawn', player_id=10, draggable=false}) == true)
        local saw_sure = false
        for _, t in ipairs(visible_texts()) do if t == 'Sure?' then saw_sure = true end end
        assert(saw_sure, 'expected Sure? label while armed')

        -- Timeout after 3s disarms without calling on_reset
        now = now + 3.1
        changed, confirmed = board:input(on_reset)
        assert(changed == true and confirmed == false and resets == 0)
        assert(board:is_reset_armed(now) == false)

        -- Two clicks within 3s confirms and fires on_reset once
        assert(board:mouse(1, r.x + 4, r.y + 4, false) == true)
        assert(board:mouse(2, r.x + 4, r.y + 4, false) == true)
        board:input(on_reset)
        assert(board:is_reset_armed(now) == true and resets == 0)
        now = now + 1.0
        assert(board:mouse(1, r.x + 4, r.y + 4, false) == true)
        assert(board:mouse(2, r.x + 4, r.y + 4, false) == true)
        changed, confirmed = board:input(on_reset)
        assert(changed == true and confirmed == true and resets == 1)
        assert(board:is_reset_armed(now) == false)

        -- Releasing outside the Reset pill does not arm or reset
        assert(board:mouse(1, r.x + 4, r.y + 4, false) == true)
        assert(board:mouse(2, r.x - 50, r.y - 50, false) == true)
        changed, confirmed = board:input(on_reset)
        assert(changed == false and confirmed == false and resets == 1)

        -- Hide clears hit-box and disarms
        assert(board:mouse(1, r.x + 4, r.y + 4, false) == true)
        assert(board:mouse(2, r.x + 4, r.y + 4, false) == true)
        board:input(on_reset)
        assert(board:is_reset_armed(now) == true)
        board:hide()
        assert(board.reset_hit == nil and board:is_reset_armed(now) == false)
    """)


def test_start_pause_button_follows_the_mode_and_needs_one_click(board_env):
    """S72: Start when stopped or paused, Pause otherwise; one click, separate from Reset."""
    lua = board_env
    lua.globals().snap = lua.table_from(_sample_snapshot(), recursive=True)
    lua.globals().empty = lua.table_from(_sample_snapshot(mode="stopped", players=[], active_seconds=0), recursive=True)
    lua.execute("""
        local sent, resets = {}, 0
        local function on_run(action) sent[#sent + 1] = action end
        local function on_reset() resets = resets + 1 end
        local function has(label)
            for _, t in ipairs(visible_texts()) do if t == label then return true end end
            return false
        end
        local function click(r)
            assert(board:mouse(1, r.x + 4, r.y + 4, false) == true)
            assert(board:mouse(2, r.x + 4, r.y + 4, false) == true)
        end
        for _, sz in ipairs{'small', 'medium', 'detailed'} do
            for mode, want in pairs{stopped='start', paused='start', auto_paused='pause', running='pause'} do
                now = now + 2
                snap.mode = mode
                assert(board:update(snap, {size=sz, look='framed', collector='Dawn', player_id=10, draggable=false}))
                assert(has(want == 'start' and 'Start' or 'Pause') and has('Reset'), sz .. ' ' .. mode)
                local run, reset = board.run_hit, board.reset_hit
                assert(run.x > board.x and run.x + run.w <= reset.x, 'buttons overlap on ' .. sz)
                click(run)
                local changed, done = board:input(on_reset, on_run)
                assert(changed and done and sent[#sent] == want)
                assert(resets == 0 and not board:is_reset_armed(now))
            end
        end
        local count = #sent
        assert(not board:input(on_reset, on_run) and #sent == count)          -- one click, one command

        -- Letting go somewhere else does nothing, including on the other button
        assert(board:mouse(1, board.run_hit.x + 4, board.run_hit.y + 4, false))
        assert(board:mouse(2, board.reset_hit.x + 4, board.reset_hit.y + 4, false))
        assert(not board:input(on_reset, on_run) and #sent == count and resets == 0)

        -- Start / Pause cancels a waiting "Sure?"
        click(board.reset_hit); board:input(on_reset, on_run)
        assert(board:is_reset_armed(now))
        click(board.run_hit); board:input(on_reset, on_run)
        assert(not board:is_reset_armed(now) and resets == 0)

        -- The buttons move with the board
        local gap = board.run_hit.x - board.x
        board:set_position(board.x + 30, board.y + 10)
        assert(board.run_hit.x - board.x == gap)

        -- An empty stopped board says what to do instead of "Waiting for combat"
        now = now + 2
        board:update(empty, {size='medium', look='panel', collector='Dawn', player_id=10, draggable=false})
        assert(has('Not counting. Press Start to begin.') and not has('Waiting for combat'))
        board:hide()
        assert(board.run_hit == nil)
    """)


def test_board_scales_70_to_150_across_all_sizes_including_click_areas(board_env):
    """S71: opts.scale (70..150 or 0.7..1.5) scales geometry, fonts, layout_bounds, and click hitboxes."""
    lua = board_env
    lua.globals().snap = lua.table_from(_sample_snapshot(), recursive=True)
    lua.execute("""
        for _, sz in ipairs{'small', 'medium', 'detailed'} do
            local prev_w, prev_h, prev_btn_w, prev_font = 0, 0, 0, 0
            for _, pair in ipairs{{70, 0.7}, {100, 1.0}, {150, 1.5}} do
                local pct, mult = pair[1], pair[2]
                now = now + 2
                assert(board:update(snap, {
                    size = sz, look = 'framed', theme = 'crystal',
                    scale = pct, collector = 'Kaelen', player_id = 10, draggable = false,
                }))
                local b_pct = board:bounds()
                local run_pct, rst_pct = board.run_hit, board.reset_hit
                local max_font = 0
                for _, n in ipairs(text_nodes) do
                    if n.shown and n.txt:match('%S') and n.font_sz > max_font then max_font = n.font_sz end
                end

                -- Percentage (70..150) and ratio (0.7..1.5) yield identical bounds & hitboxes
                now = now + 2
                assert(board:update(snap, {
                    size = sz, look = 'framed', theme = 'crystal',
                    scale = mult, collector = 'Kaelen', player_id = 10, draggable = false, force = true,
                }))
                local b_mult = board:bounds()
                assert(b_pct.w == b_mult.w and b_pct.h == b_mult.h, sz .. ' pct vs mult mismatch')
                assert(run_pct.w == board.run_hit.w and run_pct.h == board.run_hit.h)
                assert(rst_pct.w == board.reset_hit.w and rst_pct.h == board.reset_hit.h)

                -- layout_bounds supports both (size, scale) and ({size=..., scale=...})
                local lb1 = board:layout_bounds(sz, pct)
                local lb2 = board:layout_bounds({size = sz, scale = mult})
                assert(lb1.w == b_pct.w and lb2.w == b_pct.w, sz .. ' layout_bounds width mismatch')

                -- Monotonic growth from 70% -> 100% -> 150%
                assert(b_pct.w > prev_w, sz .. ' width not growing at ' .. pct)
                assert(b_pct.h > prev_h, sz .. ' height not growing at ' .. pct)
                assert(rst_pct.w > prev_btn_w, sz .. ' button width not growing at ' .. pct)
                assert(max_font > prev_font, sz .. ' font size not growing at ' .. pct)
                prev_w, prev_h, prev_btn_w, prev_font = b_pct.w, b_pct.h, rst_pct.w, max_font

                -- Click areas stay strictly inside board header and never overlap each other
                assert(run_pct.x > b_pct.x and run_pct.y >= b_pct.y)
                assert(run_pct.x + run_pct.w < rst_pct.x, sz .. ' buttons overlap at ' .. pct)
                assert(rst_pct.x + rst_pct.w <= b_pct.x + b_pct.w, sz .. ' reset overflows right at ' .. pct)
                assert(rst_pct.y + rst_pct.h <= b_pct.y + b_pct.h)

                -- Scaled hitboxes respond accurately at center and reject clicks outside
                local cx_run = run_pct.x + math.floor(run_pct.w / 2)
                local cy_run = run_pct.y + math.floor(run_pct.h / 2)
                local cx_rst = rst_pct.x + math.floor(rst_pct.w / 2)
                local cy_rst = rst_pct.y + math.floor(rst_pct.h / 2)
                assert(board:hit_run(cx_run, cy_run) == true)
                assert(board:hit_run(run_pct.x - 1, cy_run) == false)
                assert(board:hit_reset(cx_rst, cy_rst) == true)
                assert(board:hit_reset(rst_pct.x + rst_pct.w + 1, cy_rst) == false)

                -- Clicking scaled Start/Pause button fires action cleanly
                local fired = nil
                assert(board:mouse(1, cx_run, cy_run, false) == true)
                assert(board:mouse(2, cx_run, cy_run, false) == true)
                local changed, done = board:input(nil, function(a) fired = a end)
                assert(changed and done and fired == 'pause')
            end
        end

        -- Out-of-range scales clamp to [30%, 350%]
        now = now + 2
        board:update(snap, {size = 'medium', scale = 20, force = true})
        local w_low = board:bounds().w
        now = now + 2
        board:update(snap, {size = 'medium', scale = 30, force = true})
        assert(w_low == board:bounds().w)

        now = now + 2
        board:update(snap, {size = 'medium', scale = 500, force = true})
        local w_high = board:bounds().w
        now = now + 2
        board:update(snap, {size = 'medium', scale = 350, force = true})
        assert(w_high == board:bounds().w)

        -- Draggable click-catcher scales its column/row grid cleanly from 70% to 150%
        now = now + 2
        board:update(snap, {size = 'medium', scale = 70, draggable = true, force = true})
        local c70_cols, c70_rows = board.view.catcher.cols, board.view.catcher.rows
        now = now + 2
        board:update(snap, {size = 'medium', scale = 150, draggable = true, force = true})
        local c150_cols, c150_rows = board.view.catcher.cols, board.view.catcher.rows
        assert(c150_cols > c70_cols and c150_rows > c70_rows)
    """)
