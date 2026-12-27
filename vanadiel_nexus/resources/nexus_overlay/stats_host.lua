-- Game lifecycle for the two optional screen-side views. Read engines are created after a view loads.
local Host = {}
Host.__index = Host

local files = {stats='stats_view', bags='bag_view'}
local labels = {stats='Stats', bags='Bags'}
local default_y = {stats=360, bags=490}
local sources = {
    acc_main='game', acc_sub='game', acc_ranged='game', att_main='game', att_sub='game', att_ranged='game',
    defense='game', evasion='game', haste_total='est', haste_magic='est', haste_ja='est',
    dw_needed='est', tp_per_hit='est', hits_to_ws='est',
}
local caps = {
    double_attack=100, triple_attack=100, quad_attack=100, crit_rate=100, crit_damage=100, subtle_blow=50,
    haste_total=80, haste_gear=25, haste_magic=43.75, haste_ja=25, snapshot=70,
    dt=50, pdt=50, mdt=50, bdt=50, magic_burst=40, fast_cast=80, quick_cast=10,
    cure_potency=50, spell_interruption=102,
}
local defaults = {
    melee={'acc_main','att_main','haste_total','store_tp','tp_per_hit','hits_to_ws'},
    tank={'defense','evasion','dt','pdt','mdt','enmity'},
    mage={'magic_accuracy','magic_attack','fast_cast','cure_potency','refresh','magic_burst'},
    ranged={'acc_ranged','att_ranged','snapshot','rapid_shot','store_tp','ws_damage'},
    pet={'pet_acc','pet_att','pet_haste','pet_dt','pet_regen','dt'},
    dual={'acc_main','acc_sub','haste_total','dw_needed','store_tp','hits_to_ws'},
}
local role = {PLD='tank', RUN='tank', WHM='mage', BLM='mage', RDM='mage', BRD='mage', SCH='mage', GEO='mage',
    RNG='ranged', COR='ranged', BST='pet', PUP='pet', SMN='pet', DRG='pet', NIN='dual', DNC='dual', THF='dual'}

local function fallback(kind, job)
    local opts = {theme='global', font='Segoe UI', scale=100, see_through=0, box=false}
    if kind == 'stats' then
        opts.style, opts.labels, opts.columns, opts.rows, opts.cells = 'plain', 'short', 2, 3, {}
        for i, id in ipairs(defaults[role[job] or 'melee']) do
            opts.cells[i] = {id=id, col=(i-1)%2+1, row=math.floor((i-1)/2)+1}
        end
    else
        opts.layout, opts.show, opts.orange, opts.red, opts.gil, opts.hidden = 'row', 'both', 10, 0, true, {}
    end
    return opts
end

function Host.new(overlay, options, windower_api, augments)
    return setmetatable({hide_in_menus={stats=false, bags=false, loot=true},
        overlay=overlay, options=options, api=windower_api, augments=augments,
        views={}, local_on={}, incoming_options={}, missing={}, cfg={}, drawn={}, next_frame=0}, Host)
end

function Host:enabled(kind)
    if self.local_on[kind] ~= nil then return self.local_on[kind] end
    local cfg = self.incoming_options[kind]
    return cfg and cfg.enabled or false
end

local loot_fallback = {pool=true, got=true, gil=true, crystals=true, seconds=15, theme='global', font='Segoe UI',
    scale=85, see_through=0}

-- The loot pop-ups keep their own cards, clicks and place. They exist only while they are on.
function Host:ready_loot()
    if not self:enabled('loot') then return end
    if not self.loot and not self.missing.loot then
        local loader = loadfile(self.overlay.root .. 'loot_popups.lua')
        if not loader then self.missing.loot = true; return end
        self.loot = loader().new(self.overlay, self.api)
        self.loot:configure(self.incoming_options.loot or loot_fallback)
    end
    return self.loot
end

function Host:drop(kind)
    if kind == 'loot' then
        if self.loot then self.loot:destroy() end
        self.loot = nil
        return
    end
    if self.views[kind] then self.views[kind]:destroy() end
    self.views[kind], self.cfg[kind], self.drawn[kind] = nil, nil, nil
    if self.drag and self.drag.kind == kind then self.drag = nil end
    if kind == 'stats' then self.gear, self.game, self.estimate = nil, nil, nil else self.bags = nil end
end

function Host:hide()
    self.drag = nil
    if self.loot then self.loot:hide() end
    for _, view in pairs(self.views) do
        if view.visible then view:hide() end
    end
