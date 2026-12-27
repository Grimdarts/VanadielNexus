-- Battle messages describe observed effects. Countdown values are base estimates.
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
local death = set{6, 20, 97, 113, 406, 605, 646}
local action_end = set{1, 3, 4, 6, 11, 13, 14, 15}
local enemy_move = set{1, 3, 4, 7, 8, 11}
local added_status = set{160, 164}

function State.new(ffxi, resources, clock, durations)
    local state = setmetatable({ffxi = ffxi, res = resources, clock = clock, durations = durations}, State)
    state:reset()
    return state
end

function State:reset()
    self.mobs, self.scan, self.saboteur = {}, {}, {}
    self.quiet, self.manual = {}, {}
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
    return members, pets, player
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
    if not self.mobs[id] then self.mobs[id] = {buffs = {}, debuffs = {}, steps = {}} end
    return self.mobs[id]
end

local function active(effect, now)
    return not effect.expires or now < effect.expires
end

local function wake(mob)
    for status in pairs(sleep) do
        if mob.debuffs[status] then
            mob.debuffs[status], mob.status_rows = nil, nil
        end
    end
end

local function remove(mob, status)
    if not mob or status == nil then return end
    if mob.buffs[status] or mob.debuffs[status] then
        mob.buffs[status], mob.debuffs[status], mob.status_rows = nil, nil, nil
    end
end

local function overwrites(spell, id)
    for _, replaced in ipairs(spell and spell.overwrites or {}) do
        if replaced == id then return true end
    end
    return false
end

function State:effect(mob, row, status, spell_id, now, seconds)
    if not status or not self.res.buffs[status] then return end
    local spell = spell_id and self.res.spells[spell_id]
    if spell and row == 'debuffs' then
        for existing, effect in pairs(mob.debuffs) do
            if active(effect, now) and overwrites(effect.spell and self.res.spells[effect.spell], spell_id)
                and not overwrites(spell, effect.spell) then return end
        end
        for existing, effect in pairs(mob.debuffs) do
            if overwrites(spell, effect.spell) or effect.spell == spell_id then mob.debuffs[existing] = nil end
        end
    elseif row == 'buffs' then
        local duration = spell and spell.status == status and spell.duration
        seconds = duration and duration > 0 and duration or 300
    end
    mob[row][status] = {expires = seconds and now + seconds, spell = spell_id, start = now}
    mob.status_rows = nil
end

function State:step(mob, base, rank, now, timed)
    if not rank or rank < 1 or rank > 10 or rank % 1 ~= 0 then return end
    -- The status icon DAT only has dedicated icons for ranks 1–5.
    local previous, status = mob.steps[base], base + math.min(rank, 5) - 1
    local effect = previous and mob.debuffs[previous]
    local durations, seconds = self.durations
    if timed then
        if effect and effect.expires and active(effect, now) then
            seconds = math.min(durations.step_cap, effect.expires - now + durations.step_extension)
        elseif rank == 1 then
            seconds = durations.step_duration
        end
    end
    if previous then mob.debuffs[previous] = nil end
    mob.steps[base] = status
    self:effect(mob, 'debuffs', status, nil, now, seconds)
end

function State:spell_seconds(spell_id, spell, status, actor, now, player)
    if not spell or (spell.status ~= status and self.durations.status_alias[spell_id] ~= status) then return end
    if spell.skill == 35 and spell_id ~= 879 then
        if (self.saboteur[actor] or 0) > now then return end
        if player and player.id == actor then
            for _, buff in ipairs(player.buffs or {}) do
                if buff == 454 then return end
            end
        end
    end
    local seconds = self.durations.spell[spell_id]
    if type(seconds) == 'number' then return seconds end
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
    local members, pets, player = self:party()
    local now, cat = self.clock(), act.category
    local durations = self.durations
    local timed = members[act.actor_id]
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
    if timed and cat == 6 and act.param == 274 and first.id == act.actor_id then
        local result = first.actions[1]
        if result.message == 100 or (gained[result.message] and result.param == 454) then
            self.saboteur[act.actor_id] = now + 60
        end
    end
    for _, target in ipairs(act.targets) do
        if State.is_enemy(self.ffxi.get_mob_by_id(target.id), pets) then
            local mob = self:mob(target.id)
            local spell = cat == 4 and self.res.spells[act.param]
            local spell_id = spell and act.param or nil
            local ability = cat == 6 and durations.ability[act.param]
            for _, action in ipairs(target.actions) do
                local msg, param = action.message % 32768, action.param
                if death[msg] then
                    self.mobs[target.id] = nil
                    break
                end
                if damage[msg] and param > 0 then wake(mob) end
                if removed[msg] then
                    remove(mob, param)
                elseif durations.steps[msg] and (cat == 6 or cat == 14) then
                    self:step(mob, durations.steps[msg], param, now, timed)
                elseif applied[msg] or gained[msg] then
                    local debuff = act.actor_id ~= target.id
                        and (applied[msg] or ability or durations.spell[spell_id] ~= nil)
                    local seconds = timed and (ability and ability[param]
                        or self:spell_seconds(spell_id, spell, param, act.actor_id, now, player))
                    self:effect(mob, debuff and 'debuffs' or 'buffs', param, spell_id, now, seconds)
                elseif spell and durations.damage_spell[spell_id] and (msg == 2 or msg == 252) then
                    local seconds = timed and self:spell_seconds(spell_id, spell, spell.status, act.actor_id, now, player)
                    self:effect(mob, 'debuffs', spell.status, spell_id, now, seconds)
                end
                if removed[action.add_effect_message] then
                    remove(mob, action.add_effect_param)
                elseif added_status[action.add_effect_message] then
                    local status = action.add_effect_param
                    local seconds = timed and status == durations.feint_status and durations.feint_duration
                    self:effect(mob, 'debuffs', status, nil, now, seconds)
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
            self.mobs[target], self.scan[u16(data, 23)] = nil, nil
        elseif removed[message] then
            remove(self.mobs[target], param)
            if param == 454 then self.saboteur[target] = nil end
        elseif damage[message] and param > 0 and self.mobs[target] then
            wake(self.mobs[target])
        elseif (message >= 170 and message <= 178) or message == 249 then
            local player = self.ffxi.get_player()
            if not player or actor ~= player.id then return end
            local mob = self:mob(target)
            mob.level = param > 0 and param < 256 and message ~= 249 and param or -1
            local quiet = self.quiet[target]
            if quiet and self:is_quiet(quiet) then return true end
        end
    end
