-- The action packet identifies a spell or roll, but usually omits caster equipment and merits.
local Estimates = {}
Estimates.__index = Estimates

local two_handed = {[4]=true, [6]=true, [7]=true, [8]=true, [10]=true, [12]=true}
local spell_messages = {[230]=true, [237]=true, [205]=true, [266]=true, [267]=true, [278]=true}
local watched = {[46]=true, [54]=true, [64]=true, [126]=true, [353]=true, [370]=true, [380]=true}
local job_for = {[214]=10, [321]=17, [333]=17, [580]=21}
local job_ids = {}
for id, job in ipairs{'WAR','MNK','WHM','BLM','RDM','THF','PLD','DRK','BST','BRD','RNG','SAM',
    'NIN','DRG','SMN','BLU','COR','PUP','DNC','SCH','GEO','RUN'} do job_ids[job] = id end
local roster_prefixes = {'p', 'a1', 'a2'}
local party_prefix = {'p'}
-- The game reports no job for trusts. These are the ones that sing, roll or use geomancy.
local trust_jobs = {ulmia=10, joachim=10, qultada=17, sylvie=21}

function Estimates.new(data, ffxi)
    return setmetatable({data=data, ffxi=ffxi, seen={}, roll_totals={}, roll_casters={}, active={}, dirty=true}, Estimates)
end

function Estimates:configure(casters)
    self.casters, self.dirty = casters, true
    if casters then self.inferred = self.inferred or {} end
end

function Estimates:reset()
    self.seen, self.roll_totals, self.roll_casters, self.active = {}, {}, {}, {}
    self.inferred, self.geo_source, self.geo_pending, self.party_jobs, self.colure =
        self.casters and {} or nil, nil, nil, nil, nil
    self.dirty, self.zone_wait, self.zone_until = true, nil, nil
end

function Estimates:zone()
    self.zone_wait, self.zone_until = true, nil
    self.party_jobs, self.colure = nil, nil
end

local function member_name(member)
    local name = member and member.name
    if type(name) == 'string' and #name <= 16 and name:match('^[A-Za-z]+$') then return name:lower() end
end

local function slot_id(slot)
    return (slot.mob and slot.mob.id) or slot.id
end

local function slot_job(slot)
    local job = slot.main_job or (slot.mob and slot.mob.main_job)
    local sub = slot.sub_job or (slot.mob and slot.mob.sub_job)
    return job_ids[job] or tonumber(job), job_ids[sub] or tonumber(sub)
end

local function unique_caster(party, player, wanted, status, party_jobs, colure)
    if not party or not player then return end
    local self_job, self_sub = slot_job(player)
    local found, local_party
    -- An aura only reaches the geomancer's own party, and a subjob can't cast Geo- or Indi-Haste.
    local aura = status == 580
    if self_job == wanted or (self_sub == wanted and not aura) then found, local_party = member_name(player), true end
    local indeterminate = false
    if status == 580 and not found then
        for _, id in ipairs(player.buffs or {}) do if id == 612 then return end end
    end
    for _, prefix in ipairs(aura and party_prefix or roster_prefixes) do
        for i = 0, 5 do
            local slot = party[prefix .. i]
            if slot and not (prefix == 'p' and i == 0) and slot_id(slot) ~= player.id then
                local id = slot_id(slot)
                local job, sub = slot_job(slot)
                local cached = party_jobs and (party_jobs[id] or party_jobs[member_name(slot)])
                if cached and cached[1] ~= 0 then job, sub = cached[1], cached[2] end
                if slot.mob and slot.mob.is_npc then job, sub = trust_jobs[member_name(slot)] or -1, nil end
                local could_cast = not job or job == 0 or job == wanted or (sub == wanted and not aura)
                if could_cast then
                    if found or not job or job == 0 or not member_name(slot) then return end
                    found, local_party = member_name(slot), prefix == 'p'
                end
                -- A Colure Active icon on a non-GEO can be an Entrusted aura.
                if status == 580 and job ~= wanted and sub ~= wanted then
                    if colure and colure[id] then indeterminate = true end
                    for _, buff in ipairs(slot.buffs or {}) do
                        if buff == 612 then indeterminate = true end
                    end
                end
            end
        end
    end
    if not indeterminate and local_party then return found end
end

