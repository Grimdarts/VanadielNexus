"""Who gets a target bar, and how overlay boxes take the mouse without passing clicks to the game."""
import pytest

from tests.test_skillchain_overlay_lua import game  # noqa: F401  (fake Windower world)
from tests.test_target_overlay_lua import ROOT


@pytest.fixture
def bar(game):  # noqa: F811
    game.execute("""
        objects = {}
        local function object(text)
            local o = {value=text, x=0, y=0}
            for _, key in ipairs{'size','color','alpha','stroke_width','stroke_color','stroke_alpha','bold','path','font','italic'} do
                o[key] = function() end
            end
            function o:text(value) self.value = value end
            function o:pos(x, y) self.x, self.y = x, y end
            function o:extents()
                local longest, lines = 0, 0
                for line in (self.value .. '\\n'):gmatch('(.-)\\n') do
                    longest, lines = math.max(longest, #line), lines + 1
                end
                return longest * 8, lines * 16
            end
            function o:show() self.shown = true end
            function o:hide() self.shown = false end
            function o:destroy() self.shown, self.gone = false, true end
            objects[#objects + 1] = o
            return o
        end
        package.loaded.images = {new=function(settings) local o = object(''); o.settings = settings; return o end}
        package.loaded.texts = {new=function(text, settings) local o = object(text); o.settings = settings; return o end}
        injected = 0
        package.loaded.packets = {new=function() return {} end, inject=function() injected = injected + 1 end}
        windower.create_dir = function() end
        windower.file_exists = function() return true end
        battle = nil
        overlay:configure({'1','1','nexus','global','100','0','0','0','global'})
        moves = {}
        overlay.moved = function(id, x, y) moves[#moves + 1] = {id, x, y} end
        function texts_shown()
            local out = {}
            for _, o in ipairs(objects) do if o.shown and o.value:match('%S') then out[#out + 1] = o.value end end
            return table.concat(out, '|')
        end
        function frame(time) now = time; overlay:frame(false) end
    """)
    return game


def test_bar_stays_up_with_a_menu_open_and_covers_npcs_and_players(bar):
    bar.execute("menu = true; frame(101)")
    assert "Apex Bat" in bar.eval("texts_shown()") and "Lv. ?" in bar.eval("texts_shown()")
    assert bar.globals().injected == 1
    bar.execute("selected = {id=77, index=5, name='Gate Guard', spawn_type=2, hpp=100, claim_id=0}; frame(102)")
    shown = bar.eval("texts_shown()")
    assert "Gate Guard" in shown and "Lv." not in shown
    assert bar.globals().injected == 1
    bar.execute("selected = pet; pet.claim_id = 0; frame(103)")
    assert "Ifrit" in bar.eval("texts_shown()") and bar.globals().injected == 1


def test_player_can_keep_the_bar_to_enemies_and_hide_it_in_menus(bar):
    bar.execute("""
        overlay:configure({'1','0','nexus','global','100','0','0','0','global','0','1'})
        selected = {id=77, index=5, name='Gate Guard', spawn_type=2, hpp=100, claim_id=0}
        frame(101)
    """)
    assert bar.eval("overlay.screen") is None
    bar.execute("battle = other; frame(102)")   # talking to an NPC doesn't hide the enemy you're fighting
    assert "Second bat" in bar.eval("texts_shown()")
    bar.execute("menu = true; frame(103)")
    assert bar.eval("overlay.screen.count") == 0
    bar.execute("menu = false; frame(104)")
    assert "Second bat" in bar.eval("texts_shown()")


def test_sub_target_comes_first_and_dead_battle_target_gets_no_bar(bar):
    bar.execute("""
        sub = ally
        ally.claim_id, ally.index = 0, 9
        local before = game.get_mob_by_target
        game.get_mob_by_target = function(which) if which == 'st' then return sub end return before(which) end
        frame(101)
    """)
    assert ally_name(bar) in bar.eval("texts_shown()")
    bar.execute("sub, selected, battle = nil, nil, other; frame(102)")
    assert "Second bat" in bar.eval("texts_shown()")
    bar.execute("other.hpp = 0; frame(103)")
    assert bar.eval("texts_shown()") == "" and bar.eval("overlay.screen.count") == 0


def ally_name(lua):
    return lua.eval("ally.name")


def test_whole_box_drags_and_is_saved(bar):
    bar.execute("frame(101); area = overlay.boxes.target; x, y = area.x + 200, area.y + 3")
    assert bar.eval("overlay:mouse(1, x, y, false)") is True
    assert bar.eval("overlay:mouse(0, x + 300, y + 40, false)") is True
    bar.execute("frame(101.01)")
    assert (bar.eval("overlay.boxes.target.x"), bar.eval("overlay.boxes.target.y")) == (324, 150)
    bar.execute("frame(103)")   # the saved file is not read back over a drag
    assert bar.eval("overlay.boxes.target.x") == 324
    assert bar.eval("overlay:mouse(2, x + 300, y + 40, false)") is True
    assert list(bar.eval("moves[1]").values()) == ["nexus.target", 324, 150]
    saved = bar.eval("io.open(overlay.data .. 'target-position-' .. player.name .. '.lua'):read('*a')")
    assert saved == "return {x=324, y=150}\n"
    bar.execute("frame(110)")
    assert bar.eval("overlay.boxes.target.x") == 324


