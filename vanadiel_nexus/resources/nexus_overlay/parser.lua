-- Offline counting engine for decoded Windower 0x028 actions.
local Parser = {}
Parser.__index = Parser

local categories = {
    [1]='melee', [2]='ranged', [3]='weapon_skills', [4]='spells',
    [6]='abilities', [11]='abilities', [13]='abilities', [14]='abilities', [15]='abilities',
}

-- Only results whose number is HP damage or HP drained from the victim.
-- The packet category supplies the bucket, including for secondary AoE message 264.
local direct_damage = {
    [1]=true, [2]=true, [67]=true, [77]=true, [110]=true, [157]=true,
    [185]=true, [187]=true, [197]=true, [227]=true, [264]=true, [281]=true,
    [317]=true, [352]=true, [353]=true, [522]=true, [576]=true, [577]=true,
    [648]=true, [736]=true, [802]=true,
}
local bursts = {
    [252]=true, [265]=true, [274]=true, [379]=true, [650]=true,
    [747]=true, [748]=true, [749]=true, [803]=true,
}
local absorbed_hits = {[373]=true, [382]=true, [539]=true, [651]=true}
local chains = {[196]=true, [223]=true, [732]=true, [767]=true, [768]=true}
for message = 288, 302 do chains[message] = true end
local evades = {[15]=true, [63]=true, [282]=true, [354]=true}
local misses = {[188]=true, [158]=true, [324]=true}
local interrupted = {[16]=true, [17]=true, [18]=true, [49]=true, [68]=true, [313]=true, [581]=true}
local added_damage = {[161]=true, [163]=true, [229]=true}
-- Counter, spikes and retaliation reverse the actor and target.
local reflected = {[33]='melee', [44]='abilities', [132]='abilities', [536]='melee'}
local reverse_shadows = {[14]=true, [535]=true}
local countered = {[14]=true, [33]=true, [606]=true}

local function damage_buckets()
    return {melee=0, ranged=0, weapon_skills=0, spells=0, abilities=0, skillchains=0, magic_bursts=0}
end

function Parser.new(options)
    local enabled = options.local_character_id ~= nil
        and options.local_character_id == options.collector_character_id
    if enabled then
        assert(type(options.clock) == 'function', 'parser requires a monotonic elapsed-time clock')
        assert(type(options.is_hostile) == 'function', 'parser requires hostile entity lookup')
    end
    return setmetatable({
        state=enabled and 'stopped' or 'disabled', clock=options.clock, is_hostile=options.is_hostile,
        roster={}, players={}, elapsed=0, include_roster=options.include_roster,
    }, Parser)
end

function Parser:start()
    if self.state == 'disabled' or self.state == 'running' then return false end
    self.started = self.clock()
    self.state = 'running'
    self.roster_visible = self.include_roster
    return true
end

local function suspend(self, state)
    if self.state == 'running' then
        self.elapsed = self.elapsed + math.max(0, self.clock() - self.started)
        self.started = nil
    end
    self.state = state
end

function Parser:pause()
    if self.state ~= 'running' then return false end
    suspend(self, 'paused')
    return true
end

function Parser:stop()
    if self.state ~= 'running' and self.state ~= 'paused' then return false end
    suspend(self, 'stopped')
    return true
end

function Parser:reset()
    if self.state == 'disabled' then return false end
    self.players, self.elapsed = {}, 0
    self.roster_visible = self.include_roster
    if self.state == 'running' then self.started = self.clock() end
    return true
end

-- Replace the current entity map in one step. Existing totals survive roster changes.
-- A pet or trust with an unknown owner is still friendly.
function Parser:set_roster(entries)
    if self.state == 'disabled' then return end
    local roster = {}
    for _, entry in ipairs(entries) do
        roster[entry.id] = {id=entry.id, name=entry.name, kind=entry.kind, owner_id=entry.owner_id}
    end
    self.roster = roster
end

local function owner(roster, entry)
    if not entry or entry.kind == 'player' then return entry end
    local player = roster[entry.owner_id]
    if player and player.kind == 'player' then return player end
end

local function empty_player_stats(player)
    return {
        id=player.id, name=player.name or tostring(player.id), total_damage=0,
        damage=damage_buckets(), hits=0, misses=0, crits=0,
        melee_rounds=0, melee_hits_per_round={}, melee_attempts_per_round={},
        abilities={weapon_skills={}, spells={}},
        defense={
            total_damage=0, damage=damage_buckets(), hits=0, crits=0, evades=0,
            parries=0, blocks=0, guards=0, blocks_or_guards=0, shadows_absorbed=0,
        },
    }
