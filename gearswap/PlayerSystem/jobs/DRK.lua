-- DRK: Dark Magic specializations, buff overlays and Caladbolg-specific aftermath.
local M={id=8}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    mode_order={
        Enmity={'Normal','High'},
        DrainSwapWeapon={'Never','TP300','TP1000','Always'},
        Weapon={'Scythe','Greatsword'},
        Idle={'Normal','Defensive','Recovery'},
        Engaged={'Normal','Accuracy','Defensive','SubtleBlow'},
        Casting={'Normal','MagicAccuracy'},
    },
    destinations={
        {path={'midcast','Absorb-TP'},family='action',sparse=true},
        {path={'midcast','Dread Spikes','MaxHP'},family='action',sparse=true},
        {path={'midcast','Drain','Weapon'},family='action',sparse=true},
        {path={'midcast','Absorb','Weapon'},family='action',sparse=true},
        {path={'midcast','Dread Spikes','Weapon'},family='action',sparse=true},
        {path={'midcast','Stun'},family='action',sparse=true},
        {path={'midcast','Stun','HighEnmity'},family='action',sparse=true},
        {path={'utility','DreadSpikes'},family='utility',sparse=true},
        {path={'engaged','Hasso'},family='status',sparse=true},
        {path={'engaged','Seigan'},family='status',sparse=true},
        {path={'engaged','SubtleBlow'},family='status',sparse=true},
        {path={'precast','JA','Weapon Bash','HighEnmity'},family='action',sparse=true},
        {path={'precast','WS','Souleater'},family='ws'},
        {path={'precast','WS','Origin'},family='ws'},
        {path={'precast','WS','Fimbulvetr'},family='ws'},
        {path={'precast','WS','Insurgency'},family='ws'},
        {path={'precast','WS','Entropy'},family='ws'},
        {path={'precast','WS','Quietus'},family='ws'},
        {path={'precast','WS','Infernal Scythe'},family='ws'},
        {path={'precast','WS','Shadow of Death'},family='ws'},
        {path={'precast','FC','Impact'},family='action',sparse=true},
        {path={'midcast','Impact'},family='action',sparse=true},
        {path={'engaged','Weapon','Scythe'},family='status',sparse=true},
        {path={'engaged','Weapon','Scythe','Accuracy'},family='status',sparse=true},
        {path={'engaged','Weapon','Scythe','Defensive'},family='status',sparse=true},
        {path={'engaged','Weapon','Greatsword'},family='status',sparse=true},
        {path={'engaged','Weapon','Greatsword','Accuracy'},family='status',sparse=true},
        {path={'engaged','Weapon','Greatsword','Defensive'},family='status',sparse=true},
        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','Recovery'},family='status',variant='Recovery'},
        {path={'engaged'},family='status'},
        {path={'engaged','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Torcleaver'},family='ws'},
        {path={'precast','WS','Torcleaver','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Resolution'},family='ws'},
        {path={'precast','WS','Resolution','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Cross Reaper'},family='ws'},
        {path={'precast','WS','Cross Reaper','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Catastrophe'},family='ws'},
        {path={'precast','WS','Catastrophe','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','FC'},family='action'},
        {path={'precast','JA'},family='action'},
        {path={'precast','JA','Last Resort'},family='action'},
        {path={'precast','JA','Souleater'},family='action'},
        {path={'precast','JA','Scarlet Delirium'},family='action'},
        {path={'precast','JA','Dark Seal'},family='action'},
        {path={'precast','JA','Nether Void'},family='action'},
        {path={'midcast','Drain'},family='action'},
        {path={'midcast','Aspir'},family='action'},
        {path={'midcast','Dread Spikes'},family='action'},
        {path={'midcast','Endark'},family='action'},
        {path={'midcast','Absorb'},family='action'},
        {path={'midcast','Dark'},family='action'},
        {path={'midcast','Dark Seal'},family='action'},
        {path={'midcast','Nether Void'},family='action'},
        {path={'engaged','Last Resort'},family='status'},
        {path={'engaged','Souleater'},family='status'},
        {path={'engaged','Scarlet Delirium'},family='status'},
        {path={'engaged','CaladbolgAM3'},family='status'},
        {path={'midcast','Drain','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'midcast','Aspir','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'midcast','Absorb','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'midcast','Dark','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'utility','Doom'},family='utility'},
    },
}

