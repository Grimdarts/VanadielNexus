-- Worn effects only. The description index stores byte offsets, not the resource table.
local Gear = {}
Gear.__index = Gear

local slots = {'main', 'sub', 'range', 'ammo', 'head', 'body', 'hands', 'legs',
    'feet', 'neck', 'waist', 'left_ear', 'right_ear', 'left_ring', 'right_ring', 'back'}
local pets = {pet=true, ['summoned pet']=true, avatar=true, wyvern=true, automaton=true, luopan=true}
local pet_stats = {accuracy='pet_acc', attack='pet_att', haste_gear='pet_haste', dt='pet_dt', regen='pet_regen'}
local blank_extdata = string.rep('\0', 24)

local labels = {
    ['double attack']='double_attack', ['dbl.atk.']='double_attack', ['dbl. atk.']='double_attack',
    ['triple attack']='triple_attack', ['triple atk.']='triple_attack',
    ['quadruple attack']='quad_attack', ['quad attack']='quad_attack',
    ['critical hit rate']='crit_rate', ['crit. hit rate']='crit_rate',
    ['critical hit damage']='crit_damage', ['crit. hit damage']='crit_damage',
    ['weapon skill damage']='ws_damage', ['subtle blow']='subtle_blow',
    haste='haste_gear', ['dual wield']='dual_wield', ['martial arts']='martial_arts',
    ['store tp']='store_tp', snapshot='snapshot', ['rapid shot']='rapid_shot',
    accuracy='accuracy', ['acc.']='accuracy', attack='attack', ['atk.']='attack',
    ['magic evasion']='magic_evasion', ['mag. eva.']='magic_evasion', ['mag. evasion']='magic_evasion',
    ['damage taken']='dt', ['physical damage taken']='pdt', ['phys. dmg. taken']='pdt',
    ['magic damage taken']='mdt', ['magic dmg. taken']='mdt', ['breath damage taken']='bdt',
    ['physical damage taken ii']='pdt_ii', ['magic damage taken ii']='mdt_ii',
    enmity='enmity', ['magic accuracy']='magic_accuracy', ['magic acc.']='magic_accuracy',
    ['mag. acc.']='magic_accuracy', ['mag.acc.']='magic_accuracy', ['m.acc.']='magic_accuracy',
    ['magic atk. bonus']='magic_attack', ['magic attack bonus']='magic_attack',
    ['mag. atk. bns.']='magic_attack', ['mag.atk.bns.']='magic_attack',
    ['magic damage']='magic_damage', ['mag. dmg.']='magic_damage', ['m.dmg.']='magic_damage',
    ['magic burst damage']='magic_burst', ['magic burst damage ii']='magic_burst_ii',
    ['fast cast']='fast_cast', ['occ. quickens spellcasting']='quick_cast',
    ['cure potency']='cure_potency', ['cure potency ii']='cure_potency_ii',
    ['spell interruption rate']='spell_interruption', ['spell interruption rate down']='spell_interruption',
    regen='regen', refresh='refresh', refesh='refresh',
}
local suffixes = {}
for label, id in pairs(labels) do suffixes[#suffixes + 1] = {label, id} end
table.sort(suffixes, function(a, b) return #a[1] > #b[1] end)

local function add(total, id, value)
    total[id] = (total[id] or 0) + value
end

local function sum_into(total, values)
    if values then for id, value in pairs(values) do add(total, id, value) end end
end

local function normal(text)
    return (text:lower():gsub('"', ''):gsub('\194\173', ''):gsub('%s+', ' '))
end

local function condition(line)
    return line:match('%f[%a]while%f[%A]') or line:match('%f[%a]when%f[%A]')
        or line:match('%f[%a]during%f[%A]') or line:match('%f[%a]against%f[%A]') or line:find('vs.', 1, true)
end

local function effects(line, recipient, result)
    local pos = 1
    while true do
        local first, last, sign, digits = line:find('([+-])%s*(%d+)%%?', pos)
        if not first then break end
        local prefix = line:sub(pos, first - 1):gsub('%s+$', '')
        if not line:sub(last + 1, last + 1):match('[~%%]') then
            for _, entry in ipairs(suffixes) do
                local label, id = entry[1], entry[2]
                local offset = #prefix - #label
                if offset >= 0 and prefix:sub(offset + 1) == label
                    and not prefix:sub(math.max(1, offset), offset):match('[%w.]')
                    and not prefix:match('ranged [^ ]+$') then
                    local stat = recipient and pet_stats[id] or (not recipient and id)
                    if stat and stat ~= 'attack' and stat ~= 'accuracy' then
                        add(result, stat, tonumber(sign .. digits))
                    end
                    break
                end
            end
        end
        pos = last + 1
    end
end

function Gear.parse(text)
    local result, recipient, muted, has_set = {}, nil, false, false
    -- An inline recipient begins its own block. Known conditional headings also start a new block.
    text = text:gsub('%s+([Ss]et:)', '\n%1')
    for heading in pairs(pets) do
        text = text:gsub('%s+(' .. heading:gsub('^%l', string.upper) .. ':)', '\n%1')
    end
    text = text:gsub('([Aa]ttack)\n([Ss]peed)', '%1 %2')
    text = text:gsub('([Dd]amage)\n([Tt]aken)', '%1 %2')
    text = text:gsub('([Mm]agic)\n([Aa]ccuracy)', '%1 %2')
    for raw in text:gmatch('[^\r\n]+') do
        local line = normal(raw):gsub('^%s+', '')
        local heading, body = line:match("^([%a][%w%s%.'()-]*):%s*(.*)$")
        if heading and pets[heading] then
            recipient, muted, line = heading, false, body
        elseif heading and not body:match('^[+-]?%d') then
            recipient, muted = nil, true
            if heading == 'set' or heading == 'set bonus' then has_set = true end
        elseif condition(line) then
            muted = true
        end
        if not muted then
            line = line:gsub('spell interruption rate down%s*%-?%s*(%d+)%%', 'spell interruption rate-%1%%')
            effects(line, recipient, result)
        end
    end
    return result, has_set
end

local function index_file(path)
    local file = path and io.open(path, 'rb')
    if not file then return end
    local offsets = {}
    while true do
        local at = file:seek()
        local line = file:read('*l')
        if not line then break end
        local id = line:match('^%s*%[(%d+)%]%s*=')
        if id then offsets[tonumber(id)] = at end
    end
    file:close()
    return offsets
end

local escapes = {n='\n', r='\r', t='\t', ['"']='"', ['\\']='\\'}
local function english(line)
    local start = line and line:find('en="', 1, true)
    if not start then return end
    local stop = start + 4
    while stop <= #line do
        local char = line:sub(stop, stop)
        if char == '"' then return (line:sub(start + 4, stop - 1):gsub('\\(.)', escapes)) end
        stop = stop + (char == '\\' and 2 or 1)
    end
end

function Gear.new(ffxi, resources, augments, path, bonuses)
    local sets = {}
    for _, row in ipairs(bonuses.sets) do
        for _, id in ipairs(row.items) do sets[id] = row end
    end
    return setmetatable({ffxi=ffxi, resources=resources, augments=augments,
        file=path, sets=sets, ranks=bonuses.ranks, base={}, copies={}, copy_count=0, dirty=true}, Gear)
end

function Gear:invalidate()
    self.dirty = true
end

function Gear:item(id)
    if self.base[id] ~= nil then return self.base[id] end
    if not self.index then return end
    local offset = self.index[id]
    local file = offset and io.open(self.file, 'rb')
    local description
    if file then
        if file:seek('set', offset) then description = english(file:read('*l')) end
        file:close()
    end
    if description == nil then self.base[id] = false; return end
    local values, has_set = Gear.parse(description)
    local unity_line = normal(description:match('Unity Ranking:%s*([^\r\n]+)') or '')
    local unity_stats = {}
    effects(unity_line:gsub('~.*', ''), nil, unity_stats)
    local resource = self.resources.items[id]
    local delay = tonumber(description:match('[Dd]elay:%s*([+-]?%d+)'))
    -- The melee TP formula starts hand-to-hand at 480 and adds the tooltip modifier.
    -- Windower's delay field for these weapons includes a separate offset.
    if resource and resource.skill ~= 1 then delay = resource.delay or delay end
    self.base[id] = {values=values, has_set=has_set, unity_partial=next(unity_stats) ~= nil, delay=delay,
        skill=resource and resource.skill, weapon=resource and resource.category=='Weapon'}
    return self.base[id]
end

function Gear:copy(item)
    local id, raw = item.id, item.extdata
    local rank_data = self.ranks[id]
    local known_ranked = rank_data ~= nil or (id >= 23755 and id <= 23789)
    if type(raw) ~= 'string' then return nil, known_ranked end
    if raw == blank_extdata then return end
    local key = tostring(id) .. ':' .. raw
    local cached = self.copies[key]
    if cached then return cached.values, cached.partial end
    if self.copy_count >= 128 then self.copies, self.copy_count = {}, 0 end
    local values = {}
    local _, augments, decoded
    if self.augments then _, augments, decoded = self.augments(item) end
    for _, augment in ipairs(augments or {}) do sum_into(values, Gear.parse(augment)) end
    local kind, flags = raw:byte(1, 2)
    local ranked = #raw == 24 and (kind == 2 or kind == 3) and flags == 0x83
    local partial = not decoded and (kind == 2 or kind == 3) or false
    if ranked and decoded and decoded.augment_system == 4 then
        local path = rank_data and rank_data[decoded.path]
        local bonus = path and path[decoded.rank]
        sum_into(values, bonus)
        partial = decoded.rank ~= 0 and bonus == nil
    elseif known_ranked or ranked then
        partial = true
    end
    self.copies[key], self.copy_count = {values=values, partial=partial}, self.copy_count + 1
    return values, partial
end

function Gear:read()
    if not self.dirty then return self.snapshot end
    local equipped = self.ffxi.get_items('equipment')
    if type(equipped) ~= 'table' then return end
    self.dirty = false
    if not self.index_checked then
        self.index, self.index_checked = index_file(self.file), true
    end
    local snapshot = {values={}, slots={}, partial=not self.index, complete=self.index ~= nil}
    local seen, counts, waiting = {}, {}, false
    for _, slot in ipairs(slots) do
        local bag, index = equipped[slot .. '_bag'], equipped[slot]
        if index and index > 0 then
            local item = bag and self.ffxi.get_items(bag, index)
            local base = item and item.id and item.id > 0 and self:item(item.id)
            if base then
                sum_into(snapshot.values, base.values)
                local augments, rank_partial = self:copy(item)
                sum_into(snapshot.values, augments)
                snapshot.partial = snapshot.partial or rank_partial or base.unity_partial
                snapshot.slots[slot] = base
                local row = self.sets[item.id]
                if row then
                    if not seen[item.id] then
                        seen[item.id] = true
                        counts[row] = (counts[row] or 0) + 1
                    end
                elseif base.has_set then
                    snapshot.partial = true
                end
            else
                snapshot.partial, snapshot.complete = true, false
                -- After a zone or login the item itself can load late. Read again instead of keeping the gap.
                waiting = waiting or not (item and item.id and item.id > 0)
            end
        end
    end
    for row, count in pairs(counts) do
        local value = row.values[math.min(count, #row.values)]
        if value ~= 0 then add(snapshot.values, row.stat, value) end
    end
    self.snapshot, self.dirty = snapshot, waiting
    return snapshot
end

return Gear
