-- SAM: stance overlays, player-triggered JA gear and weather on hybrid Jinpu.
local M={id=12}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    mode_order={
        Proc={'Off','On'},
        Weapon={'Masamune','Dojikiri'},
        Idle={'Normal','Defensive','Recovery'},
        Engaged={'Normal','Accuracy','Defensive','SubtleBlow'},
        WS={'Normal','Accuracy','AttackCapped'},
    },
    destinations={
        {path={'engaged','SubtleBlow'},family='status',sparse=true},
        {path={'engaged','Ionis'},family='status',sparse=true},
        {path={'precast','RA','Flurry0'},family='action',sparse=true},
        {path={'midcast','RA'},family='action',sparse=true},
        {path={'precast','JA','Hagakure'},family='action'},
        {path={'precast','JA','Konzen-ittai'},family='action'},
        {path={'precast','JA','Shikikoyo'},family='action'},
        {path={'precast','JA','Hamanoha'},family='action'},
        {path={'precast','JA','Blade Bash'},family='action'},
        {path={'precast','WS','Meikyo Shisui'},family='ws'},
        {path={'precast','WS','Tachi: Kagero'},family='ws'},
        {path={'precast','WS','Tachi: Goten'},family='ws'},
        {path={'precast','WS','Tachi: Koki'},family='ws'},
        {path={'precast','WS','Tachi: Ageha'},family='ws'},
        {path={'precast','WS','Tachi: Rana'},family='ws'},
        {path={'precast','WS','Tachi: Kaiten'},family='ws'},
        {path={'precast','WS','Tachi: Mumei'},family='ws'},
        {path={'precast','WS','Impulse Drive'},family='ws'},
        {path={'precast','WS','Stardiver'},family='ws'},
        {path={'precast','WS','Sonic Thrust'},family='ws'},
        {path={'precast','WS','Apex Arrow'},family='ws'},
        {path={'engaged','Weapon','Masamune'},family='status',sparse=true},
        {path={'engaged','Weapon','Masamune','Accuracy'},family='status',sparse=true},
        {path={'engaged','Weapon','Masamune','Defensive'},family='status',sparse=true},
        {path={'engaged','Weapon','Dojikiri'},family='status',sparse=true},
        {path={'engaged','Weapon','Dojikiri','Accuracy'},family='status',sparse=true},
        {path={'engaged','Weapon','Dojikiri','Defensive'},family='status',sparse=true},
        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','Recovery'},family='status',variant='Recovery'},
        {path={'engaged'},family='status'},
        {path={'engaged','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','AttackCapped'},family='ws',variant='AttackCapped',sparse=true},
        {path={'precast','WS','Proc'},family='ws',sparse=true},
        {path={'precast','WS','Tachi: Fudo'},family='ws'},
        {path={'precast','WS','Tachi: Fudo','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Tachi: Fudo','AttackCapped'},family='ws',variant='AttackCapped',sparse=true},
        {path={'precast','WS','Tachi: Shoha'},family='ws'},
        {path={'precast','WS','Tachi: Shoha','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Tachi: Shoha','AttackCapped'},family='ws',variant='AttackCapped',sparse=true},
        {path={'precast','WS','Tachi: Kasha'},family='ws'},
        {path={'precast','WS','Tachi: Kasha','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Tachi: Kasha','AttackCapped'},family='ws',variant='AttackCapped',sparse=true},
        {path={'precast','WS','Tachi: Gekko'},family='ws'},
        {path={'precast','WS','Tachi: Gekko','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Tachi: Gekko','AttackCapped'},family='ws',variant='AttackCapped',sparse=true},
        {path={'precast','WS','Tachi: Jinpu'},family='ws'},
        {path={'precast','WS','Tachi: Jinpu','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Tachi: Jinpu','AttackCapped'},family='ws',variant='AttackCapped',sparse=true},
        {path={'precast','FC'},family='action'},
        {path={'precast','JA'},family='action'},
        {path={'precast','JA','Sekkanoki'},family='action'},
        {path={'precast','JA','Sengikori'},family='action'},
        {path={'precast','JA','Meditate'},family='action'},
        {path={'precast','JA','Meikyo Shisui'},family='action'},
        {path={'precast','JA','Hasso'},family='action'},
        {path={'precast','JA','Seigan'},family='action'},
        {path={'precast','JA','Third Eye'},family='action'},
        {path={'idle','Hasso'},family='status'},
        {path={'idle','Seigan'},family='status'},
        {path={'idle','Third Eye'},family='status'},
        {path={'engaged','Hasso'},family='status'},
        {path={'engaged','Seigan'},family='status'},
        {path={'engaged','Third Eye'},family='status'},
        {path={'precast','WS','Tachi: Jinpu','Weather'},family='ws'},
        {path={'precast','WS','Sekkanoki'},family='ws'},
        {path={'precast','WS','Sengikori'},family='ws'},
        {path={'utility','Meikyo'},family='utility',sparse=true},
        {path={'utility','Doom'},family='utility'},
    },
}

