from pathlib import Path

import pytest


def test_haste_buckets_dw_and_tp_use_observed_tiers():
    lua = pytest.importorskip("lupa.lua51").LuaRuntime()
    root = Path("vanadiel_nexus/resources/nexus_overlay")
    lua.globals().Data = lua.execute((root / "buff_estimate_data.lua").read_text(encoding="utf-8"))
    lua.globals().Estimates = lua.execute((root / "buff_estimates.lua").read_text(encoding="utf-8"))
    lua.execute("""
        local e = Estimates.new(Data)
        local p = {id=10, main_job='NIN', main_job_level=99, sub_job='SAM', sub_job_level=30}
        local gear = {complete=true, values={haste_gear=25, store_tp=10},
            slots={main={weapon=true, skill=9, delay=227}, sub={weapon=true, skill=9, delay=227}}}
        local unbuffed, unbuffed_partial=e:read(p,gear)
        assert(unbuffed.haste_total==25 and not unbuffed_partial)
        assert(e:sync({580}))
        local geo, geo_partial=e:read(p,gear)
        assert(math.abs(geo.haste_magic-29.9)<0.05 and geo_partial)
        assert(e:sync({565,228}))
        local geomancy_and_embrava=e:read(p,gear)
        assert(geomancy_and_embrava.haste_magic==(266-153)*100/1024)
        assert(e:sync({214,214}))
        local marches=e:read(p,gear)
        assert(marches.haste_magic==(163+126)*100/1024)
        assert(e:sync({33}))
        local first, partial=e:read(p,gear)
        assert(partial and first.haste_magic==15000/1024 and first.dw_needed>0)
        local function spell(id)
            e:action({category=4,param=id,targets={{id=10,actions={{message=230}}}}},10)
        end
        spell(511)
        assert(e:sync({33}))
        local seen, seen_partial=e:read(p,gear)
        assert(seen.haste_magic==30700/1024 and not seen_partial)
        spell(420)
        assert(e:sync({33,214}))
        local values, march_partial, caps=e:read(p,gear)
        assert(caps.haste_magic and values.haste_magic==43.75 and values.haste_total==68.75)
        assert(march_partial)
        assert(values.dw_needed==1 and values.tp_per_hit==68 and values.hits_to_ws==15)
        e:action({category=6,param=109,targets={{id=10,actions={{message=420,param=11}}}}},10)
        assert(e:sync({33,321}))
        local rolled, roll_partial=e:read(p,gear)
        -- Delay floor(227 * .65) = 147. Base TP 55, with 10 gear + 15 trait + 40 roll gives 90.
        assert(rolled.tp_per_hit==90 and rolled.hits_to_ws==12 and not roll_partial)
        assert(not e:sync({33,321}))
        spell(79); assert(e:sync({13,321}))
        local slowed=e:read(p,gear)
        assert(slowed.haste_magic<0 and slowed.dw_needed>values.dw_needed)
        local unknown=e:read(p,{complete=false, values={}, slots={}})
        assert(unknown.haste_total==nil and unknown.tp_per_hit==nil)

        -- SAM99 with a 450-delay great katana and Hasso: 102/1024 JA haste,
        -- 127 base TP, then +30 trait Store TP gives 165 TP and 7 landed hits.
        local sam=Estimates.new(Data)
        sam:sync({353})
        local hasso, hasso_partial=sam:read({main_job='SAM',main_job_level=99},
            {complete=true,values={},slots={main={skill=10,delay=450}}})
        assert(hasso.haste_total==10200/1024 and hasso.haste_ja==10200/1024)
        assert(hasso.tp_per_hit==165 and hasso.hits_to_ws==7 and not hasso_partial)
    """)
