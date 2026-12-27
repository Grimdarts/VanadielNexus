from pathlib import Path

import pytest


def test_checkparam_timing_results_and_manual_overlap():
    lua = pytest.importorskip("lupa.lua51").LuaRuntime()
    lua.globals().Game = lua.execute(Path(
        "vanadiel_nexus/resources/nexus_overlay/game_stats.lua").read_text(encoding="utf-8"))
    lua.execute("""
        local now, calls = 0, 0
        local player = {id=10}
        local stats
        local function packet(msg, first, second)
            return string.rep('\\0',4)..string.char(10,0,0,0,10,0,0,0,first,0,0,0,second,0,0,0)
                ..string.rep('\\0',4)..string.char(msg%256, math.floor(msg/256))
        end
        local function outgoing(injected)
            stats:outgoing(0x0DD, string.rep('\\0',4)..string.char(10,0,0,0,0,0,0,0,2), injected or false)
        end
        stats=Game.new(function() return now end, function(command)
            calls=calls+1; assert(command=='/checkparam <me>')
            stats:outgoing_text('/checkparam <me>'); outgoing()
        end)
        stats:configure({{id='haste_gear'}})
        now=3; stats:tick(player); assert(calls==0)
        stats:configure({{id='acc_main'}, {id='defense'}})
        now=4; stats:changed()
        now=5.9; stats:tick(player); assert(calls==0)
        now=6; stats:tick(player); assert(calls==1)
        assert(stats:incoming(0x029, packet(712,123,231), player))
        assert(stats.values.acc_main==123 and stats.values.att_main==231)
        assert(stats:swallow_check_text('Primary Accuracy: 123 / Primary Attack: 231'))
        assert(stats:swallow_check_text('Primary Accuracy: 123 / Primary Attack: 231'))  -- reprinted twice
        stats:changed(); now=8.1; stats:tick(player); assert(calls==1)
        now=11; stats:tick(player); assert(calls==2)
        outgoing(true)  -- another addon made its own request
        assert(not stats:incoming(0x029, packet(715,100,200), player))
        assert(not stats:swallow_check_text('Evasion: 100 / Defense: 200'))
        stats:incoming(0x061, string.rep('\\0',48)..string.char(8,1,9,2), player)
        assert(stats.values.att_main==264 and stats.values.defense==521)
        now=16; stats:tick(player); assert(calls==2)  -- a manual check never queues another one
        stats:changed(); now=18; stats:tick(player); assert(calls==3)
        assert(stats:incoming(0x029, packet(712,123,231), player))  -- ours is answered first
        stats:outgoing_text('/CHECKPARAM <me>')
        assert(not stats:incoming(0x029, packet(712,123,231), player))
        -- Continual swaps must keep the last reading and cannot starve the request.
        for t=17,23 do
            now=t; stats:changed()
            assert(stats.values.acc_main==123 and stats.values.defense==521)
            stats:tick(player)
            assert(calls==(t<23 and 3 or 4))
        end
        for t=24,30 do
            now=t; stats:changed(); stats:tick(player)
            assert(stats.values.acc_main==123 and calls==(t<30 and 4 or 5))
        end
        stats:reset_context(false); assert(stats.values.acc_main==123)
        stats:reset_context(true); assert(next(stats.values)==nil)
    """)