function Estimates:party_update(update)
    if not self.casters then return end
    if update.actor then
        local actor, job = update.actor, update.job
        if not job then return end
        self.party_jobs = self.party_jobs or {}
        local known = self.party_jobs[actor]
        if not known or known[1] ~= job then
            -- Jobs can arrive after the buff, for example after a reload. Look again for its caster.
            for status, name in pairs(self.inferred) do
                if not name then self.inferred[status] = nil end
            end
            if self.geo_source == false then self.geo_source = nil end
            self.dirty = true
        end
        local entry = {job, update.sub}
        self.party_jobs[actor] = entry
        local name = member_name({name=update.name})
        if name then self.party_jobs[name] = entry end
    elseif update.buffs then
        local colure = {}
        for actor, buffs in pairs(update.buffs) do
            for _, status in ipairs(buffs) do
                if status == 612 then colure[actor] = true; break end
            end
        end
        self.colure = colure
    end
end

function Estimates:caster_name(actor, player)
    if not actor then return end
    if player and player.id == actor then return member_name(player) end
    local mob = self.ffxi and self.ffxi.get_mob_by_id and self.ffxi.get_mob_by_id(actor)
    if mob and not mob.is_npc then return member_name(mob) end
end

function Estimates:geomancy_action(action, player, now)
    local spell_id, actor = action.param, action.actor_id
    if not actor or not spell_id or spell_id < 768 or spell_id > 827 then return end
    local target = action.targets and action.targets[1]
    local hit = target and target.actions and target.actions[1]
    if not hit or not (spell_messages[hit.message] or (spell_id >= 798 and hit.message == 0)) then return end
    local party = self.ffxi and self.ffxi.get_party and self.ffxi.get_party()
    local name = actor == player.id and member_name(player) or nil
    local own_party = actor == player.id
    for key, slot in pairs(party or {}) do
        if type(slot) == 'table' and slot_id(slot) == actor and type(key) == 'string'
            and (key:match('^p[0-5]$') or key:match('^a[12][0-5]$')) then
            name = not (slot.mob and slot.mob.is_npc) and member_name(slot) or nil
            own_party = key:match('^p') ~= nil
            break
        end
    end
    if not name or not own_party then return end
    local entrusted = spell_id < 798 and target.id ~= actor
    local channel = spell_id < 798 and target.id or actor
    local current = self.geo_pending
    if spell_id == 771 or spell_id == 801 then
        local source = {name=name, actor=actor, entrusted=entrusted, spell=spell_id, channel=channel,
            own_party=own_party}
        if self.active[580] then
            current = self.geo_source
            -- While the aura icon stays up, a separate cast could be another
            -- bubble in range. The client does not identify which one applies.
            if current and current.name == name and current.spell == spell_id and current.channel == channel then
                self.geo_source = source
            else
                self.geo_source = false
            end
        elseif not current or now > current.until_time then
            self.geo_pending = {source=source, until_time=now + 8}
        elseif not current.source or current.source.name ~= name
            or current.source.spell ~= spell_id or current.source.channel ~= channel then
            current.source = false
        end
        self.dirty = true
    elseif self.geo_source and self.geo_source.channel == channel
        and (self.geo_source.spell < 798) == (spell_id < 798) then
        self.geo_source, self.dirty = false, true
    elseif current and current.source and current.source.channel == channel
        and (current.source.spell < 798) == (spell_id < 798) then
        current.source = false
    end
end

local function has_buff(player, id)
    for _, buff in ipairs(player and player.buffs or {}) do
        if buff == id then return true end
    end
end

function Estimates:action(action, player_id, player, now)
    local spell = action.category == 4 and self.data.spells[action.param]
    local geo_slow = action.category == 4 and action.param == 825
    local roll_message = action.category == 6 or action.category == 14
    if self.casters and player and action.category == 4 then self:geomancy_action(action, player, now) end
    if not spell and not roll_message and not (self.casters and geo_slow) then return end
    for _, target in ipairs(action.targets or {}) do
        if target.id == player_id then
            for _, hit in ipairs(target.actions or {}) do
                if spell and spell_messages[hit.message] then
                    local list = spell[1] == 214 and self.seen[214] or nil
                    list = list or {}
                    for i = #list, 1, -1 do
                        if list[i].spell == spell or i >= 3 then table.remove(list, i) end
                    end
                    local march = spell[1] == 214
                    table.insert(list, 1, {spell=spell, spell_id=action.param,
                        actor=march and action.actor_id or nil,
                        name=march and self.casters and self:caster_name(action.actor_id, player) or nil,
                        soul_voice=march and action.actor_id == player_id and has_buff(player, 52)})
                    self.seen[spell[1]], self.dirty = list, true
                elseif self.casters and geo_slow and action.actor_id ~= player_id and hit.param == 565
                    and (spell_messages[hit.message] or hit.message == 82 or hit.message == 236) then
                    self.seen[565], self.dirty = {{actor=action.actor_id,
                        name=self:caster_name(action.actor_id, player)}}, true
                elseif roll_message and (hit.message == 420 or hit.message == 424) then
                    for status, row in pairs(self.data.rolls) do
                        if row.ability == action.param and row.values[hit.param] then
                            self.roll_totals[status], self.dirty = hit.param, true
                            self.roll_casters[status] = {actor=action.actor_id,
                                name=self.casters and self:caster_name(action.actor_id, player) or nil}
                        end
                    end
                end
            end
        end
    end
