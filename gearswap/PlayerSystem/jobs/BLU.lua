-- Wave 1 BLU routes: spell families, Damage/Accuracy mode, Chain Affinity + Efflux & Burst Affinity overlays.
local M={id=16,am3_weapon='Tizona'}

local physical_str={
    ['Asuran Claws']=true,['Bilgestorm']=true,['Battle Dance']=true,['Bloodrake']=true,
    ['Death Scissors']=true,['Dimensional Death']=true,['Empty Thrash']=true,['Quadrastrike']=true,
    ['Uppercut']=true,['Tourbillion']=true,['Sinker Drill']=true,['Thrashing Assault']=true,
    ['Vertical Cleave']=true,['Whirl of Rage']=true,['Saurian Slide']=true,['Spinal Cleave']=true,
    ['Paralyzing Triad']=true,['Power Attack']=true,
    ['Sickle Slash']=true,['Smite of Rage']=true,
    ['Sweeping Gouge']=true,['Terror Touch']=true,['Feather Storm']=true,
}
local physical_dex={
    ['Amorphic Spikes']=true,['Barbed Crescent']=true,['Claw Cyclone']=true,['Disseverment']=true,
    ['Foot Kick']=true,['Frenetic Rip']=true,['Goblin Rush']=true,['Hysteric Barrage']=true,
    ['Seedspray']=true,['Vanity Dive']=true,
}
local physical_vit={
    ['Cannonball']=true,['Delta Thrust']=true,['Glutinous Dart']=true,['Grand Slam']=true,
    ['Quad. Continuum']=true,['Sprout Smack']=true,['Body Slam']=true,
}
local physical_agi={
    ['Benthic Typhoon']=true,['Helldive']=true,['Hydro Shot']=true,['Jet Stream']=true,
    ['Pinecone Bomb']=true,['Wild Oats']=true,['Spiral Spin']=true,
}
local physical_int={['Mandibular Bite']=true,['Queasyshroom']=true}
local physical_mnd={['Ram Charge']=true,['Screwdriver']=true}
local physical_chr={['Bludgeon']=true}
local physical_hp={['Final Sting']=true}
local physical_acc={['Heavy Strike']=true}

