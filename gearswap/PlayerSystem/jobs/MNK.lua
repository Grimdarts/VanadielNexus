-- MNK: hand-to-hand and kick routes with Impetus and Footwork after the selected mode.
local M={id=2}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    mode_order={
        SpecialDefense={'Off','CaitSith'},
        Weapon={'Unset','Verethragna','Godhands','Staff','Proc'},
        Idle={'Normal','Defensive','Recovery'},
        Engaged={'Normal','Accuracy','Defensive','SubtleBlow'},
    },
    destinations={
        {path={'idle','Boost'},family='status',sparse=true},
        {path={'engaged','Boost'},family='status',sparse=true},
        {path={'engaged','Weapon','Verethragna'},family='status',sparse=true},
        {path={'engaged','Weapon','Godhands'},family='status',sparse=true},
        {path={'engaged','Weapon','Staff'},family='status',sparse=true},
        {path={'engaged','Weapon','Proc'},family='status',sparse=true},
        {path={'precast','JA','Boost','Idle'},family='action',sparse=true},
        {path={'precast','JA','Counterstance'},family='action'},
        {path={'precast','JA','Hundred Fists'},family='action'},
        {path={'precast','JA','Perfect Counter'},family='action'},
        {path={'precast','JA','Formless Strikes'},family='action'},
        {path={'utility','Counterstance'},family='utility',sparse=true},
        {path={'utility','HundredFists'},family='utility',sparse=true},
        {path={'utility','PerfectCounter'},family='utility',sparse=true},
        {path={'utility','FormlessStrikes'},family='utility',sparse=true},
        {path={'utility','CaitSith'},family='utility',sparse=true},
        {path={'precast','WS','Raging Fists'},family='ws'},
        {path={'precast','WS','Asuran Fists'},family='ws'},
        {path={'precast','WS',"Ascetic's Fury"},family='ws'},
        {path={'precast','WS','Maru Kala'},family='ws'},
        {path={'precast','WS','Shell Crusher'},family='ws'},
        {path={'precast','WS','Cataclysm'},family='ws'},
        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','Recovery'},family='status',variant='Recovery'},
        {path={'engaged'},family='status'},
        {path={'engaged','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'engaged','SubtleBlow'},family='status',variant='SubtleBlow'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Victory Smite'},family='ws'},
        {path={'precast','WS','Victory Smite','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Howling Fist'},family='ws'},
        {path={'precast','WS','Howling Fist','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Dragon Kick'},family='ws'},
        {path={'precast','WS','Dragon Kick','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Tornado Kick'},family='ws'},
        {path={'precast','WS','Tornado Kick','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Shijin Spiral'},family='ws'},
        {path={'precast','WS','Shijin Spiral','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','FC'},family='action'},
        {path={'precast','JA'},family='action'},
        {path={'precast','JA','Chakra'},family='action'},
        {path={'precast','JA','Boost'},family='action'},
        {path={'precast','JA','Dodge'},family='action'},
        {path={'precast','JA','Focus'},family='action'},
        {path={'precast','JA','Mantra'},family='action'},
        {path={'precast','JA','Chi Blast'},family='action'},
        {path={'precast','JA','Footwork'},family='action'},
        {path={'precast','JA','Impetus'},family='action'},
        {path={'engaged','Impetus'},family='status'},
        {path={'engaged','Footwork'},family='status'},
        {path={'precast','WS','Impetus'},family='ws'},
        {path={'precast','WS','Footwork'},family='ws'},
        {path={'utility','Doom'},family='utility'},
    },
}

local kick_ws={['Tornado Kick']=true,['Dragon Kick']=true}
local impetus_ws={['Victory Smite']=true,["Ascetic's Fury"]=true}
local boost_until
local impetus_hits=0

local function boost_active(buffs)
    return buffs and (buffs[45] or buffs[615] or buffs.boost or buffs.Boost)
end

local function impetus_active(buffs)
    return buffs and (buffs[461] or buffs.impetus or buffs.Impetus)
end

function M.reset()
    boost_until=nil
    impetus_hits=0
end