end

local function player_stats(self, player)
    local row = self.players[player.id]
    if not row then
        row = empty_player_stats(player)
        self.players[player.id] = row
    end
    row.name = player.name or row.name
    return row
end

local function add_damage(row, bucket, amount)
    row.damage[bucket] = row.damage[bucket] + amount
    row.total_damage = row.total_damage + amount
end

local function add_use(lines, id, amount)
    local line = lines[id]
    if not line then
        line = {id=id, count=0, total=0, min=amount, max=amount}
        lines[id] = line
    end
    line.count, line.total = line.count + 1, line.total + amount
    line.min, line.max = math.min(line.min, amount), math.max(line.max, amount)
end

local function defense_result(bucket, action)
    local message, reaction = action.message, action.reaction
    if message == 31 then return 'shadows_absorbed' end
    if message == 70 or (bucket == 'melee' and (reaction == 2 or reaction == 11)) then
        return 'parries'
    end
    if message == 69 or (bucket == 'melee' and action.mitigation == 'block') then return 'blocks' end
    if bucket == 'melee' and action.mitigation == 'guard' then return 'guards' end
    if bucket == 'melee' and (reaction == 4 or reaction == 12) then return 'blocks_or_guards' end
    if evades[message] or (bucket == 'melee' and reaction == 1) then return 'evades' end
end

local function count_effect(row, defense, bucket, message, amount, additional)
    if type(amount) ~= 'number' or amount < 0 then return end
    if chains[message] then
        add_damage(defense and row.defense or row, 'skillchains', amount)
    elseif additional and added_damage[message] then
        add_damage(defense and row.defense or row, bucket, amount)
    elseif reflected[message] then
        add_damage(defense and row or row.defense, reflected[message], amount)
    elseif reverse_shadows[message] and not defense then
        row.defense.shadows_absorbed = row.defense.shadows_absorbed + amount
    end
end

function Parser:on_action(event)
    if self.state ~= 'running' then return end
    local bucket = categories[event.category]
    if not bucket then return end
    local roster = self.roster
    local actor = roster[event.actor_id]
    local source = owner(roster, actor)
    local incoming = not actor and self.is_hostile(event.actor_id)
    if not source and not incoming then return end

    local ability_kind = (bucket == 'weapon_skills' or bucket == 'spells') and bucket
    local used, ability_damage, round_hits, round_attempts = false, 0, 0, 0
    for _, target in ipairs(event.targets or {}) do
        local member = roster[target.id]
        local recipient = incoming and owner(roster, member)
        local outgoing = source and not member and self.is_hostile(target.id)
        for _, action in ipairs(target.actions or {}) do
            local message, amount = action.message, action.param
            if ability_kind and source and message and message ~= 0 and not interrupted[message] then
                used = true
            end
            if recipient or outgoing then
                local burst = bursts[message]
                local mitigation = defense_result(bucket, action)
                local damage = (burst or direct_damage[message]) and type(amount) == 'number' and amount >= 0
                    and amount or nil
                local landed = (damage or absorbed_hits[message])
                    and mitigation ~= 'evades' and mitigation ~= 'parries'
                local missed = not landed and (mitigation or misses[message] or countered[message])
                local critical = message == 67 or message == 353
                    or ((bucket == 'melee' or bucket == 'ranged') and action.effect == 2)
                if landed or missed or chains[message] or reflected[message] or reverse_shadows[message]
                    or action.has_add_effect or action.has_spike_effect then
                    local row = player_stats(self, recipient or source)
                    if landed then
                        local stats = recipient and row.defense or row
                        if damage then add_damage(stats, burst and 'magic_bursts' or bucket, damage) end
                        stats.hits = stats.hits + 1
                        if critical then stats.crits = stats.crits + 1 end
                        if outgoing and ability_kind and damage then ability_damage = ability_damage + damage end
                    end
                    if recipient and mitigation then
                        local increment = mitigation == 'shadows_absorbed'
                            and (type(amount) == 'number' and math.max(0, amount) or 0) or 1
                        row.defense[mitigation] = row.defense[mitigation] + increment
                    elseif outgoing then
                        if missed then row.misses = row.misses + 1 end
                        if bucket == 'melee' and (landed or missed) then
                            round_attempts = round_attempts + 1
                            if landed then round_hits = round_hits + 1 end
                        end
                    end
                    count_effect(row, recipient, bucket, message, amount, false)
                    if action.has_add_effect then
                        count_effect(row, recipient, bucket, action.add_effect_message, action.add_effect_param, true)
                    end
                    if action.has_spike_effect then
                        count_effect(row, recipient, bucket, action.spike_effect_message, action.spike_effect_param, false)
                    end
                end
            end
        end
    end
    if used and type(event.param) == 'number' and event.param > 0 then
        add_use(player_stats(self, source).abilities[ability_kind], event.param, ability_damage)
    end
    if round_attempts > 0 then
        local row = player_stats(self, source)
        row.melee_rounds = row.melee_rounds + 1
        row.melee_hits_per_round[round_hits] = (row.melee_hits_per_round[round_hits] or 0) + 1
        row.melee_attempts_per_round[round_attempts] = (row.melee_attempts_per_round[round_attempts] or 0) + 1
    end
