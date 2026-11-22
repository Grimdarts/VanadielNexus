local M={}
local actions={
    {buff='doom',id=15,item='Holy Water',item_id=4154},
    {buff='paralysis',id=4,item='Remedy',item_id=4155},
    {buff='silence',id=6,item='Echo Drops',item_id=4151},
    {buff='blindness',id=5,item='Eye Drops',item_id=4150},
    {buff='poison',id=3,item='Antidote',item_id=4148},
}

function M.new(env,clock,notify)
    local state={enabled=false}
    local due,attempt,failures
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
    end

    function state.precast(spell)
        if attempt and not attempt.precast and matches(spell,attempt.action) then
            attempt.precast=true
            attempt.deadline=clock()+8
        else
            state.manual_command()
        end
    end

    function state.aftercast(spell)
        if attempt and attempt.precast and matches(spell,attempt.action) then finish(spell.interrupted==true)
        elseif not attempt then queue(0.25) end
    end

    function state.tick(in_action)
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

    return state
end

return M