end

function Host:reset_context(logout, job_changed)
    self:hide()
    self.next_frame = 0
    if logout then
        self:drop('stats')
        self:drop('bags')
        self:drop('loot')
        self.local_on, self.incoming_options, self.player = {}, {}, nil
        self.options.stat_overlay_wire = nil
    else
        if self.loot and not job_changed then self.loot:clear() end
        if self.bags then self.bags:reset() end
        if self.gear then self.gear:invalidate() end
        if self.game then
            self.game:reset_context(job_changed)
        end
        if self.estimate then
            if job_changed then
                self.estimate:reset()
            else
                self.estimate:zone()
            end
        end
    end
end

function Host:configure(kind, opts)
    if kind == 'menus' then self.hide_in_menus = opts; return end
    local previous = self.incoming_options[kind]
    if previous and previous.enabled ~= opts.enabled then self.local_on[kind] = nil end
    self.incoming_options[kind], self.cfg[kind], self.next_frame = opts, nil, 0
    if not self:enabled(kind) then self:drop(kind) end
    if kind == 'loot' and self:ready_loot() then self.loot:configure(opts) end
end

function Host:reset_buff_casters()
    if self.estimate and self.casters then self.estimate:configure(nil) end
    self.caster_wire, self.casters = nil, nil
end

function Host:receive_buff_casters(revision, index, count, fragment)
    if not self.caster_wire then
        local loader = loadfile(self.overlay.root .. 'buff_caster_wire.lua')
        if not loader then return end
        self.caster_wire = loader().new()
    end
    local changed, casters = self.caster_wire:receive(revision, index, count, fragment)
    if changed then
        self.casters, self.next_frame = casters, 0
        if self.estimate then self.estimate:configure(casters) end
    end
end

function Host:options_for(kind, player)
    local theme, cached = self.overlay.settings.theme, self.cfg[kind]
    if cached and cached.global_theme == theme and cached.main_job == player.main_job then return cached end
    local incoming = self.incoming_options[kind]
    if kind == 'stats' and incoming and incoming.job ~= '*' and incoming.job ~= player.main_job then incoming = nil end
    local opts = {}
    for key, value in pairs(incoming or fallback(kind, player.main_job)) do opts[key] = value end
    opts.global_theme, opts.main_job = theme, player.main_job
    -- The host decides what is on: //vn stats on also works while the app has the overlay off.
    opts.enabled, opts.draggable = true, true
    self.cfg[kind] = opts
    if kind == 'stats' and self.game then self.game:configure(opts.cells) end
    return opts
end

function Host:ensure(kind, player)
    if self.views[kind] or self.missing[kind] then return self.views[kind] end
    local root = self.overlay.root
    local ok, view = pcall(function()
        local loader = assert(loadfile(root .. files[kind] .. '.lua'))
        return loader().new({root=root, pieces=self.overlay.pieces, themes=self.overlay.themes,
            materials=self.overlay.bar_materials, clock=self.overlay.clock})
    end)
    if not ok or not view then self.missing[kind] = true; return end
    self.views[kind] = view
    view:set_position(self.overlay:position(kind, player, self.overlay.clock(), 0, 0, default_y[kind], 24))
    if kind == 'stats' then
        local Gear = assert(loadfile(root .. 'gear_stats.lua'))()
        local Game = assert(loadfile(root .. 'game_stats.lua'))()
        local Estimate = assert(loadfile(root .. 'buff_estimates.lua'))()
        local data = assert(loadfile(root .. 'buff_estimate_data.lua'))()
        local path = self.api.windower_path and self.api.windower_path .. 'res/item_descriptions.lua'
        local bonuses = assert(loadfile(root .. 'gear_bonus_data.lua'))()
        self.gear = Gear.new(self.api.ffxi, self.overlay.res, self.augments, path, bonuses)
        self.game = Game.new(self.overlay.clock, function(command)
            if self.api.chat and self.api.chat.input then
                self.api.chat.input(command)
            else
                self.api.send_command('input ' .. command)
            end
        end)
        self.estimate = Estimate.new(data, self.api.ffxi)
        if self.casters then self.estimate:configure(self.casters) end
        self.cfg.stats = nil
    else
        local Bags = assert(loadfile(root .. 'bag_state.lua'))()
        self.bags = Bags.new(self.api.ffxi, self.overlay.clock)
    end
    return view
end

