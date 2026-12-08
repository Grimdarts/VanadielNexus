-- PUP: active automaton head/frame, attachment and maneuver overlays, with native pet action phases.
local M={id=18}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    mode_order={
        MasterStyle={'Normal','Haste','SubtleBlow'},
        PetEnmityGear={'Off','Observe'},
        PetWSGear={'Off','Auto'},
        Idle={'Master','Pet','Hybrid','PetTank','Defensive'},
        Engaged={'Master','Pet','Hybrid','Overdrive','Defensive'},
    },
    mode_defaults={Idle='Master',Engaged='Master'},
    destinations={
        {path={'idle','PetWSGear'},family='status',sparse=true},
        {path={'idle','PetEnmityGear'},family='status',sparse=true},
        {path={'idle','Pet','Engaged','Ranged'},family='status',sparse=true},
        {path={'idle','Pet','Engaged','Magic'},family='status',sparse=true},
        {path={'idle','Pet','Engaged','Nuke'},family='status',sparse=true},
        {path={'engaged','PetWSGear'},family='status',sparse=true},
        {path={'engaged','PetEnmityGear'},family='status',sparse=true},
        {path={'engaged','Master','Haste'},family='status',sparse=true},
        {path={'engaged','Master','SubtleBlow'},family='status',sparse=true},
        {path={'utility','Overdrive'},family='utility',sparse=true},
        {path={'precast','JA','Activate','Overload'},family='action',sparse=true},
        {path={'precast','JA','Deus Ex Automata','Overload'},family='action',sparse=true},
        {path={'precast','JA','Repair','Oil'},family='action',sparse=true},
        {path={'precast','JA','Maintenance','Oil'},family='action',sparse=true},
        {path={'precast','JA','Tactical Switch'},family='action'},
        {path={'precast','WS','Raging Fists'},family='ws'},
        {path={'idle'},family='status'},
        {path={'idle','Master'},family='status',variant='Master'},
        {path={'idle','Pet'},family='status',variant='Pet'},
        {path={'idle','Hybrid'},family='status',variant='Hybrid'},
        {path={'idle','PetTank'},family='status',variant='PetTank'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'engaged'},family='status'},
        {path={'engaged','Master'},family='status',variant='Master'},
        {path={'engaged','Pet'},family='status',variant='Pet'},
        {path={'engaged','Hybrid'},family='status',variant='Hybrid'},
        {path={'engaged','Overdrive'},family='status',variant='Overdrive'},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Victory Smite'},family='ws'},
        {path={'precast','WS','Victory Smite','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Howling Fist'},family='ws'},
        {path={'precast','WS','Howling Fist','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Stringing Pummel'},family='ws'},
        {path={'precast','WS','Stringing Pummel','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Shijin Spiral'},family='ws'},
        {path={'precast','WS','Shijin Spiral','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','FC'},family='action'},
        {path={'precast','JA'},family='action'},
        {path={'precast','JA','Deploy'},family='action'},
        {path={'precast','JA','Activate'},family='action'},
        {path={'precast','JA','Repair'},family='action'},
        {path={'precast','JA','Maintenance'},family='action'},
        {path={'precast','JA','Deus Ex Automata'},family='action'},
        {path={'precast','JA','Overdrive'},family='action'},
        {path={'precast','JA','Maneuver'},family='action'},
        {path={'pet_midcast','WS'},family='pet'},
        {path={'pet_midcast','Magic'},family='pet'},
        {path={'pet_midcast','Cure'},family='pet'},
        {path={'idle','AutomatonHead','Harlequin Head'},family='status'},
        {path={'idle','AutomatonHead','Valoredge Head'},family='status'},
        {path={'idle','AutomatonHead','Sharpshot Head'},family='status'},
        {path={'idle','AutomatonHead','Stormwaker Head'},family='status'},
        {path={'idle','AutomatonHead','Soulsoother Head'},family='status'},
        {path={'idle','AutomatonHead','Spiritreaver Head'},family='status'},
        {path={'idle','Frame','Harlequin Frame'},family='status'},
        {path={'idle','Frame','Valoredge Frame'},family='status'},
        {path={'idle','Frame','Sharpshot Frame'},family='status'},
        {path={'idle','Frame','Stormwaker Frame'},family='status'},
        {path={'idle','Attachment','Strobe'},family='status'},
        {path={'idle','Attachment','Strobe II'},family='status'},
        {path={'idle','Attachment','Damage Gauge'},family='status'},
        {path={'idle','Attachment','Damage Gauge II'},family='status'},
        {path={'idle','Attachment','Inhibitor'},family='status'},
        {path={'idle','Attachment','Inhibitor II'},family='status'},
        {path={'idle','Attachment','Turbo Charger'},family='status'},
        {path={'idle','Attachment','Turbo Charger II'},family='status'},
        {path={'idle','Attachment','Optic Fiber'},family='status'},
        {path={'idle','Attachment','Optic Fiber II'},family='status'},
        {path={'idle','Maneuver','Fire'},family='status'},
        {path={'idle','Maneuver','Ice'},family='status'},
        {path={'idle','Maneuver','Wind'},family='status'},
        {path={'idle','Maneuver','Earth'},family='status'},
        {path={'idle','Maneuver','Thunder'},family='status'},
        {path={'idle','Maneuver','Water'},family='status'},
        {path={'idle','Maneuver','Light'},family='status'},
        {path={'idle','Maneuver','Dark'},family='status'},
        {path={'engaged','AutomatonHead','Harlequin Head'},family='status'},
        {path={'engaged','AutomatonHead','Valoredge Head'},family='status'},
        {path={'engaged','AutomatonHead','Sharpshot Head'},family='status'},
        {path={'engaged','AutomatonHead','Stormwaker Head'},family='status'},
        {path={'engaged','AutomatonHead','Soulsoother Head'},family='status'},
        {path={'engaged','AutomatonHead','Spiritreaver Head'},family='status'},
        {path={'engaged','Frame','Harlequin Frame'},family='status'},
        {path={'engaged','Frame','Valoredge Frame'},family='status'},
        {path={'engaged','Frame','Sharpshot Frame'},family='status'},
        {path={'engaged','Frame','Stormwaker Frame'},family='status'},
        {path={'engaged','Attachment','Strobe'},family='status'},
        {path={'engaged','Attachment','Strobe II'},family='status'},
        {path={'engaged','Attachment','Damage Gauge'},family='status'},
        {path={'engaged','Attachment','Damage Gauge II'},family='status'},
        {path={'engaged','Attachment','Inhibitor'},family='status'},
        {path={'engaged','Attachment','Inhibitor II'},family='status'},
        {path={'engaged','Attachment','Turbo Charger'},family='status'},
        {path={'engaged','Attachment','Turbo Charger II'},family='status'},
        {path={'engaged','Attachment','Optic Fiber'},family='status'},
        {path={'engaged','Attachment','Optic Fiber II'},family='status'},
        {path={'engaged','Maneuver','Fire'},family='status'},
        {path={'engaged','Maneuver','Ice'},family='status'},
        {path={'engaged','Maneuver','Wind'},family='status'},
        {path={'engaged','Maneuver','Earth'},family='status'},
        {path={'engaged','Maneuver','Thunder'},family='status'},
        {path={'engaged','Maneuver','Water'},family='status'},
        {path={'engaged','Maneuver','Light'},family='status'},
        {path={'engaged','Maneuver','Dark'},family='status'},
        {path={'utility','Doom'},family='utility'},
    },
}

