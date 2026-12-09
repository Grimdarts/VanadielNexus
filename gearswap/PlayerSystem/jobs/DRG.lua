-- DRG: Jump, wyvern trigger gear and native pet Breath routing. All abilities are manual.
local M={id=14}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    mode_order={
        Idle={'Normal','Defensive','Wyvern'},
        Engaged={'Normal','Accuracy','Defensive','SubtleBlow','PDL','Crit'},
    },
    destinations={
        {path={'midcast','HB_Trigger'},family='action',sparse=true},
        {path={'precast','JA','Spirit Surge'},family='action'},
        {path={'precast','JA','Deep Breathing'},family='action'},
        {path={'precast','JA','Steady Wing'},family='action'},
        {path={'precast','JA','Dragon Breaker'},family='action'},
        {path={'precast','JA','Jump','Accuracy'},family='action',sparse=true},
        {path={'precast','JA','High Jump','Accuracy'},family='action',sparse=true},
        {path={'precast','JA','Spirit Jump','Accuracy'},family='action',sparse=true},
        {path={'precast','JA','Soul Jump','Accuracy'},family='action',sparse=true},
        {path={'pet_midcast','SteadyWing'},family='pet',sparse=true},
        {path={'engaged','Hasso'},family='status',sparse=true},
        {path={'engaged','Seigan'},family='status',sparse=true},
        {path={'engaged','Wyvern'},family='status',sparse=true},
        {path={'engaged','SpiritSurge'},family='status',sparse=true},
        {path={'engaged','SubtleBlow'},family='status',sparse=true},
        {path={'engaged','PDL'},family='status',sparse=true},
        {path={'engaged','Crit'},family='status',sparse=true},
        {path={'precast','WS','Stardiver','DayBonus'},family='ws',sparse=true},
        {path={'precast','WS','Impulse Drive','HighTP'},family='ws',sparse=true},
        {path={'precast','WS','Diarmuid'},family='ws'},
        {path={'precast','WS','Drakesbane'},family='ws'},
        {path={'precast','WS','Geirskogul'},family='ws'},
        {path={'precast','WS','Sonic Thrust'},family='ws'},
        {path={'precast','WS','Raiden Thrust'},family='ws'},
        {path={'precast','WS','Leg Sweep'},family='ws'},
        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','Wyvern'},family='status',variant='Wyvern'},
        {path={'engaged'},family='status'},
        {path={'engaged','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Stardiver'},family='ws'},
        {path={'precast','WS','Stardiver','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Camlann\'s Torment'},family='ws'},
        {path={'precast','WS','Camlann\'s Torment','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Impulse Drive'},family='ws'},
        {path={'precast','WS','Impulse Drive','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Savage Blade'},family='ws'},
        {path={'precast','WS','Savage Blade','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','FC'},family='action'},
        {path={'precast','FC','HealingBreath'},family='action'},
        {path={'precast','JA'},family='action'},
        {path={'precast','JA','Jump'},family='action'},
        {path={'precast','JA','High Jump'},family='action'},
        {path={'precast','JA','Spirit Jump'},family='action'},
        {path={'precast','JA','Soul Jump'},family='action'},
        {path={'precast','JA','Super Jump'},family='action'},
        {path={'precast','JA','Angon'},family='action'},
        {path={'precast','JA','Ancient Circle'},family='action'},
        {path={'precast','JA','Spirit Link'},family='action'},
        {path={'precast','JA','Restoring Breath'},family='action'},
        {path={'precast','JA','Smiting Breath'},family='action'},
        {path={'precast','JA','Call Wyvern'},family='action'},
        {path={'pet_midcast','Breath'},family='pet'},
        {path={'pet_midcast','HealingBreath'},family='pet'},
        {path={'pet_midcast','ElementalBreath'},family='pet'},
        {path={'pet_midcast','RemoveBreath'},family='pet'},
        {path={'utility','Doom'},family='utility'},
    },
}

local healing_sub={WHM=true,BLM=true,RDM=true,SMN=true,BLU=true,SCH=true,GEO=true}
local hybrid_sub={PLD=true,DRK=true,NIN=true,BRD=true,RUN=true}
local stardiver_days={[3]=true,[6]=true,[7]=true}