local function gear_value(gear, id, cap)
    if not gear.complete then return nil, cap end
    local set = gear.values
    local value = set[id] or 0
    if id == 'pdt' or id == 'mdt' or id == 'bdt' then
        value = math.max(-50, value + (set.dt or 0))
        if (set[id .. '_ii'] or 0) < 0 then value, cap = value + set[id .. '_ii'], 87.5 end
    elseif id == 'magic_burst' and (set.magic_burst_ii or 0) > 0 then
        -- The first bucket caps at 40%; there is no documented cap for Magic Burst Damage II.
        value, cap = math.min(cap, value) + set.magic_burst_ii, nil
    elseif id == 'cure_potency' and (set.cure_potency_ii or 0) > 0 then
        value, cap = math.min(cap, value) + math.min(30, set.cure_potency_ii), cap + 30
    end
    return value, cap
end

function Host:stat_snapshot(player, opts, busy)
    local gear = self.gear:read() or {partial=true, complete=false, values={}, slots={}}
    if self.estimate:sync(player.buffs, self.overlay.clock(), player) then self.game:changed() end
    if not busy then self.game:tick(player) end
    local est, partial, estimated_caps = self.estimate:read(player, gear)
    local snapshot = {job=player.main_job, sub=player.sub_job, stats={}, partial=partial or gear.partial}
    for _, cell in ipairs(opts.cells) do
        local id = cell.id
        local source, cap, value = sources[id] or 'gear', caps[id]
        if source == 'game' then
            value = self.game.values[id]
        elseif source == 'est' then
            value = est[id]
        else
            value, cap = gear_value(gear, id, cap)
        end
        local signed = id == 'dt' or id == 'pdt' or id == 'mdt' or id == 'bdt' or id == 'spell_interruption'
        local capped = false
        if value and cap then
            if source == 'est' then
                capped = estimated_caps[id] == true
            elseif signed and value <= -cap then
                value, capped = -cap, true
            elseif not signed and value >= cap then
                value, capped = cap, true
            end
            if (id == 'pdt' or id == 'mdt' or id == 'bdt') and value == -cap then capped = true end
        end
        snapshot.stats[id] = {value=value, cap=cap, source=source, capped=capped}
    end
    return snapshot
end

function Host:draw(kind, view, snapshot, opts, force)
    opts.force = force
    if view:update(snapshot, opts) then
        local area = view:bounds()
        if area then view:set_position(self.overlay:clamp_parser_position(area.x, area.y, area)) end
    end
    opts.force = nil
    self.drawn[kind] = {snapshot, opts}
end

-- A new text can only be measured once it has been drawn, so finish placing it on the next draws.
function Host:settle()
    for kind, view in pairs(self.views) do
        local drawn = self.drawn[kind]
        if drawn and view.visible and view.view and view.view.restless then
            self:draw(kind, view, drawn[1], drawn[2], true)
        end
    end
end

