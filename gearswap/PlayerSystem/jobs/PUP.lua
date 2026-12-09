-- PUP: active automaton head/frame, attachment and maneuver overlays, with native pet action phases.
local M={id=18,incoming_packets={[0x063]=true}}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    commands={
        ['ps.help']={},['ps.status']={},['ps.mode']={},['ps.cycle']={},
        ['ps.weapon']={},['ps.lock']={},['ps.toggle']={},['ps.maneuver']={},
    },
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
local maneuver_by_id={
    [300]='Fire Maneuver',[301]='Ice Maneuver',[302]='Wind Maneuver',[303]='Earth Maneuver',
    [304]='Thunder Maneuver',[305]='Water Maneuver',[306]='Light Maneuver',[307]='Dark Maneuver',
}
local pet_id,master_ws_until,strobe_due,flashbulb_due,prior_ammo,maneuver_packet,last_tick_key

local function pet_engaged(pet)
    return pet and pet.isvalid and (pet.status=='Engaged' or pet.status==1)
end

local function pet_role(pet)
    if not (pet and pet.isvalid) then return end
    if pet.head=='Spiritreaver Head' then return 'Nuke' end
    if pet.head=='Sharpshot Head' or pet.frame=='Sharpshot Frame' then return 'Ranged' end
    if pet.head=='Stormwaker Head' or pet.head=='Soulsoother Head' or pet.frame=='Stormwaker Frame' then
        return 'Magic'
    end
end

local function has_tp_hold_attachment(pet)
    local att=pet and pet.attachments
    return att and (att['Inhibitor'] or att['Inhibitor II'] or att['Speedloader'] or att['Speedloader II'])
end

local function pet_ws_ready(ctx,now)
    if not (ctx and ctx.modes and ctx.modes.PetWSGear=='Auto' and pet_engaged(ctx.pet)) then return false end
    local pup=ctx.settings and ctx.settings.features and ctx.settings.features.pup
    local floor=pup and pup.pet_ws_tp or 1000
    if floor<=0 or type(ctx.pet.tp)~='number' or ctx.pet.tp<floor then return false end
    if has_tp_hold_attachment(ctx.pet) then
        return master_ws_until~=nil and now~=nil and now<master_ws_until
    end
    return true
end

local function pet_enmity_ready(ctx,now)
    if not (ctx and ctx.modes and ctx.modes.PetEnmityGear=='Observe' and ctx.pet and ctx.pet.isvalid and now) then
        return false
    end
    local buffs=ctx.buffs or {}
    local fire=buffs[300] or buffs['fire maneuver'] or buffs['Fire Maneuver']
    local light=buffs[306] or buffs['light maneuver'] or buffs['Light Maneuver']
    if strobe_due and now>=strobe_due and now<=strobe_due+10 and fire then return true end
    if flashbulb_due and now>=flashbulb_due and now<=flashbulb_due+10 and light then return true end
    return false
end

function M.reset()
    pet_id,master_ws_until,strobe_due,flashbulb_due,prior_ammo,maneuver_packet,last_tick_key=nil,nil,nil,nil,nil,nil,nil
end

function M.tick(now,ctx)
    if not ctx then return end
    if ctx.pet and ctx.pet.isvalid then
        if pet_id and ctx.pet.id and ctx.pet.id~=pet_id then
            master_ws_until,strobe_due,flashbulb_due=nil,nil,nil
        end
        pet_id=ctx.pet.id
    elseif pet_id then
        pet_id,master_ws_until,strobe_due,flashbulb_due=nil,nil,nil,nil
    end
    local key=(pet_ws_ready(ctx,now) and '1' or '0')..(pet_enmity_ready(ctx,now) and '1' or '0')
    if last_tick_key~=nil and key~=last_tick_key then
        last_tick_key=key
        return true
    end
    last_tick_key=key
end

