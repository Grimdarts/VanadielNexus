-- BST: declared master/pet modes, jug and Reward gear, and two-phase Sic/Ready gear.
local M={id=9}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    mode_order={
        Unleash={'Normal','Hold'},
        ReadyGear={'Normal','PreserveMaster'},
        CorrelationMode={'Normal','Favorable'},
        RewardMode={'Equipped','Theta','Zeta','Eta'},
        JugMode={'Equipped','Selected'},
        Idle={'Normal','Defensive','PetDT','Refresh'},
        Engaged={'Normal','Hybrid','Damage','Accuracy','Defensive','PetSurvival'},
        PetMode={'Normal','MagicAccuracy','PetSurvival'},
        Wield={'Auto','Single','Dual'},
    },
    mode_defaults={Engaged='Hybrid'},
    pairing_modes={Wield=true},
    destinations={
        {path={'precast','WS','Raging Axe'},family='ws'},
        {path={'precast','WS','Smash Axe'},family='ws'},
        {path={'precast','WS','Gale Axe'},family='ws'},
        {path={'precast','WS','Avalanche Axe'},family='ws'},
        {path={'precast','WS','Spinning Axe'},family='ws'},
        {path={'precast','WS','Calamity'},family='ws'},
        {path={'precast','WS','Bora Axe'},family='ws'},
        {path={'precast','WS','Blitz'},family='ws'},
        {path={'precast','JA','Bestial Loyalty','Jug'},family='action',sparse=true},
        {path={'precast','JA','Call Beast','Jug'},family='action',sparse=true},
        {path={'precast','JA','Reward','Theta'},family='action',sparse=true},
        {path={'precast','JA','Reward','Zeta'},family='action',sparse=true},
        {path={'precast','JA','Reward','Eta'},family='action',sparse=true},
        {path={'precast','JA','Reward','DW'},family='action',sparse=true},
        {path={'precast','JA','Spur','DW'},family='action',sparse=true},
        {path={'pet_midcast','Ready','TPBonus'},family='pet',sparse=true},
        {path={'pet_midcast','Ready','Favorable'},family='pet',sparse=true},
        {path={'precast','WS','KillerInstinct'},family='ws',sparse=true},
        {path={'precast','WS','Mekira'},family='ws',sparse=true},
        {path={'idle','Pet','Engaged'},family='status',sparse=true},
        {path={'idle','Refresh'},family='status',sparse=true},
        {path={'engaged','Killer'},family='status',sparse=true},
        {path={'engaged','KillerDW'},family='status',sparse=true},
        {path={'utility','Killer'},family='utility',sparse=true},
        {path={'utility','FallbackShield'},family='utility',sparse=true},
        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','PetDT'},family='status',variant='PetDT'},
        {path={'engaged'},family='status'},
        {path={'engaged','Hybrid'},family='status',variant='Hybrid'},
        {path={'engaged','Damage'},family='status',variant='Damage'},
        {path={'engaged','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'engaged','PetSurvival'},family='status',variant='PetSurvival'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Decimation'},family='ws'},
        {path={'precast','WS','Decimation','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Primal Rend'},family='ws'},
        {path={'precast','WS','Primal Rend','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Cloudsplitter'},family='ws'},
        {path={'precast','WS','Cloudsplitter','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Mistral Axe'},family='ws'},
        {path={'precast','WS','Mistral Axe','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Rampage'},family='ws'},
        {path={'precast','WS','Rampage','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Ruinator'},family='ws'},
        {path={'precast','WS','Ruinator','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Onslaught'},family='ws'},
        {path={'precast','WS','Onslaught','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Savage Blade'},family='ws'},
        {path={'precast','WS','Savage Blade','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','FC'},family='action'},
        {path={'precast','Ready'},family='action'},
        {path={'precast','JA'},family='action'},
        {path={'precast','JA','Call Beast'},family='action'},
        {path={'precast','JA','Bestial Loyalty'},family='action'},
        {path={'precast','JA','Reward'},family='action'},
        {path={'precast','JA','Spur'},family='action'},
        {path={'precast','JA','Feral Howl'},family='action'},
        {path={'precast','JA','Killer Instinct'},family='action'},
        {path={'midcast','Stoneskin'},family='action'},
        {path={'engaged','Wield','Single'},family='status'},
        {path={'engaged','Wield','Dual'},family='status'},
        {path={'engaged','Pet'},family='status'},
        {path={'pet_midcast','Ready','Physical'},family='pet'},
        {path={'pet_midcast','Ready','MultiHit'},family='pet'},
        {path={'pet_midcast','Ready','Magic'},family='pet'},
        {path={'pet_midcast','Ready','MagicAccuracy'},family='pet'},
        {path={'pet_midcast','Ready','PhysicalDebuff'},family='pet'},
        {path={'pet_midcast','Ready','Support'},family='pet'},
        {path={'pet_midcast','Ready','Physical','PetSurvival'},family='pet',variant='PetSurvival'},
        {path={'pet_midcast','Ready','MultiHit','PetSurvival'},family='pet',variant='PetSurvival'},
        {path={'pet_midcast','Ready','Magic','PetSurvival'},family='pet',variant='PetSurvival'},
        {path={'pet_midcast','Ready','MagicAccuracy','PetSurvival'},family='pet',variant='PetSurvival'},
        {path={'pet_midcast','Ready','PhysicalDebuff','PetSurvival'},family='pet',variant='PetSurvival'},
        {path={'pet_midcast','Ready','Support','PetSurvival'},family='pet',variant='PetSurvival'},
        {path={'pet_midcast','Ready','Magic','MagicAccuracy'},family='pet',variant='MagicAccuracy'},
        {path={'pet_midcast','Ready','PhysicalDebuff','MagicAccuracy'},family='pet',variant='MagicAccuracy'},
        {path={'utility','Doom'},family='utility'},
    },
}