end

function Estimates:sync(buffs, now, player)
    if self.zone_wait then
        -- The host only polls after inventory is ready. Allow the initial empty
        -- buff list to settle, including after a long zone load.
        self.zone_until = self.zone_until or now + 2
        if (not buffs or not next(buffs)) and now < self.zone_until then return false end
        self.zone_wait, self.zone_until = nil, nil
    end
    local next_buffs = {}
    for _, id in ipairs(buffs or {}) do
        if watched[id] or self.data.magic[id] or self.data.rolls[id] then
            next_buffs[id] = (next_buffs[id] or 0) + 1
        end
    end
    local changed = self.dirty
    for id, count in pairs(self.active) do
        if not next_buffs[id] then
            self.seen[id], self.roll_totals[id], self.roll_casters[id] = nil, nil, nil
            if self.inferred then self.inferred[id] = nil end
            if id == 580 then self.geo_source, self.geo_pending = nil, nil end
        elseif next_buffs[id] < count and id == 214 then
            -- Several effects share the same status and the client did not say which one expired.
            self.seen[id] = nil
            if self.inferred then self.inferred[id] = false end
        end
        changed = changed or next_buffs[id] ~= count
    end
    if self.casters then
        local party
        for id, job in pairs(job_for) do
            if next_buffs[id] and self.inferred[id] == nil then
                if party == nil then
                    party = (self.ffxi and self.ffxi.get_party and self.ffxi.get_party()) or false
                end
                self.inferred[id] = unique_caster(party, player, job, id, self.party_jobs, self.colure) or false
            end
        end
        if next_buffs[580] and self.geo_source == nil then
            local recent = self.geo_pending
            if recent and now <= recent.until_time then
                self.geo_source = recent.source
            elseif self.inferred[580] then
                self.geo_source = {name=self.inferred[580], own_party=true}
            else
                self.geo_source = false
            end
            self.geo_pending = nil
        end
    end
    for id, count in pairs(next_buffs) do changed = changed or self.active[id] ~= count end
    self.active, self.dirty = next_buffs, false
    return changed
end

local function trait(rows, job, level)
    local value = 0
    for _, tier in ipairs(rows[job] or {}) do
        if (level or 0) >= tier[1] then value = tier[2] end
    end
    return value
end

local function highest(rows, player)
    return math.max(trait(rows, player.main_job, player.main_job_level),
        trait(rows, player.sub_job, player.sub_job_level))
end

local function tp_base(data, delay)
    for _, segment in ipairs(data.segments) do
        if delay > segment[1] or segment[1] == 0 then
            return math.floor(segment[2] + (delay - (segment[4] or segment[1])) * segment[3] / 360)
        end
    end
end

function Estimates:caster_entry(status, record, player)
    local name
    if record then
        name = record.name or self:caster_name(record.actor, player)
        if name then record.name = name end
    else
        name = self.inferred[status]
    end
    return name and self.casters[name]
end

local function geomancy_value(row, bonus)
    return row.base + math.floor(row.bonus_num * bonus / row.bonus_den + 0.5)
end

function Estimates:magic_strength(status, spell_id, record, units, player)
    local data = self.data.caster_gear
    if status == 580 then
        local source = self.geo_source
        local saved = source and self.casters[source.name]
        if not saved or not source.own_party then return units, false end
        if saved.geo then return saved.geo * 1024 / 100, true end
        if saved.geomancy and not source.entrusted then
            local value = geomancy_value(data.geo, saved.geomancy)
            if source.actor == player.id and has_buff(player, 513) then value = value * 2 end
            return value, true
        end
    elseif status == 214 and spell_id then
        local saved = self:caster_entry(status, record, player)
        local row = data.march[spell_id]
        if saved and saved[row[1]] then return saved[row[1]] * 1024 / 100, record ~= nil end
        if saved and saved.song then
            local value = math.floor(units * (10 + math.min(saved.song, row[2])) / 10)
            if record and record.soul_voice then value = value * 2 end
            return value, record ~= nil
        end
    elseif status == 565 and record then
        local saved = self:caster_entry(status, record, player)
        if saved and saved.geomancy then return -geomancy_value(data.slow, saved.geomancy), true end
    end
    return units, false