function M.aftercast(spell,ctx,env)
    if not spell then return end
    local name=spell.english or ''
    if (name=='Repair' or name=='Maintenance') and prior_ammo then
        local restore_ammo=prior_ammo
        prior_ammo=nil
        if not (ctx and ctx.slot_disabled and ctx.slot_disabled('ammo')) and env and env.equip then
            env.equip({ammo=restore_ammo})
        end
    end
    if not spell.interrupted and (spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill'
        or spell.prefix=='/weaponskill') and ctx and ctx.now then
        master_ws_until=ctx.now()+8
    end
end

M.events={
    action=function(ctx,action)
        local pet=ctx and ctx.pet
        if not (pet and pet.isvalid) then
            pet_id,master_ws_until,strobe_due,flashbulb_due=nil,nil,nil,nil
            return
        end
        if pet.id and pet_id and pet.id~=pet_id then
            master_ws_until,strobe_due,flashbulb_due=nil,nil,nil
        end
        pet_id=pet.id
        if not (action and pet.id and action.actor_id==pet.id) then return end
        local now=ctx.now and ctx.now()
        local pup=ctx.settings and ctx.settings.features and ctx.settings.features.pup
        if action.param==1945 and now then
            strobe_due=now+(pup and pup.strobe_seconds or 23)
        elseif action.param==1947 and now then
            flashbulb_due=now+(pup and pup.flashbulb_seconds or 38)
        elseif action.category==11 then
            master_ws_until=nil
        end
    end,
    ['incoming chunk']=function(_,id,data,_,injected,blocked)
        if id==0x063 and not injected and not blocked and type(data)=='string' and #data>=200 and data:byte(5)==9 then
            maneuver_packet=data
        end
    end,
}

function M.maneuver_refresh(env,notify)
    if type(maneuver_packet)~='string' or #maneuver_packet<200 then
        if notify then notify('No active maneuver timers found.') end
        return
    end
    local count,shortest_name,shortest_exp=0,nil,nil
    for i=0,31 do
        local bid=maneuver_packet:byte(9+i*2)+maneuver_packet:byte(10+i*2)*256
        local mname=maneuver_by_id[bid]
        if mname then
            local o=73+i*4
            local exp=maneuver_packet:byte(o)+maneuver_packet:byte(o+1)*256
                +maneuver_packet:byte(o+2)*65536+maneuver_packet:byte(o+3)*16777216
            if exp>0 then
                count=count+1
                if not shortest_exp or exp<shortest_exp then
                    shortest_exp,shortest_name=exp,mname
                end
            end
        end
    end
    if count==0 or not shortest_name then
        if notify then notify('No active maneuver timers found.') end
        return
    end
    if count>=3 then
        if notify then notify('Three maneuvers are already active; wait for one to wear off before refreshing.') end
        return
    end
    if env and env.windower and env.windower.send_command then
        env.windower.send_command(('input /ja "%s" <me>'):format(shortest_name))
    end
end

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
    elseif name=='Repair' or name=='Maintenance' then
        local pup=ctx.settings and ctx.settings.features and ctx.settings.features.pup
        if pup and pup.oil_item_id and pup.oil_item_id>0
            and not (ctx.slot_disabled and ctx.slot_disabled('ammo')) then
            local current=ctx.equipment and ctx.equipment.ammo
            if type(current)=='string' and current~='' and current~='empty' then
                prior_ammo=current
            end
        end
        add('precast','JA',name,'Oil')
    end
end

function M.status_overlays(phase,ctx,add)
    if ctx.buffs.overdrive and ctx.settings.features.pup.overdrive_hold then add('utility','Overdrive') end
    if phase=='idle' and pet_engaged(ctx.pet) then
        local role=pet_role(ctx.pet)
        if role then add('idle','Pet','Engaged',role) end
    end
    if phase=='engaged' and ctx.modes.MasterStyle and ctx.modes.MasterStyle~='Normal' then
        add('engaged','Master',ctx.modes.MasterStyle)
    end
    local now=ctx.now and ctx.now()
    if pet_ws_ready(ctx,now) then add(phase,'PetWSGear') end
    if pet_enmity_ready(ctx,now) then add(phase,'PetEnmityGear') end
end

return M
