local M={}
local actions={
    {buff='doom',id=15,item='Holy Water',item_id=4154},
    {buff='paralysis',id=4,item='Remedy',item_id=4155},
    {buff='silence',id=6,item='Echo Drops',item_id=4151},
    {buff='blindness',id=5,item='Eye Drops',item_id=4150},
    {buff='poison',id=3,item='Antidote',item_id=4148},
}
local sanguine_blade={id=47,name='Sanguine Blade'}
local catastrophe={id=105,name='Catastrophe'}
local emergency_blocks={
    [0]='ko',[2]='sleep',[7]='petrification',[10]='stun',[14]='charm',[16]='amnesia',
    [17]='charm',[19]='sleep',[28]='terror',[261]='impairment',
}
local emergency_interval,emergency_retry=0.5,3

function M.new(env,clock,notify,emergency_clock,emergency_notice,job)
    local state={enabled=false}
    local due,attempt,failures
    local watching_emergency,emergency_next,emergency_sent_until,emergency_pending
    local ffxi=env.windower.ffxi
    local function active(action)
        local buffs=env.buffactive or {}
        return buffs[action.id] or buffs[action.buff]
    end
    local function queue(delay)
        if state.enabled then due=clock()+delay end
    end
    local function available(action)
        local inventory=env.windower.ffxi.get_items and env.windower.ffxi.get_items('inventory')
        for _,item in pairs(inventory or {}) do
            if type(item)=='table' and item.id==action.item_id and (item.count or 0)>0 then return true end
        end
    end
    local function matches(spell,action)
        return spell and (spell.action_type=='Item' or spell.type=='Item' or spell.prefix=='/item')
            and (spell.id==action.item_id or spell.english==action.item)
    end
    local function finish(interrupted)
        local action=attempt.action
        attempt=nil
        if not state.enabled or not active(action) then return end
        if interrupted then
            local count=(failures[action.buff] or 0)+1
            failures[action.buff]=count
            if count==2 then notify(action.item..' reaction paused after two unsuccessful uses.') end
        else
            failures[action.buff]=nil
        end
        queue(1.2)
    end

    function state.reset()
        state.enabled,due,attempt,failures=false,nil,nil,{}
        watching_emergency,emergency_next,emergency_sent_until,emergency_pending=nil,0,0,nil
    end
    state.reset()

    function state.toggle()
        state.enabled=not state.enabled
        due,failures=nil,{}
        if attempt and not attempt.precast then attempt=nil end
        if state.enabled then queue(0.25) end
        return state.enabled
    end

    function state.buff_change(name,gain)
        for _,action in ipairs(actions) do
            if action.buff==name then
                if gain then queue(0.25) else failures[name]=nil end
                return
            end
        end
    end

    function state.manual_command()
        due=nil
        if attempt and not attempt.precast then attempt=nil end
        if watching_emergency then
            emergency_pending=nil
            emergency_next=emergency_clock()+emergency_interval
        end
    end

    function state.precast(spell)
        if attempt and not attempt.precast and matches(spell,attempt.action) then
            attempt.precast=true
            attempt.deadline=clock()+8
            return
        end
        if emergency_pending and emergency_clock()<emergency_sent_until and spell
            and (spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill' or spell.prefix=='/weaponskill')
            and (spell.id==emergency_pending.id or spell.english==emergency_pending.name) then
            emergency_pending=nil
            return
        end
        state.manual_command()
    end

    function state.aftercast(spell)
        if attempt and attempt.precast and matches(spell,attempt.action) then finish(spell.interrupted==true)
        elseif not attempt then queue(0.25) end
    end

    local function tick_items(in_action)
        if not state.enabled then return end
        local now=clock()
        local busy=in_action or not env.midaction or env.midaction()
        if attempt and now>=attempt.deadline and not busy then finish(true) end
        if not due or now<due or attempt or busy then return end
        due=nil
        for _,action in ipairs(actions) do
            if active(action) and (failures[action.buff] or 0)<2 and available(action) then
                attempt={action=action,deadline=now+2}
                env.windower.send_command('input /item "'..action.item..'" <me>')
                return
            end
        end
    end

    local function available_emergency_ws(vitals,limit)
        if not vitals or not vitals.hp or vitals.hp<=0 or not vitals.hpp
            or vitals.hpp>limit or not vitals.tp or vitals.tp<1000 then return end
        local buffs=env.buffactive or {}
        for id,name in pairs(emergency_blocks) do
            if buffs[id] or buffs[name] then return end
        end
        local target=ffxi.get_mob_by_target and ffxi.get_mob_by_target('t')
        if not target or not target.id or target.valid_target==false
            or (target.spawn_type~=16 and target.type~='MONSTER')
            or not target.hpp or target.hpp<=0 or not target.distance or target.distance<0 then return end
        -- Windower reports squared center-to-center distance. Allow for the target's model size.
        local reach=3.2+(target.model_size or 0)
        if target.distance>reach*reach then return end
        local abilities=ffxi.get_abilities and ffxi.get_abilities()
        for _,id in ipairs(abilities and abilities.weapon_skills or {}) do
            if id==sanguine_blade.id then return sanguine_blade end
            if job=='DRK' and id==catastrophe.id then return catastrophe end
        end
    end

    function state.tick(in_action,policy,player)
        watching_emergency=policy and policy.enabled and player and player.status==1
        if not watching_emergency then
            emergency_pending=nil
            tick_items(in_action)
            return
        end
        -- Give an already-sent command time to reach precast, and item reactions first chance between actions.
        if emergency_pending then
            if emergency_clock()<emergency_sent_until then return end
            emergency_pending=nil
        end
        tick_items(in_action)
        if attempt or due or in_action then return end
        local now=emergency_clock()
        if now<emergency_next or now<emergency_sent_until then return end
        emergency_next=now+emergency_interval
        if not env.midaction or env.midaction() then return end
        local ws=available_emergency_ws(player.vitals,policy.hpp)
        if not ws then return end
        emergency_sent_until=now+emergency_retry
        emergency_pending=ws
        env.windower.send_command('input /ws "'..ws.name..'" <t>')
        emergency_notice(ws.name)
    end

    return state
end

return M
