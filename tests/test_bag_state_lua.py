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


def test_every_bag_list_follows_the_view_house_menu():
    from vanadiel_nexus.core import bag_overlay

    order = (["inventory", "safe", "safe2", "storage", "locker", "satchel", "sack", "case", "wardrobe"]
             + [f"wardrobe{n}" for n in range(2, 9)] + ["temporary", "recycle"])
    assert list(bag_overlay.BAGS) == order   # app preview and switches

    overlay = Path("vanadiel_nexus/resources/nexus_overlay")
    lua = pytest.importorskip("lupa.lua51").LuaRuntime()
    lua.globals().Bags = lua.execute((overlay / "bag_state.lua").read_text(encoding="utf-8"))
    live = lua.execute("""
        local ffxi = {get_bag_info=function(id) return {max=80, count=id} end}
        return Bags.new(ffxi, function() return 0 end):read({hidden={}}).bags
    """)
    assert [bag.id for bag in live.values()] == order
    ids = {bag.id: bag.used for bag in live.values()}   # each name still reads its own game bag
    assert ids == {"inventory": 0, "safe": 1, "storage": 2, "temporary": 3, "locker": 4, "satchel": 5, "sack": 6,
                   "case": 7, "wardrobe": 8, "safe2": 9, **{f"wardrobe{n}": n + 8 for n in range(2, 9)}, "recycle": 17}

    view = (overlay / "bag_view.lua").read_text(encoding="utf-8")
    block = view.split("local DEFAULT_BAG_ORDER = {", 1)[1].split("}", 1)[0]
    assert [name.strip().strip("'") for name in block.split(",") if name.strip()] == order
