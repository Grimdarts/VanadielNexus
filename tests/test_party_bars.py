from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1] / "vanadiel_nexus/resources/nexus_overlay"


@pytest.fixture
def lua():
    lua = pytest.importorskip("lupa.lua51").LuaRuntime()
    lua.globals().root = ROOT.as_posix() + "/"
    lua.execute("""
        View = assert(loadfile(root .. 'party_view.lua'))()
        Overlay = assert(loadfile(root .. 'overlays.lua'))()
        calls={}
        layer=setmetatable({alpha=238,count=0},{__index=function(_,key)
            return function(_,...) if key~='pad' then calls[#calls+1]={key,...} end end
        end})
        theme={text={},muted={},track={},panel={},header={},edge={},outline={}}
        party={party1_count=1,p0={name='Dawn',zone=17,tp=1120,mpp=62,hpp=85}}
        target={name='Training Bat',hpp=64}
        game={get_party=function() return party end,
            get_mob_by_target=function(k) if k=='t' then return target end end}
    """)
    return lua


def test_game_list_moves_with_party_size_and_includes_same_zone_alliance(lua):
    lua.execute("""
        local first=View.read(game,17,true,true)
        View.game_draw(layer,first,3840,2160,theme,1.3)
        local first_y=calls[2][3]
        party.party1_count=3
        party.p1={name='River',zone=18,tp=2999,hpp=99,mpp=99}
        party.p2={name='Ash',zone=17,tp=0}
        party.a10={name='Rain',zone=17,tp=2210}
        party.a20={name='Cloud',zone=17,tp=1700}
        local alliance=View.read(game,17,true,true)
        assert(#alliance.members==5 and alliance.members[2].tp==nil)
        calls={}
        View.game_draw(layer,alliance,3840,2160,theme,1.3)
        assert(#calls==5 and calls[2][3]==first_y-40)
        assert(calls[3][4]=='0' and calls[4][4]=='2210' and calls[5][4]=='1700')
        assert(calls[4][3]==2160-383 and calls[5][3]==2160-282)
    """)


def test_game_list_rows_align_for_party_sizes_1_to_6_across_resolutions_and_scales(lua):
    """T10: native party rows follow Windower UI resolution, pitch=20px, centered in pocket, scale-capped."""
    lua.execute("""
        local screens = {
            {x_res=1920, y_res=1080, ui_x_res=1920, ui_y_res=1080},
            {x_res=2560, y_res=1600, ui_x_res=1707, ui_y_res=1067},
            {x_res=3840, y_res=2160, ui_x_res=1920, ui_y_res=1080},
            {x_res=1280, y_res=720,  ui_x_res=1280, ui_y_res=720},
        }
        for _, scr in ipairs(screens) do
            local m = View.game_metrics(scr)
            assert(m.ui_w == scr.ui_x_res and m.ui_h == scr.ui_y_res)
            for count = 1, 6 do
                local p = {party1_count = count}
                for slot = 0, count - 1 do
                    p['p' .. slot] = {name = 'Member' .. slot, zone = 17, tp = 500 + slot * 400}
                end
                local g = {get_party = function() return p end, get_mob_by_target = function() end}
                local data = View.read(g, 17, true, false)
                for _, overlay_scale in ipairs{0.8, 1.0, 1.3, 1.5} do
                    calls = {}
                    local seen_scales = {}
                    local probe = setmetatable({scale = overlay_scale}, {
                        __index = function(self, key)
                            return function(s, ...)
                                if key == 'text' then seen_scales[#seen_scales + 1] = s.scale end
                                if key ~= 'pad' then calls[#calls + 1] = {key, ...} end
                            end
                        end
                    })
                    View.game_draw(probe, data, scr.ui_x_res, scr.ui_y_res, theme, overlay_scale, scr)
                    assert(#calls == count, 'expected one TP text per member')
                    assert(probe.scale == overlay_scale, 'scale must be restored')
                    for i = 1, count do
                        -- Scale inside fixed native FFXI row never exceeds 1.0
                        assert(seen_scales[i] <= 1.0 and seen_scales[i] >= 0.8)
                        -- Font size fits inside 10 UI px pocket; centered vertically via style.center
                        assert(calls[i][5] == 8)
                        assert(calls[i][11] and calls[i][11].center == true)
                        assert(calls[i][2] == scr.ui_x_res - 102)
                        local expected_y = (scr.ui_y_res - 31) - 20 * (count - i)
                        assert(calls[i][3] == expected_y)
                        if i > 1 then
                            assert(calls[i][3] - calls[i - 1][3] == 20)
                        end
                    end
                end
            end
        end
    """)


def test_party_disabled_returns_before_any_game_reads(lua):
    lua.execute("""
        local function unexpected() error('unexpected game read') end
        local overlay=setmetatable({settings={},clock=unexpected,small_addons={settings={party={enabled=false}}},
            ffxi=setmetatable({}, {__index=unexpected})},Overlay)
        overlay:frame(false)
        assert(overlay.party_view==nil and overlay.party_screen==nil)
    """)

def test_game_list_look_ignores_a_spot_saved_by_dragging_a_panel(lua):
    """I44: after moving a panel look and switching back, the numbers sit on the game's party list again."""
    lua.execute("""
        windower={get_windower_settings=function() return {ui_x_res=1920,ui_y_res=1080} end}
        rawset(layer,'catcher',false); rawset(layer,'party_frame',false)
        local overlay=setmetatable({settings={enabled=true,theme='nexus',scale=1,see_through=0},
            party_view=View,party_screen=layer,boxes={},ffxi=game,themes={nexus=theme},
            position=function() return 300,200 end},Overlay)
        local expected={}
        View.game_draw(setmetatable({},{__index=function(_,key)
            return function(_,...) expected[#expected+1]={key,...} end end}),
            View.read(game,17,true,true),1920,1080,theme,1)
        calls={}
        overlay:frame_party({name='Dawn'},{zone=17},0,{look='game',theme='global'})
        local drawn={}
        for _, call in ipairs(calls) do if call[1]=='text' then drawn[#drawn+1]=call end end
        assert(#drawn>0 and drawn[1][2]==expected[1][2] and drawn[1][3]==expected[1][3])
    """)
