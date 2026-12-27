-- Pop-ups for treasure: what dropped, what you got, and gil. Click an item to cast lots, or Pass on it.
-- Nothing here lots or passes on its own: both happen only after the player's own click.
local Loot = {}
Loot.__index = Loot

local WIDTH, HEIGHT, GAP, MAX_CARDS = 226, 38, 4, 10
local PASS_W, PASS_H = 42, 20
local GIL = 65535
local SHORT, ANSWER_WAIT, STEADY = 3.5, 4, 0.35
local colors = {pool={74, 158, 255}, got={82, 201, 120}, gil={240, 190, 60}, gone={140, 150, 165}}

local function u8(data, at) return data:byte(at + 1) or 0 end
local function u16(data, at) return u8(data, at) + u8(data, at + 1) * 0x100 end
local function u32(data, at) return u16(data, at) + u16(data, at + 2) * 0x10000 end

local function comma(value)
    return (tostring(math.floor(value)):reverse():gsub('(%d%d%d)', '%1,'):reverse():gsub('^,', ''))
end

local function inside(x, y, left, top, w, h)
    return x >= left and x < left + w and y >= top and y < top + h
end

function Loot.new(overlay, api)
    return setmetatable({overlay=overlay, api=api, ffxi=api.ffxi, cards={}, pool={}, time=0, icons={}}, Loot)
end

function Loot:configure(opts)
    self.opts, self.dirty = opts, true
    for i = #self.cards, 1, -1 do
        if not self:wanted(self.cards[i].kind, self.cards[i].item) then self:remove(i) end
    end
end

function Loot:wanted(kind, item)
    local opts = self.opts
    if kind == 'gil' then return opts.gil end
    if item and item >= 4096 and item <= 4111 and not opts.crystals then return false end
    if kind == 'got' then return opts.got end
    return opts.pool
end

function Loot:player_id()
    local player = self.ffxi.get_player()
    return player and player.id
end

function Loot:name(item, count)
    local entry = self.overlay.res and self.overlay.res.items[item]
    local name = entry and (entry.en or entry.name) or 'Unknown item'
    return count and count > 1 and name .. ' x' .. count or name
end

function Loot:icon(item)
    if self.icons[item] == nil then
        if not self.icon_reader then
            local loader = loadfile(self.overlay.root .. 'item_icons.lua')
            self.icon_reader = loader and loader() or {path=function() end}
        end
        local ok, path = pcall(self.icon_reader.path, item, self.overlay.data)
        self.icons[item] = ok and path or false
    end
    return self.icons[item] or nil
end

function Loot:pool_seconds()
    return self.opts.seconds > 0 and self.opts.seconds or 300   -- the game drops a pool item after five minutes
end

function Loot:set(card, kind, title, seconds)
    card.kind, card.title, card.left, card.total = kind, title, seconds, seconds
    self.dirty = true
end

function Loot:remove(index)
    local card = table.remove(self.cards, index)
    if self.press and self.press.card == card then self.press.card = nil end   -- its release is still ours
    self.dirty = true
end