-- Default category is Physical. Category maps cover the staged starter moves and common Ready effects.
local category={}
local moves={
    MultiHit={'Pentapeck','Tegmina Buffet','Pecking Flurry','Double Claw','Claw Cyclone'},
    Magic={'Charged Whisker','Foul Waters','Gloom Spray','Molting Plumage','Fireball','Bubble Shower',
        'Dust Cloud','Venom','Dark Spore','Silence Gas','Cursed Sphere','Snow Cloud','Nepenthic Plunge',
        'Acid Spray','Stink Bomb','Venom Spray'},
    MagicAccuracy={'Corrosive Ooze','Purulent Ooze','Pestilent Plume','Chaotic Eye','Blaster',
        'Infected Leech','Acid Mist','Venom Shower','Sheep Song','Soporific','Hi-Freq Field','Infrasonics',
        'Nihility Song','Intimidate','Jettatura','Noisome Powder','Roar','Sandpit','Spider Web','Filamented Hold'},
    PhysicalDebuff={'Swooping Frenzy','Sweeping Gouge','Wild Oats','Rhinowrecker','Tortoise Stomp','Disembowel','Spiral Spin'},
    Support={'Wild Carrot','Zealous Snort','Digest','TP Drainkiss','Drainkiss','Bubble Curtain','Scissor Guard',
        'Metallic Body','Rage','Fantod','Secretion','Rhino Guard','Harden Shell','Water Wall','Frenzied Rage'},
}
for family,names in pairs(moves) do
    for _,name in ipairs(names) do category[name]=family end
end

function M.ready_family(name)
    return category[name] or 'Physical'
end

local non_ready={Fight=true,Heel=true,Stay=true,Leave=true,Snarl=true,Reward=true,
    ['Call Beast']=true,['Bestial Loyalty']=true,Spur=true}

local mekira_days={
    Decimation={[0]=true,[5]=true,[6]=true},
    Ruinator={[1]=true,[2]=true,[5]=true},
    Rampage={[3]=true},
    ['Mistral Axe']={[0]=true,[6]=true},
    Calamity={[3]=true,[4]=true},
    ['Bora Axe']={[2]=true,[3]=true},
    Cloudsplitter={[1]=true,[4]=true,[7]=true},
    ['Primal Rend']={[5]=true,[7]=true},
    Onslaught={[3]=true,[7]=true},
    Blitz={[2]=true,[4]=true,[6]=true},
    ['Savage Blade']={[2]=true,[3]=true,[4]=true},
    ['Raging Axe']={[2]=true,[4]=true},
    ['Smash Axe']={[1]=true,[5]=true},
}