M.events={
    action=function(ctx,action)
        if not impetus_active(ctx and ctx.buffs) then
            impetus_hits=0
            return
        end
        if not (action and ctx.player and action.actor_id==ctx.player.id and action.category==1) then return end
        for _,target in ipairs(action.targets or {}) do
            for _,act in ipairs(target.actions or {}) do
                local msg=act.message
                if msg==1 or msg==67 then
                    impetus_hits=math.min(50,impetus_hits+1)
                elseif msg==15 or msg==63 then
                    impetus_hits=0
                end
            end
        end
    end,
}

function M.tick(now)
    if boost_until and now>=boost_until then
        boost_until=nil
        return true
    end
end

function M.aftercast(spell,ctx,_,notify)
    if not spell then return end
    local name=spell.english
    if spell.interrupted then
        if name=='Boost' then boost_until=nil end
        return
    end
    if spell.action_type~='Ability' and spell.prefix~='/jobability' then return end
    local mnk=ctx and ctx.settings and ctx.settings.features and ctx.settings.features.mnk
    if name=='Boost' then
        local grace=mnk and mnk.boost_grace or 0
        if grace>0 and ctx.now then boost_until=ctx.now()+grace end
        if mnk and mnk.boost_warcry_guard and (ctx.buffs[68] or ctx.buffs.warcry or ctx.buffs.Warcry) and notify then
            notify('Boost used while Warcry is active (Warcry blocks Boost).')
        end
    elseif name=='Warcry' and mnk and mnk.boost_warcry_guard and notify then
        local holding=boost_until and ctx.now and ctx.now()<boost_until
        if boost_active(ctx.buffs) or holding then
            notify('Warcry used while Boost is active (Warcry overwrites Boost).')
        end
    end
end

function M.action_paths(phase,spell,day,weather,ctx)
    if not spell then return end
    local name=spell.english or ''
    if phase=='precast' then
        if spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill' or spell.prefix=='/weaponskill' then
            local named={'precast','WS',name}
            local base=(ctx.has_set(named) or (ctx.modes.WS=='Accuracy'
                and ctx.has_set({'precast','WS',name,'Accuracy'}))) and named or {'precast','WS'}
            local paths={base}
            if not impetus_active(ctx.buffs) then
                impetus_hits=0
            elseif impetus_ws[name] then
                local mnk=ctx.settings and ctx.settings.features and ctx.settings.features.mnk
                local need=(ctx.modes.WS=='Accuracy') and (mnk and mnk.impetus_accuracy_hits or 9)
                    or (mnk and mnk.impetus_hits or 6)
                if impetus_hits>=need then paths[#paths+1]={'precast','WS','Impetus'} end
            end
            if kick_ws[name] and (ctx.buffs['Footwork'] or ctx.buffs['footwork']) then paths[#paths+1]={'precast','WS','Footwork'} end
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

function M.status_paths(status,ctx)
    if status==0 or status=='Idle' then return {{'idle'}} end
    if status~=1 and status~='Engaged' then return end
    local paths={{'engaged'}}
    if (ctx.buffs['Impetus'] or ctx.buffs['impetus']) then paths[#paths+1]={'engaged','Impetus'} end
    if (ctx.buffs['Footwork'] or ctx.buffs['footwork']) then paths[#paths+1]={'engaged','Footwork'} end
    return paths
end

function M.action_overlays(phase,spell,ctx,add)
    local name,buffs=spell.english or '',ctx.buffs
    if phase=='precast' and name=='Boost' and (ctx.status==0 or ctx.status=='Idle') then
        add('precast','JA','Boost','Idle')
    end
end

function M.status_overlays(phase,ctx,add)
    if phase=='engaged' and ctx.modes.Weapon and ctx.modes.Weapon~='Unset' then
        add('engaged','Weapon',ctx.modes.Weapon)
    end
    if boost_active(ctx.buffs) then
        boost_until=nil
        add(phase,'Boost')
    elseif boost_until then
        if ctx.now and ctx.now()<boost_until then add(phase,'Boost')
        else boost_until=nil end
    end
    for _,buff in ipairs({{'counterstance','Counterstance'},{'hundred fists','HundredFists'},
        {'perfect counter','PerfectCounter'},{'formless strikes','FormlessStrikes'}}) do
        if ctx.buffs[buff[1]] then add('utility',buff[2]) end
    end
    if ctx.modes.SpecialDefense=='CaitSith' then add('utility','CaitSith') end
end

return M
