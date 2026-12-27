-- Windower packets/fields.lua: five 48-byte records, 32 status bytes plus two high bits per slot.
local State = {}
State.__index = State
local prefixes = {'p', 'a1', 'a2'}
local codes = {'WAR','MNK','WHM','BLM','RDM','THF','PLD','DRK','BST','BRD','RNG','SAM',
    'NIN','DRG','SMN','BLU','COR','PUP','DNC','SCH','GEO','RUN'}
local by_code = {}
for id, code in ipairs(codes) do by_code[code] = id end

local function job_id(value)
    local id = tonumber(value) or by_code[value]
    return id and codes[id] and id or nil
end

function State.actor_id(member)
    return member and tonumber(member.mob and member.mob.id or member.id)
end
local actor_id = State.actor_id

local function member_key(member)
    local id = actor_id(member)
    return id and id > 0 and id or member.name
end

function State.decode(id, data, parse)
    if type(data) ~= 'string' then return end
    if id == 0x0DD or id == 0x0DF then
        if #data < (id == 0x0DD and 40 or 38) then return end
        local ok, packet = pcall(parse, 'incoming', data)
        local actor = ok and packet and tonumber(packet.ID)
        if actor and actor > 0 then
            -- Zone 0 means the same zone as you. The game only names a zone, and leaves the job out, for one elsewhere.
            local zone = tonumber(packet.Zone)
            return {actor=actor, name=packet.Name, zone=zone ~= 0 and zone or nil, here=zone == 0,
                job=job_id(packet['Main job']), sub=job_id(packet['Sub job'])}
        end
    elseif id == 0x076 and #data >= 244 then
        local buffs = {}
        for pos = 5, 197, 48 do
            local a, b, c, d = data:byte(pos, pos + 3)
            local actor = a + b * 256 + c * 65536 + d * 16777216
            if actor > 0 then
                local list = {}
                for i = 0, 31 do
                    local low = data:byte(pos + 16 + i)
                    local mask = data:byte(pos + 8 + math.floor(i / 4))
                    local status = low + 256 * (math.floor(mask / 4^(i % 4)) % 4)
                    if status ~= 255 then list[#list+1] = status end
                end
                buffs[actor] = list
            end
        end
        return {buffs=buffs}
    end
end

function State.new(known)
    return setmetatable({jobs={}, known=known or {}, buffs={}, seen={}, own_source={}, own={}}, State)
end

local function same(a, b)
    if not a or #a ~= #b then return false end
    for i, id in ipairs(b) do if id ~= a[i] then return false end end
    return true
end

local debuffs = {[156]=true,[167]=true,[168]=true,[174]=true,[175]=true,[177]=true,[186]=true,
    [189]=true,[192]=true,[194]=true,[259]=true,[298]=true,[404]=true,[567]=true,[572]=true}
function State.harmful(id)
    return id <= 31 or (id >= 128 and id <= 142) or (id >= 144 and id <= 149)
        or (id >= 557 and id <= 564) or debuffs[id] or false
end

local function ordered(a, b)
    local bad_a, bad_b = State.harmful(a), State.harmful(b)
    if bad_a ~= bad_b then return bad_a end
    return a < b
end

function State:sync(party, zone)
    local roster = {}
    for group, prefix in ipairs(prefixes) do
        local count = math.max(0, math.min(6, tonumber(party['party' .. group .. '_count']) or 6))
        for slot = 0, count - 1 do
            local member = party[prefix .. slot]
            local id = member and member_key(member)
            if id then
                local mob = member.mob
                local job = job_id(member.main_job) or job_id(mob and mob.main_job)
                local sub = job_id(member.sub_job) or job_id(mob and mob.sub_job)
                local old = self.jobs[id]
                if not old or old.name ~= member.name or old.zone ~= member.zone then
                    if member.zone ~= zone then self.seen[id] = nil end
                    self.jobs[id] = {name=member.name, zone=member.zone, live=job, live_sub=sub}
                    self.buffs[id] = nil
                elseif (job and old.live and job ~= old.live) or (sub and old.live_sub and sub ~= old.live_sub) then
                    old.job, old.sub, self.buffs[id], self.seen[id] = nil, nil, nil, nil
                    self.known[id], self.known[member.name] = nil, nil
                end
                local row = self.jobs[id]
                -- The game names a member's job once, often before that member is on the party list or in sight.
                local told = self.known[id] or self.known[member.name]
                if told and not row.job and not job then row.job, row.sub = told.job, told.sub end
                row.live, row.live_sub = job or row.live, sub or row.live_sub
                local was_in_range = row.in_range
                row.in_range = group == 1 and slot > 0 and member.zone == zone and mob and not mob.is_npc
                    and (not row.packet_zone or row.packet_zone == zone)
                if row.in_range then
                    -- The buffs often come just before the member is in sight, and only once.
                    self.buffs[id] = self.buffs[id] or self.seen[id]
                else
                    self.buffs[id] = nil
                    if was_in_range then self.seen[id] = nil end
                end
                roster[id] = true
            end
        end
    end
    for id in pairs(self.jobs) do
        if not roster[id] then
            if self.jobs[id].in_range then self.seen[id] = nil end   -- out of sight: what we knew gets old
            self.jobs[id], self.buffs[id] = nil, nil
        end
    end
end

function State:update(update, zone, show_buffs)
    if update.buffs then
        if not show_buffs then return end
        for id in pairs(self.buffs) do
            if not update.buffs[id] then self.buffs[id] = nil end
        end
        self.seen = update.buffs
        for id, list in pairs(update.buffs) do
            local row = self.jobs[id]
            table.sort(list, ordered)
            if row and row.in_range then
                if not same(self.buffs[id], list) then self.buffs[id] = list end
            end
        end
        return
    end
    local told = update.job and {job=update.job, sub=update.sub} or nil
    -- Only a 0x0DD about a member in your own zone can take a job away. From another zone, or in an HP update,
    -- a missing job says nothing.
    local keep = not told and (not update.name or (update.zone and update.zone ~= zone))
    if not keep then
        self.known[update.actor] = told
        if update.name then self.known[update.name] = told end
    end
    local row = self.jobs[update.actor] or self.jobs[update.name]
    if not row or (update.name and row.name ~= update.name) then return end
    local prior_job, prior_sub = row.job or row.live, row.sub or row.live_sub
    -- An update that leaves the job out, such as an MP tick, must not take the buffs away.
    if (update.zone and update.zone ~= zone) or (update.job
        and ((prior_job and prior_job ~= update.job) or (prior_sub and prior_sub ~= update.sub))) then
        self.buffs[update.actor], self.seen[update.actor] = nil, nil
    end
    if not keep then row.job, row.sub = update.job, update.sub end
    if row.name and not keep then self.known[row.name] = told end   -- 0x0DF carries no name
    if update.zone or update.here then row.packet_zone = update.zone end
end

function State:member_job(member, player)
    local mob = member.mob
    if mob and mob.is_npc then return end
    local row = self.jobs[member_key(member)]
    local job = player and job_id(player.main_job)
        or row and (row.job or row.live) or job_id(member.main_job or (mob and mob.main_job))
    return job and codes[job]
end

function State:member_buffs(member, player)
    if not player then return self.buffs[actor_id(member)] end
    local list = player.buffs or {}
    if not same(self.own_source, list) then
        self.own_source, self.own = {}, {}
        for i, id in ipairs(list) do
            self.own_source[i] = id
            if id ~= 255 then self.own[#self.own+1] = id end
        end
        table.sort(self.own, ordered)
    end
    return self.own
end

return State
