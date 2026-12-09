-- RNG: Flurry snapshot and ranged modes. The shared rare-ammo guard applies to RA and ranged WS.
local M={id=11}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    mode_order={
        Idle={'Normal','Defensive','Recovery'},
        Engaged={'Normal','Accuracy','Defensive','SubtleBlow','PDL'},
        Ranged={'Normal','Accuracy','Crit','StoreTP','HighAccuracy'},
        Flurry={'Auto','Flurry0','Flurry1','Flurry2'},
    },
    destinations={
        {path={'midcast','RA','Ammo','Normal'},family='action',sparse=true},
        {path={'midcast','RA','Ammo','Accuracy'},family='action',sparse=true},
        {path={'precast','WS','Ammo','Ranged'},family='ws',sparse=true},
        {path={'precast','WS','Ammo','Magic'},family='ws',sparse=true},
        {path={'precast','WS','Ammo','Melee'},family='ws',sparse=true},
        {path={'precast','RA','Flurry0'},family='action',sparse=true},
        {path={'precast','RA','Velocity'},family='action',sparse=true},
        {path={'precast','RA','Gastraphetes'},family='action',sparse=true},
        {path={'precast','RA','Perun'},family='action',sparse=true},
        {path={'midcast','RA','TrueShot'},family='action',sparse=true},
        {path={'midcast','RA','VelocityShot'},family='action',sparse=true},
        {path={'midcast','RA','DoubleShot','Critical'},family='action',sparse=true},
        {path={'midcast','RA','Camouflage'},family='action',sparse=true},
        {path={'midcast','RA','UnlimitedShot'},family='action',sparse=true},
        {path={'midcast','RA','Overkill'},family='action',sparse=true},
        {path={'midcast','RA','StoreTP'},family='action',sparse=true},
        {path={'midcast','RA','HighAccuracy'},family='action',sparse=true},
        {path={'utility','Camouflage'},family='utility',sparse=true},
        {path={'precast','JA','Eagle Eye Shot'},family='action'},
        {path={'precast','JA','Bounty Shot'},family='action'},
        {path={'engaged','SubtleBlow'},family='status',sparse=true},
        {path={'engaged','PDL'},family='status',sparse=true},
        {path={'precast','WS','MaxTP'},family='ws'},
        {path={'precast','WS','Critical'},family='ws',sparse=true},
        {path={'precast','WS','Apex Arrow'},family='ws'},
        {path={'precast','WS','Evisceration'},family='ws'},
        {path={'precast','WS','Rampage'},family='ws'},
        {path={'precast','RA','Gastraphetes','Flurry0'},family='action',sparse=true},
        {path={'precast','RA','Gastraphetes','Flurry1'},family='action',sparse=true},
        {path={'precast','RA','Gastraphetes','Flurry2'},family='action',sparse=true},
        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','Recovery'},family='status',variant='Recovery'},
        {path={'engaged'},family='status'},
        {path={'engaged','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Trueflight'},family='ws'},
        {path={'precast','WS','Trueflight','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Wildfire'},family='ws'},
        {path={'precast','WS','Wildfire','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Last Stand'},family='ws'},
        {path={'precast','WS','Last Stand','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Coronach'},family='ws'},
        {path={'precast','WS','Coronach','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Jishnu\'s Radiance'},family='ws'},
        {path={'precast','WS','Jishnu\'s Radiance','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Savage Blade'},family='ws'},
        {path={'precast','WS','Savage Blade','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','FC'},family='action'},
        {path={'precast','JA'},family='action'},
        {path={'precast','JA','Velocity Shot'},family='action'},
        {path={'precast','JA','Sharpshot'},family='action'},
        {path={'precast','JA','Scavenge'},family='action'},
        {path={'precast','JA','Shadowbind'},family='action'},
        {path={'precast','JA','Barrage'},family='action'},
        {path={'precast','JA','Double Shot'},family='action'},
        {path={'precast','RA'},family='action'},
        {path={'precast','RA','Flurry1'},family='action',variant='Flurry1'},
        {path={'precast','RA','Flurry2'},family='action',variant='Flurry2'},
        {path={'midcast','RA'},family='action'},
        {path={'midcast','RA','Accuracy'},family='action',variant='Accuracy'},
        {path={'midcast','RA','Crit'},family='action',variant='Crit'},
        {path={'midcast','RA','Double Shot'},family='action'},
        {path={'midcast','RA','Barrage'},family='action'},
        {path={'midcast','RA','Aftermath'},family='action'},
        {path={'precast','WS','Trueflight','Weather'},family='ws'},
        {path={'precast','WS','Wildfire','Weather'},family='ws'},
        {path={'utility','Doom'},family='utility'},
    },
}

local weather_ws={Trueflight=6,Wildfire=0}
local crit_ws={["Jishnu's Radiance"]=true,Evisceration=true,Rampage=true}

