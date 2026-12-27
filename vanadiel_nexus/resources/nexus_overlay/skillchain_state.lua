-- Read observed links from action finishes. Only suggestions use the planner's rules.
local State = {}
State.__index = State

-- Windower action_messages: damage and absorption report the same skillchain.
local results = {}
for i, name in ipairs{'Light', 'Darkness', 'Gravitation', 'Fragmentation', 'Distortion', 'Fusion',
    'Compression', 'Liquefaction', 'Induration', 'Reverberation', 'Transfixion', 'Scission', 'Detonation',
    'Impaction'} do
    results[287 + i], results[384 + i] = name, name
end
results[767], results[768], results[769], results[770] = 'Radiance', 'Umbra', 'Radiance', 'Umbra'

local hit = {[110]=true, [161]=true, [162]=true, [185]=true, [187]=true, [317]=true}
local modes = {[93]='azure', [94]='affinity', [317]='immanence'}
local buff_ids = {azure=163, affinity=164, immanence=470}
local prefix = 'VN_SKILLCHAIN_1'

local function properties(row, extra)
    local list = extra and {extra} or {}
    if row then
        for _, field in ipairs{'skillchain_a', 'skillchain_b', 'skillchain_c'} do
            local value = row[field]
            if value and value ~= '' and value ~= extra then list[#list + 1] = value end
        end
    end
    return list
end

local function display(name)
    return name or 'Party member'
end

function State.new(ffxi, resources, clock, rules, timing)
    local self = setmetatable({ffxi=ffxi, res=resources, clock=clock, rules=rules, timing=timing}, State)
    self:reset()
    return self
end

function State:reset()
    self.chains, self.modes, self.peers = {}, {}, {}
    self.shown_target = nil
    self:invalidate_skills()
end

function State:invalidate_skills()
    self.next_publish, self.local_list = 0, nil
end

function State:party(player)
    local actors, members = {}, {}
    local function add(mob, slot)
        if not mob.id or actors[mob.id] then return end
        local member = {id=mob.id, name=display(mob.name or slot.name), tp=slot.tp}
        actors[mob.id] = member
        members[#members + 1] = member
        local pet = mob.pet_index and mob.pet_index > 0 and self.ffxi.get_mob_by_index(mob.pet_index)
        if not pet and mob.id == player.id then pet = self.ffxi.get_mob_by_target('pet') end
        if pet and pet.id then
            actors[pet.id] = {name=pet.name or member.name .. "'s pet", pet=true}
        end
    end
    local party = self.ffxi.get_party() or {}
    add(player, {tp=player.vitals and player.vitals.tp or party.p0 and party.p0.tp})
    for _, slot in pairs(party) do
        if type(slot) == 'table' and slot.mob then add(slot.mob, slot) end
    end
    return actors, members
end

local function enemy(mob, actors)
    return mob and not actors[mob.id] and mob.spawn_type == 16 and mob.hpp ~= 0
end

function State:local_skills(player)
    local abilities = self.ffxi.get_abilities() or {}
    local skills = {}
    for _, id in ipairs(abilities.weapon_skills or {}) do
        if #properties(self.res.weapon_skills[id]) > 0 then skills[#skills + 1] = id end
    end
    table.sort(skills)

    local aftermath = 0
    for _, id in ipairs(player.buffs or {}) do
        if id >= 270 and id <= 272 then aftermath = id - 269 end
    end
    local grants = {}
    if aftermath > 0 then
        local items = self.ffxi.get_items()
        local gear = items and items.equipment
        for _, slot in ipairs{'main', 'range'} do
            local item = gear and gear[slot] and gear[slot] > 0
                and self.ffxi.get_items(gear[slot .. '_bag'], gear[slot])
            local desc = item and self.res.item_descriptions[item.id]
            local name = desc and desc.en and desc.en:find('Ultimate Skillchain', 1, true)
                and desc.en:match('\n"([^"]+)"\n')
            for _, id in ipairs(skills) do
                if name and self.rules.aeonic[id] and self.res.weapon_skills[id].en == name then
                    grants[self.res.weapon_skills[id].skill] = id
                end
            end
        end
    end
    return {skills=skills, grants=grants, aftermath=aftermath}
end

function State:prune(now)
    for id, chain in pairs(self.chains) do
        if now >= chain.expires + self.timing.fade then self.chains[id] = nil end
    end
    for id, peer in pairs(self.peers) do
        if peer.expires <= now then self.peers[id] = nil end
    end
    for id, modes_for_actor in pairs(self.modes) do
        for mode, expiry in pairs(modes_for_actor) do
            if expiry <= now then modes_for_actor[mode] = nil end
        end
        if not next(modes_for_actor) then self.modes[id] = nil end
    end
end

function State:publish(player, zone, now)
    if now < self.next_publish then return end
    self.next_publish = now + self.timing.publish
    self:prune(now)
    self.local_list = self:local_skills(player)
    local list = self.local_list
    local grants = {}
    for _, id in pairs(list.grants) do grants[#grants + 1] = id end
    table.sort(grants)
    windower.send_ipc_message(table.concat({prefix, zone or 0, player.id, list.aftermath,
        table.concat(grants, ','), table.concat(list.skills, ',')}, '|'))
end

function State:ipc(message, zone)
    if type(message) ~= 'string' or #message > 1600 or message:sub(1, #prefix) ~= prefix then return end
    local sender_zone, id, aftermath, grants, skills = message:match(
        '^VN_SKILLCHAIN_1|(%d+)|(%d+)|([0-3])|([%d,]*)|([%d,]*)$')
    if tonumber(sender_zone) ~= zone or not id then return end
    local player = self.ffxi.get_player()
    id = tonumber(id)
    if not player or id == player.id then return end
    local actors = self:party(player)
    if not actors[id] or actors[id].pet then return end
    local list = {skills={}, grants={}, aftermath=tonumber(aftermath), expires=self.clock() + self.timing.peer_lifetime}
    local seen = {}
    for value in skills:gmatch('%d+') do
        local ws = tonumber(value)
        if self.res.weapon_skills[ws] and not seen[ws] then
            seen[ws] = true
            list.skills[#list.skills + 1] = ws
        end
    end
    for value in grants:gmatch('%d+') do
        local ws = tonumber(value)
        if seen[ws] and self.rules.aeonic[ws] then list.grants[self.res.weapon_skills[ws].skill] = ws end
    end
    self.peers[id] = list
end

function State:weapon(id, list)
    local row = self.res.weapon_skills[id]
    if not row then return end
    local grant = list and list.grants[row.skill]
    return row, properties(row, grant == id and self.rules.aeonic[id]), grant and list.aftermath or 0
end

function State:spell_mode(actor_id, player, mode, now)
    if actor_id == player.id and player.buffs then
        for _, id in ipairs(player.buffs) do
            if id == buff_ids[mode] then return true end
        end
    end
    local flags = self.modes[actor_id]
    return flags and (flags[mode] or 0) > now
end

function State:action(act)
    local category, id = act.category, act.param
    if category ~= 3 and category ~= 4 and category ~= 6 and category ~= 11 and category ~= 13 then return end
    local player = self.ffxi.get_player()
    if not player then return end
    local actors = self:party(player)
    local actor = actors[act.actor_id]
    if not actor then return end
    local now = self.clock()
    local first = act.targets[1]
    local action = first and first.actions[1]
    if category == 6 then
        local mode = modes[id]
        if mode and not actor.pet and first and first.id == act.actor_id and action
            and action.message ~= 0 and action.message ~= 75 then
            local flags = self.modes[act.actor_id] or {}
            flags[mode] = now + self.timing[mode]
            self.modes[act.actor_id] = flags
        end
        return
    end
    local row, props, spell_mode
    if category == 3 and not actor.pet then
        local peer = self.peers[act.actor_id]
        local list = act.actor_id == player.id and self:local_skills(player)
            or peer and peer.expires > now and peer or nil
        row, props = self:weapon(id, list)
    elseif category == 4 and not actor.pet then
        row = self.res.spells[id]
        if self.rules.blue[id] then
            props = self.rules.blue[id]
            spell_mode = self:spell_mode(act.actor_id, player, 'azure', now) and 'azure'
                or self:spell_mode(act.actor_id, player, 'affinity', now) and 'affinity'
        elseif row and self.rules.sch_spells[id] and self.rules.immanence[row.element] then
            props = {self.rules.immanence[row.element]}
            spell_mode = self:spell_mode(act.actor_id, player, 'immanence', now) and 'immanence'
        end
    elseif category == 11 then   -- pets, and trusts with moves of their own
        row = self.res.monster_abilities[id]
    elseif actor.pet and category == 13 then
        row = self.res.job_abilities[id]
    end
    props = props or properties(row)
    local consumed
    for _, target in ipairs(act.targets) do
        if enemy(self.ffxi.get_mob_by_id(target.id), actors) then
            local outcome, landed
            for _, effect in ipairs(target.actions) do
                outcome = outcome or (effect.add_effect_message and results[effect.add_effect_message % 32768])
                landed = landed or (category == 4 and effect.message == 2) or hit[effect.message]
            end
            if outcome or (row and #props > 0 and landed and (category ~= 4 or spell_mode)) then
                self:record(target.id, now, actor.name, row and row.en or 'Unknown move', props, outcome)
                consumed = true
            end
        end
    end
    if consumed and spell_mode and self.modes[act.actor_id] then
        self.modes[act.actor_id][spell_mode == 'azure' and 'affinity' or spell_mode] = nil
    end
end

function State:record(id, now, name, move, props, outcome)
    local previous = self.chains[id]
    if previous and previous.expires <= now then previous = nil end
    local step = outcome and ((previous and previous.step or 1) + 1) or 1
    if (outcome == 'Light' or outcome == 'Darkness') and previous and
        (previous.result == outcome or self:predict(previous.properties, props, step, 0) == 'Double ' .. outcome) then
        outcome = 'Double ' .. outcome
    end
    local t = self.timing
    local closed = outcome and (self.rules.terminal[outcome] or step >= t.last_step)
    local close_at = now + t.first_close - (step - 1) * t.shrink
    local burst_at = outcome and now + t.burst_window or 0
    self.chains[id] = {
        time=now, name=name, move=move, step=step, result=outcome,
        after=outcome and previous and (previous.name .. ' · ' .. previous.move),
        properties=outcome and {outcome} or props, closed=closed,
        close_at=close_at, expires=closed and burst_at or math.max(close_at, burst_at),
    }
end

function State:predict(active, props, step, aftermath)
    for _, left in ipairs(active) do
        local options = self.rules.transitions[left]
        for _, right in ipairs(props) do
            local result = options and options[right]
            if result then
                if aftermath > 0 and step >= 5 - aftermath then result = self.rules.ultimate[result] or result end
                return result
            end
        end
    end
end

function State:level(result)
    if result == 'Light' or result == 'Darkness' or self.rules.ultimate[result] then return 3 end
    local elements = self.rules.bursts[result]
    if elements then return #elements end
    return 4
end

-- You come first, with every weapon skill that fits, strongest chain on top.
-- Everyone else gets one line, their strongest.
function State:suggestions(chain, members, player, now)
    local own, rows = {}, {}
    for _, member in ipairs(members) do
        local list = member.id == player.id and self.local_list or self.peers[member.id]
        if list and (not list.expires or list.expires > now) then
            local mine, best = member.id == player.id, nil
            for _, id in ipairs(list.skills) do
                local row, props, aftermath = self:weapon(id, list)
                local result = row and self:predict(chain.properties, props, chain.step + 1, aftermath)
                local level = result and self:level(result)
                if level and (mine or not best or level > best.level) then
                    best = {name=member.name, move=row.en, result=result, level=level,
                        tp=member.tp, ready=(member.tp or 0) >= 1000}
                    if mine then own[#own + 1] = best end
                end
            end
            if best and not mine then rows[#rows + 1] = best end
        end
    end
    table.sort(rows, function(a, b)
        if a.ready ~= b.ready then return a.ready end
        if a.level ~= b.level then return a.level > b.level end
        return a.name < b.name
    end)
    table.sort(own, function(a, b)
        if a.level ~= b.level then return a.level > b.level end
        return a.move < b.move
    end)
    for i = math.min(#own, self.timing.own_rows), 1, -1 do
        own[i].again = i > 1   -- the name and TP are on the line above
        table.insert(rows, 1, own[i])
    end
    return rows
end

function State:read(player, now, menu_open)
    local actors, members = self:party(player)
    local function find(target)
        if enemy(target, actors) then return self.chains[target.id] end
    end
    local target = self.ffxi.get_mob_by_target('t')
    local battle_target = self.ffxi.get_mob_by_target('bt')
    if menu_open and not target and not battle_target and self.shown_target then
        target = self.ffxi.get_mob_by_id(self.shown_target)
    end
    local selected, battle = find(target), find(battle_target)
    local function current(chain)
        return chain and chain.expires > now and chain
    end
    local function fading(chain)
        return chain and chain.expires + self.timing.fade > now and chain
    end
    -- A targeted enemy shows only its own chain (owner, 2026-12-20: chains on other mobs took over the
    -- readout). The battle target is used only while no enemy is targeted.
    local chain
    if enemy(target, actors) then
        chain = current(selected) or fading(selected)
    else
        chain = current(battle) or fading(battle)
    end
    self.shown_target = chain and (chain == selected and target.id or battle_target.id)
    if not chain then return end
    local start, finish, phase
    local opens = chain.time + self.timing.wait
    if not chain.closed and now < opens then
        start, finish, phase = chain.time, opens, 'WAIT'
    elseif not chain.closed and now < chain.close_at then
        start, finish, phase = opens, chain.close_at, 'GO!'
    elseif chain.closed or (chain.result and chain.expires > chain.close_at) then
        start, finish, phase = chain.closed and chain.time or chain.close_at, chain.expires, 'BURST'
    else
        start, finish, phase = opens, chain.close_at, 'GO!'
    end
    local seconds = math.max(0, finish - now)
    local elements = chain.result and self.rules.bursts[self.rules.terminal[chain.result] or chain.result]
    -- The burst window opens as soon as the skillchain lands, while the chain can still be carried on.
    local burst_ends = chain.time + self.timing.burst_window
    local burst = chain.result and {started=chain.time, ends=burst_ends, remaining=math.max(0, burst_ends - now),
        fill=math.max(0, burst_ends - now) / self.timing.burst_window}
    return {chain=chain, phase=phase, burst=burst, seconds=math.ceil(seconds), remaining=seconds,
        started=start, ends=finish, fill=seconds / math.max(finish - start, 0.01),
        opacity=math.min(1, 1 - (now - chain.expires) / self.timing.fade),
        level=chain.result and self:level(chain.result), elements=elements or {},
        rows=phase ~= 'BURST' and self:suggestions(chain, members, player, now) or {}}
end

return State