local heads={['Harlequin Head']=true,['Valoredge Head']=true,['Sharpshot Head']=true,['Stormwaker Head']=true,['Soulsoother Head']=true,['Spiritreaver Head']=true}
local frames={['Harlequin Frame']=true,['Valoredge Frame']=true,['Sharpshot Frame']=true,['Stormwaker Frame']=true}
local attachments={'Strobe','Strobe II','Damage Gauge','Damage Gauge II','Inhibitor','Inhibitor II','Turbo Charger','Turbo Charger II','Optic Fiber','Optic Fiber II'}
local maneuvers={'Fire','Ice','Wind','Earth','Thunder','Water','Light','Dark'}

function M.pet_action(spell)
    return spell and (spell.type=='Monster' or spell.type=='Pet'
        or spell.action_type=='Monster' or spell.action_type=='Pet')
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
            if name:match(' Maneuver$') then return {{'precast','JA','Maneuver'}} end
            local path={'precast','JA',name}
            return {ctx.has_set(path) and path or {'precast','JA'}}
        end
        if spell.action_type=='Magic' then
            return {{'precast','FC'}}
        end
    end
    if phase=='pet_midcast' then
        if spell.action_type=='Magic' or spell.prefix=='/magic' or spell.skill=='Healing Magic' then
            local healing=name=='Cure' or name:match('^Cure ') or name=='Curaga' or name:match('^Curaga ')
            return {{'pet_midcast',healing and 'Cure' or 'Magic'}}
        end
        return {{'pet_midcast','WS'}}
    end
end

function M.status_paths(status,ctx)
    local base
    if status==0 or status=='Idle' then base='idle' end
    if status==1 or status=='Engaged' then base='engaged' end
    if not base then return end
    local paths={{base}}
    local pet=ctx.pet
    if not pet or not pet.isvalid then return paths end
    if heads[pet.head] then paths[#paths+1]={base,'AutomatonHead',pet.head} end
    if frames[pet.frame] then paths[#paths+1]={base,'Frame',pet.frame} end
    for _,name in ipairs(attachments) do
        if pet.attachments and pet.attachments[name] then paths[#paths+1]={base,'Attachment',name} end
    end
    for _,element in ipairs(maneuvers) do
        local name=element..' Maneuver'
        if ctx.buffs[name] or ctx.buffs[name:lower()] then paths[#paths+1]={base,'Maneuver',element} end
    end
    return paths
end

function M.action_overlays(phase,spell,ctx,add)
    if phase~='precast' then return end
    local name=spell.english or ''
    if name=='Activate' or name=='Deus Ex Automata' then add('precast','JA',name,'Overload')
    elseif name=='Repair' or name=='Maintenance' then add('precast','JA',name,'Oil') end
end

function M.status_overlays(phase,ctx,add)
    if ctx.buffs.overdrive and ctx.settings.features.pup.overdrive_hold then add('utility','Overdrive') end
    if phase=='engaged' and ctx.modes.MasterStyle and ctx.modes.MasterStyle~='Normal' then
        add('engaged','Master',ctx.modes.MasterStyle)
    end
end

return M
