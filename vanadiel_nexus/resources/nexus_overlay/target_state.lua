-- Battle messages describe observed effects. This module does not calculate debuff timers.
local State = {}
State.__index = State

local function set(values)
    local result = {}
    for _, value in ipairs(values) do result[value] = true end
    return result
end

local sleep = set{2, 19, 193}
local damage = set{1, 2, 67, 110, 185, 252, 264, 317, 352, 353, 576, 577}
local applied = set{82, 127, 141, 203, 236, 237, 242, 243, 267, 268, 269, 270, 271, 272, 277, 278, 279, 320, 645, 754, 755, 804}
local gained = set{186, 194, 205, 230, 266, 280, 319}
local removed = set{64, 159, 168, 204, 206, 341, 342, 343, 344, 350, 531, 647, 805, 806}
local death = set{6, 20, 113, 406, 605, 646}
local action_end = set{1, 3, 4, 6, 11, 13, 14, 15}
local enemy_move = set{1, 3, 4, 7, 8, 11}
local added_status = set{160, 164}

function State.new(ffxi, resources, clock)
    local state = setmetatable({ffxi = ffxi, res = resources, clock = clock}, State)
    state:reset()
    return state
end

function State:reset()
    self.mobs, self.scan, self.pending = {}, {}, {}
end

function State:party()
    local members, pets = {}, {}
    local player = self.ffxi.get_player()
    if player then members[player.id] = true end
    local pet = self.ffxi.get_mob_by_target('pet')
    if pet and pet.index then pets[pet.index] = true end
    for _, slot in pairs(self.ffxi.get_party() or {}) do
        if type(slot) == 'table' and slot.mob then
            members[slot.mob.id] = true
            if slot.mob.pet_index then pets[slot.mob.pet_index] = true end
        end
    end
    return members, pets
end

function State.is_enemy(mob, pets)
    return mob and mob.spawn_type == 16 and not pets[mob.index]
end

function State.claim(mob, members)
    if mob.hpp == 0 then return 'dead' end
    if not mob.claim_id or mob.claim_id == 0 then return 'open' end
    return members[mob.claim_id] and 'party' or 'other'
end

function State:mob(id)
    if not self.mobs[id] then self.mobs[id] = {buffs = {}, debuffs = {}} end
    return self.mobs[id]
end

local function wake(mob)
    for status in pairs(sleep) do mob.debuffs[status] = nil end
end

local function remove(mob, status)
    if not mob or status == nil then return end
    mob.buffs[status], mob.debuffs[status] = nil, nil
end

function State:effect(mob, row, status, spell_id, now)
    if not status or not self.res.buffs[status] then return end
    local spell = spell_id and self.res.spells[spell_id]
    if spell and row == 'debuffs' then
        for existing, effect in pairs(mob.debuffs) do
            local old = effect.spell and self.res.spells[effect.spell]
            for _, overwritten in ipairs(old and old.overwrites or {}) do
                if overwritten == spell_id then return end
            end
            for _, overwritten in ipairs(spell.overwrites or {}) do
                if overwritten == effect.spell then mob.debuffs[existing] = nil end
            end
        end
    end
    local duration = spell and spell.status == status and spell.duration
    mob[row][status] = {expires = now + (duration and duration > 0 and duration or 300), spell = spell_id}
end

-- Categories 3 and 7 are weapon-skill finish and readying. Category 6 is a job ability.
function State:action_name(category, param)
    local list = ({
        [3] = self.res.weapon_skills, [4] = self.res.spells, [6] = self.res.job_abilities,
        [7] = self.res.monster_abilities, [8] = self.res.spells,
    })[category]
    return list and list[param] and list[param].en
end