local spell_sets={['Dread Spikes']='Dread Spikes',Endark='Endark',['Endark II']='Endark'}
local downgrade_chains={
    ['Drain III']={id=880,lower={{name='Drain II',id=246},{name='Drain',id=245}}},
    ['Drain II']={id=246,lower={{name='Drain',id=245}}},
    ['Aspir II']={id=248,lower={{name='Aspir',id=247}}},
}

function M.precast_intercept(spell,ctx,env)
    if not (ctx and ctx.settings and ctx.settings.features and ctx.settings.features.drk
        and ctx.settings.features.drk.drain_aspir_downgrade) then return false end
    if not spell or spell.action_type~='Magic' then return false end
    local chain=downgrade_chains[spell.english]
    if not chain then return false end
    local ffxi=env and env.windower and env.windower.ffxi
    if not (ffxi and ffxi.get_spell_recasts) then return false end
    local recasts=ffxi.get_spell_recasts() or {}
    if (recasts[chain.id] or 0)<=0 then return false end
    for _,tier in ipairs(chain.lower) do
        if (recasts[tier.id] or 0)<=0 then
            if env.cancel_spell then env.cancel_spell() end
            local target=(spell.target and spell.target.raw) or (spell.target and spell.target.id) or '<t>'
            if env.windower and env.windower.send_command then
                env.windower.send_command(('input /ma "%s" %s'):format(tier.name,tostring(target)))
            end
            return true
        end
    end
    return false
end
M.filtered_intercept=M.precast_intercept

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
            return {{'precast','FC'}}
        end
    elseif phase=='midcast' and spell.action_type=='Magic' then
        local family=spell_sets[name] or name:match('^(Drain)') or name:match('^(Aspir)') or name:match('^(Absorb)%-')
        if not family and spell.skill=='Dark Magic' then family='Dark' end
        if not family then return end
        local paths={{'midcast',family}}
        if spell.skill=='Dark Magic' then
            if (ctx.buffs['Dark Seal'] or ctx.buffs['dark seal']) then paths[#paths+1]={'midcast','Dark Seal'} end
            if name~='Dread Spikes' and (ctx.buffs['Nether Void'] or ctx.buffs['nether void']) then
                paths[#paths+1]={'midcast','Nether Void'}
            end
        end
        return paths,'Casting'
    end
end

function M.status_paths(status,ctx)
    if status==0 or status=='Idle' then return {{'idle'}} end
    if status~=1 and status~='Engaged' then return end
    local paths={{'engaged'}}
    for _,buff in ipairs({'Last Resort','Souleater','Scarlet Delirium'}) do
        if ctx.buffs[buff] or ctx.buffs[buff:lower()] then paths[#paths+1]={'engaged',buff} end
    end
    if ctx.equipment.main=='Caladbolg' and (ctx.buffs[272] or (ctx.buffs['Aftermath: Lv.3'] or ctx.buffs['aftermath: lv.3'])) then
        paths[#paths+1]={'engaged','CaladbolgAM3'}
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
    if phase=='precast' then
        if name=='Weapon Bash' and ctx.modes.Enmity=='High' then add('precast','JA',name,'HighEnmity') end
        if (spell.type=='WeaponSkill' or spell.prefix=='/weaponskill') and buffs.souleater then
            add('precast','WS','Souleater')
        end
        return
    end
    if phase~='midcast' then return end
    if name=='Stun' then
        add('midcast','Stun')
        if ctx.modes.Enmity=='High' then add('midcast','Stun','HighEnmity') end
    elseif name=='Absorb-TP' then add('midcast','Absorb-TP')
    elseif name=='Dread Spikes' then add('midcast','Dread Spikes','MaxHP') end
    local tp=ctx.player.tp
    local ceiling=({TP300=300,TP1000=1000,Always=3000})[ctx.modes.DrainSwapWeapon]
    if ceiling and type(tp)=='number' and tp<=ceiling then
        if name:match('^Drain') then add('midcast','Drain','Weapon')
        elseif name:match('^Absorb%-') then add('midcast','Absorb','Weapon')
        elseif name=='Dread Spikes' then add('midcast','Dread Spikes','Weapon') end
    end
end

function M.status_overlays(phase,ctx,add)
    if phase=='engaged' then
        if ctx.buffs[353] or ctx.buffs.Hasso or ctx.buffs.hasso then add('engaged','Hasso') end
        if ctx.buffs[354] or ctx.buffs.Seigan or ctx.buffs.seigan then add('engaged','Seigan') end
    end
    if ctx.settings.features.drk.spikes_hold and ctx.buffs['dread spikes'] then add('utility','DreadSpikes') end
end

return M