function Loot:add(kind, title, seconds, item, name, slot)
    if #self.cards >= MAX_CARDS then
        local oldest = 1
        for i, card in ipairs(self.cards) do
            if card.kind ~= 'pool' then oldest = i; break end
        end
        self:remove(oldest)
    end
    local card = {item=item, name=name, slot=slot}
    self:set(card, kind, title, seconds)
    self.cards[#self.cards + 1] = card
    return card
end

function Loot:pool_card(slot)
    for i, card in ipairs(self.cards) do
        if card.kind == 'pool' and card.slot == slot then return card, i end
    end
end

-- Your own lots as the game keeps them: nothing yet, a number, or passed.
function Loot:read_lot(card)
    local party = self.ffxi.get_party and self.ffxi.get_party()
    local lot = party and party.p0 and party.p0.lots and party.p0.lots[card.slot]
    if type(lot) == 'number' then card.lot = lot elseif lot ~= nil then card.passed = true end
end

function Loot:title(card)
    if card.waiting then return card.waiting == 'lot' and 'Casting lots...' or 'Passing...' end
    if card.passed then return 'You passed' end
    if card.lot then
        -- The number comes first, so a long name is what gets cut.
        if card.high and card.high > card.lot and card.high_by then
            return 'You ' .. card.lot .. ', ' .. card.high .. ' by ' .. card.high_by
        elseif card.high and card.high > card.lot then
            return 'Your lot ' .. card.lot .. ', high ' .. card.high
        end
        return 'Your lot: ' .. card.lot
    end
    if card.high and card.high_by then return 'Click to lot, ' .. card.high .. ' by ' .. card.high_by end
    if card.high then return 'Click to lot (high ' .. card.high .. ')' end
    return 'Click to cast lots'
end

function Loot:show_pool()
    local pool, shown = self.ffxi.get_items('treasure') or {}, 0
    for slot = 0, 9 do
        local item = pool[slot] and pool[slot].item_id
        if item and item > 0 and item ~= GIL then
            shown = shown + 1
            local card = self:pool_card(slot)
            if not card then
                card = self:add('pool', '', self:pool_seconds(), item, self:name(item), slot)
                local known = self.pool[slot]
                if known and known.item == item then card.high, card.high_by = known.high, known.high_by end
            end
            card.left, card.total = self:pool_seconds(), self:pool_seconds()
            self:read_lot(card)
            card.title = self:title(card)
        end
    end
    return shown
end

function Loot:gil(amount, exact)
    if amount < 1 or not self:wanted('gil') then return end
    -- The drop and the chat line both report it. The chat line is your own share, so it wins.
    local last = self.last_gil
    if last and self.overlay.clock() - last.at < 2 and last.exact ~= exact then
        if exact and last.card.left > 0 then last.card.name, self.dirty = comma(amount) .. ' gil', true end
        self.last_gil = nil
        return
    end
    local card = self:add('gil', 'Gil obtained', SHORT, GIL, comma(amount) .. ' gil')
    self.last_gil = {at=self.overlay.clock(), exact=exact, card=card}
end

function Loot:dropped(data)
    local item, slot, count = u16(data, 0x10), u8(data, 0x14), u32(data, 0x0C)
    if item == GIL then return self:gil(count, false) end
    if item == 0 or slot > 9 then return end
    self.pool[slot] = {item=item, count=count}
    if u8(data, 0x15) ~= 0 or not self:wanted('pool', item) then return end   -- it was there before you joined
    local _, stale = self:pool_card(slot)
    if stale then self:remove(stale) end
    local card = self:add('pool', '', self:pool_seconds(), item, self:name(item, count), slot)
    card.title = self:title(card)
end

function Loot:lotted(data)
    local slot, result = u8(data, 0x14), u8(data, 0x15)
    local card, index = self:pool_card(slot)
    local me = self:player_id()
    local top = data:sub(0x17, 0x26):match('^%w+')   -- holds the high lot, then wins the item
    if result == 0 then
        local high, lot = u16(data, 0x0E), u16(data, 0x12)
        if high > 0 and high < 0xFFFF then
            for _, entry in pairs({card or false, self.pool[slot] or false}) do
                if entry then entry.high, entry.high_by = high, top end
            end
        end
        if not card then return end
        if me and u32(data, 0x08) == me then
            card.waiting = nil
            if lot == 0xFFFF then
                card.passed = true
                self:set(card, 'gone', 'You passed', 1.5)
                return
            end
            card.lot = lot
        end
        card.title, self.dirty = self:title(card), true
        return
    end
    local known = self.pool[slot]
    self.pool[slot] = nil
    local item = card and card.item or known and known.item
    if result == 1 and me and u32(data, 0x04) == me then
        if not item then
            local entry = (self.ffxi.get_items('treasure') or {})[slot]
            item = entry and entry.item_id
        end
        if not item or not self:wanted('got', item) then
            if index then self:remove(index) end
        elseif card then
            self:set(card, 'got', 'Item obtained', SHORT)
        else
            self:add('got', 'Item obtained', SHORT, item, self:name(item, known and known.count))
        end
    elseif card then
        self:set(card, 'gone', result == 1 and top and top .. ' got it' or 'Lost', SHORT)
    elseif result == 1 and top and item and self:wanted('pool', item) then
        -- Most items are won long after their pop-up ran out.
        self:add('gone', top .. ' got it', SHORT, item, self:name(item, known.count))
    end
end

function Loot:incoming(id, data)
    if type(data) ~= 'string' then return end
    if id == 0x0D2 and #data >= 0x16 then
        self:dropped(data)
    elseif id == 0x0D3 and #data >= 0x26 then
        self:lotted(data)
    elseif id == 0x029 and #data >= 0x1A and u16(data, 0x18) % 0x8000 == 565 then
        if u32(data, 0x08) == self:player_id() then self:gil(u32(data, 0x0C), true) end
    elseif id == 0x02D and #data >= 0x1A and u16(data, 0x18) % 0x8000 == 565 then
        if u32(data, 0x04) == self:player_id() then self:gil(u32(data, 0x10), true) end
    end
end

function Loot:owns_rare(item)
    local entry = self.overlay.res and self.overlay.res.items[item]
    if not entry or not entry.flags or not entry.flags.Rare then return false end
    for _, bag in pairs(self.ffxi.get_items() or {}) do
        if type(bag) == 'table' and bag.max then
            for _, slot in ipairs(bag) do
                if type(slot) == 'table' and slot.id == item then return true end
            end
        end
    end
    return false
end

-- The only place that lots or passes. The slot must still hold the item on the card.
function Loot:act(card, what)
    if card.kind ~= 'pool' or card.waiting or card.passed or (what == 'lot' and card.lot) then return end
    local entry = (self.ffxi.get_items('treasure') or {})[card.slot]
    if not entry or entry.item_id ~= card.item then
        self:set(card, 'gone', 'No longer in the pool', SHORT)
        return
    end
    self:read_lot(card)
    if card.passed or (what == 'lot' and card.lot) then
        card.title, self.dirty = self:title(card), true
        return
    end
    if what == 'lot' and self:owns_rare(card.item) then
        card.title, card.left, self.dirty = 'Rare: you already have one', math.max(card.left, SHORT), true
        return
    end
    if what == 'lot' then self.ffxi.lot_item(card.slot) else self.ffxi.pass_item(card.slot) end
    card.waiting, card.asked = what, self.time
    card.left = math.max(card.left, ANSWER_WAIT + SHORT)
    card.title, self.dirty = self:title(card), true
end

function Loot:scale()
    return self.opts.scale / 100
end

function Loot:place(rows)
    local info = self.api.get_windower_settings and self.api.get_windower_settings() or {}
    local s = self:scale()
    local w, h = math.floor(WIDTH * s), math.floor((HEIGHT * rows + GAP * (rows - 1)) * s)
    local x, y
    if self.press and self.press.drag then
        x, y = self.press.left, self.press.top
    else
        local player = self.ffxi.get_player()
        if not player then return end
        x, y = self.overlay:position('loot', player, self.overlay.clock(), w, h, 170,
            (info.ui_x_res or 1920) - w - 60)
    end
    return x, y, w, h
end

function Loot:theme()
    local key = self.opts.theme
    local themes, materials = self.overlay.themes or {}, self.overlay.bar_materials or {}
    return themes[key] or materials[key] or themes[self.overlay.settings.theme] or themes.nexus
end

function Loot:draw()
    local x, y, w, h = self:place(#self.cards)
    if not x then return end
    if not self.view then
        self.view = self.overlay.pieces.new(self.overlay.root, require('images'), require('texts'))
        self.view:reserve(4 * 12, 4 * 3)
    end
    local view, s, theme = self.view, self:scale(), self:theme()
    view.font_override = self.opts.font
    view:begin(theme, s, self.opts.see_through)
    self.area = {x=x, y=y, w=w, h=h}
    local dragging = self.press and self.press.drag
    local icon, pad = math.floor(26 * s), math.floor(6 * s)
    local card_h, pass_w, pass_h = math.floor(HEIGHT * s), math.floor(PASS_W * s), math.floor(PASS_H * s)
    for i, card in ipairs(self.cards) do
        local top = y + math.floor((i - 1) * (HEIGHT + GAP) * s)
        if card.top ~= top or card.x ~= x then
            -- A card that just moved under the pointer can't be clicked yet.
            if not dragging then card.placed = self.time end
            card.x, card.top = x, top
        end
        card.h = card_h
        local color = colors[card.kind]
        view.boxed = true
        view:rounded(x, top, w, card_h, theme.panel, view.alpha, 'panel', 6)
        local path = self:icon(card.item)
        if path then
            view:image(x + pad, top + math.floor((card_h - icon) / 2) - 1, icon, icon, {255, 255, 255}, 255, path)
        end
        card.pass = nil
        local room = w - icon - 3 * pad
        if card.kind == 'pool' and not card.waiting and not card.passed then
            card.pass = {x=x + w - pass_w - pad, y=top + math.floor((card_h - pass_h) / 2) - 1, w=pass_w, h=pass_h}
            view:image(card.pass.x, card.pass.y, pass_w, pass_h, theme.header, 235)
            room = room - pass_w - pad
        end
        local thick = math.max(2, math.floor(2 * s))
        view:image(x + 3, top + card_h - thick, w - 6, thick, theme.track, 160)
        card.line_w, card.line_h = w - 6, thick
        card.line = view:image(x + 3, top + card_h - thick,
            math.max(1, card.line_w * card.left / card.total), thick, color, 255)
        local left = x + icon + 2 * pad
        view:text(left, top + math.floor(2 * s), card.title, 7.5, theme.muted, false, room)
        view:text(left, top + math.floor(15 * s), card.name, 9.5, theme.text, true, room)
        if card.pass then
            view:text(card.pass.x + pass_w / 2, card.pass.y + pass_h / 2, 'Pass', 8, theme.text, true, nil, false, nil,
                {center=true})
        end
    end
    view:finish()
    view:catch_clicks(x, y, w, h)
    self.visible = true
    self.dirty = view.restless or not view.catcher.cell_w   -- the click catcher is measured a draw later
end

function Loot:hide()
    if self.visible then self.view:hide() end
    self.visible, self.press, self.dirty = false, nil, true
end

-- hidden() is only asked while there is something to show.
function Loot:frame(hidden)
    local now = self.overlay.clock()
    local step = math.max(0, math.min(0.5, now - (self.last or now)))
    self.last = now
    if #self.cards == 0 then
        if self.visible then self:hide() end
        return
    end
    if hidden() then self:hide(); return end   -- the timers wait too
    self.time = self.time + step
    for i = #self.cards, 1, -1 do
        local card = self.cards[i]
        local over = self.visible and self.mx and card.top
            and inside(self.mx, self.my, card.x, card.top, self.area.w, card.h)
        if card.waiting and self.time - card.asked > ANSWER_WAIT then
            card.waiting = nil
            self:read_lot(card)
            card.title = (card.lot or card.passed) and self:title(card) or 'No answer. Try again'
            self.dirty = true
        end
        -- Pointing at an item holds it on screen while you decide.
        if not (card.kind == 'pool' and over) and not (self.press and self.press.card == card) then
            card.left = card.left - step
            if card.left <= 0 then self:remove(i) end
        end
    end
    if #self.cards == 0 then self:hide(); return end
    if self.dirty then self:draw(); return end
    for _, card in ipairs(self.cards) do
        self.view:image_width(card.line, card.line_w * card.left / card.total, card.line_h)
    end
end

function Loot:hit(x, y)
    if not self.visible then return end
    for _, card in ipairs(self.cards) do
        if card.top and inside(x, y, card.x, card.top, self.area.w, card.h) then
            local p = card.pass
            if card.kind ~= 'pool' then return card end
            return card, p and inside(x, y, p.x, p.y, p.w, p.h) and 'pass' or 'lot'
        end
    end
end

-- Press and let go on the same card to lot or pass. Moving first drags the stack instead.
function Loot:mouse(kind, x, y, blocked)
    if kind == 0 then self.mx, self.my = x, y end
    if kind == 1 then self.press = nil end
    local press = self.press
    if press then
        if kind == 0 then
            if not press.drag and math.abs(x - press.x) + math.abs(y - press.y) > 5 then press.drag = true end
            if press.drag then
                press.left, press.top = self.overlay:clamp_parser_position(x - press.dx, y - press.dy, self.area)
                self.dirty = true
            end
            return true
        elseif kind == 2 then
            self.press = nil
            if press.drag then
                self:save(press.left, press.top)
            else
                local card, part = self:hit(x, y)
                if card and card == press.card and part and part == press.part then self:act(card, part) end
            end
            return true
        end
        return
    end
    if blocked or kind ~= 1 then return end
    local card, part = self:hit(x, y)
    if not card then return end
    if self.time - (card.placed or self.time) < STEADY then part = nil end
    self.press = {card=card, part=part, x=x, y=y, dx=x - self.area.x, dy=y - self.area.y,
        left=self.area.x, top=self.area.y}
    return true
end

function Loot:save(x, y)
    local player = self.ffxi.get_player()
    if not player then return end
    self.overlay:save_spot('loot', player.name, x, y)
    self.overlay.positions.loot, self.dirty = nil, true
end

function Loot:reset_spot()
    local info = self.api.get_windower_settings and self.api.get_windower_settings() or {}
    self:save((info.ui_x_res or 1920) - math.floor(WIDTH * self:scale()) - 60, 170)
end

function Loot:layout_item()
    local x, y, w, h = self:place(3)
    if x then return {id='nexus.loot', label='Loot pop-ups', x=x, y=y, w=w, h=h, stat_kind='loot'} end
end

function Loot:clear()
    self.cards, self.pool, self.last_gil = {}, {}, nil
    self:hide()
end

function Loot:destroy()
    self:clear()
    if self.view then self.view:destroy() end
    self.view = nil
end

return Loot
