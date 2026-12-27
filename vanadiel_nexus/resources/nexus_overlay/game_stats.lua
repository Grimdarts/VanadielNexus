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
-- After our own request its reply is hidden however late it comes and however often it is repeated.
-- Only the player's own check opens it up for a moment, as with the target bar's quiet check.
local quiet_seconds, manual_seconds, text_seconds = 30, 5, 10
-- The game answers our request with one of these while the chat log or a window is open.
local refusals = {'You cannot use that command while viewing the chat log',
    'You must close the currently open window to use that command'}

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
        self.due, self.deadline, self.awaiting = nil, nil, nil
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
    -- A reply can still arrive after zoning, so it stays quiet.
    self.due, self.deadline = nil, nil
    self:changed()
end

function Game:manual()
    self.awaiting, self.hidden = nil, {}
    local now = self.clock()
    -- The reply to a typed check is read like any other, so never queue another request here: when Nexus
    -- failed to recognise its own request, that asked again every five seconds, in plain sight.
    self.manual_until = now + manual_seconds
end

function Game:outgoing_text(original, modified)
    local text = modified or original
    if type(text) ~= 'string' then return end
    local lower = text:lower()
    if not (lower:match('^%s*/checkparam%f[%A]') or lower:match('^%s*/cparam%f[%A]')) then return end
    local awaiting = self.awaiting
    local ours = awaiting and self.clock() <= awaiting.until_t
        and (awaiting.sync or lower:match('^%s*(.-)%s*$') == command)
    -- Windower may report our own command late, twice (another addon sends it on again) or not at all.
    -- Until the reply comes it is ours; after that, only if it was never reported.
    if ours and not (awaiting.text and awaiting.answered) then
        awaiting.text = true
    else
        self:manual()
    end
end

function Game:outgoing(id, data, injected)
    if id ~= 0x0DD or type(data) ~= 'string' or #data < 13 or data:byte(13) ~= 2 then return end
    -- The game may send one request twice, so its packet alone is never taken for a typed check:
    -- typing is seen as text. A packet made by another addon has no text.
    if injected then
        self:manual()
    elseif self.awaiting then
        self.awaiting.sent = true
    end
end

function Game:tick(player)
    local now = self.clock()
    if self.awaiting and now > self.awaiting.until_t then self.awaiting = nil end
    if not player or not self.due or now < self.due or now < (self.manual_until or 0)
        or now < (self.last or -5) + 5 then return end
    self.due, self.deadline, self.last = nil, nil, now
    local awaiting = {id=player.id, until_t=now + text_seconds, refused_until=now + 2, sync=true}
    self.awaiting, self.quiet = awaiting, {id=player.id, until_t=now + quiet_seconds}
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
    local now, quiet = self.clock(), self.quiet
    if self.awaiting then self.awaiting.answered = true end
    if not quiet or now > quiet.until_t or quiet.id ~= player.id or now < (self.manual_until or 0) then return end
    local text
    if ids then
        text = ids[3] .. ': ' .. first .. ' / ' .. ids[4] .. ': ' .. second
    elseif message == 731 then
        text = 'Average item level: ' .. first
    end
    self.hidden[message] = {until_t=now + 2, text=text, line=not text and player.name and player.name .. ':'}
    return true
end

-- As with the target bar's quiet check, suppress every chat-addon reprint of a hidden reply.
function Game:swallow_check_text(text)
    if type(text) ~= 'string' then return end
    local now, awaiting = self.clock(), self.awaiting
    if awaiting and not awaiting.sent and not awaiting.answered and now <= awaiting.refused_until then
        for _, refusal in ipairs(refusals) do
            if text:find(refusal, 1, true) then
                awaiting.refused_until = -math.huge
                return true
            end
        end
    end
    if not next(self.hidden) then return end
    local plain = text:gsub('[%z\1-\31\127]', '')
    for message, hidden in pairs(self.hidden) do
        if now > hidden.until_t then
            self.hidden[message] = nil
        else
            -- The name line must match whole, or it would hide what that character says.
            if hidden.text and plain:find(hidden.text, 1, true)
                or hidden.line and plain:match('^%s*(.-)%s*$') == hidden.line then
                return true
            end
        end
    end
end

return Game
