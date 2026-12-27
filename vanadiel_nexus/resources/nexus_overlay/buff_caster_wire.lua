-- Assemble a revision before using it. A new revision retires the old one on
-- its first valid fragment so a removed caster cannot linger during a retry.
local Wire = {}
Wire.__index = Wire
local fields = {'geomancy', 'song', 'roll', 'geo', 'victory', 'advancing', 'honor'}
local limits = {10, 8, 8, 100, 100, 100, 100}

function Wire.new()
    return setmetatable({revision=0}, Wire)
end

local function integer(token)
    return token:match('^%d+$') and tonumber(token)
end

local function parse(fragment)
    local result = {}
    if fragment == '-' then return result end
    if fragment == '' or fragment:match('^;') or fragment:match(';$') or fragment:find(';;', 1, true) then return end
    for row in fragment:gmatch('[^;]+') do
        local name, values = row:match('^([a-z]+),(.+)$')
        if not name or #name > 16 or result[name] then return end
        local entry, i = {}, 0
        for token in (values .. ','):gmatch('([^,]*),') do
            i = i + 1
            if i > #fields then return end
            if token ~= '-' then
                local value = tonumber(token)
                if not value or not (value >= 0 and value <= limits[i]) or (i <= 3 and value % 1 ~= 0) then
                    return
                end
                entry[fields[i]] = value
            end
        end
        if i ~= #fields or not next(entry) then return end
        result[name] = entry
    end
    return result
end

function Wire:receive(revision, index, count, fragment)
    revision, index, count = integer(revision), integer(index), integer(count)
    if not revision or revision < self.revision or revision > 2^53 - 1
        or not index or not count or index < 1 or index > count or count > 65535 then return end
    local newer = revision > self.revision
    local pending = self.pending
    if not newer and (not pending or pending.count ~= count or pending.parts[index]) then return end
    if fragment == '-' and count ~= 1 then return end
    local rows = parse(fragment)
    if not rows then return end
    if newer then
        pending = {count=count, received=0, parts={}, casters={}}
        self.revision, self.pending = revision, pending
    end
    for name in pairs(rows) do
        if pending.casters[name] then return end
    end
    for name, entry in pairs(rows) do pending.casters[name] = entry end
    pending.parts[index], pending.received = true, pending.received + 1
    if pending.received == count then
        self.pending = nil
        return true, next(pending.casters) and pending.casters or nil
    end
    return newer
end

return Wire