local function armageddon_am3(ctx)
    local buffs=ctx.buffs
    return ctx.equipment and ctx.equipment.range=='Armageddon'
        and buffs and (buffs[272] or buffs['aftermath: lv.3'] or buffs['Aftermath: Lv.3'])
end

function M.aftercast(spell,ctx,env)
    if not (ctx and ctx.settings and ctx.settings.features and ctx.settings.features.rng
        and ctx.settings.features.rng.shadowbind_timer) then return end
    if not spell or spell.interrupted or spell.english~='Shadowbind' then return end
    local target_name=tostring((spell.target and spell.target.name) or 'Target'):gsub('"','')
    if env and env.windower and env.windower.send_command then
        pcall(env.windower.send_command,('timers c "Shadowbind [%s]" 42 down'):format(target_name))
    end
end

function M.action_paths(phase,spell,day,weather,ctx)
    if not spell then return end
    local name=spell.english or ''
    local buffs=ctx.buffs
    if spell.action_type=='Ranged Attack' or spell.type=='Ranged Attack' or spell.prefix=='/range' then
        if phase=='precast' then
            local flurry=ctx.modes.Flurry or 'Auto'
            if flurry=='Auto' then
                flurry=(buffs[581] or buffs['Flurry II'] or buffs['flurry ii']) and 'Flurry2'
                    or (buffs[265] or buffs.Flurry or buffs.flurry) and 'Flurry1' or 'Flurry0'
            end
            local paths={{'precast','RA'}}
            if ctx.has_set({'precast','RA',flurry}) then paths[1]={'precast','RA',flurry} end
            if ctx.equipment and ctx.equipment.range=='Gastraphetes' then
                if ctx.has_set({'precast','RA','Gastraphetes'}) then paths[#paths+1]={'precast','RA','Gastraphetes'} end
                paths[#paths+1]={'precast','RA','Gastraphetes',flurry}
            end
            return paths
        end
        if phase=='midcast' then
            local paths={{'midcast','RA'}}
            for _,buff in ipairs({'Double Shot','Barrage'}) do
                if buffs[buff] or buffs[buff:lower()] then paths[#paths+1]={'midcast','RA',buff} end
            end
            if buffs[270] or buffs[271] or buffs[272] or buffs['aftermath: lv.1']
                or buffs['aftermath: lv.2'] or buffs['aftermath: lv.3'] then
                paths[#paths+1]={'midcast','RA','Aftermath'}
            end
            return paths,'Ranged'
        end
        return
    end
    if phase=='precast' then
        if spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill' or spell.prefix=='/weaponskill' then
            local named={'precast','WS',name}
            local base=(ctx.has_set(named) or (ctx.modes.WS=='Accuracy'
                and ctx.has_set({'precast','WS',name,'Accuracy'}))) and named or {'precast','WS'}
            local paths={base}
            local element=weather_ws[name]
            if element and (day==element or weather==element) then paths[#paths+1]={'precast','WS',name,'Weather'} end
            return paths,'WS'
        end
        if spell.action_type=='Ability' or spell.prefix=='/jobability' then
            local path={'precast','JA',name}
            return {ctx.has_set(path) and path or {'precast','JA'}}
        end
        if spell.action_type=='Magic' then
            return {{'precast','FC'}}
        end
    end
end

function M.status_paths(status)
    if status==0 or status=='Idle' then return {{'idle'}} end
    if status==1 or status=='Engaged' then return {{'engaged'}} end
end

function M.action_overlays(phase,spell,ctx,add)
    local name,buffs=spell.english or '',ctx.buffs
    if phase=='precast' and (spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill' or spell.prefix=='/weaponskill') then
        if crit_ws[name] and (ctx.modes.Ranged=='Crit' or armageddon_am3(ctx)) then
            add('precast','WS','Critical')
        end
        return
    end
    if spell.action_type~='Ranged Attack' and spell.type~='Ranged Attack' and spell.prefix~='/range' then return end
    if phase=='precast' then
        if buffs[371] or buffs['Velocity Shot'] or buffs['velocity shot'] then add('precast','RA','Velocity') end
        if ctx.equipment.range=='Perun' or ctx.equipment.range=='Perun +1' then add('precast','RA','Perun') end
    elseif phase=='midcast' then
        for _,entry in ipairs({{'velocity shot','VelocityShot'},{'camouflage','Camouflage'},
            {'unlimited shot','UnlimitedShot'},{'overkill','Overkill'}}) do
            if buffs[entry[1]] then add('midcast','RA',entry[2]) end
        end
        if ctx.true_shot and ctx.true_shot(ctx,'rng') then add('midcast','RA','TrueShot') end
        if buffs['double shot'] and armageddon_am3(ctx) then add('midcast','RA','DoubleShot','Critical') end
    end
end

function M.status_overlays(phase,ctx,add)
    if ctx.settings.features.rng.camouflage_hold and ctx.buffs.camouflage then add('utility','Camouflage') end
end

return M