end

function Estimates:read(player, gear)
    local data, active = self.data, self.active
    local magic, slow, ja, partial = 0, 0, 0, false
    local stats, capped = {}, {}
    local values, slots = gear.values, gear.slots
    local main, sub = slots.main, slots.sub
    local h2h = main and main.skill == 1
    local dual = main and sub and main.weapon and sub.weapon and not h2h
    for id, count in pairs(active) do
        local base = data.magic[id]
        if base then
            local seen = self.seen[id] or {}
            local march_index = 0
            for n = 1, count do
                local record = seen[n]
                local observed = record and record.spell
                local spell_id = record and record.spell_id
                local units = observed and observed[2] or base[1]
                local uncertain = (observed and observed[4] == true) or (not observed and base[3] == true)
                if id == 214 and not observed then
                    local fallback
                    repeat
                        march_index = march_index + 1
                        spell_id = data.march_fallbacks[march_index]
                        fallback = data.spells[spell_id]
                    until not fallback or ((not seen[1] or fallback ~= seen[1].spell)
                        and (not seen[2] or fallback ~= seen[2].spell) and (not seen[3] or fallback ~= seen[3].spell))
                    units = fallback and fallback[2] or 0
                end
                if self.casters then
                    local strength, known = self:magic_strength(id, spell_id, record, units, player)
                    units, uncertain = strength, uncertain and not known
                end
                if units < 0 then slow = slow - units else magic = magic + units end
                partial = partial or uncertain
            end
        end
        local ability = data.ja[id]
        if ability and (id ~= 353 or (main and two_handed[main.skill])) then
            ja, partial = ja + ability[1], partial or ability[3] == true
        end
    end
    if active[64] and main and two_handed[main.skill] then
        local blows = highest(data.traits.blows, player)
        ja = ja + math.floor(blows * 1024 / 100 + 0.5)
    end
    if active[46] or active[370] then
        partial = true
    end
    local caps = data.caps
    capped.haste_magic, capped.haste_ja = magic >= caps.magic, ja >= caps.ja
    magic, ja = math.min(magic, caps.magic), math.min(ja, caps.ja)
    stats.haste_magic, stats.haste_ja = (magic - slow) * 100 / 1024, ja * 100 / 1024
    local store_tp, blitzer = 0, 0
    for status, row in pairs(data.rolls) do
        if active[status] then
            local total = self.roll_totals[status]
            local value = row.values[total or row.fallback]
            if self.casters then
                local saved = self:caster_entry(status, self.roll_casters[status], player)
                if saved and saved.roll then value = value + saved.roll * row.gear end
            end
            if status == 321 then store_tp = value else blitzer = value end
            partial = partial or not total
        end
    end
    if not gear.complete then return stats, true, capped end
    local displayed_gear = values.haste_gear or 0
    -- Tooltips show whole percents. Convert the sum to the nearest game unit.
    local gear_units = math.min(caps.gear, math.floor(displayed_gear * 1024 / 100 + 0.5))
    local haste = (gear_units + magic + ja - slow) / 1024
    capped.haste_total = haste * 100 >= caps.total
    stats.haste_total = math.min(caps.total, haste * 100)
    partial = partial or gear.partial == true

    local dw = math.max(0, math.min(99, (values.dual_wield or 0) + highest(data.traits.dw, player)))
    local tp_traits = highest(data.traits.stp, player)
    local delay = main and main.delay
    if dual then
        local remaining = (1 - haste) * (1 - blitzer / 100)
        local needed = remaining > 0.2 and math.ceil((1 - 0.2 / remaining) * 100 - 1e-9) or 0
        stats.dw_needed = math.max(0, needed - dw)
        delay = delay and sub.delay and (delay + sub.delay) * (1 - dw / 100) / 2
    elseif h2h then
        local ma = (values.martial_arts or 0) + highest(data.traits.ma, player)
        delay = delay and math.max(data.tp.h2h_min_swing, (data.tp.h2h_base + delay - ma) / 2)
    end
    if delay and delay > 0 and not active[54] then
        local base = tp_base(data.tp, math.floor(delay * (1 - blitzer / 100)))
        local tp = math.floor(base * (100 + (values.store_tp or 0) + tp_traits + store_tp) / 100)
        if tp > 0 then stats.tp_per_hit, stats.hits_to_ws = tp, math.ceil(1000 / tp) end
    end
    return stats, partial, capped
end

return Estimates
