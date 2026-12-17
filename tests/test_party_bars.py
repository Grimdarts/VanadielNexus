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
            return function(_,...) calls[#calls+1]={key,...} end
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
        assert(calls[4][3]==2160-389 and calls[5][3]==2160-288)
    """)


@pytest.mark.parametrize('look', ['deck','stacked'])
def test_panel_target_hides_with_enemy_bar_and_never_shows_remote_values(lua, look):
    lua.globals().look = look
    lua.execute("""
        party.party1_count=2
        party.p1={name='River',zone=18,tp=2999,hpp=99,mpp=99}
        party.a10={name='Rain',zone=17,tp=2210}
        local overlay=setmetatable({settings={enabled=false,theme='nexus',scale=1.3,see_through=0},
            party_view=View,party_screen=layer,boxes={},ffxi=game,themes={nexus=theme},
            position=function() return 0,0 end},Overlay)
        local settings={look=look,theme='global'}
        overlay:frame_party({name='Dawn'},{zone=17},0,settings)
        local function contains(value)
            for _, call in ipairs(calls) do if call[1]=='text' and call[4]==value then return true end end
            return false
        end
        assert(contains('Training Bat') and contains('River'))
        assert(not contains('Rain') and not contains('99%') and not contains('2999'))
        overlay.settings.enabled=true
        calls={}
        overlay:frame_party({name='Dawn'},{zone=17},1,settings)
        assert(not contains('Training Bat') and contains('River'))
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
        rawset(layer,'catcher',false)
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
