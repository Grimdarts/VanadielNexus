-- RNG: Flurry snapshot and ranged modes. The shared rare-ammo guard applies to RA and ranged WS.
local M={id=11}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    mode_order={
        Idle={'Normal','Defensive','Recovery'},
        Engaged={'Normal','Accuracy','Defensive'},
        Ranged={'Normal','Accuracy','Crit'},
        Flurry={'Auto','Flurry0','Flurry1','Flurry2'},
    },
    destinations={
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

function M.action_paths(phase,spell,day,weather,ctx)
    if not spell then return end
    local name=spell.english or ''
    local buffs=ctx.buffs
    if spell.action_type=='Ranged Attack' or spell.type=='Ranged Attack' or spell.prefix=='/range' then
        if phase=='precast' then
            local flurry=ctx.modes.Flurry
            if flurry=='Auto' then
                local tier=(buffs[581] or buffs['Flurry II'] or buffs['flurry ii']) and 'Flurry2'
                    or (buffs[265] or buffs.Flurry or buffs.flurry) and 'Flurry1'
                if tier and ctx.has_set({'precast','RA',tier}) then return {{'precast','RA',tier}} end
                return {{'precast','RA'}}
            end
            return {{'precast','RA'}},'Flurry'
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

return M
