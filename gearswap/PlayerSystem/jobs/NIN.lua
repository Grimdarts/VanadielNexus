-- NIN: manual haste/tank and casting modes with gear on requested Utsusemi and elemental ninjutsu.
local M={id=13}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    mode_order={
        Elemental={'Katon','Hyoton','Huton','Doton','Raiton','Suiton'},
        Proc={'Off','On'},
        Idle={'Normal','Defensive','Recovery'},
        Engaged={'Normal','Balanced','Damage','Accuracy','Tank','Haste0','Haste15','Haste30','Haste35','HasteCap','Defensive'},
        Casting={'Normal','Damage','Accuracy','MagicBurst'},
        Futae={'Auto','Off'},
    },
    destinations={
        {path={'precast','WS','Blade: Rin'},family='ws'},
        {path={'precast','WS','Blade: Retsu'},family='ws'},
        {path={'precast','WS','Zesho Meppo'},family='ws'},
        {path={'precast','WS','Sanguine Blade'},family='ws'},
        {path={'precast','WS','Evisceration'},family='ws'},
        {path={'precast','WS','Aeolian Edge'},family='ws'},
        {path={'midcast','RA','Ammo','Normal'},family='action',sparse=true},
        {path={'midcast','RA','Ammo','Accuracy'},family='action',sparse=true},
        {path={'precast','WS','Ammo','Ranged'},family='ws',sparse=true},
        {path={'precast','WS','Ammo','Magic'},family='ws',sparse=true},
        {path={'precast','WS','Ammo','Melee'},family='ws',sparse=true},
        {path={'idle','DayMovement'},family='status',sparse=true},
        {path={'idle','NightMovement'},family='status',sparse=true},
        {path={'midcast','Utsusemi','Yonin'},family='action',sparse=true},
        {path={'precast','RA'},family='action',sparse=true},
        {path={'midcast','RA'},family='action',sparse=true},
        {path={'midcast','RA','Sange'},family='action',sparse=true},
        {path={'utility','Migawari'},family='utility',sparse=true},
        {path={'utility','Sange'},family='utility',sparse=true},
        {path={'precast','JA','Issekigan'},family='action',sparse=true},
        {path={'precast','JA','Mijin Gakure','Nagi'},family='action',sparse=true},
        {path={'precast','JA','Provoke'},family='action',sparse=true},
        {path={'precast','WS','Blade: Teki'},family='ws'},
        {path={'precast','WS','Blade: Kamu'},family='ws'},
        {path={'precast','WS','Savage Blade'},family='ws'},
        {path={'precast','WS','Blade: Jin'},family='ws'},
        {path={'precast','WS','Blade: Ku'},family='ws'},
        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','Recovery'},family='status',variant='Recovery'},
        {path={'engaged'},family='status'},
        {path={'engaged','Balanced'},family='status',variant='Balanced'},
        {path={'engaged','Damage'},family='status',variant='Damage'},
        {path={'engaged','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','Tank'},family='status',variant='Tank'},
        {path={'engaged','Haste0'},family='status',variant='Haste0'},
        {path={'engaged','Haste15'},family='status',variant='Haste15'},
        {path={'engaged','Haste30'},family='status',variant='Haste30'},
        {path={'engaged','Haste35'},family='status',variant='Haste35'},
        {path={'engaged','HasteCap'},family='status',variant='HasteCap'},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Proc'},family='ws',sparse=true},
        {path={'precast','WS','Blade: Shun'},family='ws'},
        {path={'precast','WS','Blade: Shun','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Blade: Hi'},family='ws'},
        {path={'precast','WS','Blade: Hi','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Blade: Ten'},family='ws'},
        {path={'precast','WS','Blade: Ten','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Blade: Metsu'},family='ws'},
        {path={'precast','WS','Blade: Metsu','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Blade: Chi'},family='ws'},
        {path={'precast','WS','Blade: Chi','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Blade: To'},family='ws'},
        {path={'precast','WS','Blade: To','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Blade: Ei'},family='ws'},
        {path={'precast','WS','Blade: Ei','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Blade: Yu'},family='ws'},
        {path={'precast','WS','Blade: Yu','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','FC'},family='action'},
        {path={'precast','FC','Ninjutsu'},family='action'},
        {path={'precast','FC','Utsusemi'},family='action'},
        {path={'midcast','Utsusemi'},family='action'},
        {path={'midcast','Utsusemi','Ichi'},family='action'},
        {path={'midcast','Utsusemi','Ni'},family='action'},
        {path={'midcast','Utsusemi','San'},family='action'},
        {path={'precast','JA'},family='action'},
        {path={'precast','JA','Futae'},family='action'},
        {path={'precast','JA','Innin'},family='action'},
        {path={'precast','JA','Yonin'},family='action'},
        {path={'midcast','Ninjutsu'},family='action'},
        {path={'midcast','Ninjutsu','Elemental'},family='action'},
        {path={'midcast','Ninjutsu','Enfeebling'},family='action'},
        {path={'midcast','Ninjutsu','Enhancing'},family='action'},
        {path={'midcast','Ninjutsu','Futae'},family='action'},
        {path={'midcast','Ninjutsu','Innin'},family='action'},
        {path={'midcast','Ninjutsu','Yonin'},family='action'},
        {path={'midcast','Ninjutsu','Elemental','Katon'},family='action'},
        {path={'midcast','Ninjutsu','Elemental','Hyoton'},family='action'},
        {path={'midcast','Ninjutsu','Elemental','Huton'},family='action'},
        {path={'midcast','Ninjutsu','Elemental','Doton'},family='action'},
        {path={'midcast','Ninjutsu','Elemental','Raiton'},family='action'},
        {path={'midcast','Ninjutsu','Elemental','Suiton'},family='action'},
        {path={'midcast','Ninjutsu','Elemental','Damage'},family='action',variant='Damage'},
        {path={'midcast','Ninjutsu','Elemental','Accuracy'},family='action',variant='Accuracy'},
        {path={'midcast','Ninjutsu','Elemental','MagicBurst'},family='action',variant='MagicBurst'},
        {path={'midcast','Ninjutsu','Elemental','Katon','Damage'},family='action',variant='Damage'},
        {path={'midcast','Ninjutsu','Elemental','Katon','Accuracy'},family='action',variant='Accuracy'},
        {path={'midcast','Ninjutsu','Elemental','Katon','MagicBurst'},family='action',variant='MagicBurst'},
        {path={'midcast','Ninjutsu','Elemental','Hyoton','Damage'},family='action',variant='Damage'},
        {path={'midcast','Ninjutsu','Elemental','Hyoton','Accuracy'},family='action',variant='Accuracy'},
        {path={'midcast','Ninjutsu','Elemental','Hyoton','MagicBurst'},family='action',variant='MagicBurst'},
        {path={'midcast','Ninjutsu','Elemental','Huton','Damage'},family='action',variant='Damage'},
        {path={'midcast','Ninjutsu','Elemental','Huton','Accuracy'},family='action',variant='Accuracy'},
        {path={'midcast','Ninjutsu','Elemental','Huton','MagicBurst'},family='action',variant='MagicBurst'},
        {path={'midcast','Ninjutsu','Elemental','Doton','Damage'},family='action',variant='Damage'},
        {path={'midcast','Ninjutsu','Elemental','Doton','Accuracy'},family='action',variant='Accuracy'},
        {path={'midcast','Ninjutsu','Elemental','Doton','MagicBurst'},family='action',variant='MagicBurst'},
        {path={'midcast','Ninjutsu','Elemental','Raiton','Damage'},family='action',variant='Damage'},
        {path={'midcast','Ninjutsu','Elemental','Raiton','Accuracy'},family='action',variant='Accuracy'},
        {path={'midcast','Ninjutsu','Elemental','Raiton','MagicBurst'},family='action',variant='MagicBurst'},
        {path={'midcast','Ninjutsu','Elemental','Suiton','Damage'},family='action',variant='Damage'},
        {path={'midcast','Ninjutsu','Elemental','Suiton','Accuracy'},family='action',variant='Accuracy'},
        {path={'midcast','Ninjutsu','Elemental','Suiton','MagicBurst'},family='action',variant='MagicBurst'},
        {path={'utility','Doom'},family='utility'},
    },
}

