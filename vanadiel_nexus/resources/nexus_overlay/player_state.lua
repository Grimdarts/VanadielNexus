local State = {}
State.__index = State

local jobs = {BST=true, SMN=true, PUP=true, DRG=true, GEO=true}
local elements = {'Fire','Ice','Wind','Earth','Thunder','Water','Light','Dark'}

function State.new(ffxi)
    return setmetatable({ffxi=ffxi}, State)
end

function State:reset()
    self.pet, self.automaton = nil, nil
end

function State:read_pet(player)
    local mob = self.ffxi.get_mob_by_target('pet')
    if not mob or mob.hpp == 0 then self.pet = nil; return end
    if not self.pet or self.pet.id ~= mob.id then
        self.pet, self.automaton = {id=mob.id, index=mob.index}, nil
    end
    local pet = self.pet
    pet.name, pet.hpp = mob.name or 'Pet', mob.hpp
    pet.job = jobs[player.main_job] and player.main_job or player.sub_job
    if pet.name == 'Luopan' or pet.job == 'GEO' then pet.job = 'GEO' end
    local puppet = pet.job == 'PUP' and self.automaton
    if puppet and puppet.name == pet.name then
        pet.hp, pet.max_hp = puppet.hp, puppet.max_hp
        pet.mp, pet.max_mp = puppet.mp, puppet.max_mp
    end
    return pet
end

function State:incoming(id, data, player, packets)
    local pet = self:read_pet(player)
    if not pet then return end
    if id == 0x044 then
        if pet.job ~= 'PUP' or data:byte(5) ~= 0x12 or data:byte(6) ~= 0 then return end
        local p = packets.parse('incoming', data)
        if not p then return end
        self.automaton = {name=(p['Pet Name'] or ''):gsub('%z.*', ''),
            hp=p['Current HP'], max_hp=p['Max HP'], mp=p['Current MP'], max_mp=p['Max MP']}
        return
    end
    if pet.job == 'GEO' then return end
    local p = packets.parse('incoming', data)
    if not p then return end
    if id == 0x068 and (p['Owner ID'] ~= player.id
        or (pet.index and p['Pet Index'] ~= pet.index)) then return end
    if id == 0x067 and (p['Message Type'] ~= 4 or p['Pet Index'] ~= player.index
        or (p['Owner Index'] and pet.index and p['Owner Index'] ~= pet.index)) then return end
    if p['Current MP%'] ~= nil then pet.mpp = p['Current MP%'] end
    if p['Pet TP'] ~= nil then pet.tp = p['Pet TP'] end
end

local function time(left)
    left = math.ceil(left)
    return ('%d:%02d'):format(math.floor(left / 60), left % 60)
end

function State:job_line(pet, player, charge)
    local job = pet.job
    if not jobs[job] or job == 'GEO' then return end
    local recasts = self.ffxi.get_ability_recasts() or {}
    local function ability(name, id)
        local wait = recasts[id]
        return name .. ' ' .. (wait == nil and '-' or (wait <= 0 and 'Ready' or time(wait)))
    end
    if job == 'SMN' then return ability('Rage', 173) .. '   ' .. ability('Ward', 174) end
    if job == 'DRG' then return ability('Spirit Link', 162) .. '   ' .. ability('Steady Wing', 70) end
    if job == 'BST' then
        local wait = recasts[102]
        local ready = '-'
        if wait then
            ready = ('%d/3'):format(math.max(0, math.min(3, math.floor(3 - wait / charge))))
            if wait > 0 then ready = ready .. ' ' .. time((wait - 1) % charge + 1) end
        end
        return 'Ready ' .. ready .. '   ' .. ability('Reward', 103)
    end
    local parts, counts = {}, {}
    for _, id in ipairs(player.buffs or {}) do counts[id] = (counts[id] or 0) + 1 end
    if counts[299] then parts[#parts+1] = '! Overload' end
    for index, element in ipairs(elements) do
        local count = counts[299 + index]
        if count then parts[#parts+1] = count > 1 and element .. ' x' .. count or element end
    end
    parts[#parts+1] = ability('Repair', 206)
    return table.concat(parts, '   ')
end

return State
