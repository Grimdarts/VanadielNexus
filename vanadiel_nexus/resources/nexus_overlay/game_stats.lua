-- Passive 0x061 and 0x029 readers. Nexus uses the normal /checkparam command path.
local Game = {}
Game.__index = Game

local pairs_by_message = {
    [712]={'acc_main', 'att_main', 'Primary Accuracy', 'Primary Attack'},
    [713]={'acc_sub', 'att_sub', 'Auxiliary Accuracy', 'Auxiliary Attack'},
    [714]={'acc_ranged', 'att_ranged', 'Ranged Accuracy', 'Ranged Attack'},
    [715]={'evasion', 'defense', 'Evasion', 'Defense'},
}
-- The two lines above the numbers: the name and the item level. They are hidden with the rest.
local headers = {[731]=true, [733]=true}
local command = '/checkparam <me>'
local function u16(data, pos)
    local a, b = data:byte(pos, pos + 1)
    return a + 256 * b
end

local function u32(data, pos)
    return u16(data, pos) + 65536 * u16(data, pos + 2)
end

function Game.new(clock, send)
    return setmetatable({clock=clock, send=send, values={}, hidden={}}, Game)
end

function Game:configure(cells)
    local enabled, query = {}, false
    for _, cell in ipairs(cells) do enabled[cell.id] = true end
    for _, ids in pairs(pairs_by_message) do query = query or enabled[ids[1]] or enabled[ids[2]] end
    self.enabled, self.query = enabled, query
    if query then
        self:changed()
    else
        self.due, self.deadline, self.pending, self.awaiting = nil, nil, nil, nil
    end
end

function Game:changed()
    if not self.query then return end
    local now = self.clock()
    self.deadline = self.deadline or now + 6
    self.due = math.min(now + 2, self.deadline)
end

function Game:reset_context(job_changed)
    if job_changed then self.values = {} end
    self.pending, self.awaiting, self.hidden = nil, nil, {}
    self.due, self.deadline = nil, nil
    self:changed()
end

function Game:manual()
    self.pending, self.awaiting, self.hidden = nil, nil, {}
    local now = self.clock()
    -- The reply to a typed check is read like any other, so never queue another request here: when Nexus
    -- failed to recognise its own request, that asked again every five seconds, in plain sight.
    self.manual_until = now + 5
end

function Game:outgoing_text(original, modified)
    local text = modified or original
    if type(text) ~= 'string' then return end
    local lower = text:lower()
    if not (lower:match('^%s*/checkparam%f[%A]') or lower:match('^%s*/cparam%f[%A]')) then return end
    local awaiting = self.awaiting
    -- Windower may report our own command late, or not at all, so the first one after sending is ours.
    if awaiting and not awaiting.text and self.clock() <= awaiting.until_t
        and (awaiting.sync or lower:match('^%s*(.-)%s*$') == command) then
        awaiting.text = true
    else
        self:manual()
    end
end

function Game:outgoing(id, data, injected)
    if id ~= 0x0DD or type(data) ~= 'string' or #data < 13 or data:byte(13) ~= 2 then return end
    local now, awaiting = self.clock(), self.awaiting
    if not injected and awaiting and now <= awaiting.until_t and u32(data, 5) == awaiting.id then
        self.pending = {id=awaiting.id, until_t=now + 3, seen={}}
        self.awaiting = nil
    else
        self:manual()
    end
end

function Game:tick(player)
    local now = self.clock()
    if self.pending and now > self.pending.until_t then self.pending = nil end
    if self.awaiting and now > self.awaiting.until_t then self.awaiting = nil end
    if not player or not self.due or now < self.due or now < (self.manual_until or 0)
        or now < (self.last or -5) + 5 then return end
    self.due, self.deadline, self.last = nil, nil, now
    local awaiting = {id=player.id, until_t=now + 3, sync=true}
    self.awaiting = awaiting
    self.send(command)
    awaiting.sync = false
end

function Game:incoming(id, data, player, injected, blocked)
    if injected or not self.enabled then return end
    if id == 0x061 and #data >= 52 then
        self.values.att_main, self.values.defense = u16(data, 49), u16(data, 51)
        return
    end
    if not self.query or id ~= 0x029 or #data < 26 or not player then return end
    local message = u16(data, 25) % 32768
    local ids = pairs_by_message[message]
    if not (ids or headers[message]) or u32(data, 5) ~= player.id or u32(data, 9) ~= player.id then return end
    local first, second = u32(data, 13), u32(data, 17)
    if ids then self.values[ids[1]], self.values[ids[2]] = first, second end
    local now, pending, awaiting = self.clock(), self.pending, self.awaiting
    -- A reply to a request whose packet was never seen leaving is still ours.
    if not pending and awaiting and now <= awaiting.until_t and awaiting.id == player.id then
        pending = {id=player.id, until_t=now + 3, seen={}}
        self.pending, self.awaiting = pending, nil
    end
    if blocked or not pending or now > pending.until_t or pending.id ~= player.id or pending.seen[message] then return end
    pending.seen[message] = true
    local text
    if ids then
        text = ids[3] .. ': ' .. first .. ' / ' .. ids[4] .. ': ' .. second
    elseif message == 731 then
        text = 'Average item level: ' .. first
    end
    self.hidden[message] = {until_t=now + 2, text=text, line=not text and player.name and player.name .. ':'}
    return true
end

-- As with the target bar's quiet check, suppress one matching chat-addon reprint per hidden reply.
function Game:swallow_check_text(text)
    if not next(self.hidden) or type(text) ~= 'string' then return end
    local now = self.clock()
    local plain = text:gsub('[%z\1-\31\127]', '')
    for message, hidden in pairs(self.hidden) do
        if now > hidden.until_t then
            self.hidden[message] = nil
        else
            -- The name line must match whole, or it would hide what that character says.
            if hidden.text and plain:find(hidden.text, 1, true)
                or hidden.line and plain:match('^%s*(.-)%s*$') == hidden.line then
                self.hidden[message] = nil
                return true
            end
        end
    end
end

return Game
