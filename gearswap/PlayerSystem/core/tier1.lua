-- Tier 1 observes game state. Only the routing callback changes gear.
local M={}
local towns={}
for _,name in ipairs({
    'Southern San d’Oria','Northern San d’Oria','Port San d’Oria','Chateau d’Oraguille',
    'Bastok Mines','Bastok Markets','Port Bastok','Metalworks',
    'Windurst Waters','Windurst Walls','Port Windurst','Windurst Woods','Heavens Tower',
    'Ru’Lude Gardens','Upper Jeuno','Lower Jeuno','Port Jeuno','Aht Urhgan Whitegate','Al Zahbi',
    'Tavnazian Safehold','Nashmau','Selbina','Mhaura','Norg','Rabao','Kazham',
    'Western Adoulin','Eastern Adoulin','Mog House','Mog Garden','Celennia Memorial Library',
}) do towns[name:gsub('’',"'")]=true end

local dot={{3,'poison'},{540,'poison'},{128,'burn'},{129,'frost'},{130,'choke'},
    {131,'rasp'},{132,'shock'},{133,'drown'},{134,'dia'},{135,'bio'},{186,'helix'},{192,'requiem'}}
local elements={Fire=0,Ice=1,Wind=2,Earth=3,Lightning=4,Thunder=4,Water=5,Light=6,Dark=7}
local opposite={[0]=5,[1]=0,[2]=1,[3]=2,[4]=3,[5]=4,[6]=7,[7]=6}
local magical_ws={
    ['Aeolian Edge']=true,['Sanguine Blade']=true,['Leaden Salute']=true,Wildfire=true,Trueflight=true,
    ['Seraph Blade']=true,['Red Lotus Blade']=true,['Burning Blade']=true,['Shining Blade']=true,
    ['Cyclone']=true,['Gust Slash']=true,['Energy Drain']=true,['Energy Steal']=true,
    ['Shining Strike']=true,['Seraph Strike']=true,['Flash Nova']=true,['Cataclysm']=true,
    ['Infernal Scythe']=true,['Dark Harvest']=true,['Shadow of Death']=true,
    ['Earth Crusher']=true,['Rock Crusher']=true,['Starburst']=true,['Sunburst']=true,
    ['Garland of Bliss']=true,['Omniscience']=true,['Vidohunir']=true,['Tartarus Torpor']=true,
    ['Herculean Slash']=true,['Freezebite']=true,['Frostbite']=true,
    ['Cloudsplitter']=true,['Primal Rend']=true,
    ['Blade: Ei']=true,['Blade: Yu']=true,['Blade: Teki']=true,['Blade: To']=true,
    ['Blade: Chi']=true,['Tachi: Goten']=true,['Tachi: Jinpu']=true,
    ['Tachi: Koki']=true,['Tachi: Kagero']=true,
    ['Thunder Thrust']=true,['Raiden Thrust']=true,['Shining Shot']=true,['Flaming Arrow']=true,
    ['Hot Shot']=true,
}
local ninjutsu={Katon=0,Hyoton=1,Huton=2,Doton=3,Raiton=4,Suiton=5}
local rune_elements={
    {523,'ignis',0},{524,'gelus',1},{525,'flabra',2},{526,'tellus',3},
    {527,'sulpor',4},{528,'unda',5},{529,'lux',6},{530,'tenebrae',7},
}
local two_hand_skills={[1]=true,[4]=true,[6]=true,[7]=true,[8]=true,[10]=true,[12]=true}
local result_categories={[1]=true,[2]=true,[3]=true,[4]=true,[6]=true,[14]=true}
local hit={[1]=true,[2]=true,[67]=true,[77]=true,[157]=true,[185]=true,[197]=true,
    [252]=true,[264]=true,[265]=true,[267]=true,[268]=true,[280]=true,[281]=true,[309]=true,
    [317]=true,[352]=true,[353]=true,[576]=true,[577]=true}
local defeat={[6]=true,[20]=true,[113]=true,[406]=true,[605]=true,[646]=true}

local function active(buffs,id,name)
    return buffs[id] or buffs[name] or buffs[name:lower()]
end
local function enemy(mob)
    return mob and mob.id and (mob.type=='MONSTER' or mob.spawn_type==16)
end
local function name_of(item)
    if type(item)=='table' then return item.name end
    return item