local function loyalty_fallback(spell,ctx,env)
    local bst=ctx and ctx.settings and ctx.settings.features and ctx.settings.features.bst
    if not (bst and bst.loyalty_call_beast_fallback and spell and spell.english=='Bestial Loyalty') then return end
    local ffxi=env and env.windower and env.windower.ffxi
    local recasts=ffxi and ffxi.get_ability_recasts and ffxi.get_ability_recasts()
    if type(recasts)~='table' then return end
    if (recasts[94] or 0)>0 and (recasts[104] or 0)==0 then
        if env.cancel_spell then env.cancel_spell() end
        if env.windower and env.windower.send_command then
            env.windower.send_command('input /ja "Call Beast" <me>')
        end
        return true
    end
end

M.precast_intercept=loyalty_fallback
M.filtered_intercept=loyalty_fallback

function M.pet_action(spell)
    if not spell or non_ready[spell.english] then return false end
    local name=spell.english
    return name=='Ready' or name=='Sic' or spell.type=='Monster' or spell.type=='Pet'
        or spell.prefix=='/pet'
end

function M.action_paths(phase,spell,day,weather,ctx)
    if not spell then return end
    local name=spell.english or ''
    if phase=='precast' then
        if M.pet_action(spell) then return {{'precast','Ready'}} end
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
            return {{'precast','FC'}}
        end
    elseif phase=='midcast' and spell.action_type=='Magic' then
        if name=='Stoneskin' then return {{'midcast','Stoneskin'}} end
    end
    if phase=='pet_midcast' then
        local family=M.ready_family(name)
        return {{'pet_midcast','Ready',family}},'PetMode'
    end
end

local function is_dual_wield(ctx)
    local level=ctx.player and ctx.player.sub_job_level or 0
    local dual_sub=(ctx.sub=='NIN' and level>=10) or (ctx.sub=='DNC' and level>=20)
    local wield=ctx.modes and ctx.modes.Wield or 'Auto'
    if wield=='Auto' then return dual_sub end
    return wield=='Dual' and dual_sub
end

function M.status_paths(status,ctx)
    if status==0 or status=='Idle' then return {{'idle'}} end
    if status~=1 and status~='Engaged' then return end
    local paths={{'engaged'}}
    paths[#paths+1]={'engaged','Wield',is_dual_wield(ctx) and 'Dual' or 'Single'}
    if ctx.pet and ctx.pet.isvalid then paths[#paths+1]={'engaged','Pet'} end
    return paths
end

function M.action_overlays(phase,spell,ctx,add)
    local name,skill,buffs=spell.english or '',spell.skill,ctx.buffs
    if phase=='precast' then
        if (name=='Bestial Loyalty' or name=='Call Beast') and ctx.modes.JugMode=='Selected' then
            add('precast','JA',name,'Jug')
        elseif name=='Reward' and ctx.modes.RewardMode~='Equipped' and ctx.modes.RewardMode then
            add('precast','JA','Reward',ctx.modes.RewardMode)
        end
        if (name=='Reward' or name=='Spur') and (ctx.sub=='NIN' or ctx.sub=='DNC') then
            add('precast','JA',name,'DW')
        end
        if (spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill' or spell.prefix=='/weaponskill') then
            if buffs['killer instinct'] then add('precast','WS','KillerInstinct') end
            if ctx.day and mekira_days[name] and mekira_days[name][ctx.day] then add('precast','WS','Mekira') end
        end
    elseif phase=='pet_midcast' and M.pet_action(spell) then
        local tp=ctx.pet and ctx.pet.tp
        if type(tp)=='number' and tp>=0 and tp<ctx.settings.features.bst.ready_tp_bonus_below
            and not (buffs[498] or buffs.unleash) then add('pet_midcast','Ready','TPBonus') end
        if ctx.modes.CorrelationMode=='Favorable' then add('pet_midcast','Ready','Favorable') end
    end
end

function M.status_overlays(phase,ctx,add)
    if phase=='idle' and ctx.pet and ctx.pet.isvalid and (ctx.pet.status=='Engaged' or ctx.pet.status==1) then
        add('idle','Pet','Engaged')
    end
    if ctx.settings.features.bst.single_fallback_shield and not is_dual_wield(ctx) then
        add('utility','FallbackShield')
    end
    if ctx.buffs[349] or ctx.buffs['Killer Instinct'] or ctx.buffs['killer instinct'] then
        add('utility','Killer')
        if phase=='engaged' then
            add('engaged','Killer')
            if is_dual_wield(ctx) then add('engaged','KillerDW') end
        end
    end
end

return M
