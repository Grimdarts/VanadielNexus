from pathlib import Path

import pytest


def test_bags_use_owned_capacity_and_coalesce_changes():
    lua = pytest.importorskip("lupa.lua51").LuaRuntime()
    source = Path("vanadiel_nexus/resources/nexus_overlay/bag_state.lua").read_text(encoding="utf-8")
    lua.globals().Bags = lua.execute(source)
    lua.execute("""
        local now, calls, gil = 0, 0, 123
        local ffxi = {
            get_bag_info=function(id)
                calls=calls+1
                if id==0 then return {max=80,count=62} end
                if id==1 then return {max=80,count=14,enabled=false} end
                if id==3 then return {max=80} end
                if id==17 then return {max=10,count=1} end
                return {max=0,count=0}
            end,
            get_items=function(id)
                if id==nil then return {gil=gil} end
                if id==3 then return {count=2} end
            end,
        }
        local bags = Bags.new(ffxi, function() return now end)
        local opts = {gil=true, hidden={safe=true}}
        assert(calls==0)
        local first = bags:read(opts)
        assert(first.gil==123 and #first.bags==3 and first.bags[1].used==62)
        assert(first.bags[2].id=='temporary' and first.bags[2].used==2)
        assert(first.bags[3].id=='recycle')
        assert(calls==17 and bags:read(opts)==first)
        gil=456; now=0.9; bags:invalidate(); bags:invalidate()
        assert(bags:read(opts)==first and calls==17)
        now=1
        local second=bags:read({gil=true, hidden={}})
        assert(second.gil==456 and calls==35 and second.bags[2].used==14)
        now=2
        local third=bags:read({gil=false, hidden={}})
        assert(third.gil==nil)
    """)