function Host:frame(layout, inventory_ready)
    if self.loot and (#self.loot.cards > 0 or self.loot.visible) then
        self.loot:frame(function()
            local info = self.api.ffxi.get_info()
            return self.overlay.hidden or layout or not info or not info.logged_in
                or (info.menu_open and self.hide_in_menus.loot)
        end)
    end
    if not self:enabled('stats') and not self:enabled('bags') then return end
    local info = self.api.ffxi.get_info()
    if self.overlay.hidden or layout or not info or not info.logged_in then
        self:hide()
        return
    end
    for kind, view in pairs(self.views) do
        if info.menu_open and self.hide_in_menus[kind] and view.visible then
            view:hide()
            if self.drag and self.drag.kind == kind then self.drag = nil end
        end
    end
    local now = self.overlay.clock()
    if now < self.next_frame then self:settle(); return end
    self.next_frame = now + 0.25
    local player = self.api.ffxi.get_player()
    if not player then self:hide(); return end
    if self.player and self.player.name ~= player.name then self:reset_context(true); return end
    self.player = player
    -- Engaging opens a menu, so the numbers are still asked for in a fight. Not in other menus or with NPCs.
    local busy = info.chat_open or (info.menu_open and player.status ~= 1)
    for _, kind in ipairs({'stats','bags'}) do
        if self:enabled(kind) and not (info.menu_open and self.hide_in_menus[kind]) then
            local view = self:ensure(kind, player)
            if view then
                local opts = self:options_for(kind, player)
                local snapshot
                if kind == 'stats' then
                    if inventory_ready then snapshot = self:stat_snapshot(player, opts, busy) end
                elseif inventory_ready then
                    snapshot = self.bags:read(opts)
                end
                if snapshot then
                    self:draw(kind, view, snapshot, opts, not view.visible)
                elseif view.visible then
                    view:hide()
                end
            end
        end
    end
end

function Host:move(kind, x, y, size, save)
    if kind == 'loot' then
        if self.loot and save then self.loot:save(self.overlay:clamp_parser_position(x, y, size)) end
        return
    end
    local view = self.views[kind]
    if not view or not self.player then return end
    x, y = self.overlay:clamp_parser_position(x, y, size)
    view:set_position(x, y)
    if save then self.overlay:save_spot(kind, self.player.name, x, y) end
end

function Host:command(kind, intent)
    if kind == 'loot' and (intent == 'show' or intent == 'reset') then
        if not self:ready_loot() then return 'off' end
        if intent == 'reset' then self.loot:reset_spot(); return true end
        return self.loot:show_pool() > 0 or 'empty'
    end
    if intent == 'reset' then
        local player = self.api.ffxi.get_player()
        if not player or not player.name then return end
        local view = self.views[kind]
        if view then
            self:move(kind, 24, default_y[kind], view:layout_bounds(self:options_for(kind, player)), true)
        else
            self.overlay:save_spot(kind, player.name, 24, default_y[kind])
        end
        self.overlay.positions[kind] = nil
    elseif intent == 'on' or intent == 'off' or intent == 'toggle' then
        self.local_on[kind] = intent == 'on' or (intent == 'toggle' and not self:enabled(kind))
        self.next_frame = 0
        if not self:enabled(kind) then self:drop(kind) elseif kind == 'loot' then self:ready_loot() end
    else
        return false
    end
    return true
end

function Host:layout_items(items)
    if self.loot then items[#items + 1] = self.loot:layout_item() end
    if not self.player then return end
    for _, kind in ipairs({'stats','bags'}) do
        local view = self.views[kind]
        if view and self:enabled(kind) then
            local area = view:layout_bounds(self:options_for(kind, self.player))
            local x, y = view:get_position()
            items[#items + 1] = {id='nexus.' .. kind, label=labels[kind], x=x, y=y, w=area.w, h=area.h, stat_kind=kind}
        end
    end
end

function Host:mouse(kind, x, y, blocked)
    if self.loot and not self.drag and self.loot:mouse(kind, x, y, blocked) then return true end
    if kind == 1 then self.drag = nil end
    local drag = self.drag
    if drag then
        if kind == 0 then
            self:move(drag.kind, x - drag.dx, y - drag.dy, drag.area, false)
            drag.moved = true
        elseif kind == 2 then
            local px, py = self.views[drag.kind]:get_position()
            if drag.moved then self:move(drag.kind, px, py, drag.area, true) end
            self.drag = nil
        end
        return kind == 0 or kind == 2
    end
    if blocked or kind ~= 1 or self.overlay.drag or self.overlay.parser_drag then return end
    for _, id in ipairs({'bags','stats'}) do
        local view = self.views[id]
        local area = view and view.visible and view:bounds()
        if area and x >= area.x and x < area.x + area.w and y >= area.y and y < area.y + area.h then
            self.drag = {kind=id, area=area, dx=x-area.x, dy=y-area.y}
            return true
        end
    end
end

function Host:inventory()
    if self.bags then self.bags:invalidate() end
end

function Host:buff_change()
    if self.game then self.game:changed() end
end

function Host:incoming(id, data, blocked, get_action)
    if self.loot then self.loot:incoming(id, data) end
    if id >= 0x01C and id <= 0x020 and not blocked then self:inventory() end
    if not self.game or type(data) ~= 'string' then return end
    if (id == 0x00A or id == 0x00B) and not blocked then
        self:reset_context(false)
    elseif id == 0x050 and not blocked then
        self.gear:invalidate()
        self.game:changed()
    elseif id == 0x028 and not blocked and self.api.packets and self.api.packets.parse_action and self.player then
        local action
        if get_action then action = get_action() else action = self.api.packets.parse_action(data) end
        if action then
            local player = self.player
            if self.casters and action.actor_id == player.id and action.category == 4 then
                player = self.api.ffxi.get_player() or player
            end
            self.estimate:action(action, player.id, player, self.casters and self.overlay.clock() or nil)
        end
    elseif id == 0x029 or id == 0x061 then
        return self.game:incoming(id, data, self.player, false, blocked)
    end
end

return Host