def test_clicks_outside_hidden_or_not_ours_reach_the_game(bar):
    bar.execute("frame(101); area = overlay.boxes.target; x, y = area.x + 5, area.y + 5")
    assert bar.eval("overlay:mouse(1, area.x - 1, y, false)") is None
    assert bar.eval("overlay:mouse(0, x, y, false)") is None
    assert bar.eval("overlay:mouse(2, x, y, false)") is None   # ends a camera drag begun elsewhere
    assert bar.eval("overlay:mouse(1, x, y, true)") is None
    assert bar.eval("overlay:mouse(1, x, y, false)") is True
    assert bar.eval("overlay:mouse(2, x, y, false)") is True
    assert bar.eval("#moves") == 0                              # a plain click moves nothing
    bar.execute("selected = nil; frame(102)")
    assert bar.eval("overlay:mouse(1, x, y, false)") is None


def test_click_catcher_fills_the_box_and_no_text_drags_alone(bar):
    bar.execute("frame(101); frame(102); catcher = overlay.screen.catcher.object; w, h = catcher:extents()")
    assert bar.eval("catcher.shown and catcher.settings.bg.visible and catcher.settings.bg.alpha == 1")
    assert bar.eval("overlay.boxes.target.width - w") < 8
    assert 0 <= bar.eval("overlay.boxes.target.height - h") < 16
    assert bar.eval("""(function()
        for _, o in ipairs(objects) do
            local s = o.settings
            if s.text and s.flags.draggable ~= false then return false end
            if s.texture and s.draggable ~= false then return false end
        end
        return true
    end)()""")
    bar.execute("selected = nil; frame(103)")
    assert not bar.eval("catcher.shown")


def test_level_is_read_when_another_addon_hides_the_reply():
    source = (ROOT.parent / "VanadielNexus.lua").read_text(encoding="utf-8")
    start = source.index("windower.register_event('incoming chunk', function(id, original, modified, injected, blocked)")
    handler = source[start:source.index("\nend)\n", start) + 6]
    lua = pytest.importorskip("lupa.lua51").LuaRuntime(unpack_returned_tuples=True)
    lua.execute("""
        windower = {register_event=function(_, fn) chunk = fn end}
        seen, recorded = {}, 0
        overlay = {incoming=function(_, id, data) seen[#seen + 1] = data; return data == 'ours' end}
        record_item_packet = function() recorded = recorded + 1 end
    """ + handler)
    assert lua.eval("chunk(0x029, 'shown', nil, false, true)") is None   # already hidden by battlemod
    assert lua.eval("chunk(0x029, 'ours', nil, false, false)") is True
    lua.execute("chunk(0x029, 'fake', nil, true, false)")
    assert list(lua.globals().seen.values()) == ["shown", "ours"]
    lua.execute("chunk(0x01E, 'item', nil, false, true)")
    assert lua.globals().recorded == 0


BARS = """
    player.vitals = {hp=1800, hpp=90, mp=500, mpp=50, tp=1200}
    package.preload.xml = function() return {parse=function() return nil end} end
    windower.file_exists = function() return true end
    game.get_ability_recasts = function() return {} end
    overlay:configure({'0','0','nexus','global','100','0','0','0','global'})
    looks = {player={enabled=true, look='framed', size='full', pet_look='same', pet_size='same',
        theme='global', down=false, details='hide'}, party={enabled=false, look='deck', theme='global'}}
    overlay.small_addons = {settings=looks}
"""


def test_player_bars_stay_up_in_menus_and_drag_with_the_pet(bar):
    bar.execute(BARS + """
        pet.hpp = 80
        local before = game.get_mob_by_target
        game.get_mob_by_target = function(which) if which == 'pet' then return pet end return before(which) end
        menu = true
        frame(101); area = overlay.boxes.player
    """)
    assert bar.eval("overlay.player_screen.count") > 0
    assert bar.eval("area.y < area.spot_y")   # the pet bar is above, and can be grabbed too
    bar.execute("spot_x, spot_y, x, y = area.spot_x, area.spot_y, area.x + 5, area.y + 5")
    assert bar.eval("overlay:mouse(1, x, y, false)") is True
    bar.execute("overlay:mouse(0, x + 50, y - 20, false); frame(101.01)")
    assert bar.eval("overlay.boxes.player.spot_x - spot_x") == 50
    assert bar.eval("overlay.boxes.player.spot_y - spot_y") == -20
    assert bar.eval("overlay:mouse(2, x + 50, y - 20, false)") is True
    assert bar.eval("moves[1][1]") == "nexus.player"
    assert bar.eval("moves[1][3]") == bar.eval("overlay.boxes.player.spot_y")


def test_party_panel_takes_clicks_but_the_game_party_list_stays_clickable(bar):
    bar.execute(BARS + """
        looks.player.enabled, looks.party.enabled, menu = false, true, true
        game.get_party = function() return {party1_count=1, p0={name='Dawn', zone=180, tp=1100, hpp=90, mpp=50}} end
        frame(101); area = overlay.boxes.party; x, y = area.x + 5, area.y + 5
    """)
    assert bar.eval("overlay:mouse(1, x, y, false)") is True
    assert bar.eval("overlay:mouse(2, x, y, false)") is True
    bar.execute("overlay:configure_party_bars('stacked','glass','1','0','1','hex'); frame(102)")
    assert bar.eval("overlay.party_screen.count") > 0
    assert bar.eval("overlay.boxes.party") is None and bar.eval("overlay.party_screen.catcher") is None
    assert bar.eval("overlay:mouse(1, x, y, false)") is None
    bar.execute("overlay:configure_party_bars('numbers','glass','0','0','1','hex'); frame(103)")
    assert bar.eval("overlay.party_screen.count") > 0
    assert bar.eval("overlay.boxes.party") is None and bar.eval("overlay.party_screen.catcher") is None
    assert bar.eval("overlay:mouse(1, x, y, false)") is None