local function breath_trigger(ctx)
    local vitals=ctx.player.vitals or ctx.player
    local has_armet=ctx.has_set({'midcast','HB_Trigger'})
    local hpp_cfg=ctx.settings and ctx.settings.features and ctx.settings.features.drg
        and ctx.settings.features.drg.breath_hpp or {}
    local threshold
    if healing_sub[ctx.sub] then
        threshold=has_armet and (hpp_cfg.mage_armet or 65) or (hpp_cfg.mage or 50)
    elseif hybrid_sub[ctx.sub] then
        threshold=has_armet and (hpp_cfg.hybrid_armet or 45) or (hpp_cfg.hybrid or 33)
    end
    return ctx.pet and ctx.pet.isvalid and threshold and vitals.hpp and vitals.hpp<=threshold
end

function M.precast_intercept(spell,ctx,env,notify)
    if not (ctx and ctx.settings and ctx.settings.features and ctx.settings.features.drg
        and ctx.settings.features.drg.dismiss_guard) then return false end
    if not spell or spell.english~='Dismiss' then return false end
    if spell.action_type~='Ability' and spell.prefix~='/jobability' and spell.prefix~='/pet' then return false end
    local pet=ctx.pet
    if pet and pet.isvalid and type(pet.hpp)=='number' and pet.hpp<100 then
        if env and env.cancel_spell then env.cancel_spell() end
        if notify then
            notify(('Dismiss blocked: wyvern is at %d%% HP (must be 100%%).'):format(pet.hpp))
        end
        return true
    end
    return false
end

function M.pet_action(spell)
    local name=spell and spell.english
    return name=='Restoring Breath' or name=='Smiting Breath' or name=='Steady Wing'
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

            return paths,'WS'
        end
        if spell.action_type=='Ability' or spell.prefix=='/jobability' then
            local path={'precast','JA',name}
            return {ctx.has_set(path) and path or {'precast','JA'}}
        end
        if spell.action_type=='Magic' then
            local trigger={'precast','FC','HealingBreath'}
            if breath_trigger(ctx) and ctx.has_set(trigger) then return {trigger} end
            return {{'precast','FC'}}
        end
    elseif phase=='midcast' and spell.action_type=='Magic' then
        if breath_trigger(ctx) and ctx.has_set({'midcast','HB_Trigger'}) then
            return {{'midcast','HB_Trigger'}}
        end
    end
    if phase=='pet_midcast' and name:find('Breath',1,true) then
        local family=name:match('^Healing Breath') and 'HealingBreath'
            or name:match('^Remove ') and 'RemoveBreath' or 'ElementalBreath'
        local special={'pet_midcast',family}
        return {ctx.has_set(special) and special or {'pet_midcast','Breath'}}
    end
end

function M.status_paths(status,ctx)
    if status==0 or status=='Idle' then
        if ctx.pet and ctx.pet.isvalid and ctx.modes.Idle=='Normal' and ctx.has_set({'idle','Wyvern'}) then
            return {{'idle','Wyvern'}}
        end
        return {{'idle'}}
    end
    if status==1 or status=='Engaged' then return {{'engaged'}} end
end

function M.action_overlays(phase,spell,ctx,add)
    local name,buffs=spell.english or '',ctx.buffs
    if phase=='precast' and (spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill' or spell.prefix=='/weaponskill') then
        if name=='Impulse Drive' and type(ctx.player.tp)=='number'
            and ctx.player.tp>=ctx.settings.features.drg.high_tp then add('precast','WS',name,'HighTP') end
        if name=='Stardiver' and stardiver_days[ctx.day] then add('precast','WS','Stardiver','DayBonus') end
    end
    if phase=='precast' and ctx.modes.Engaged=='Accuracy' and name:match('Jump$') then
        add('precast','JA',name,'Accuracy')
    end
    if phase=='pet_midcast' and name=='Steady Wing' then add('pet_midcast','SteadyWing') end
end

function M.status_overlays(phase,ctx,add)
    if phase~='engaged' then return end
    if ctx.pet and ctx.pet.isvalid then add('engaged','Wyvern') end
    if ctx.buffs.hasso then add('engaged','Hasso') end
    if ctx.buffs.seigan then add('engaged','Seigan') end
    if ctx.buffs['spirit surge'] then add('engaged','SpiritSurge') end
end

return M