local elemental={Katon=true,Hyoton=true,Huton=true,Doton=true,Raiton=true,Suiton=true}
local enfeebling={Hojo=true,Jubaku=true,Kurayami=true,Dokumori=true,Yurin=true,Aisha=true}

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
            local school=name:match('^(%a+):')
            if school=='Utsusemi' and ctx.has_set({'precast','FC','Utsusemi'}) then
                return {{'precast','FC','Utsusemi'}}
            end
            if (spell.type=='Ninjutsu' or spell.skill=='Ninjutsu') and ctx.has_set({'precast','FC','Ninjutsu'}) then
                return {{'precast','FC','Ninjutsu'}}
            end
            return {{'precast','FC'}}
        end
    elseif phase=='midcast' and spell.action_type=='Magic' then
        if spell.type~='Ninjutsu' and spell.skill~='Ninjutsu' then return end
        local school,tier=name:match('^(%a+): (%a+)$')
        if school=='Utsusemi' then
            local path={'midcast','Utsusemi',tier}
            return {ctx.has_set(path) and path or {'midcast','Utsusemi'}}
        end
        local base={'midcast','Ninjutsu'}
        if elemental[school] then
            local named={'midcast','Ninjutsu','Elemental',school}
            local family={'midcast','Ninjutsu','Elemental'}
            local variant=ctx.modes.Casting
            if ctx.has_set(named) or ctx.has_set({'midcast','Ninjutsu','Elemental',school,variant}) then base=named
            elseif ctx.has_set(family) or ctx.has_set({'midcast','Ninjutsu','Elemental',variant}) then base=family end
        else
            local path={'midcast','Ninjutsu',enfeebling[school] and 'Enfeebling' or 'Enhancing'}
            if ctx.has_set(path) then base=path end
        end
        local paths={base}
        if elemental[school] and ctx.modes.Futae~='Off' and (ctx.buffs.Futae or ctx.buffs.futae) then
            paths[#paths+1]={'midcast','Ninjutsu','Futae'}
        end
        for _,stance in ipairs({'Innin','Yonin'}) do
            if ctx.buffs[stance] or ctx.buffs[stance:lower()] then paths[#paths+1]={'midcast','Ninjutsu',stance} end
        end
        return paths,'Casting'
    end
end

function M.status_paths(status)
    if status==0 or status=='Idle' then return {{'idle'}} end
    if status==1 or status=='Engaged' then return {{'engaged'}} end
end

function M.action_overlays(phase,spell,ctx,add)
    local name,skill,buffs=spell.english or '',spell.skill,ctx.buffs
    if phase=='midcast' and name:match('^Utsusemi') and (buffs[420] or buffs.yonin) then
        add('midcast','Utsusemi','Yonin')
    elseif spell.action_type=='Ranged Attack' or spell.type=='Ranged Attack' or spell.prefix=='/range' then
        if phase=='precast' then add('precast','RA')
        elseif phase=='midcast' then
            add('midcast','RA')
            if buffs.sange then add('midcast','RA','Sange') end
        end
    elseif phase=='precast' and name=='Mijin Gakure' and ctx.settings.features.nin.nagi_swap then
        add('precast','JA',name,'Nagi')
    elseif phase=='precast' and (spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill' or spell.prefix=='/weaponskill')
        and ctx.modes.Proc=='On' then
        add('precast','WS','Proc')
    end
end

function M.status_overlays(phase,ctx,add)
    if ctx.buffs[471] or ctx.buffs.migawari then add('utility','Migawari') end
    if ctx.buffs.sange then add('utility','Sange') end
    if phase=='idle' and ctx.settings.features.nin.day_movement and ctx.world and type(ctx.world.time)=='number' then
        add('idle',ctx.world.time>=360 and ctx.world.time<1080 and 'DayMovement' or 'NightMovement')
    end
end

local tools={{1179,'Shihei'},{2972,'Shikanofuda'},{2973,'Chonofuda'},{2971,'Inoshishinofuda'}}
local toolbags={[5314]=true,[5868]=true,[5869]=true,[5867]=true}
local function count_tools(get_items)
    local counts={bags=0}
    for _,tool in ipairs(tools) do counts[tool[1]]=0 end
    if not get_items then return counts end
    for _,item in pairs(get_items(0) or {}) do
        if type(item)=='table' and counts[item.id] then
            counts[item.id]=counts[item.id]+(item.count or 0)
        end
    end
    for _,bag in ipairs{5,6,7} do
        for _,item in pairs(get_items(bag) or {}) do
            if type(item)=='table' and toolbags[item.id] then counts.bags=counts.bags+(item.count or 0) end
        end
    end
    return counts
end

function M.status_lines(ctx)
    local counts=ctx.count_inventory(count_tools)
    local threshold=ctx.settings.features.nin.tool_warning
    local rows={}
    for _,tool in ipairs(tools) do
        local value=counts and counts[tool[1]]
        local tone=value and (value==0 and 'bad' or value<=threshold and 'warn') or 'normal'
        rows[#rows+1]={label=tool[2],value=value or '--',tone=tone}
    end
    local buffs=ctx.buffs
    local shadows=(buffs[446] or buffs['copy image (4+)']) and '4+'
        or (buffs[445] or buffs['copy image (3)']) and 3
        or (buffs[444] or buffs['copy image (2)']) and 2
        or (buffs[66] or buffs['copy image']) and 1 or 0
    rows[#rows+1]={label='Spare toolbags',value=counts and counts.bags or '--',tone='normal'}
    rows[#rows+1]={label='Shadows',value=shadows,tone='normal'}
    return rows
end

return M