local function meikyo_active(buffs)
    return buffs and (buffs[54] or buffs['meikyo shisui'] or buffs['Meikyo Shisui'])
end

function M.aftercast(spell,ctx,_,_,routing)
    if not (ctx and ctx.settings and ctx.settings.features and ctx.settings.features.sam
        and ctx.settings.features.sam.meikyo_cancel_low_tp) then return end
    if not (ctx.settings.protections and ctx.settings.protections.buff_cancel) then return end
    if not spell or spell.interrupted then return end
    if spell.type~='WeaponSkill' and spell.action_type~='WeaponSkill' and spell.prefix~='/weaponskill' then return end
    if not meikyo_active(ctx.buffs) then return end
    if type(ctx.player.tp)=='number' and ctx.player.tp<1000 and routing and routing.cancel_buff then
        routing.cancel_buff(54)
    end
end

function M.action_paths(phase,spell,day,weather,ctx)
    if not spell then return end
    local name=spell.english or ''
    if phase=='precast' then
        if spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill' or spell.prefix=='/weaponskill' then
            local named={'precast','WS',name}
            local ws_mode=ctx.modes.WS
            local has_named_variant=ws_mode and ws_mode~='Normal' and ctx.has_set({'precast','WS',name,ws_mode})
            local base=(ctx.has_set(named) or has_named_variant) and named or {'precast','WS'}
            local paths={base}
            if ws_mode=='AttackCapped' and base==named and not has_named_variant
                and ctx.has_set({'precast','WS','AttackCapped'}) then
                paths[#paths+1]={'precast','WS','AttackCapped'}
            end
            if name=='Tachi: Jinpu' and (day==2 or weather==2) then
                paths[#paths+1]={'precast','WS',name,'Weather'}
            end
            if (ctx.buffs['Sekkanoki'] or ctx.buffs['sekkanoki']) then paths[#paths+1]={'precast','WS','Sekkanoki'} end
            if (ctx.buffs['Sengikori'] or ctx.buffs['sengikori']) then paths[#paths+1]={'precast','WS','Sengikori'} end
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
    local base
    if status==0 or status=='Idle' then base='idle' end
    if status==1 or status=='Engaged' then base='engaged' end
    if not base then return end
    local paths={{base}}
    for _,buff in ipairs({'Hasso','Seigan','Third Eye'}) do
        if ctx.buffs[buff] or ctx.buffs[buff:lower()] then paths[#paths+1]={base,buff} end
    end
    if ctx.modes.Weapon and (status==1 or status=='Engaged') then
        local path={'engaged','Weapon',ctx.modes.Weapon}
        paths[#paths+1]=path
        local mode=ctx.modes.Engaged
        if mode=='Accuracy' or mode=='Defensive' then
            paths[#paths+1]={'engaged','Weapon',ctx.modes.Weapon,mode}
        end
    end
    return paths
end

function M.action_overlays(phase,spell,ctx,add)
    local name,buffs=spell.english or '',ctx.buffs
    if spell.action_type=='Ranged Attack' or spell.type=='Ranged Attack' or spell.prefix=='/range' then
        if phase=='precast' then add('precast','RA','Flurry0') elseif phase=='midcast' then add('midcast','RA') end
    elseif phase=='precast' and (spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill' or spell.prefix=='/weaponskill') then
        if meikyo_active(buffs) then add('precast','WS','Meikyo Shisui') end
        if ctx.modes.Proc=='On' then add('precast','WS','Proc') end
    end
    if ctx.settings and ctx.settings.features and ctx.settings.features.sam
        and ctx.settings.features.sam.meikyo_hold and meikyo_active(buffs) then
        add('utility','Meikyo')
    end
end

function M.status_overlays(phase,ctx,add)
    if phase=='engaged' and ctx.buffs.ionis then add('engaged','Ionis') end
    if ctx.settings and ctx.settings.features and ctx.settings.features.sam
        and ctx.settings.features.sam.meikyo_hold and meikyo_active(ctx.buffs) then
        add('utility','Meikyo')
    end
end

return M