function State:action(act)
    local first = act.targets[1]
    if not first or not first.actions[1] then return end
    local _, pets = self:party()
    local now, cat = self.clock(), act.category
    local actor = self.ffxi.get_mob_by_id(act.actor_id)
    if State.is_enemy(actor, pets) and enemy_move[cat] then
        local mob = self:mob(act.actor_id)
        local victim = self.ffxi.get_mob_by_id(first.id)
        if victim and victim.id ~= actor.id and not State.is_enemy(victim, pets) then
            mob.victim, mob.last_attack = victim.id, now
        end
        wake(mob)
        if cat == 7 or cat == 8 then
            local param = first.actions[1].param
            local spell = cat == 8 and self.res.spells[param]
            mob.cast = act.param == 24931 and {
                name = self:action_name(cat, param) or (cat == 7 and 'TP move' or 'Spell'),
                label = cat == 7 and 'Readying' or 'Casting',
                start = now, duration = spell and spell.cast_time or 0,
            } or nil
        elseif cat ~= 1 then
            mob.cast = nil
        end
    end
    if not action_end[cat] then return end
    for _, target in ipairs(act.targets) do
        if State.is_enemy(self.ffxi.get_mob_by_id(target.id), pets) then
            local mob = self:mob(target.id)
            local spell = cat == 4 and self.res.spells[act.param]
            local spell_id = spell and act.param or nil
            for _, action in ipairs(target.actions) do
                local msg, param = action.message, action.param
                if damage[msg] and param > 0 then wake(mob) end
                if removed[msg] then
                    remove(mob, param)
                elseif gained[msg] then
                    self:effect(mob, 'buffs', param, spell_id, now)
                elseif applied[msg] then
                    local row = actor and actor.id == target.id and 'buffs' or 'debuffs'
                    self:effect(mob, row, param, spell_id, now)
                elseif spell and (msg == 2 or msg == 252) and spell.status then
                    self:effect(mob, 'debuffs', spell.status, spell_id, now)
                end
                if removed[action.add_effect_message] then
                    remove(mob, action.add_effect_param)
                elseif added_status[action.add_effect_message] then
                    self:effect(mob, 'debuffs', action.add_effect_param, nil, now)
                end
            end
        end
    end
end

local function u16(data, at)
    local lo, hi = data:byte(at, at + 1)
    return lo + hi * 256
end

local function u32(data, at)
    return u16(data, at) + u16(data, at + 2) * 65536
end

function State:chunk(id, data)
    if id == 0x0F4 and #data >= 7 then
        local index, level = u16(data, 5), data:byte(7)
        if level > 0 then self.scan[index] = level end
    elseif id == 0x0F5 and #data >= 20 then
        local index, level = u16(data, 19), data:byte(17)
        if level > 0 then self.scan[index] = level end
    elseif id == 0x029 and #data >= 26 then
        local actor, target, param = u32(data, 5), u32(data, 9), u32(data, 13)
        local message = u16(data, 25) % 32768
        if death[message] then
            self.mobs[target], self.pending[target], self.scan[u16(data, 23)] = nil, nil, nil
        elseif removed[message] then
            remove(self.mobs[target], param)
        elseif damage[message] and param > 0 and self.mobs[target] then
            wake(self.mobs[target])
        elseif (message >= 170 and message <= 178) or message == 249 then
            local player = self.ffxi.get_player()
            if not player or actor ~= player.id then return end
            local mob = self:mob(target)
            mob.level = param > 0 and param < 256 and message ~= 249 and param or -1
            local pending = self.pending[target]
            self.pending[target] = nil
            if pending and self.clock() <= pending then return true end
        end
    end
end

function State:manual_check(target)
    -- Let the player's own /check through even if it overlaps our request.
    self.pending[target] = nil
    self:mob(target).last_check = self.clock()
end

function State:check(target, send)
    local mob = self:mob(target.id)
    local now = self.clock()
    if mob.level or self.scan[target.index] or (mob.tries or 0) >= 3
        or (mob.last_check and now - mob.last_check < 5) then return end
    mob.last_check, mob.tries = now, (mob.tries or 0) + 1
    self.pending[target.id] = now + 4
    send(target)
end

function State:read(target, pets)
    local mob, now = self:mob(target.id), self.clock()
    local victim
    if mob.victim and now - mob.last_attack <= 20 then victim = self.ffxi.get_mob_by_id(mob.victim) end
    if (not victim or victim.hpp == 0) and (target.target_index or 0) > 0 then
        victim = self.ffxi.get_mob_by_index(target.target_index)
    end
    if victim and (victim.id == target.id or not victim.hpp or victim.hpp == 0 or State.is_enemy(victim, pets)) then
        victim = nil
    end
    local function live(row)
        local ids = {}
        for id, effect in pairs(row) do
            if now < effect.expires then ids[#ids + 1] = id else row[id] = nil end
        end
        table.sort(ids)
        return ids
    end
    local cast = mob.cast
    if cast and now - cast.start > (cast.duration > 0 and cast.duration + 1 or 6) then
        mob.cast, cast = nil, nil
    end
    return (mob.level and mob.level > 0 and mob.level or self.scan[target.index]), victim, cast,
        live(mob.buffs), live(mob.debuffs)
end

return State