end
local function le(bytes,i,count)
    local result=0
    for off=count-1,0,-1 do result=result*256+bytes:byte(i+off) end
    return result
end
local function float(bytes,i)
    local word=le(bytes,i,4)
    local sign=word>=2147483648 and -1 or 1
    local exponent=math.floor(word/8388608)%256
    if exponent==255 then return end
    local mantissa=word%8388608/8388608
    return sign*math.ldexp(exponent==0 and mantissa or 1+mantissa,math.max(1,exponent)-127)
end

function M.is_ws(spell)
    return spell and (spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill' or spell.prefix=='/weaponskill')
end

local function received_path(name)
    if name:match('^Phalanx%s') or name=='Phalanx' then return 'PhalanxReceived' end
    if name:match('^Refresh%s') or name=='Refresh' then return 'RefreshReceived' end
    if name=='Cursna' then return 'CursnaReceived' end
    local stem=name:match('^%S+')
    if stem=='Cure' or stem=='Cura' or stem=='Curaga' or name=='Full Cure' then return 'CureReceived' end
    if stem=='Protect' or stem=='Protectra' or stem=='Shell' or stem=='Shellra' then return 'Sheltered' end
end

local function distance(player,target)
    if not target then return end
    if player and type(player.x)=='number' and type(player.y)=='number'
        and type(target.x)=='number' and type(target.y)=='number' then
        return math.sqrt((target.x-player.x)^2+(target.y-player.y)^2+((target.z or 0)-(player.z or 0))^2)
    end
    -- Windower mob.distance is the squared center-to-center distance.
    if type(target.distance)=='number' and target.distance>=0 then return math.sqrt(target.distance) end
end

function M.new(env,job,now,notify)
    local state={}
    local ffxi=env.windower.ffxi
    local res=env.gearswap.res
    local tagged,accession,incoming
    local x,y,move_count,stop_count,moving
    local transport,lock_due,macro_due,macro_sub,macro_last,macro_sent,macro_set,macro_override
    local stoneskin_cancelled
    local function player_mob()
        return ffxi.get_mob_by_target and ffxi.get_mob_by_target('me')
    end

    local true_shot_bands={Gun={3.0,4.3},Crossbow={4.3,7.5},Bow={5.9,9.5}}
    function state.true_shot(ctx,job_key)
        local policy=ctx and ctx.settings and ctx.settings.features and ctx.settings.features[job_key]
        if not (policy and policy.true_shot) then return false end
        local me=player_mob() or ctx.player
        local target=ctx.target or ctx.current_target
        local dist=distance(me,target)
        if not dist then return false end
        local adjust=(target and type(target.model_size)=='number' and target.model_size or 0)
            +(me and type(me.model_size)=='number' and me.model_size or 0)
        dist=math.max(0,dist-adjust)
        local item=ctx.equipped_resource and ctx.equipped_resource('range')
        local band=item and true_shot_bands[item.range_type]
            or (item and item.skill==25 and true_shot_bands.Bow) or true_shot_bands.Gun
        local lo=(type(policy.true_shot_min)=='number' and policy.true_shot_min>0) and policy.true_shot_min or band[1]
        local hi=(type(policy.true_shot_max)=='number' and policy.true_shot_max>0) and policy.true_shot_max or band[2]
        return dist>=lo and dist<=hi
    end

    function state.zone()
        local had_status=moving or (incoming and next(incoming)) or next(tagged)
        tagged,accession,incoming={},{},{}
        x,y,move_count,stop_count,moving=nil,nil,0,0,false
        transport=nil
        stoneskin_cancelled=false
        return not not had_status
    end
    function state.reset()
        tagged={}
        state.zone()
        state.kiting=false
        lock_due,macro_due,macro_sub,macro_last,macro_sent,macro_set,macro_override=nil,nil,nil,nil,nil,nil,nil
    end
    state.reset()

    function state.town(candidate,context)
        local world=env.world or {}
        if not candidate.settings.features.town_idle or not context.restore then return false end
        local area=world.area
        if world.in_mog_house then area='Mog House' end
        return towns[area]==true
    end

    function state.kite(candidate,engaged)
        local options=candidate.settings.features.kiting
        return (state.kiting or options.movement_detect and moving) and (not engaged or options.engaged)
    end

    function state.movement(candidate,id,data,in_action)
        if id~=0x015 or not candidate.settings.features.kiting.movement_detect
            or type(data)~='string' or #data<16 then return end
        local nx,ny=float(data,5),float(data,13)
        if not nx or not ny then return end
        if in_action then
            x,y,move_count,stop_count=nil,nil,0,0
            return
        end
        local was=moving
        if x then
            if (nx-x)^2+(ny-y)^2>0.01 then
                move_count,stop_count=move_count+1,0
                if move_count>=2 then moving=true end
            else
                move_count,stop_count=0,stop_count+1
                if stop_count>=3 then moving=false end
            end
        end
        x,y=nx,ny
        return was~=moving
    end

    function state.party_buffs(candidate,id,data)
        if id~=0x076 or not candidate.settings.features.received.enabled
            or type(data)~='string' or #data<244 then return end
        accession={}
        for i=5,197,48 do
            local member=le(data,i,4)
            if member~=0 then
                for slot=0,31 do
                    local high=math.floor(data:byte(i+8+math.floor(slot/4))/4^(slot%4))%4
                    if data:byte(i+16+slot)+high*256==366 then
                        accession[member]=true
                        break
                    end
                end
            end
        end
    end

    local function party_member(id)
        for key,member in pairs(ffxi.get_party and ffxi.get_party() or {}) do
            if type(key)=='string' and (key:match('^p%d$') or key:match('^a[12]%d$'))
                and type(member)=='table' and member.mob and member.mob.id==id then return true end
        end
        return false
    end

    function state.consumes_action(candidate,modes)
        if candidate.settings.features.th.enabled and modes.TH and modes.TH~='None' and modes.TH~='Off'
            and candidate.lookup({'utility','TH'}) then return true end
        if not candidate.settings.features.received.enabled then return false end
        for _,path in ipairs({'PhalanxReceived','RefreshReceived','CursnaReceived','CureReceived','Sheltered'}) do
            if candidate.lookup({'utility',path}) then return true end
        end
        return false
    end

    function state.action(candidate,ctx,action,in_action)
        if not action or not action.actor_id then return end
        local player=ctx.player
        local mode=ctx.modes.TH
        local changed=false
        if action.actor_id==player.id and candidate.settings.features.th.enabled and ctx.has_set({'utility','TH'})
            and mode and mode~='None' and mode~='Off' and result_categories[action.category] then
            for _,target in ipairs(action.targets or {}) do
                local mob=ctx.mob_by_id and ctx.mob_by_id(target.id)
                local current=ctx.current_target
                if (not tagged[target.id] or tagged[target.id]<=now()) and (enemy(mob) or enemy(current) and current.id==target.id) then
                    for _,result in ipairs(target.actions or {}) do
                        if hit[result.message] then
                            tagged[target.id]=now()+(candidate.settings.features.th.tag_ttl or 180)
                            changed=changed or current and current.id==target.id
                            break
                        end
                    end
                end
            end
            return changed
        end
        if not player.id or action.actor_id==player.id then return end
        local previous=incoming[action.actor_id]
        if action.category==4 or (action.category==8 and action.param==28787) then
            incoming[action.actor_id]=nil
            return previous~=nil
        end
        local options=candidate.settings.features.received
        if action.category~=8 or in_action or not options.enabled or not party_member(action.actor_id) then return end
        for _,target in ipairs(action.targets or {}) do
            local first=target.actions and target.actions[1]
            local spell_id=first and first.param
            local spell=res.spells and res.spells[spell_id]
            local name=spell and (spell.en or spell.english) or ''
            local path=received_path(name)
            if path then
                local stem=name:match('^%S+')
                local aoe=stem=='Cura' or stem=='Curaga' or stem=='Protectra' or stem=='Shellra'
                    or accession[action.actor_id]
                local target_mob=aoe and ctx.mob_by_id and ctx.mob_by_id(target.id)
                local separation=distance(player_mob(),target_mob)
                if target.id==player.id or separation and separation<=10 then
                    incoming[action.actor_id]={path=path,until_time=now()+options.timeout}
                    return true
                end
            end
        end
    end

    function state.action_message(actor,target,message)
        if defeat[message] and target then
            tagged[target]=nil
            local had_received=incoming[target]~=nil
            incoming[target]=nil
            return had_received
        end
        -- Interrupt messages can arrive without a category 8 end.
        if message==16 or message==62 then
            if incoming[actor] then incoming[actor]=nil; return true end
        end
    end

    function state.received(candidate)
        if not candidate.settings.features.received.enabled then return end
        local latest,actor
        for id,cast in pairs(incoming) do
            if cast.until_time>now() and (not latest or cast.until_time>latest.until_time
                or cast.until_time==latest.until_time and id>actor) then latest,actor=cast,id end
        end
        return latest and {'utility',latest.path}
    end

    function state.th(candidate,mode,target,buffs,engaged)
        if not candidate.settings.features.th.enabled or not candidate.lookup({'utility','TH'}) then return false end
        if mode=='Fulltime' or mode=='On' then return engaged or enemy(target) end
        if mode=='SATA' then
            local thf=candidate.settings.features.thf
            local feint=thf and thf.sata_feint and active(buffs,343,'Feint')
            return enemy(target) and (active(buffs,65,'Sneak Attack') or active(buffs,87,'Trick Attack') or feint)
        end
        return mode=='Tag' and enemy(target) and (not tagged[target.id] or tagged[target.id]<=now())
    end

    function state.sleep(candidate,context,cancel)
        local config=candidate.settings.features.sleep_wakeup
        local buffs=env.buffactive or {}
        if not active(buffs,2,'sleep') and not active(buffs,19,'sleep') then
            if not context.inspect then stoneskin_cancelled=false end
            return false
        end
        if not config.enabled then return false end
        local player=env.player or {}
        local hp=player.hp or (player.vitals and player.vitals.hp)
        if not hp or hp<config.hp_floor or active(buffs,14,'charm') or active(buffs,17,'charm')
            or active(buffs,15,'doom') then return false end
        for _,buff in ipairs(dot) do if active(buffs,buff[1],buff[2]) then return false end end
        local path={'utility','SleepWakeUp'}
        local stoneskin=active(buffs,37,'Stoneskin')
        if not stoneskin and not context.inspect then stoneskin_cancelled=false end
        if candidate.lookup(path) and config.cancel_stoneskin and stoneskin then
            if context.inspect then return stoneskin_cancelled end
            if not stoneskin_cancelled then stoneskin_cancelled=cancel(37)==true end
            if not stoneskin_cancelled then return false end
        end
        return true
    end

    function state.no_swap(candidate,slot)
        local options=candidate.settings.features.no_swap_gear
        if not options.enabled then return false end
        local equipment=env.player and env.player.equipment or {}
        local names={ear1='left_ear',ear2='right_ear',ring1='left_ring',ring2='right_ring'}
        local short={ear1='lear',ear2='rear',ring1='lring',ring2='rring'}
        local name=name_of(equipment[slot] or equipment[names[slot]] or equipment[short[slot]])
        if type(name)~='string' then return false end
        -- GearSwap reports the short name (Mecisto. Mantle); the list may use the long one (Mecistopins Mantle).
        local key=state.item_key(name)
        for _,protected in ipairs(options.items) do
            if name:lower()==protected:lower() or key==state.item_key(protected) then return true end
        end
        return false
    end

    -- One lowercase key per item, so a short and a long name of the same item compare equal.
    local item_keys={}
    function state.item_key(name)
        if type(name)=='table' then name=name.name end
        if type(name)~='string' then return nil end
        local lower=name:lower()
        local key=item_keys[lower]
        if key==nil then
            key=lower
            local res=env.gearswap and env.gearswap.res and env.gearswap.res.items or {}
            for _,row in pairs(res) do
                local en,enl=row.en or row.english,row.enl or row.english_log
                if (en and en:lower()==lower) or (enl and enl:lower()==lower) then
                    key=(en or enl):lower()
                    break
                end
            end
            item_keys[lower]=key
        end
        return key
    end

    local item_rows={}
    local function lookup_item(name)
        if type(name)=='table' then name=name.name end
        if type(name)~='string' or name=='' or name:lower()=='empty' then return nil end
        local lower=name:lower()
        local cached=item_rows[lower]
        if cached~=nil then return cached~=false and cached or nil end
        local found=false
        for _,row in pairs((env.gearswap and env.gearswap.res and env.gearswap.res.items) or {}) do
            local en,enl=row.en or row.english,row.enl or row.english_log
            if (en and en:lower()==lower) or (enl and enl:lower()==lower) then
                found=row
                break
            end
        end
        item_rows[lower]=found
        return found~=false and found or nil
    end

    function state.belt(candidate,context)
        if not candidate.settings.features.elemental_belt then return end
        local spell=context.spell
        local info=context.tier
        if not spell or not info then return end
        local name=spell.english or ''
        local stem=name:match('^(%S+)')
        local nin=spell.skill=='Ninjutsu' and ninjutsu[name:match('^([^:]+):')]
        local shot=(spell.type=='CorsairShot' or spell.type=='Corsair Shot') and name:match('^(.+) Shot$')
        local ws=M.is_ws(spell) and (magical_ws[name] or job.elemental_ws and job.elemental_ws[name])
        local helix=name:lower():find('helix',1,true)~=nil
        local blu_nuke=spell.skill=='Blue Magic' and job.is_magic_nuke and job.is_magic_nuke(spell)
        local dark_nuke=(spell.skill=='Dark Magic' or not spell.skill)
            and (name:match('^Drain') or name:match('^Aspir') or name:match('^Absorb%-'))
        local divine_nuke=(spell.skill=='Divine Magic' or not spell.skill)
            and (name:match('^Banish') or name:match('^Holy'))
        local rune_nuke=(name=='Lunge' or name=='Swipe')
            and (spell.action_type=='Ability' or spell.type=='JobAbility' or spell.prefix=='/jobability')
        local qualifying=helix or nin or shot or ws or spell.skill=='Elemental Magic'
            or blu_nuke or dark_nuke or divine_nuke or rune_nuke
        if not qualifying then return end
        local ability=context.phase=='precast' and (ws or shot or rune_nuke)
        if not ability and context.phase~='midcast' then return end
        local rune_el
        if rune_nuke then
            local buffs=info.buffs or env.buffactive or {}
            for _,entry in ipairs(rune_elements) do
                if active(buffs,entry[1],entry[2]) then rune_el=entry[3]; break end
            end
        end
        local element=nin or rune_el or (type(spell.element)=='string' and elements[spell.element] or spell.element)
            or (type(shot)=='string' and elements[shot]) or elements[stem]
            or (dark_nuke and 7) or (divine_nuke and 6)
        local function bonus(weather,value)
            if type(element)~='number' then return 0 end
            if weather==element then return value end
            return weather==opposite[element] and opposite[element]~=nil and -value or 0
        end
        local obi=bonus(info.day,10)+bonus(info.weather,info.intensity==2 and 25 or 10)
        local target=spell.target
        local mob=target and target.id and ffxi.get_mob_by_id and ffxi.get_mob_by_id(target.id) or target
        local player=player_mob() or info.player
        local center=distance(player,mob)
        local orpheus
        if center then
            local edge=math.max(0,center-(mob.model_size or 0)-(player and player.model_size or 0))
            orpheus=math.max(1,15-math.max(0,edge-1))
        end
        local obi_path,orp_path={'overlay','Hachirin'},{'overlay','Orpheus'}
        if helix then
            if orpheus and orpheus>1 then return orp_path end
        elseif orpheus and candidate.lookup(orp_path) and (obi<=orpheus or not candidate.lookup(obi_path)) then
            return orp_path
        elseif obi>0 then
            return obi_path
        elseif orpheus then
            return orp_path
        end
    end

    function state.fotia(spell)
        if not M.is_ws(spell) then return false end
        local name=spell.english or ''
        return not (magical_ws[name] or (job.elemental_ws and job.elemental_ws[name]))
    end

    function state.max_tp(candidate,weapon,spell,context)
        local options=candidate.settings.features.moonshade
        local player=env.player or {}
        local tp=player.tp or (player.vitals and player.vitals.tp)
        if not (options.enabled and M.is_ws(spell) and tp) then return false end
        local bonus=options.tp_bonus[weapon] or 0
        local buffs=(context and context.tier and context.tier.buffs) or env.buffactive or {}
        if active(buffs,68,'Warcry') and (player.main_job=='WAR' or job.id==1) then
            bonus=bonus+500
        end
        if active(buffs,408,'Sekkanoki') then
            bonus=bonus+1000
        end
        local sub_job=(context and context.tier and context.tier.sub) or player.sub_job
        local fencer_bonus=(player.main_job=='WAR' or job.id==1 or player.main_job=='BST' or job.id==9) and 450
            or (player.main_job=='BRD' or job.id==10) and 300
            or (sub_job=='WAR') and 200 or 0
        if fencer_bonus>0 then
            local equipment=(context and context.tier and context.tier.equipment) or player.equipment or {}
            local main_row=lookup_item(equipment.main)
            local sub_name=name_of(equipment.sub)
            local sub_row=lookup_item(sub_name)
            local is_2h=main_row and two_hand_skills[tonumber(main_row.skill)]
            local sub_empty=not sub_name or sub_name=='' or (type(sub_name)=='string' and sub_name:lower()=='empty')
            local sub_shield=sub_row and sub_row.shield_size~=nil
            local sub_weapon=sub_row and sub_row.category=='Weapon' and not sub_shield
            local sub_grip=not sub_empty and not sub_shield and not sub_weapon
                and type(sub_name)=='string' and sub_name:lower():find('grip',1,true)~=nil
            if not is_2h and (sub_empty or sub_shield) and not sub_weapon and not sub_grip then
                bonus=bonus+fencer_bonus
            end
        end
        return tp+bonus>=options.threshold
    end

    function state.lugra(candidate,context,engaged)
        local config=candidate.settings.features.lugra
        local time=env.world and env.world.time
        return config.enabled and type(time)=='number' and (time>=1020 or time<420)
            and (M.is_ws(context.spell) or context.restore and engaged and config.engaged)
    end

    function state.transport(candidate,spell)
        local config=candidate.settings.features.transport_lock
        if not config.enabled then transport=nil; return false end
        local name=spell and spell.english or ''
        local travel=name=='Warp' or name=='Warp II' or name=='Escape' or name=='Retrace'
            or name:match('^Teleport%-') or name:match('^Recall%-')
        if not travel then return false end
        if transport and transport.name==name and now()<transport.until_time then transport=nil; return false end
        transport={name=name,until_time=now()+config.window}
        notify(name..' cancelled. Cast the same spell again to confirm.')
        env.cancel_spell()
        return true
    end

    function state.ready(candidate,identity)
        local settings=candidate.settings
        if settings.features.lockstyle.enabled and settings.lockstyle then
            lock_due=now()+settings.features.lockstyle.delay
        end
        state.subjob(identity.sub,candidate)
    end

    function state.subjob(sub,candidate)
        if macro_sub~=sub or not macro_sent then
            macro_sub,macro_due,macro_sent,macro_set=sub,true,false,nil
            if candidate and candidate.settings and candidate.settings.features.lockstyle.enabled
                and candidate.settings.lockstyle then
                lock_due=now()+candidate.settings.features.lockstyle.delay
            end
        end
    end

    function state.request_macro(entry)
        if type(entry)~='table' or not entry.book or not entry.set then return false end
        macro_override={book=entry.book,set=entry.set}
        macro_due=true
        return true
    end

    function state.tick(candidate,identity)
        local time=now()
        local settings=candidate.settings
        if lock_due and time>=lock_due then
            lock_due=nil
            if settings.features.lockstyle.enabled and settings.lockstyle then
                env.windower.send_command('input /lockstyleset '..settings.lockstyle)
            end
        end
        if macro_set and time>=macro_set.at then
            if macro_set.explicit then
                env.windower.send_command('input /macro set '..macro_set.set)
            elseif settings.features.macros.enabled and macro_set.sub==identity.sub then
                local macros=settings.macros
                local selected=macros and ((macros.subjobs and macros.subjobs[identity.sub]) or macros)
                if selected and selected.book==macro_set.book and selected.set==macro_set.set then
                    env.windower.send_command('input /macro set '..selected.set)
                end
            end
            macro_set=nil
        end
        if macro_due and (not macro_last or time-macro_last>=2) then
            macro_due,macro_sent=nil,true
            local explicit=macro_override~=nil
            local selected=macro_override
            macro_override=nil
            if not explicit and settings.features.macros.enabled and settings.macros then
                local macros=settings.macros
                selected=(macros.subjobs and macros.subjobs[identity.sub]) or macros
            end
            if selected and selected.book and selected.set then
                env.windower.send_command('input /macro book '..selected.book)
                macro_set={book=selected.book,set=selected.set,sub=identity.sub,explicit=explicit,at=time+1}
                macro_last=time
            end
        end
        local expired=false
        for actor,cast in pairs(incoming) do
            if time>=cast.until_time then incoming[actor]=nil; expired=true end
        end
        return expired
    end
    return state
end

return M