@pytest.mark.parametrize("text_event", ["at once", "late", "never", "name filled in"])
@pytest.mark.parametrize("packet_event", ["seen", "never"])
def test_own_check_is_hidden_and_never_repeats(text_event, packet_event):
    """Owner 2026-12-26: the reply filled the chat log, over and over."""
    lua = pytest.importorskip("lupa.lua51").LuaRuntime()
    lua.globals().Game = lua.execute(Path(
        "vanadiel_nexus/resources/nexus_overlay/game_stats.lua").read_text(encoding="utf-8"))
    lua.globals().text_event, lua.globals().packet_event = text_event, packet_event
    lua.execute("""
        local now, calls = 0, 0
        local player = {id=10, name='Smalls'}
        local stats
        local function packet(msg, first, second)
            return string.rep('\\0',4)..string.char(10,0,0,0,10,0,0,0,first,0,0,0,second,0,0,0)
                ..string.rep('\\0',4)..string.char(msg%256, math.floor(msg/256))
        end
        stats=Game.new(function() return now end, function()
            calls=calls+1
            if text_event=='at once' then stats:outgoing_text('/checkparam <me>') end
            if text_event=='name filled in' then stats:outgoing_text('/checkparam Smalls') end
        end)
        stats:configure({{id='acc_main'}})
        now=2; stats:tick(player); assert(calls==1)
        now=2.3
        if text_event=='late' then stats:outgoing_text('/checkparam <me>') end
        if packet_event=='seen' then
            stats:outgoing(0x0DD, string.rep('\\0',4)..string.char(10,0,0,0,0,0,0,0,2), false)
        end
        now=3
        for _, msg in ipairs({733,731,712,713,714,715}) do
            assert(stats:incoming(0x029, packet(msg,117,99), player), msg)
        end
        assert(stats.values.acc_main==117)
        assert(not stats:swallow_check_text('Smalls: hello'))
        assert(stats:swallow_check_text('Smalls:') and stats:swallow_check_text('Average item level: 117.'))
        for t=4,120 do now=t; stats:tick(player) end
        assert(calls==1, 'asked again with nothing changed')
        -- Your own check still prints, and does not start a loop either.
        stats:outgoing_text('/checkparam <me>')
        stats:outgoing(0x0DD, string.rep('\\0',4)..string.char(10,0,0,0,0,0,0,0,2), false)
        for _, msg in ipairs({733,731,712}) do assert(not stats:incoming(0x029, packet(msg,117,99), player)) end
        for t=121,240 do now=t; stats:tick(player) end
        assert(calls==1)
    """)


@pytest.mark.parametrize("oddity", ["late reply", "packet twice", "text twice", "reply twice", "zoned", "blocked first"])
def test_own_check_stays_hidden_when_the_game_is_untidy(oddity):
    """Owner 2026-12-27: 2.12.0 still printed the whole reply now and then."""
    lua = pytest.importorskip("lupa.lua51").LuaRuntime()
    lua.globals().Game = lua.execute(Path(
        "vanadiel_nexus/resources/nexus_overlay/game_stats.lua").read_text(encoding="utf-8"))
    lua.globals().oddity = oddity
    lua.execute("""
        local now, player = 0, {id=10, name='Smalls'}
        local refused = 'You cannot use that command while viewing the chat log.'
        local function packet(msg)
            return string.rep('\\0',4)..string.char(10,0,0,0,10,0,0,0,117,0,0,0,99,0,0,0)
                ..string.rep('\\0',4)..string.char(msg%256, math.floor(msg/256))
        end
        local stats=Game.new(function() return now end, function() end)
        local function sent()
            stats:outgoing(0x0DD, string.rep('\\0',4)..string.char(10,0,0,0,0,0,0,0,2), false)
        end
        local function reply(hidden)
            for _, msg in ipairs({733,731,712,713,714,715}) do
                local got = stats:incoming(0x029, packet(msg), player, false, oddity=='blocked first')
                assert((got or false) == hidden, msg)
            end
            assert((stats:swallow_check_text('Primary Accuracy: 117 / Primary Attack: 99.') or false) == hidden)
        end
        stats:configure({{id='acc_main'}})
        now=2; stats:tick(player)
        stats:outgoing_text('/checkparam <me>')
        if oddity=='text twice' then stats:outgoing_text('/checkparam <me>') end
        sent()
        assert(not stats:swallow_check_text(refused))  -- ours was sent, so this is about something else
        now=2.4
        if oddity=='packet twice' then sent() end
        if oddity=='zoned' then stats:reset_context(false) end
        if oddity=='late reply' then now=9 end
        reply(true)
        if oddity=='reply twice' then now=2.8; reply(true) end
        -- A typed check straight afterwards still prints.
        now=now+0.5; stats:outgoing_text('/checkparam <me>'); sent(); reply(false)
    """)


def test_refusal_of_own_check_is_hidden_once():
    lua = pytest.importorskip("lupa.lua51").LuaRuntime()
    lua.globals().Game = lua.execute(Path(
        "vanadiel_nexus/resources/nexus_overlay/game_stats.lua").read_text(encoding="utf-8"))
    lua.execute("""
        local now, refused = 0, 'You cannot use that command while viewing the chat log.'
        local stats=Game.new(function() return now end, function() end)
        stats:configure({{id='acc_main'}})
        assert(not stats:swallow_check_text(refused))
        now=2; stats:tick({id=10, name='Smalls'}); now=2.1
        assert(stats:swallow_check_text(refused) and not stats:swallow_check_text(refused))
        stats:changed(); now=7.5; stats:tick({id=10, name='Smalls'}); now=10
        assert(not stats:swallow_check_text(refused))
    """)