local magical_dark={
    ['Blood Saber']=true,['Dark Orb']=true,['Death Ray']=true,['Eyes On Me']=true,
    ['Evryone. Grudge']=true,['Palling Salvo']=true,['Tenebral Crush']=true,
}
local magical_light={
    ['Blinding Fulgor']=true,['Diffusion Ray']=true,['Magic Hammer']=true,
    ['Rail Cannon']=true,['Retinal Glare']=true,
}
local magical_earth={['Embalming Earth']=true,['Entomb']=true,['Sandspin']=true}
local magical_mnd={['Mind Blast']=true,['Nectarous Deluge']=true,['Scouring Spate']=true}
local magical_chr={['Mysterious Light']=true}
local magical_vit={['Thermal Pulse']=true}
local magical_dex={['Anvil Lightning']=true,['Charged Whisker']=true}
local magical_nuke={
    ['Acrid Stream']=true,['Blazing Bound']=true,
    ['Crashing Thunder']=true,['Droning Whirlwind']=true,['Firespit']=true,['Foul Waters']=true,
    ['Gates of Hades']=true,['Ice Break']=true,['Leafstorm']=true,['Molting Plumage']=true,
    ['Polar Roar']=true,['Regurgitation']=true,['Rending Deluge']=true,
    ['Searing Tempest']=true,['Silent Storm']=true,['Spectral Floe']=true,
    ['Subduction']=true,['Tem. Upheaval']=true,['Thunderbolt']=true,
    ['Uproot']=true,['Water Bomb']=true,
}
local blue_skill={
    ['Diamondhide']=true,['Metallic Body']=true,['Magic Barrier']=true,
    ['Occultation']=true,['Atra. Libations']=true,
}
local blue_buffs={
    ['Barrier Tusk']=true,['Cocoon']=true,['Carcharian Verve']=true,['Erratic Flutter']=true,
    ['Harden Shell']=true,['Orcish Counterstance']=true,['Plasma Charge']=true,['Pyric Bulwark']=true,
    ['Memento Mori']=true,['Mighty Guard']=true,['Nat. Meditation']=true,['Reactor Cool']=true,
    ['Saline Coat']=true,['Feather Barrier']=true,['Refueling']=true,['Warm-Up']=true,
    ['Zephyr Mantle']=true,['Amplification']=true,['Battery Charge']=true,
}
local blue_healing={
    ['Healing Breeze']=true,['Magic Fruit']=true,['Plenilune Embrace']=true,
    ['Pollen']=true,['Restoral']=true,['Wild Carrot']=true,['White Wind']=true,['Regeneration']=true,
}
local blue_stun={
    ['Frypan']=true,['Head Butt']=true,['Sudden Lunge']=true,['Tail Slap']=true,
    ['Tail slap']=true,['Sub-zero Smash']=true,
}
local blue_enmity={
    ['Actinic Burst']=true,['Exuviation']=true,['Fantod']=true,['Jettatura']=true,['Temporal Shift']=true,
}
local blue_macc={
    ['1000 Needles']=true,['Absolute Terror']=true,['Auroral Drape']=true,['Awful Eye']=true,
    ['Blastbomb']=true,['Blank Gaze']=true,['Blistering Roar']=true,['Blitzstrahl']=true,
    ['Blood Drain']=true,['Chaotic Eye']=true,['Cimicine Discharge']=true,['Cold Wave']=true,['Cruel Joke']=true,
    ['Digest']=true,['Corrosive Ooze']=true,['Demoralizing Roar']=true,['Dream Flower']=true,
    ['Enervation']=true,['Feather Tickle']=true,['Filamented Hold']=true,['Frightful Roar']=true,
    ['Geist Wall']=true,['Hecatomb Wave']=true,['Infrasonics']=true,['Light of Penance']=true,
    ['Lowing']=true,['Mind Blast']=true,['Mortal Ray']=true,['MP Drainkiss']=true,
    ['Osmosis']=true,['Reaving Wind']=true,['Sheep Song']=true,['Soporific']=true,
    ['Sound Blast']=true,['Stinking Gas']=true,['Venom Shell']=true,['Voracious Trunk']=true,['Yawn']=true,
}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    commands={
        ['ps.help']={},['ps.status']={},['ps.mode']={},['ps.cycle']={},
        ['ps.weapon']={},['ps.lock']={},['ps.toggle']={},
    },
    mode_order={
        Burst={'Off','On'},
        Learning={'Off','On'},
        AM3={'Default','AccuracyLite','AccuracyMid','AccuracyFull','CappedHaste','DualWield','Auto'},
        Idle={'Normal','Defensive','Recovery','Evasion','Refresh'},
        Casting={'Damage','Accuracy','SIRD'},
        TH={'Off','On'},
    },
    mode_defaults={Casting='Damage',TH='Off'},
    destinations={
        {path={'precast','FC','RDM'},family='action',sparse=true},
        {path={'midcast','BlueMagic','WhiteWind'},family='action',sparse=true},
        {path={'midcast','BlueMagic','HealingSelf'},family='action',sparse=true},
        {path={'midcast','BlueMagic','Occultation'},family='action',sparse=true},
        {path={'midcast','BlueMagic','Breath'},family='action',sparse=true},
        {path={'midcast','BlueMagic','CarcharianVerve'},family='action',sparse=true},
        {path={'midcast','BlueMagic','BatteryCharge'},family='action',sparse=true},
        {path={'midcast','BlueMagic','FastRecast'},family='action',sparse=true},
        {path={'midcast','BlueMagic','Magical','MagicBurst'},family='action',sparse=true},
        {path={'midcast','BlueMagic','Magical','MagicHammer'},family='action',sparse=true},
        {path={'midcast','BlueMagic','Magical','ObservedBurst'},family='action',sparse=true},
        {path={'midcast','Enhancing','Phalanx'},family='action',sparse=true},
        {path={'midcast','Enhancing','Stoneskin'},family='action',sparse=true},
        {path={'midcast','Enhancing','Aquaveil'},family='action',sparse=true},
        {path={'midcast','Enhancing','Refresh'},family='action',sparse=true},
        {path={'midcast','Enhancing','ProtectShell'},family='action',sparse=true},
        {path={'midcast','SIRD'},family='action',sparse=true},
        {path={'midcast','BlueMagic','Physical','INT'},family='action',sparse=true},
        {path={'midcast','BlueMagic','Physical','MND'},family='action',sparse=true},
        {path={'midcast','BlueMagic','Physical','CHR'},family='action',sparse=true},
        {path={'midcast','BlueMagic','Physical','HP'},family='action',sparse=true},
        {path={'midcast','BlueMagic','Magical','MND'},family='action',sparse=true},
        {path={'midcast','BlueMagic','Magical','CHR'},family='action',sparse=true},
        {path={'midcast','BlueMagic','Magical','VIT'},family='action',sparse=true},
        {path={'midcast','BlueMagic','Magical','DEX'},family='action',sparse=true},
        {path={'midcast','BlueMagic','Stun','Physical'},family='action',sparse=true},
        {path={'midcast','BlueMagic','Stun','Magical'},family='action',sparse=true},
        {path={'midcast','BlueMagic','Stun','Accuracy'},family='action',variant='Accuracy',sparse=true},
        {path={'idle','Evasion'},family='status',sparse=true},
        {path={'idle','Refresh'},family='status',sparse=true},
        {path={'idle','LatentRefresh'},family='status',sparse=true},
        {path={'utility','Learning'},family='utility',sparse=true},
        {path={'precast','JA','Azure Lore'},family='action',sparse=true},
        {path={'precast','JA','Chain Affinity'},family='action',sparse=true},
        {path={'precast','JA','Convergence'},family='action',sparse=true},
        {path={'precast','JA','Enchainment'},family='action',sparse=true},
        {path={'precast','JA','Provoke'},family='action',sparse=true},
        {path={'precast','WS','Black Halo'},family='ws'},
        {path={'precast','WS','Judgment'},family='ws'},
        {path={'precast','WS','Flash Nova'},family='ws'},
        {path={'precast','WS','Realmrazer'},family='ws'},
        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','Recovery'},family='status',variant='Recovery'},
        {path={'engaged'},family='status'},
        {path={'engaged','DW'},family='status',sparse=true},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'engaged','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','Aftermath','Tizona','AM3'},family='status',sparse=true},
        {path={'engaged','Aftermath','Tizona','AM3','Accuracy'},family='status',sparse=true},
        {path={'engaged','Aftermath','Tizona','AM3','AccuracyLite'},family='status',sparse=true},
        {path={'engaged','Aftermath','Tizona','AM3','AccuracyMid'},family='status',sparse=true},
        {path={'engaged','Aftermath','Tizona','AM3','AccuracyFull'},family='status',sparse=true},
        {path={'engaged','Aftermath','Tizona','AM3','CappedHaste'},family='status',sparse=true},
        {path={'engaged','Aftermath','Tizona','AM3','DualWield'},family='status',sparse=true},
        {path={'precast','FC'},family='action'},
        {path={'precast','FC','BlueMagic'},family='action'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Savage Blade'},family='ws'},
        {path={'precast','WS','Savage Blade','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Chant du Cygne'},family='ws'},
        {path={'precast','WS','Chant du Cygne','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Expiacion'},family='ws'},
        {path={'precast','WS','Expiacion','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Sanguine Blade'},family='ws'},
        {path={'precast','WS','Red Lotus Blade'},family='ws'},
        {path={'precast','WS','Requiescat'},family='ws'},
        {path={'midcast','BlueMagic','Physical'},family='action'},
        {path={'midcast','BlueMagic','Physical','STR'},family='action'},
        {path={'midcast','BlueMagic','Physical','DEX'},family='action'},
        {path={'midcast','BlueMagic','Physical','VIT'},family='action'},
        {path={'midcast','BlueMagic','Physical','AGI'},family='action'},
        {path={'midcast','BlueMagic','Physical','Accuracy'},family='action',variant='Accuracy'},
        {path={'midcast','BlueMagic','ChainAffinity'},family='action'},
        {path={'midcast','BlueMagic','Efflux'},family='action'},
        {path={'midcast','BlueMagic','Magical'},family='action'},
        {path={'midcast','BlueMagic','Magical','Accuracy'},family='action',variant='Accuracy'},
        {path={'midcast','BlueMagic','Magical','Dark'},family='action'},
        {path={'midcast','BlueMagic','Magical','Light'},family='action'},
        {path={'midcast','BlueMagic','Magical','Earth'},family='action'},
        {path={'midcast','BlueMagic','BurstAffinity'},family='action'},
        {path={'midcast','BlueMagic','Skill'},family='action'},
        {path={'midcast','BlueMagic','Buffs'},family='action'},
        {path={'midcast','BlueMagic','Diffusion'},family='action'},
        {path={'midcast','BlueMagic','MagicAccuracy'},family='action'},
        {path={'midcast','BlueMagic','Stun'},family='action'},
        {path={'midcast','BlueMagic','Healing'},family='action'},
        {path={'midcast','BlueMagic','Enmity'},family='action'},
        {path={'midcast','Cure'},family='action'},
        {path={'midcast','Enhancing'},family='action'},
        {path={'midcast','Enfeebling'},family='action'},
        {path={'utility','TH'},family='utility'},
        {path={'utility','Doom'},family='utility'},
    },
}

