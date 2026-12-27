-- Numeric sources are the BG Wiki mechanic pages under https://www.bg-wiki.com/ffxi/.
-- IDs are from Windower's spells, buffs, job_abilities and action_messages resources.
local function source(page) return 'https://www.bg-wiki.com/ffxi/' .. page end

return {
    -- Attack_Speed: units of 1/1024 unless otherwise stated.
    caps={gear=256, magic=448, ja=256, total=80, source=source('Attack_Speed')},
    spells={
        [57]={33,150,source('Haste')}, [358]={33,153,source('Hastega')},
        [511]={33,307,source('Haste_II')}, [530]={33,102,source('Refueling')},
        [661]={33,150,source('Animating_Wail')}, [710]={33,307,source('Erratic_Flutter')},
        [417]={214,126,source('Honor_March'), true},
        [419]={214,108,source('Advancing_March'), true},
        [420]={214,163,source('Victory_March'), true},
        [56]={13,-150,source('Slow'), true}, [357]={13,-150,source('Slow'), true},
        [79]={13,-169,source('Slow_II'), true},
    },
    -- Use full-skill base potency, without equipment or special ability bonuses.
    -- A single unidentified March is treated as Victory March.
    magic={
        [13]={-300,source('Slow'), true}, [33]={150,source('Haste'), true},
        [214]={163,source('Victory_March'), true}, [228]={266,source('Embrava'), true},
        [565]={-153,source('Geo-Slow'), true}, [580]={306,source('Geo-Haste'), true},
        [604]={150,source('Mighty_Guard')},
    },
    march_fallbacks={420,417,419},
    -- Full-skill Geomancy+ and March+ models. Python previews are checked
    -- against these values in test_buff_casters.py.
    caster_gear={
        geo={base=306, bonus_num=111, bonus_den=10,
            source='https://www.ffxiah.com/forum/topic/52145/finally-releasing-this-addon-gearinfo/6/'},
        slow={base=153, bonus_num=512, bonus_den=100,
            source='https://forum.square-enix.com/ffxi/threads/48432-Effect-Values-of-Indicolure-Enfeebling-Spells'},
        march={[417]={'honor',4}, [419]={'advancing',8}, [420]={'victory',8},
            source='https://wiki.ffo.jp/html/2151.html'},
    },
    -- Hasso and Last Resort require two-handed weapons. Samba status alone does not imply a dazed target.
    ja={
        [126]={256,source('Spirit_Surge')}, [353]={102,source('Hasso')},
        [380]={51,source('Haste_Samba'), true},
    },
    rolls={
        -- A middle base potency for a roll whose number was missed.
        [321]={ability=109, fallback=7, gear=4, values={8,32,10,12,14,4,16,20,22,24,40}, source=source('Samurai_Roll')},
        [333]={ability=121, fallback=6, gear=1, values={2,3,4,11,5,6,7,8,1,10,12}, source=source("Blitzer%27s_Roll")},
    },
    traits={
        dw={source=source('Dual_Wield'), NIN={{10,10},{25,15},{45,25},{65,30},{85,35}},
            DNC={{20,10},{40,15},{60,25},{80,30}}, THF={{83,10},{90,15},{98,25}}},
        ma={source=source('Martial_Arts'), MNK={{1,80},{16,100},{31,120},{46,140},{61,160},{75,180},{82,200}},
            PUP={{25,80},{50,100},{75,120},{87,140},{97,160}}},
        stp={source=source('Store_TP'), SAM={{10,10},{30,15},{50,20},{70,25},{90,30}}},
        blows={source=source('Desperate_Blows'), DRK={{15,5},{30,10},{45,15}}},
    },
    -- Floor the piecewise base return, then floor again after Store TP.
    tp={source=source('Tactical_Points'), segments={
        {900,173,28},{720,161,24},{630,154,28},{540,149,20},{180,61,88},{0,61,63,180},
    }, h2h_base=480, h2h_min_swing=48},
}