end

local function copy(value)
    if type(value) ~= 'table' then return value end
    local result = {}
    for key, item in pairs(value) do result[key] = copy(item) end
    return result
end

local function histogram_rows(histogram)
    local rows = {}
    for strikes, rounds in pairs(histogram) do rows[#rows + 1] = {strikes=strikes, rounds=rounds} end
    table.sort(rows, function(a, b) return a.strikes < b.strikes end)
    return rows
end

function Parser:snapshot()
    local elapsed = self.elapsed
    if self.state == 'running' then elapsed = elapsed + math.max(0, self.clock() - self.started) end
    local rows = {}
    for _, stats in pairs(self.players) do
        local row = copy(stats)
        row.dps = elapsed > 0 and row.total_damage / elapsed or 0
        row.melee_hits_per_round = histogram_rows(row.melee_hits_per_round)
        row.melee_attempts_per_round = histogram_rows(row.melee_attempts_per_round)
        for kind, lines in pairs(row.abilities) do
            local uses = {}
            for _, line in pairs(lines) do
                line.average = line.total / line.count
                uses[#uses + 1] = line
            end
            table.sort(uses, function(a, b) return a.id < b.id end)
            row.abilities[kind] = uses
        end
        rows[#rows + 1] = row
    end
    if self.roster_visible then
        -- Show current members before their first action without saving a zero
        -- row that would survive their departure.
        for id, player in pairs(self.roster) do
            if player.kind == 'player' and not self.players[id] then
                local row = empty_player_stats(player)
                row.dps = 0
                rows[#rows + 1] = row
            end
        end
    end
    table.sort(rows, function(a, b) return a.id < b.id end)
    return {version=1, state=self.state, active_seconds=elapsed, players=rows}
end


-- Live collector adapter. The addon loads this file only for the selected client.
local Collector = {}
Collector.__index = Collector
local channels = {p=true, l=true, l2=true}
local array_fields = {players=true, melee_hits_per_round=true, melee_attempts_per_round=true}

local function comma_int(value)
    return string.format('%.0f', math.floor(value + 0.5)):reverse()
        :gsub('(%d%d%d)', '%1,'):reverse():gsub('^,', '')
end

local function chat_line(snapshot)
    local total = 0
    for _, row in ipairs(snapshot.players) do total = total + row.total_damage end
    local damage = total >= 1000000 and string.format('%.2fM', total / 1000000)
        or total >= 1000 and string.format('%.1fk', total / 1000) or comma_int(total)
    -- The board and the app both divide by the snapshot's active combat clock.
    local seconds = snapshot.active_seconds
    local dps = seconds > 0 and total / seconds or 0
    local rounded = math.floor(seconds + 0.5)
    local hours, mins, secs = math.floor(rounded / 3600), math.floor(rounded % 3600 / 60), rounded % 60
    local clock = hours > 0 and string.format('%d:%02d:%02d', hours, mins, secs)
        or string.format('%02d:%02d', mins, secs)
    local line = string.format('Nexus parse | %s damage | %s/s | %s',
        damage, comma_int(dps < math.huge and dps or 0), clock):sub(1, 120)
    table.sort(snapshot.players, function(a, b)
        if a.total_damage == b.total_damage then return a.id < b.id end
        return a.total_damage > b.total_damage
    end)
    local separator = ' | Top: '
    for _, row in ipairs(snapshot.players) do
        if row.total_damage > 0 and row.name:match('^[A-Za-z]+$') then
            if #line + #separator + #row.name > 120 then break end
            line, separator = line .. separator .. row.name, ', '
        end
    end
    return line
end

local function encode(value, escape, array)
    local kind = type(value)
    if kind == 'string' then return '"' .. escape(value) .. '"' end
    if kind ~= 'table' then return tostring(value) end
    local parts = {}
    if array then
        for _, item in ipairs(value) do parts[#parts + 1] = encode(item, escape) end
        return '[' .. table.concat(parts, ',') .. ']'
    end
    local keys = {}
    for key in pairs(value) do keys[#keys + 1] = key end
    table.sort(keys)
    for _, key in ipairs(keys) do
        local child_array = array_fields[key] or (type(value[key]) == 'table' and (key == 'spells' or key == 'weapon_skills'))
        parts[#parts + 1] = '"' .. key .. '":' .. encode(value[key], escape, child_array)
    end
    return '{' .. table.concat(parts, ',') .. '}'
end

function Parser.collector(options)
    local self = setmetatable(options, Collector)
    self.mode, self.run_id, self.next_snapshot = 'stopped', 0, 0
    self.trusts, self.summons, self.trust_seen = {}, {}, {}
    self.party_slots = {}
    self.engine = Parser.new({
        local_character_id=self.player_id, collector_character_id=self.player_id,
        include_roster=true,
        clock=function() return self.deadline and math.min(self.clock(), self.deadline) or self.clock() end,
        is_hostile=function(id)
            local mob = self.ffxi.get_mob_by_id(id)
            return mob and mob.spawn_type == 16 and not mob.charmed
        end,
    })
    self:roster(self.clock())
    return self
end

function Collector:roster(now)
    local game = self.ffxi
    local party = game.get_party() or {}
    local rows, members, groups, engaged = {}, {}, {}, false
    local seen_trusts, sole_player, party_slots = {}, {}, {}
    for key, slot in pairs(party) do
        local group = type(key) == 'string' and key:match('^([pa][12]?)%d$')
        if group and type(slot) == 'table' then
            local mob = slot.mob
            if mob and mob.id then
                local kind = mob.is_npc and 'trust' or 'player'
                local row = {id=mob.id, name=slot.name or mob.name, kind=kind}
                rows[#rows + 1], members[mob.id] = row, row
                groups[mob.id] = group
                if kind == 'trust' then
                    seen_trusts[mob.id] = row
                else
                    party_slots[key] = row
                    if mob.id == self.player_id then self.local_row = row end
                    if sole_player[group] == nil then
                        sole_player[group] = mob.id
                    else
                        sole_player[group] = false
                    end
                    engaged = engaged or mob.status == 1
                    local pet = mob.pet_index and mob.pet_index > 0 and game.get_mob_by_index(mob.pet_index)
                    if not pet and mob.id == self.player_id then pet = game.get_mob_by_target('pet') end
                    if pet and pet.id and not members[pet.id] then
                        local companion = {id=pet.id, name=pet.name, kind='pet', owner_id=mob.id}
                        rows[#rows + 1], members[pet.id] = companion, companion
                    end
                end
            elseif slot.name then
                -- Windower can know who occupies a slot before exposing its mob.
                local previous = self.party_slots[key]
                if previous and previous.name == slot.name and previous.id ~= self.player_id
                    and not members[previous.id] then
                    rows[#rows + 1], members[previous.id] = previous, previous
                    groups[previous.id], party_slots[key] = group, previous
                end
                sole_player[group] = false
            end
        end
    end
    self.party_slots = party_slots
    if not members[self.player_id] then
        local player = game.get_player()
        if player and player.id == self.player_id then
            self.local_row = {id=player.id, name=player.name, kind='player'}
            engaged = engaged or player.status == 1
            local pet = game.get_mob_by_target('pet')
            if pet and pet.id and not members[pet.id] then
                local companion = {id=pet.id, name=pet.name, kind='pet', owner_id=player.id}
                rows[#rows + 1], members[pet.id] = companion, companion
            end
        end
        if self.local_row then
            rows[#rows + 1], members[self.player_id], groups[self.player_id] = self.local_row, self.local_row, 'p'
            if sole_player.p == nil then sole_player.p = self.player_id else sole_player.p = false end
        end
    end

    for id in pairs(self.trust_seen) do
        if not seen_trusts[id] then
            self.trust_seen[id], self.trusts[id] = nil, nil
        end
    end
    for id in pairs(seen_trusts) do
        self.trust_seen[id] = self.trust_seen[id] or now
    end
    -- A completed Trust cast plus a unique, newly observed same-party entity with the
    -- resource's party name establishes ownership. Keep only current roster evidence.
    for name, cast in pairs(self.summons) do
        if now >= cast.expires or not members[cast.owner] then
            self.summons[name] = nil
        else
            local match, ambiguous
            for id, row in pairs(seen_trusts) do
                if row.name == name and not self.trusts[id] and groups[id] == groups[cast.owner]
                    and self.trust_seen[id] >= cast.since then
                    if match then ambiguous = true end
                    match = id
                end
            end
            if match and not ambiguous then
                self.trusts[match] = cast.owner
                self.summons[name] = nil
            end
        end
    end
    for id, row in pairs(seen_trusts) do
        local master = self.trusts[id] or sole_player[groups[id]]
        if master and members[master] and groups[master] == groups[id] then row.owner_id = master end
    end
    self.engine:set_roster(rows)
    return members, engaged
end

function Collector:auto_pause()
    self.engine:pause()
    self.mode, self.deadline, self.was_engaged = 'auto_paused', nil, false
end

function Collector:action(event)
    local spell = event.category == 4 and self.resources.spells[event.param]
    local trust_spell = spell and spell.type == 'Trust' and spell.party_name
    if not trust_spell and (self.mode == 'stopped' or self.mode == 'paused') then return end
    local now = self.clock()
    local members, engaged = self:roster(now)
    local actor = members[event.actor_id]
    if trust_spell and actor and actor.kind == 'player' then
        for _, target in ipairs(event.targets or {}) do
            local result = target.actions and target.actions[1]
            if target.id == actor.id and result and (result.message == 0 or result.message == 42 or result.message == 309) then
                self.summons[trust_spell] = {owner=actor.id, since=now - 1, expires=now + 3}
                members, engaged = self:roster(now)
                break
            end
        end
    end
    if self.mode == 'stopped' or self.mode == 'paused' then return end
    if self.deadline and now >= self.deadline then self:auto_pause() end
    local fighting = false
    if actor and owner(members, actor) then
        fighting = not trust_spell
    elseif not actor and self.engine.is_hostile(event.actor_id) then
        for _, target in ipairs(event.targets or {}) do
            local member = members[target.id]
            if member and owner(members, member) then fighting = true; break end
        end
    end
    if fighting then
        self.deadline, self.was_engaged = now + 10, self.was_engaged or engaged
        if self.mode == 'auto_paused' then
            self.engine:start()
            self.mode = 'running'
        end
    end
    self.engine:on_action(event)
end

function Collector:publish()
    local snapshot = self.engine:snapshot()
    snapshot.mode, snapshot.run_id = self.mode, self.run_id
    local encoded = encode(snapshot, self.escape)
    self.needs_publish = self.last_snapshot ~= encoded and not self.send(encoded)
    if not self.needs_publish then self.last_snapshot = encoded end
end

function Collector:tick()
    local now = self.clock()
    if self.mode == 'running' then
        local _, engaged = self:roster(now)
        if now >= self.deadline or (self.was_engaged and not engaged) then
            self:auto_pause()
            self.needs_publish = true
        end
        self.was_engaged = self.mode == 'running' and (self.was_engaged or engaged)
    end
    if now >= self.next_snapshot and (self.mode == 'running' or self.needs_publish or not self.last_snapshot) then
        self.next_snapshot = now + 2
        self:publish()
    end
end

function Collector:zone()
    if self.mode == 'running' then self:auto_pause() end
    self.trusts, self.summons, self.trust_seen = {}, {}, {}
    self.party_slots = {}
    self.engine:set_roster({})
    self:publish()
end

function Collector:command(command, channel)
    if command == 'start' then
        if self.mode ~= 'running' then self.mode = 'auto_paused' end
    elseif command == 'pause' then
        self.engine:pause()
        self.mode, self.deadline, self.was_engaged = 'paused', nil, false
    elseif command == 'reset' then
        self:roster(self.clock())
        self.engine:reset()
        self.run_id = self.run_id + 1
    elseif command == 'report' and channels[channel] then
        self.report(channel, chat_line(self.engine:snapshot()))
        return true
    else
        return false
    end
    self:publish()
    return true
end

return Parser