local function has_buff(buffs,id,name)
    if not buffs then return false end
    return buffs[id] or buffs[name] or buffs[name:lower()]
end

function M.action_paths(phase,spell,day_element,weather_element,context)
    if not spell then return end
    if spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill' or spell.prefix=='/weaponskill' then
        if phase=='precast' then
            local has_set=context and context.has_set
            local name=spell.english
            if name and (not has_set or has_set({'precast','WS',name})) then
                return {{'precast','WS',name}},'WS'
            end
            return {{'precast','WS'}},'WS'
        end
        return
    end
    if spell.action_type~='Magic' then return end
    local name=spell.english or ''
    local skill=spell.skill
    local buffs=context and context.buffs
    local accuracy=context and context.modes and context.modes.Casting=='Accuracy'
    local has_set=context and context.has_set

    if phase=='precast' then
        if skill=='Blue Magic' and (not has_set or has_set({'precast','FC','BlueMagic'})) then
            return {{'precast','FC','BlueMagic'}}
        end
        return {{'precast','FC'}}
    end

    -- Midcast routing.
    if physical_str[name] or physical_dex[name] or physical_vit[name] or physical_agi[name]
        or physical_int[name] or physical_mnd[name] or physical_chr[name] or physical_hp[name]
        or physical_acc[name] then
        local sub='STR'
        if physical_dex[name] then sub='DEX'
        elseif physical_vit[name] then sub='VIT'
        elseif physical_agi[name] then sub='AGI'
        elseif physical_int[name] then sub='INT'
        elseif physical_mnd[name] then sub='MND'
        elseif physical_chr[name] then sub='CHR'
        elseif physical_hp[name] then sub='HP'
        elseif physical_acc[name] then sub='Accuracy' end
        local base={'midcast','BlueMagic','Physical',sub}
        if has_set and not has_set(base) then
            base={'midcast','BlueMagic','Physical'}
        end
        local paths={base}
        local accuracy_path={'midcast','BlueMagic','Physical','Accuracy'}
        if accuracy and #base==4 and sub~='Accuracy' and (not has_set or has_set(accuracy_path)) then
            paths[#paths+1]=accuracy_path
        end
        if has_buff(buffs,164,'Chain Affinity') then
            paths[#paths+1]={'midcast','BlueMagic','ChainAffinity'}
        end
        if has_buff(buffs,457,'Efflux') then
            paths[#paths+1]={'midcast','BlueMagic','Efflux'}
        end
        return paths,'Casting'
    end

    if magical_dark[name] or magical_light[name] or magical_earth[name]
        or magical_mnd[name] or magical_chr[name] or magical_vit[name] or magical_dex[name]
        or magical_nuke[name] then
        local base={'midcast','BlueMagic','Magical'}
        if magical_dark[name] and (not has_set or has_set({'midcast','BlueMagic','Magical','Dark'})) then
            base={'midcast','BlueMagic','Magical','Dark'}
        elseif magical_light[name] and (not has_set or has_set({'midcast','BlueMagic','Magical','Light'})) then
            base={'midcast','BlueMagic','Magical','Light'}
        elseif magical_earth[name] and (not has_set or has_set({'midcast','BlueMagic','Magical','Earth'})) then
            base={'midcast','BlueMagic','Magical','Earth'}
        elseif magical_mnd[name] and (not has_set or has_set({'midcast','BlueMagic','Magical','MND'})) then
            base={'midcast','BlueMagic','Magical','MND'}
        elseif magical_chr[name] and (not has_set or has_set({'midcast','BlueMagic','Magical','CHR'})) then
            base={'midcast','BlueMagic','Magical','CHR'}
        elseif magical_vit[name] and (not has_set or has_set({'midcast','BlueMagic','Magical','VIT'})) then
            base={'midcast','BlueMagic','Magical','VIT'}
        elseif magical_dex[name] and (not has_set or has_set({'midcast','BlueMagic','Magical','DEX'})) then
            base={'midcast','BlueMagic','Magical','DEX'}
        end
        local paths={base}
        local accuracy_path={'midcast','BlueMagic','Magical','Accuracy'}
        if accuracy and #base==4 and (not has_set or has_set(accuracy_path)) then
            paths[#paths+1]=accuracy_path
        end
        if has_buff(buffs,165,'Burst Affinity') then
            paths[#paths+1]={'midcast','BlueMagic','BurstAffinity'}
        end
        return paths,'Casting'
    end

    if blue_skill[name] then return {{'midcast','BlueMagic','Skill'}},'Casting' end
    if blue_buffs[name] then
        local paths={{'midcast','BlueMagic','Buffs'}}
        if has_buff(buffs,356,'Diffusion') then
            paths[#paths+1]={'midcast','BlueMagic','Diffusion'}
        end
        return paths,'Casting'
    end
    if blue_healing[name] then return {{'midcast','BlueMagic','Healing'}},'Casting' end
    if blue_stun[name] then return {{'midcast','BlueMagic','Stun'}},'Casting' end
    if blue_enmity[name] then return {{'midcast','BlueMagic','Enmity'}},'Casting' end
    if blue_macc[name] or skill=='Blue Magic' then
        return {{'midcast','BlueMagic','MagicAccuracy'}},'Casting'
    end
    if skill=='Healing Magic' then return {{'midcast','Cure'}},'Casting' end
    if skill=='Enhancing Magic' then return {{'midcast','Enhancing'}},'Casting' end
    if skill=='Enfeebling Magic' then return {{'midcast','Enfeebling'}},'Casting' end
end

function M.am3_auto(need)
    if need then return need<=11 and 'CappedHaste' or 'DualWield' end
end

function M.status_paths(status,context)
    if status==0 or status=='Idle' then return {{'idle'}} end
    if status==1 or status=='Engaged' then
        local paths={{'engaged'}}
        local can_dw=context and (context.can_dual_wield or context.sub=='NIN' or context.sub=='DNC')
        local has_set=context and context.has_set
        if can_dw and has_set and has_set({'engaged','DW'}) then
            paths[#paths+1]={'engaged','DW'}
        end
        return paths
    end
end

local unbridled_spells={
    Thunderbolt=true,['Harden Shell']=true,['Absolute Terror']=true,['Gates of Hades']=true,
    Tourbillion=true,['Pyric Bulwark']=true,Bilgestorm=true,Bloodrake=true,['Blistering Roar']=true,
    ['Droning Whirlwind']=true,['Carcharian Verve']=true,Uproot=true,['Crashing Thunder']=true,
    ['Polar Roar']=true,['Mighty Guard']=true,['Cruel Joke']=true,['Tearing Gust']=true,Cesspool=true,
}

function M.warn_unbridled(spell,ctx,notify)
    if spell and spell.action_type=='Magic' and unbridled_spells[spell.english]
        and ctx.settings.features.blu.unbridled_notice
        and not has_buff(ctx.buffs,485,'Unbridled Learning') and not has_buff(ctx.buffs,505,'Unbridled Wisdom') then
        notify(spell.english..' requires Unbridled Learning or Unbridled Wisdom.')
    end
end

function M.action_overlays(phase,spell,ctx,add)
    local name,skill,buffs=spell.english or '',spell.skill,ctx.buffs
    if phase=='precast' then
        if (spell.type=='BlueMagic' or skill=='Blue Magic') and ctx.sub=='RDM' then add('precast','FC','RDM') end
    elseif phase=='midcast' then
        local specific={['White Wind']='WhiteWind',Occultation='Occultation',
            ['Carcharian Verve']='CarcharianVerve',['Battery Charge']='BatteryCharge',
            ['Feather Tickle']='FastRecast',['Reaving Wind']='FastRecast',Osmosis='FastRecast'}
        if specific[name] then add('midcast','BlueMagic',specific[name]) end
        if name=='Magic Hammer' then add('midcast','BlueMagic','Magical','MagicHammer') end
        if blue_healing[name] and spell.target and spell.target.type=='SELF' then add('midcast','BlueMagic','HealingSelf') end
        if name=='Heat Breath' or name=='Frost Breath' or name=='Poison Breath' or name=='Radiant Breath'
            or name=='Magnetite Cloud' or name=='Flying Hip Press' or name=='Bad Breath' then
            add('midcast','BlueMagic','Breath')
        end
        if ctx.modes.Burst=='On' and M.is_magic_nuke(spell) and has_buff(buffs,165,'Burst Affinity') then
            add('midcast','BlueMagic','Magical','MagicBurst')
        end
        if name=='Head Butt' or name=='Sudden Lunge' then add('midcast','BlueMagic','Stun','Physical')
        elseif name=='Temporal Shift' or name=='Blitzstrahl' then add('midcast','BlueMagic','Stun','Magical') end
        if skill=='Enhancing Magic' then
            local stem=name:match('^%S+')
            if stem=='Phalanx' or stem=='Stoneskin' or stem=='Aquaveil' or stem=='Refresh' then
                add('midcast','Enhancing',stem)
            elseif name:match('^Protect') or name:match('^Shell') then add('midcast','Enhancing','ProtectShell') end
        end
        if ctx.modes.Casting=='SIRD' then add('midcast','SIRD') end
    end
end

function M.status_overlays(phase,ctx,add)
    if phase=='idle' and type(ctx.player.mpp)=='number'
        and ctx.player.mpp<=ctx.settings.features.blu.latent_refresh_mpp then add('idle','LatentRefresh') end
    if ctx.modes.Learning=='On' then add('utility','Learning') end
end

function M.is_magic_nuke(spell)
    local name=spell and spell.english or ''
    return (magical_dark[name] or magical_light[name] or magical_earth[name]
        or magical_mnd[name] or magical_chr[name] or magical_vit[name] or magical_dex[name]
        or magical_nuke[name]) and true or false
end

local cc_timer_durations={
    ['Dream Flower']=90,['Soporific']=90,['Sheep Song']=60,['Yawn']=90,['Entomb']=60,
}

function M.aftercast(spell,ctx,env)
    if not (ctx and ctx.settings and ctx.settings.features.blu.crowd_control_timers) then return end
    if not spell or spell.action_type~='Magic' or spell.interrupted then return end
    local name=spell.english
    local duration=cc_timer_durations[name]
    if not duration then return end
    local target_name=(spell.target and spell.target.name) or 'Target'
    target_name=tostring(target_name):gsub('"','')
    if env.windower and env.windower.send_command then
        pcall(env.windower.send_command,('timers c "%s [%s]" %d down'):format(name,target_name,duration))
    end
end

return M