end

-- The game says "seems like a tough opponent"; BattleMod says "seems to be level 129 (T)".
-- A color code is two bytes, and BattleMod puts one around every word of a name, so take both bytes out.
local function check_reply(text)
    local plain = text:gsub('[\30\31].', ''):gsub('[%z\1-\31\127]', '')
    if plain:find('seems like', 1, true) or plain:find('seems to be level', 1, true)
        or plain:find('impossible to gauge', 1, true) then return plain end
end

-- After our own quiet check, every reply about that enemy is hidden, however many addons ask or reprint it and
-- however late it comes. Only the player's own /check opens it up for a moment.
local quiet_seconds, manual_seconds = 30, 5
function State:is_quiet(quiet)
    local now = self.clock()
    return now - quiet.at <= quiet_seconds and now - (self.manual[quiet.name] or -math.huge) > manual_seconds
end

function State:swallow_check_text(text)
    if not next(self.quiet) or type(text) ~= 'string' then return end
    local plain = check_reply(text)
    if not plain then return end
    for _, quiet in pairs(self.quiet) do
        if quiet.name ~= '' and plain:find(quiet.name, 1, true) and self:is_quiet(quiet) then return true end
    end
end

function State:manual_check(target)
    -- By name: the chat line can't tell two enemies with the same name apart.
    local entity = self.ffxi.get_mob_by_id(target)
    local quiet = self.quiet[target]
    local name = entity and entity.name or quiet and quiet.name
    if name then self.manual[name] = self.clock() end
    self:mob(target).last_check = self.clock()
end

function State:check(target, send)
    local mob = self:mob(target.id)
    local now = self.clock()
    if mob.level or self.scan[target.index] or (mob.tries or 0) >= 3
        or (mob.last_check and now - mob.last_check < 5) then return end
    mob.last_check, mob.tries = now, (mob.tries or 0) + 1
    for id, quiet in pairs(self.quiet) do
        if now - quiet.at > quiet_seconds then self.quiet[id] = nil end
    end
    self.quiet[target.id] = {name = target.name or '', at = now}
    send(target)
end

local empty = {}

local function live(row, now, labels, sampled_at)
    local ids = {}
    for id, effect in pairs(row) do
        if active(effect, now) then
            ids[#ids + 1] = id
            if labels and effect.expires then
                local seconds = math.max(1, math.ceil(effect.expires - math.max(effect.start, sampled_at)))
                labels[id] = seconds < 60 and tostring(seconds)
                    or string.format('%d:%02d', math.floor(seconds / 60), seconds % 60)
            end
        else
            row[id] = nil
        end
    end
    table.sort(ids)
    return ids
end

function State:read(target, pets, show_timers)
    if target.hpp == 0 then
        self.mobs[target.id] = nil
        return self.scan[target.index], nil, nil, empty, empty
    end
    local mob, now = self:mob(target.id), self.clock()
    local victim
    if mob.victim and now - mob.last_attack <= 20 then victim = self.ffxi.get_mob_by_id(mob.victim) end
    if (not victim or victim.hpp == 0) and (target.target_index or 0) > 0 then
        victim = self.ffxi.get_mob_by_index(target.target_index)
    end
    if victim and (victim.id == target.id or not victim.hpp or victim.hpp == 0 or State.is_enemy(victim, pets)) then
        victim = nil
    end
    -- Only the visible target is read. Effect messages can change the row
    -- immediately, while the countdown clock advances at most once a second.
    local sampled_at = mob.status_sample
    if not sampled_at or now >= sampled_at + 1 then
        mob.status_sample, sampled_at, mob.status_rows = now, now, nil
    end
    show_timers = show_timers ~= false
    local rows = mob.status_rows
    if not rows or rows.show_timers ~= show_timers then
        local labels = show_timers and {} or nil
        rows = {show_timers = show_timers, labels = labels, buffs = live(mob.buffs, now),
            debuffs = live(mob.debuffs, now, labels, sampled_at)}
        mob.status_rows = rows
    end
    local cast = mob.cast
    if cast and now - cast.start > (cast.duration > 0 and cast.duration + 1 or 6) then
        mob.cast, cast = nil, nil
    end
    return (mob.level and mob.level > 0 and mob.level or self.scan[target.index]), victim, cast,
        rows.buffs, rows.debuffs, rows.labels
end

return State
