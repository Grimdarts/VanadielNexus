_addon.name = 'VanadielNexus'
_addon.author = 'Grimdarts'
_addon.version = '1.24.12'
_addon.commands = {'vn', 'vanadielnexus', 'nexus'}

local socket = require('socket')
local res = require('resources')
local ok_ext, extdata = pcall(require, 'extdata')
local overlay, small_addons
if windower.addon_path then
    local tools_loader = loadfile(windower.addon_path .. 'nexus_overlay/small_addons.lua')
    if tools_loader then small_addons = tools_loader().new(windower.addon_path, socket.gettime) end
    local loader = loadfile(windower.addon_path .. 'nexus_overlay/overlays.lua')
    if loader then
        local ok, result = pcall(function() return loader().new(windower.addon_path, res, socket.gettime) end)
        if ok then
            overlay = result
            overlay.small_addons = small_addons
        else
            windower.add_to_chat(167, '[Nexus] Overlay files could not load. Check Setup in the app.')
        end
    end
end

local UDP_HOST = '127.0.0.1'
local UDP_SEND_PORT = 5017   -- Python overlay listener
-- 1.7.0: each Windower instance binds its own OS-assigned port (up to six boxes on one PC) and
-- reports it as "listen_port", so the app answers each character on its own port.
local UDP_LISTEN_PORT = 0
local HEARTBEAT_SECONDS = 10

local udp_out = socket.udp()
local udp_in = socket.udp()
local listen_port = nil
pcall(function()
    udp_in:setsockname(UDP_HOST, UDP_LISTEN_PORT)
    udp_in:settimeout(0)
end)
pcall(function()
    local _, port = udp_in:getsockname()
    port = tonumber(port)
    if port and port >= 1024 and port <= 65535 and port == math.floor(port) then listen_port = port end
end)

local function port_field()
    return listen_port and string.format(',"listen_port":%d', listen_port) or ''
end

local BAG_DEFS = {
    {id = 0,  name = 'Inventory'},
    {id = 1,  name = 'Mog Safe 1'},
    {id = 2,  name = 'Mog Storage'},
    {id = 4,  name = 'Mog Locker'},
    {id = 5,  name = 'Mog Satchel'},
    {id = 6,  name = 'Mog Sack'},
    {id = 7,  name = 'Mog Case'},
    {id = 8,  name = 'Wardrobe 1'},
    {id = 9,  name = 'Mog Safe 2'},
    {id = 10, name = 'Wardrobe 2'},
    {id = 11, name = 'Wardrobe 3'},
    {id = 12, name = 'Wardrobe 4'},
    {id = 13, name = 'Wardrobe 5'},
    {id = 14, name = 'Wardrobe 6'},
    {id = 15, name = 'Wardrobe 7'},
    {id = 16, name = 'Wardrobe 8'},
    {id = 17, name = 'Recycle'}
}

local SLOT_NAMES = {
    [0] = 'main', [1] = 'sub', [2] = 'range', [3] = 'ammo',
    [4] = 'head', [5] = 'body', [6] = 'hands', [7] = 'legs',
    [8] = 'feet', [9] = 'neck', [10] = 'waist', [11] = 'left_ear',
    [12] = 'right_ear', [13] = 'left_ring', [14] = 'right_ring', [15] = 'back'
}

local function json_escape(s)
    if s == nil then return '' end
    s = tostring(s)
    s = s:gsub('\\', '\\\\'):gsub('"', '\\"'):gsub('\n', '\\n'):gsub('\r', '\\r'):gsub('\t', '\\t')
    return (s:gsub('[%z\1-\31]', function(c)
        return string.format('\\u%04x', c:byte())
    end))
end

local function decode_augments(item_tbl)
    if not ok_ext or not extdata or not item_tbl or not item_tbl.extdata then
        return ''
    end
    local ok, dec = pcall(extdata.decode, item_tbl)
    if not ok or not dec then return '' end
    local parts = {}
    if dec.rank then
        table.insert(parts, 'Rank ' .. tostring(dec.rank))
    end
    if type(dec.augments) == 'table' then
        for _, aug in ipairs(dec.augments) do
            if aug and aug ~= 'none' and aug ~= '' then
                table.insert(parts, tostring(aug))
            end
        end
    end
    return table.concat(parts, ', '), parts, dec
end

if overlay and small_addons then
    local loader = loadfile(windower.addon_path .. 'nexus_overlay/stats_host.lua')
    if loader then overlay.stats_host = loader().new(overlay, small_addons, windower, decode_augments) end
end

local function jse_neck_fields(data, tier)
    -- Windower augment system 4. The low two bits of the little-endian
    -- word in bytes 5-6 are the path; JSE necks only use path A.
    if type(data) ~= 'string' or #data ~= 24 then return ',"jse_neck":{}' end
    local kind, flags = data:byte(1, 2)
    local low, high, rank_byte = data:byte(5, 7)
    local rank = math.floor(rank_byte % 128 / 4)
    if (kind ~= 2 and kind ~= 3) or flags ~= 0x83 or low % 4 ~= 0
        or rank < 1 or rank > 15 + 5 * tier then return ',"jse_neck":{}' end
    -- The research records +0x28 for a 10 RP Heroism Crystal and a reset
    -- at rank-up. After removing the path bits, this is RP earned at this rank.
    local rp_earned = math.floor((low + high * 256) / 4)
    return string.format(',"jse_neck":{"path":"A","rank":%d,"rp_earned":%d}', rank, rp_earned)
end

local function jse_inventory_fields(item, augment_lines)
    -- All 132 IDs are contiguous: three necks, then three earrings per job.
    if item.id < 25417 or item.id > 25548 then return '' end
    local slot = (item.id - 25417) % 6
    if slot < 3 then return jse_neck_fields(item.extdata, slot) end
    local escaped = {}
    for _, line in ipairs(augment_lines or {}) do
        escaped[#escaped + 1] = '"' .. json_escape(line) .. '"'
    end
    return ',"jse_earring_augments":[' .. table.concat(escaped, ',') .. ']'
end

local function classify_resource_item(res_item)
    if not res_item then return 'General' end
    local cat = tostring(res_item.category or '')
    local slots = res_item.slots
    if cat == 'Weapon' then
        if slots and (slots[2] or slots[3]) and not slots[0] then
            return 'Ranged & Ammo'
        end
        return 'Weapons'
    elseif cat == 'Armor' then
        if slots then
            if slots[1] then return 'Shields, Grips & Straps' end
            if slots[4] or slots[9] then return 'Head & Neck' end
            if slots[5] or slots[6] then return 'Body & Hands' end
            if slots[7] or slots[8] or slots[10] then return 'Legs, Feet & Waist' end
            if slots[11] or slots[12] or slots[13] or slots[14] or slots[15] then return 'Rings, Ears & Back' end
        end
        return 'Armor'
    elseif cat == 'Usable' then
        return 'Consumables & Medicines'
    end
    return 'General / Materials'
end

-- Storage slips hold their items as bits in the slip's extdata; bit n is the
-- slip's nth item in res.slips (same decoding as Windower libs/slips.lua).
local slips_by_item
local function slip_defs()
    if slips_by_item then return slips_by_item end
    slips_by_item = {}
    local ok, slip_res = pcall(function() return res.slips end)
    if ok and type(slip_res) == 'table' then
        for _, slip in pairs(slip_res) do
            if type(slip) == 'table' and type(slip.item_id) == 'number' and type(slip.items) == 'table' then
                slips_by_item[slip.item_id] = slip
            end
        end
    end
    return slips_by_item
end

local function add_slip_items(found_slips, char_name, inv_list, mat_counts)
    local defs = slip_defs()
    for slip_id, itm in pairs(found_slips) do
        local slip = defs[slip_id]
        local ext = itm.extdata
        if slip and type(ext) == 'string' then
            local slip_name = slip.en or ('Storage Slip ' .. tostring(slip.id))
            for byte_index = 1, #ext do
                local byte = ext:byte(byte_index)
                for bit = 0, 7 do
                    if math.floor(byte / 2 ^ bit) % 2 == 1 then
                        local stored_id = slip.items[(byte_index - 1) * 8 + bit + 1]
                        local r_item = stored_id and stored_id > 0 and res.items[stored_id]
                        if r_item and r_item.en and r_item.en ~= '' then
                            table.insert(inv_list, {
                                name = r_item.en,
                                count = 1,
                                character = char_name,
                                bag = slip_name,
                                augments = '',
                                category = classify_resource_item(r_item),
                                item_id = stored_id
                            })
                            mat_counts[r_item.en] = (mat_counts[r_item.en] or 0) + 1
                        end
                    end
                end
            end
        end
    end
end

-- Like Windower findAll, an already logged-in load may use the current cache.
-- Zone packets invalidate it; 0x01D commits temporary items after its callback.
local inventory_ready = windower.ffxi.get_info().logged_in == true
local inventory_commit_pending = false

-- I25: a move cut off by a zone can leave a stale slot in Windower's bag view that the
-- server never clears, so the same copy shows in two places. Track the item slots the
-- server itself sent since the last zone. After the full zone load (0x01D flag 1), a
-- slot the server never sent is hidden from scans, but only in a bag the server did
-- send and only when the same item sits in a slot the server did confirm.
local server_slots, server_loaded = {}, false
local zone_ready_at, bags_loaded_at
local BAGS_SETTLING = 'Your bags are still loading after the zone. Try again in a moment.'
local SETTLE_SECONDS = 8

local function u32(data, offset)
    local a, b, c, d = data:byte(offset + 1, offset + 4)
    if not d then return nil end
    return a + 256 * b + 65536 * c + 16777216 * d
end

local function u16(data, offset)
    local a, b = data:byte(offset + 1, offset + 2)
    if not b then return nil end
    return a + 256 * b
end

local function record_item_packet(id, data)
    if type(data) ~= 'string' then return end
    local count, item, bag, index
    if id == 0x01E then
        count, bag, index = u32(data, 4), data:byte(9), data:byte(10)
        if count ~= 0 then return end
    elseif id == 0x01F then
        count, item, bag, index = u32(data, 4), u16(data, 8), data:byte(11), data:byte(12)
    else
        count, item, bag, index = u32(data, 4), u16(data, 12), data:byte(15), data:byte(16)
    end
    if not count or not bag or not index then return end
    server_slots[bag] = server_slots[bag] or {}
    server_slots[bag][index] = (count > 0 and item and item > 0) and item or false
end

local function server_confirms(item_id)
    for _, slots in pairs(server_slots) do
        for _, seen in pairs(slots) do
            if seen == item_id then return true end
        end
    end
    return false
end

local function ghost_slot(bag, index, item_id)
    local seen = server_loaded and server_slots[bag]
    if not seen or not next(seen) or seen[index] then return false end
    return server_confirms(item_id)
end

local function bags_settling(at)
    if not zone_ready_at or not at then return false end
    return at - math.max(zone_ready_at, bags_loaded_at or 0) < SETTLE_SECONDS
end

local function move_ext(item)
    if type(item.extdata) ~= 'string' then return nil end
    return (item.extdata:gsub('.', function(byte) return string.format('%02x', byte:byte()) end))
end

local mog_bag_ids = {1, 2, 4, 9}
local last_mog_access
local move_zone = 0

local function get_bag_info(id)
    local ok, info = pcall(windower.ffxi.get_bag_info, id)
    if ok and type(info) == 'table' then return info end
end

local function mog_bags_open()
    for _, id in ipairs(mog_bag_ids) do
        local info = get_bag_info(id)
        if info and info.enabled == true then return true end
    end
    return false
end

local function scan_all_bags()
    if not inventory_ready then return nil end
    -- get_items() uses named keys, not numeric bag IDs (Windower Lua API).
    local items_data = windower.ffxi.get_items()
    local bag_cache, move_capacity, equipped_slots = {}, {}, {}
    local player = windower.ffxi.get_player()
    local char_name = (player and player.name) or 'Main'
    local inv_list = {}
    local equipped_list = {}
    local mat_counts = {}
    local found_slips = {}

    if not items_data then
        return nil
    end

    local eq_tbl = items_data.equipment
    if type(eq_tbl) == 'table' then
        for _, slot in pairs(SLOT_NAMES) do
            local bag, index = eq_tbl[slot .. '_bag'], eq_tbl[slot]
            if bag and index and index > 0 then
                equipped_slots[bag .. ':' .. index] = true
            end
        end
    end

    for _, bdef in ipairs(BAG_DEFS) do
        local ok, bag_tbl = pcall(windower.ffxi.get_items, bdef.id)
        -- Never turn an API failure into an authoritative empty snapshot.
        if not ok or type(bag_tbl) ~= 'table' then return nil end
        bag_cache[bdef.id] = bag_tbl
        local occupied = 0
        if type(bag_tbl) == 'table' then
            for idx, itm in pairs(bag_tbl) do
                if type(idx) == 'number' then
                    if type(itm) ~= 'table' or type(itm.id) ~= 'number' or itm.id < 0
                        or itm.id % 1 ~= 0 or type(itm.count) ~= 'number'
                        or itm.count < 0 or itm.count % 1 ~= 0
                        or (itm.id > 0 and itm.count == 0)
                        or (itm.id == 0 and itm.count ~= 0) then return nil end
                end
                if type(idx) == 'number' and type(itm) == 'table' and itm.id and itm.id > 0 and itm.count and itm.count > 0
                    and ghost_slot(bdef.id, idx, itm.id) then
                    -- Still counted as occupied: Windower's own count includes it.
                    occupied = occupied + 1
                elseif type(idx) == 'number' and type(itm) == 'table' and itm.id and itm.id > 0 and itm.count and itm.count > 0 then
                    occupied = occupied + 1
                    local r_item = res.items[itm.id]
                    if not r_item or not r_item.en or r_item.en == '' then return nil end
                    if r_item and r_item.en then
                        local iname = r_item.en
                        local aug_str, aug_lines = decode_augments(itm)
                        local icat = classify_resource_item(r_item)
                        table.insert(inv_list, {
                            name = iname,
                            count = itm.count,
                            character = char_name,
                            bag = bdef.name,
                            augments = aug_str,
                            category = icat,
                            item_id = itm.id,
                            jse_fields = jse_inventory_fields(itm, aug_lines),
                            move_copy = bdef.id ~= 17 and move_ext(itm) or nil,
                            move_stack = bdef.id ~= 17 and r_item.stack or nil,
                            move_gear = r_item.slots and next(r_item.slots) ~= nil or false,
                            move_equipped = equipped_slots[bdef.id .. ':' .. idx] == true or itm.status == 5,
                            move_bazaar = (itm.bazaar or 0) > 0,
                            move_busy = itm.status ~= 0
                        })
                        mat_counts[iname] = (mat_counts[iname] or 0) + itm.count
                    end
                    -- A slip in the recycle bin no longer stores anything.
                    if bdef.id ~= 17 and not found_slips[itm.id] and slip_defs()[itm.id] then
                        found_slips[itm.id] = itm
                    end
                end
            end
        end
        -- count is occupied slots, not the sum of item stack quantities.
        if bag_tbl.count ~= nil and (type(bag_tbl.count) ~= 'number'
            or bag_tbl.count ~= occupied) then return nil end
        if bag_tbl.max ~= nil and (type(bag_tbl.max) ~= 'number'
            or bag_tbl.max < occupied or bag_tbl.max < 0
            or bag_tbl.max % 1 ~= 0) then return nil end
        local info = get_bag_info(bdef.id)
        if bdef.id ~= 17 and info and type(info.max) == 'number' and info.max >= occupied then
            move_capacity[#move_capacity + 1] = string.format(
                '"%d":{"max":%d,"free":%d,"enabled":%s}', bdef.id, info.max,
                info.max - occupied, tostring(info.enabled == true))
        end
    end
    add_slip_items(found_slips, char_name, inv_list, mat_counts)

    if type(eq_tbl) == 'table' then
        for slot_id = 0, 15 do
            local sname = SLOT_NAMES[slot_id]
            local inv_idx = eq_tbl[sname]
            local bag_id = eq_tbl[sname .. '_bag']
            if inv_idx and inv_idx > 0 and bag_id ~= nil and bag_cache[bag_id] then
                local itm = bag_cache[bag_id][inv_idx]
                if type(itm) == 'table' and itm.id and itm.id > 0 then
                    local r_item = res.items[itm.id]
                    if r_item and r_item.en then
                        table.insert(equipped_list, {
                            slot = sname,
                            name = r_item.en,
                            augments = decode_augments(itm)
                        })
                    end
                end
            end
        end
    end

    return inv_list, equipped_list, mat_counts, move_capacity
end

-- Nonce combines independent per-load VM/socket identity and high-resolution
-- clocks; it is an ordering namespace, not a security credential.
local function new_session_id()
    return string.format('%.6f-%.6f-%s-%s', socket.gettime(), os.clock(), tostring({}), tostring(udp_out))
end
local session_id = new_session_id()
local update_sequence = 0
local last_move_id = 0
local move_needs_scan = false
local bridge_challenge = ''
local function send_snapshot(payload, sequence, kind)
    -- Stay below the UDP maximum even with the JSON envelope. Hex encoding
    -- permits splitting arbitrary UTF-8 bytes without corrupting item names.
    local chunk_bytes = 10000
    local total = math.ceil(#payload / chunk_bytes)
    if #payload > 2097152 or total > 256 then return end
    local stamp = socket.gettime()
    local scan_id = tostring(sequence)
    for index = 0, total - 1 do
        local fragment = payload:sub(index * chunk_bytes + 1, (index + 1) * chunk_bytes)
        local hex = fragment:gsub('.', function(c) return string.format('%02x', c:byte()) end)
        local packet = string.format(
            '{"type":"%s","session_id":"%s","challenge":"%s","update_seq":%d%s,"scan_id":"%s","scan_time":%.6f,"index":%d,"total":%d,"data":"%s"}',
            kind or 'SNAPSHOT_CHUNK', json_escape(session_id), bridge_challenge, sequence,
            port_field(), scan_id, stamp, index, total, hex)
        local ok, sent = pcall(function() return udp_out:sendto(packet, UDP_HOST, UDP_SEND_PORT) end)
        if not ok or not sent then return end
    end
    return true
end

local function build_and_send_state(include_bags, scan_token)
    local p = windower.ffxi.get_player()
    local info = windower.ffxi.get_info()
    if not p then return end

    local zone_name = 'Unknown'
    if info and info.zone and res.zones[info.zone] then
        zone_name = res.zones[info.zone].en
    end

    local inv_json = '[]'
    local eq_json = '[]'
    local mat_json = '{}'

    local inv_list, eq_list, mat_counts, move_capacity
    if include_bags then
        inv_list, eq_list, mat_counts, move_capacity = scan_all_bags()
        include_bags = inv_list ~= nil
    end
    if include_bags then
        local inv_parts = {}
        for _, it in ipairs(inv_list) do
            local move_fields = ''
            if type(it.move_stack) == 'number' then
                move_fields = string.format(
                    ',"move_copy":"%s","move_stack":%d,"move_gear":%s,"move_equipped":%s,"move_bazaar":%s,"move_busy":%s',
                    it.move_stack > 1 and '-' or (it.move_copy or ''), it.move_stack,
                    tostring(it.move_gear), tostring(it.move_equipped), tostring(it.move_bazaar), tostring(it.move_busy))
            end
            table.insert(inv_parts, string.format(
                '{"name":"%s","count":%d,"character":"%s","bag":"%s","augments":"%s","category":"%s","item_id":%d%s%s}',
                json_escape(it.name), it.count, json_escape(it.character),
                json_escape(it.bag), json_escape(it.augments),
                json_escape(it.category), it.item_id or 0, move_fields, it.jse_fields or ''
            ))
        end
        inv_json = '[' .. table.concat(inv_parts, ',') .. ']'

        local eq_parts = {}
        for _, eq in ipairs(eq_list) do
            table.insert(eq_parts, string.format(
                '{"slot":"%s","name":"%s","augments":"%s"}',
                json_escape(eq.slot), json_escape(eq.name), json_escape(eq.augments)
            ))
        end
        eq_json = '[' .. table.concat(eq_parts, ',') .. ']'

        local mat_parts = {}
        for k, v in pairs(mat_counts) do
            table.insert(mat_parts, string.format('"%s":%d', json_escape(k), v))
        end
        mat_json = '{' .. table.concat(mat_parts, ',') .. '}'
    end

    local sub_job = p.sub_job or ''
    if sub_job == 'NON' then sub_job = '' end
    local payload = string.format(
        '{"type":"STATE_UPDATE","state":{"player_name":"%s","main_job":"%s","main_job_lvl":%d,"sub_job":"%s","sub_job_lvl":%d,"master_lvl":%d,"zone_name":"%s","materials":%s,"equipped":%s,"inventory":%s}}',
        json_escape(p.name or 'Player'),
        json_escape(p.main_job or 'WAR'),
        p.main_job_level or 99,
        json_escape(sub_job),
        sub_job ~= '' and (p.sub_job_level or 0) or 0,
        p.superior_level or 0,
        json_escape(zone_name),
        mat_json,
        eq_json,
        inv_json
    )

    -- The UI resolution is the coordinate space addon windows are placed in (layout page).
    local ok_res, ws = pcall(windower.get_windower_settings)
    if ok_res and type(ws) == 'table' and tonumber(ws.ui_x_res) and tonumber(ws.ui_y_res) then
        payload = payload:sub(1, -3) .. string.format(',"ui_x_res":%d,"ui_y_res":%d}}', ws.ui_x_res, ws.ui_y_res)
    end
    -- Server ID tags the snapshot, so one character name on two worlds never shares evidence.
    local server = info and info.server
    if type(server) == 'number' and server >= 1 and server == math.floor(server) then
        payload = payload:sub(1, -3) .. string.format(',"server":%d}}', server)
    end
    payload = payload:sub(1, -3) .. ',"snapshot_complete":' .. tostring(include_bags) .. '}}'
    last_mog_access = mog_bags_open()
    payload = payload:sub(1, -3) .. string.format(
        ',"mog_house_bags_open":%s,"move_bags_loaded":%s,"move_zone":%d,"move_via_inventory":%s}}',
        tostring(last_mog_access), tostring(inventory_ready), move_zone,
        tostring(type(windower.ffxi.move_item) ~= 'function'))
    if include_bags then
        payload = payload:sub(1, -3) .. ',"move_capacity":{' .. table.concat(move_capacity, ',') .. '}}}'
        if scan_token then
            payload = payload:sub(1, -3) .. ',"move_scan_token":"' .. scan_token .. '"}}'
        end
    end
    if listen_port and bridge_challenge ~= '' then
        payload = payload:sub(1, -3)
            .. (small_addons and ',"g13_overlay_font":true,"find_max_lines":21,"g13_overlay_recasts":true,"enemy_bar_debuff_timers":true,"g13_overlay_polish":true,"parser_protocol":1,"parser_board_protocol":1,"overlay_dock_protocol":1,"status_panel_protocol":1,"stats_overlays_protocol":1' or '')
            .. (overlay and ',"overlay_fonts_protocol":2,"party_extras_protocol":1,"party_headpieces_protocol":1,"info_pills_protocol":1,"party_bars_protocol":1' or '')
            .. (overlay and ',"overlay_sizes_protocol":2' or '')
            .. (overlay and overlay.stats_host and ',"buff_casters_protocol":1,"loot_popups_protocol":1,"overlay_menus_protocol":1' or '')
            .. string.format(',"addon_version":"' .. _addon.version .. '","field_items_protocol":1,"overlay_protocol":%d,"burst_look_protocol":%d,"small_addons_protocol":%d,"addon_characters_protocol":1,"addon_state_protocol":1,"move_protocol":1,"move_stack_selection":true,"move_last_job_id":%d}}', overlay and 6 or 0, overlay and 2 or 0, small_addons and 5 or 0, last_move_id)
    end
    update_sequence = update_sequence + 1
    payload = string.format('{"session_id":"%s","challenge":"%s","update_seq":%d%s,', json_escape(session_id), bridge_challenge, update_sequence, port_field()) .. payload:sub(2)
    if include_bags then
        send_snapshot(payload, update_sequence)
    else
        pcall(function() udp_out:sendto(payload, UDP_HOST, UDP_SEND_PORT) end)
    end
    return include_bags
end

-- Layout mode (//vn layout): labeled frames stand in for every addon window, because one addon
-- can't move another's. The app sends the frames and writes the final spots into each addon.
-- FFXI reads the left mouse button itself, so a plain left-drag also walks the character; the
-- keyboard controls (Tab / arrows / Enter / Esc) and right-button-held dragging avoid that.
local layout = {active = false, items = {}, frames = {}, buttons = {}, selected = 0, shift = false, swallow = {}}
local FRAME_COLOR = {90, 34, 211, 238}
local SELECTED_COLOR = {150, 233, 196, 106}
local DIK = {esc = 0x01, tab = 0x0F, enter = 0x1C, numpad_enter = 0x9C, lshift = 0x2A, rshift = 0x36}
local ARROWS = {[0xC8] = {0, -1}, [0xD0] = {0, 1}, [0xCB] = {-1, 0}, [0xCD] = {1, 0}}

local function send_message(kind, body)
    update_sequence = update_sequence + 1
    local packet = string.format('{"session_id":"%s","challenge":"%s","update_seq":%d%s,"type":"%s"%s}',
        json_escape(session_id), bridge_challenge, update_sequence, port_field(), kind, body or '')
    pcall(function() udp_out:sendto(packet, UDP_HOST, UDP_SEND_PORT) end)
end

local combat = {generation=0}
local small_addons_wire
do
    local last_report = -math.huge
    local function send(encoded)
        if bridge_challenge == '' or not listen_port then return end
        update_sequence = update_sequence + 1
        local packet = string.format(
            '{"type":"PARSER_SNAPSHOT","session_id":"%s","challenge":"%s","update_seq":%d,"generation":%d,"snapshot":%s}',
            json_escape(session_id), bridge_challenge, update_sequence, combat.generation, encoded)
        return send_snapshot(packet, update_sequence, 'PARSER_CHUNK')
    end

    local function board_config()
        local cfg = small_addons and small_addons.parser_board
        if combat.collector and overlay and cfg and cfg.enabled then return cfg end
    end

    local function board_allowed()
        if not board_config() or overlay.hidden or layout.active then return false end
        local info = windower.ffxi.get_info()
        return info ~= nil and info.logged_in == true and not (info.menu_open and overlay.settings.hide_in_menus)
    end

    local function ensure_board()
        if combat.board then return combat.board end
        if combat.board_unavailable then return end
        local loader = loadfile(overlay.root .. 'parser_board.lua')
        if not loader then combat.board_unavailable = true; return end
        local board = loader().new({
            root=overlay.root, pieces=overlay.pieces, themes=overlay.themes,
            materials=overlay.bar_materials, clock=os.clock, resources=res,
        })
        board:set_position(overlay:parser_position(combat.player))
        combat.board = board
        return board
    end

    local function position_dock(board, dock)
        local area = board:layout_bounds(combat.board_size, dock.scale)
        board:set_position(dock:geometry(area.w, area.h))
        dock:draw()
        if dock.docked and not dock.animation and board.visible then board:hide() end
    end

    local function draw_board(force, reuse_snapshot)
        combat.board_allowed = board_allowed()
        if not combat.board_allowed then
            if combat.board and combat.board.visible then combat.board:hide() end
            if combat.dock then combat.dock:conceal() end
            if overlay and overlay.parser_drag then overlay.parser_drag.board = nil end
            return
        end
        local board = ensure_board()
        if not board then return end
        local cfg, settings = board_config(), overlay.settings
        local dock = combat.dock
        local dock_cfg = small_addons.parser_dock
        if dock_cfg and dock_cfg.enabled and not dock and small_addons.dock_module then
            board:hide()
            dock = small_addons.dock_module.new({windower=windower, clock=socket.gettime, label='Parser',
                layer=overlay.pieces.new(overlay.root, require('images'), require('texts')),
                dir=overlay.data, path=overlay.data .. 'parser-dock-' .. combat.player.name .. '.txt'})
            combat.dock = dock
            windower.send_command('nexus_overlay g13_dock query')
        elseif dock and (not dock_cfg or not dock_cfg.enabled) then
            dock.layer:destroy()
            combat.dock, dock = nil, nil
            board:set_position(overlay:parser_position(combat.player))
        end
        if dock then
            if dock.config and dock.config.edge ~= dock_cfg.edge then dock:conceal() end
            dock.config = dock_cfg
            dock:combat(combat.collector.mode)
        end
        local needs_snapshot = not dock or not dock.docked or dock_cfg.tab == 'live'
        if not reuse_snapshot and needs_snapshot then
            local now = os.clock()
            local stale = not combat.board_snapshot or combat.board_snapshot.run_id ~= combat.collector.run_id
                or combat.board_snapshot.mode ~= combat.collector.mode
            if not dock and not force and not stale and combat.board_sampled and now - combat.board_sampled < 1 then return end
            if not combat.board_sampled or now - combat.board_sampled >= 1 or stale or (force and not dock) then
                local snapshot = combat.collector.engine:snapshot()
                snapshot.mode, snapshot.run_id = combat.collector.mode, combat.collector.run_id
                combat.board_snapshot, combat.board_sampled = snapshot, now
            end
            if dock and dock_cfg.tab == 'live' then
                dock.readout = dock.readout_sample == combat.board_sampled and dock.readout
                    or board:dock_readout(combat.board_snapshot)
                dock.readout_sample = combat.board_sampled
            end
        end
        local player = combat.player
        local player_look, board_theme = nil, cfg.theme
        if cfg.look == 'same' then
            player_look = small_addons.settings.player.look
            if player_look == 'saved' then player_look = overlay:ensure_player_profile(player).look end
            board_theme = small_addons.settings.player.theme or board_theme
        end
        local font_override = overlay:font_override('parser')
        local board_font = (overlay.fonts and overlay.fonts.parser) or cfg.font
        local opts = {
            size=cfg.size, look=cfg.look, player_look=player_look, theme=board_theme, global_theme=settings.theme,
            font=board_font, font_override=font_override, box=cfg.box, max_rows=cfg.max_rows,
            scale=cfg.scale and cfg.scale / 100 or settings.scale,
            see_through=settings.see_through, collector=player.name, player_id=player.id,
            draggable=not dock, force=force,
        }
        if dock then
            dock.theme, dock.scale, dock.font = board:dock_style(opts), opts.scale, board_font
            dock.box, dock.see, dock.other = cfg.box, settings.see_through, combat.g13_rail
            combat.board_size = cfg.size
            position_dock(board, dock)
            if dock.docked or (dock.animation and board.visible) then return end
        end
        if board:update(combat.board_snapshot, opts) then
            if dock then
                position_dock(board, dock)
            else
                local area = board:bounds()
                if area then board:set_position(overlay:clamp_parser_position(area.x, area.y, area)) end
            end
        end
    end

    function combat.toggle_dock(intent)
        local dock = combat.dock
        if not dock or not combat.board_allowed then return end
        dock:combat(combat.collector.mode, true)
        dock:toggle(intent)
        draw_board(true)
    end

    function combat.dock_frame()
        local dock = combat.dock
        if not dock or not dock.hit then return end
        if dock.drag then
            local moved, clicked = dock:input()
            if clicked then combat.toggle_dock()
            elseif moved then position_dock(combat.board, dock) end
        end
        if dock.animation then
            dock:step()
            position_dock(combat.board, dock)
        end
    end

    function combat.board_frame()
        local board = combat.board
        if not board or not board.visible then return end
        local changed, confirmed = board:input(function() combat.command('reset') end, combat.command)
        if changed and not confirmed then draw_board(true, true) end
    end

    function combat.g13_dock_rail(edge, offset, span)
        combat.g13_rail = offset and span and {edge=edge, offset=offset, span=span} or nil
        local dock = combat.dock
        if dock and dock.hit then
            dock.other = combat.g13_rail
            position_dock(combat.board, dock)
        end
    end

    function combat.board_visibility()
        if board_allowed() ~= combat.board_allowed then draw_board(true) end
    end

    function combat.board_layout_item()
        local cfg = board_config()
        local board = cfg and ensure_board()
        if not board then return end
        local x, y = board:get_position()
        if combat.dock then x, y = overlay:parser_position(combat.player) end
        local area = board:layout_bounds(cfg.size, cfg.scale and cfg.scale / 100 or overlay.settings.scale)
        area.x, area.y = x, y
        area.id, area.label, area.board = 'nexus.parser', 'Combat Parser', board
        return area
    end

    function combat.move_board(x, y, area, save)
        local board = combat.board
        board:set_position(overlay:clamp_parser_position(x, y, area))
        if save then
            local px, py = board:get_position()
            overlay:save_spot('parser', combat.player.name, px, py)
        else
            draw_board(true, true)
        end
    end

    function combat.board_settings_changed()
        draw_board(true)
    end

    function combat.clear()
        if combat.dock then combat.dock.layer:destroy(); combat.dock = nil end
        if combat.board then
            combat.board:destroy()
            overlay.positions.parser = nil
        end
        combat.collector, combat.player = nil, nil
        combat.board, combat.board_snapshot, combat.board_sampled = nil, nil, nil
        combat.board_allowed, combat.board_unavailable = false, nil
    end

    function combat.configure(name, generation)
        if generation <= combat.generation then return end
        combat.generation = generation
        local player = windower.ffxi.get_player()
        combat.clear()
        if name == '-' then
            small_addons.parser_board, small_addons.parser_board_wire = nil, nil
            small_addons:configure_parser_dock(nil)
            return
        end
        if not player or not player.id or not player.name or player.name:lower() ~= name then return end
        local loader = loadfile(windower.addon_path .. 'nexus_overlay/parser.lua')
        if not loader then return end
        -- The Windows CRT clock is elapsed process lifetime, independent of calendar changes.
        local collector = loader().collector({
            player_id=player.id, ffxi=windower.ffxi, resources=res, clock=os.clock, escape=json_escape, send=send,
            report=function(channel, line)
                local now = os.clock()
                if now - last_report < 1.5 then
                    windower.add_to_chat(207, '[Nexus] Wait a moment before sending another parse report.')
                    return
                end
                last_report = now
                windower.send_command('input /' .. channel .. ' ' .. line)
            end,
        })
        combat.collector, combat.player = collector, player
        local function tick()
            if combat.collector ~= collector then return end
            collector:tick()
            draw_board(false)
            coroutine.schedule(tick, 1)
        end
        tick()
    end

    function combat.command(action, channel)
        if not combat.collector or not combat.collector:command(action, channel) then return false end
        if action ~= 'report' then draw_board(true) end
        return true
    end

    function combat.zone()
        if not combat.collector then return end
        combat.collector:zone()
        if combat.dock then
            combat.dock.combat_mode, combat.dock.quiet_since = combat.collector.mode, nil
        end
        draw_board(true)
    end

    function combat.disconnect()
        combat.clear()
        combat.generation = 0
        small_addons_wire = nil
        if small_addons then
            small_addons.parser_board, small_addons.parser_board_wire = nil, nil
            small_addons:configure_parser_dock(nil)
        end
    end
end

-- Heartbeat and goodbye let the app tell a closed box from a quiet one. They carry the current
-- sequence without advancing it, so they never reorder state updates.
local function send_presence(kind)
    if not listen_port then return end
    local packet = string.format('{"type":"%s","session_id":"%s","challenge":"%s","update_seq":%d%s}',
        kind, json_escape(session_id), bridge_challenge, math.max(update_sequence, 1), port_field())
    pcall(function() udp_out:sendto(packet, UDP_HOST, UDP_SEND_PORT) end)
end

local function layout_clear()
    for _, f in ipairs(layout.frames) do
        f.box:destroy()
        f.label:destroy()
    end
    for _, b in pairs(layout.buttons) do b:destroy() end
    if layout.hint then layout.hint:destroy() end
    if layout.active then windower.send_command('nexus_overlay layout off') end
    layout.frames, layout.buttons, layout.hint, layout.active, layout.selected = {}, {}, nil, false, 0
end

local function layout_button(text, x, y, r, g, b)
    local texts = require('texts')
    local t = texts.new(text, {
        pos = {x = x, y = y},
        text = {size = 12, font = 'Arial', stroke = {width = 1, alpha = 255}},
        bg = {alpha = 235, red = r, green = g, blue = b},
        padding = 6,
        flags = {draggable = false, bold = true},
    })
    t:show()
    return t
end

-- The selected frame is the one the arrow keys move
local function layout_select(index)
    for n, f in ipairs(layout.frames) do
        local c = n == index and SELECTED_COLOR or FRAME_COLOR
        f.box:color(c[2], c[3], c[4])
        f.box:alpha(c[1])
    end
    layout.selected = index
end

local function layout_position(x, y, w, h, screen)
    return math.max(0, math.min(x, screen.ui_x_res - w)),
        math.max(0, math.min(y, screen.ui_y_res - h))
end

local function layout_show()
    layout_clear()
    local ok_libs, images, texts = pcall(function() return require('images'), require('texts') end)
    if not ok_libs then return end
    local parser_item = combat.board_layout_item()
    local info_items = {}
    local native_info = overlay and overlay:info_layout_items(info_items)
    local party = small_addons and small_addons.settings.party
    local design = overlay and party and overlay:party_design(party)
    local native_party = party and party.enabled and (design and (design.snap or design.layout == 'numbers')
        or not design and party.look == 'game')
    local items = {}
    for _, it in ipairs(layout.items) do
        if it.id ~= 'nexus.parser' and it.id ~= 'nexus.status_panel' and it.id ~= 'nexus.stats'
            and it.id ~= 'nexus.bags' and it.id ~= 'nexus.loot' and not (native_info and it.id == 'nexus.info')
            and not (native_party and it.id == 'nexus.party') then items[#items + 1] = it end
    end
    for _, it in ipairs(info_items) do items[#items + 1] = it end
    if parser_item then items[#items + 1] = parser_item end
    if layout.panel then items[#items + 1] = layout.panel end
    if overlay and overlay.stats_host then
        overlay.stats_host:layout_items(items)
        overlay.stats_host:hide()
    end
    local ws = windower.get_windower_settings()
    for _, it in ipairs(items) do
        local area = overlay and overlay:layout_area(it.id)
        local x, y, w, h = it.x, it.y, it.w, it.h
        if area then x, y, w, h = area.x, area.y, area.width, area.height end
        local anchor_x, anchor_y = area and area.spot_x - x or 0, area and area.spot_y - y or 0
        w, h = math.min(w, ws.ui_x_res), math.min(h, ws.ui_y_res)
        x, y = layout_position(x, y, w, h, ws)
        local box = images.new({
            pos = {x = math.floor(x), y = math.floor(y)},
            size = {width = math.floor(w), height = math.floor(h)},
            color = {alpha = FRAME_COLOR[1], red = FRAME_COLOR[2], green = FRAME_COLOR[3], blue = FRAME_COLOR[4]},
            draggable = true,
        })
        local label = texts.new(it.label, {
            pos = {x = math.floor(x) + 4, y = math.floor(y) + 2},
            text = {size = 10, font = 'Arial', stroke = {width = 1, alpha = 255}},
            bg = {alpha = 0},
            flags = {draggable = false, bold = true},
        })
        box:show()
        label:show()
        table.insert(layout.frames, {id = it.id, box = box, label = label, parser = it.board and it,
            stat_item = it.stat_kind and it, info_item = it.info_box and it,
            anchor_x = anchor_x, anchor_y = anchor_y, w = w, h = h})
    end
    local cx = math.floor(ws.ui_x_res / 2)
    layout.buttons.save = layout_button('Save layout', cx - 130, 40, 14, 165, 198)
    layout.buttons.cancel = layout_button('Cancel', cx + 30, 40, 38, 50, 77)
    layout.hint = texts.new('Tab: next frame    Arrows: move (Shift = 10 px)    Enter: save    Esc: cancel\n'
        .. 'Mouse: hold the RIGHT button, then drag a frame with the left (left alone walks you)', {
        pos = {x = cx - 300, y = 82},
        text = {size = 10, font = 'Arial', stroke = {width = 1, alpha = 255}},
        bg = {alpha = 200, red = 20, green = 24, blue = 36},
        padding = 6,
        flags = {draggable = false},
    })
    layout.hint:show()
    layout.active = true
    combat.board_visibility()
    windower.send_command('nexus_overlay layout on')
    if #layout.frames > 0 then layout_select(1) end
    windower.add_to_chat(207, '[VanadielNexus] Layout mode: Tab picks a frame, arrows move it (Shift = 10 px), Enter saves, Esc cancels. '
        .. 'To drag with the mouse, hold the right button first. (//vn layout save | //vn layout cancel)')
end

local function layout_finish(save)
    if not layout.active then return end
    if save then
        local parts = {}
        for _, f in ipairs(layout.frames) do
            local x, y = f.box:pos()
            x, y = layout_position(x, y, f.w, f.h, windower.get_windower_settings())
            x, y = math.floor(x + 0.5), math.floor(y + 0.5)
            if f.parser then
                if f.parser.board == combat.board and combat.board_layout_item() then
                    combat.move_board(x, y, f.parser, true)
                end
            elseif f.id == 'nexus.status_panel' then
                windower.send_command(('nexus_overlay panel_position move %d %d'):format(x,y))
            elseif f.stat_item then
                overlay.stats_host:move(f.stat_item.stat_kind, x, y, f.stat_item, true)
            elseif f.info_item then
                overlay:move_info(f.info_item, x, y)
            else
                table.insert(parts, string.format('"%s":[%d,%d]', json_escape(f.id),
                    math.floor(x + f.anchor_x + 0.5), math.floor(y + f.anchor_y + 0.5)))
            end
        end
        send_message('LAYOUT_RESULT', ',"positions":{' .. table.concat(parts, ',') .. '}')
        windower.add_to_chat(207, '[VanadielNexus] Layout sent to the app. Your addons move in a moment.')
    else
        windower.add_to_chat(207, '[VanadielNexus] Layout mode closed without saving.')
    end
    layout_clear()
    combat.board_visibility()
end

-- A chat addon (BattleMod) can reprint the reply to the enemy bar's quiet level check after the
-- packet was blocked; hide that one line too.
windower.register_event('incoming text', function(original, modified, mode, modified_mode, blocked)
    local game = overlay and overlay.stats_host and overlay.stats_host.game
    if not blocked and game and (game:swallow_check_text(original)
        or (modified ~= original and game:swallow_check_text(modified))) then return true end
    if not blocked and overlay and overlay.state and overlay.state.swallow_check_text
        and overlay.state:swallow_check_text(original) then
        return true
    end
end)

-- Mouse kinds: 1 left down, 2 left up. The buttons act on release; a click on a frame selects it.
windower.register_event('mouse', function(kind, x, y, delta, blocked)
    if not layout.active then
        if overlay and overlay.stats_host and overlay.stats_host:mouse(kind, x, y, blocked) then return true end
        if combat.dock and combat.dock:mouse(kind, x, y, blocked) then return true end
        if combat.dock and combat.board and combat.board:mouse(kind, x, y, blocked) then return true end
        if overlay and not combat.dock and (combat.board or overlay.parser_drag)
            and overlay:parser_mouse(combat.board, combat.player and combat.player.name,
                kind, x, y, blocked, combat.move_board) then return true end
        return overlay and overlay:mouse(kind, x, y, blocked) or nil
    end
    for name, b in pairs(layout.buttons) do
        if b:hover(x, y) then
            if kind == 2 then layout_finish(name == 'save') end
            return kind == 1 or kind == 2
        end
    end
    if kind == 1 then
        for n, f in ipairs(layout.frames) do
            if f.box:hover(x, y) then
                layout_select(n)
                return
            end
        end
    end
end)

-- Layout keys are kept from the game, press and release, while layout mode is open
windower.register_event('keyboard', function(dik, pressed, flags, blocked)
    if overlay and (not layout.active or not pressed) and overlay:key(dik, pressed, blocked) then
        combat.board_visibility()
        return true
    end
    if dik == DIK.lshift or dik == DIK.rshift then
        layout.shift = pressed
        return
    end
    if not pressed and layout.swallow[dik] then
        layout.swallow[dik] = nil
        return true
    end
    if not layout.active or not pressed then return end
    local info = windower.ffxi.get_info()
    if info and info.chat_open then return end   -- typing in the chat line
    if ARROWS[dik] then
        local f = layout.frames[layout.selected]
        if f then
            local step = layout.shift and 10 or 1
            local x, y = f.box:pos()
            f.box:pos(layout_position(x + ARROWS[dik][1] * step, y + ARROWS[dik][2] * step,
                f.w, f.h, windower.get_windower_settings()))
        end
    elseif dik == DIK.tab then
        if #layout.frames > 0 then layout_select(layout.selected % #layout.frames + 1) end
    elseif dik == DIK.enter or dik == DIK.numpad_enter then
        layout_finish(true)
    elseif dik == DIK.esc then
        layout_finish(false)
    else
        return
    end
    layout.swallow[dik] = true
    return true
end)


-- Single-item move runner. Only this state machine submits inventory mutations.
local MOVE_GAP, MOVE_TIMEOUT, MOVE_POLL = 0.5, 5, 0.1
local move_bags = {}
for _, bag in ipairs(BAG_DEFS) do
    if bag.id ~= 17 then move_bags[bag.id] = bag.name end
end
local move_job, last_move_at, next_move_poll = nil, -math.huge, 0
local move_results, move_result_order = {}, {}
local last_chat_move_id = 0
local field_bags = {[5]='Satchel', [6]='Sack', [7]='Case'}
local field_enabled, field_put_back = true, true
-- An Utsusemi cast waiting for an opened toolbag's item-use animation to end.
local pending_cast
local character_addons, character_addons_wire = {}, nil
local addon_commands = {}
local function send_addon_state()
    if bridge_challenge == '' or not listen_port then return end
    local keys = {}
    for name in pairs(addon_commands) do keys[#keys + 1] = name end
    table.sort(keys)
    local parts = {}
    for _, name in ipairs(keys) do
        parts[#parts + 1] = string.format('"%s":%s', json_escape(name), tostring(addon_commands[name] == true))
    end
    send_message('ADDON_STATE', ',"addons":{' .. table.concat(parts, ',') .. '}')
end
local field_dir = windower.addon_path and windower.addon_path .. 'data/'
local field_path = field_dir and field_dir .. 'field-items.txt'
local field_saved

if field_path then
    local file = io.open(field_path, 'r')
    if file then
        local value = file:read('*l')
        file:close()
        if value and value:match('^[01][01]$') then
            field_saved = value
            field_enabled, field_put_back = value:sub(1, 1) == '1', value:sub(2) == '1'
        end
    end
end

local function field_settings(parts)
    if #parts ~= 5 or parts[2] ~= session_id or bridge_challenge == '' or parts[3] ~= bridge_challenge
        or not parts[4]:match('^[01]$') or not parts[5]:match('^[01]$') then return end
    field_enabled, field_put_back = parts[4] == '1', parts[5] == '1'
    local value = parts[4] .. parts[5]
    if field_path and value ~= field_saved then
        if not windower.dir_exists(field_dir) then windower.create_dir(field_dir) end
        local file = io.open(field_path, 'w')
        if file then
            local written = file:write(value .. '\n')
            if file:close() and written then field_saved = value end
        end
    end
end

local function move_integer(value, minimum, maximum)
    if type(value) == 'string' and not value:match('^%d+$') then return nil end
    local number = tonumber(value)
    if number and number >= minimum and number <= maximum and number % 1 == 0 then return number end
end

local function move_identity()
    local info, player = windower.ffxi.get_info(), windower.ffxi.get_player()
    if info and info.logged_in and player and player.name and move_integer(info.server, 1, 255) then
        return player.name, info.server
    end
end

local function move_chat(message)
    windower.add_to_chat(207, '[VanadielNexus] ' .. message)
end

local function send_move(job, replay)
    local kind = job.done and 'MOVE_RESULT' or 'MOVE_PROGRESS'
    local packet = string.format(
        '{"type":"%s","session_id":"%s","challenge":"%s"%s,"job_id":"%s","revision":%d,"character":"%s","server":%d,"item_id":%d,"count":%d,"last_confirmed_bag":%d,"status":"%s","message":"%s"}',
        kind, json_escape(session_id), job.challenge, port_field(), job.id, job.revision,
        json_escape(job.character), job.server, job.item_id, job.count, job.location,
        job.status, json_escape(job.message))
    pcall(function() udp_out:sendto(packet, UDP_HOST, UDP_SEND_PORT) end)
    if job.chat or replay then move_chat('Move ' .. job.id .. ': ' .. job.message) end
end

local function move_update(job, status, message, done)
    if job.field then
        job.status, job.message, job.done = status, message, done
        return
    end
    job.revision = job.revision + 1
    job.status, job.message, job.done = status, message, done
    if done then
        move_results[job.id] = job
        table.insert(move_result_order, job.id)
        if #move_result_order > 32 then move_results[table.remove(move_result_order, 1)] = nil end
        if move_job == job then move_job = nil end
    end
    send_move(job)
    if done and job.refresh and inventory_ready then
        local character, server = move_identity()
        if character == job.character and server == job.server then build_and_send_state(true) end
    end
end

local function move_read(bag, access)
    local ok, items = pcall(windower.ffxi.get_items, bag)
    if not ok or type(items) ~= 'table' then return nil, 'Could not read ' .. move_bags[bag] .. '.' end
    local used = 0
    for slot, item in pairs(items) do
        if type(slot) == 'number' then
            if type(item) ~= 'table' or type(item.id) ~= 'number' or type(item.count) ~= 'number'
                or item.id < 0 or item.count < 0 or (item.id == 0) ~= (item.count == 0) then
                return nil, 'Could not read ' .. move_bags[bag] .. '.'
            end
            if item.id > 0 then used = used + 1 end
        end
    end
    if items.count ~= nil and items.count ~= used then return nil, 'Waiting for the bag to update.' end
    if not access then return items end
    local ok_info, info = pcall(windower.ffxi.get_bag_info, bag)
    if not ok_info or type(info) ~= 'table' or type(info.max) ~= 'number' then
        return nil, 'Could not check access to ' .. move_bags[bag] .. '.'
    end
    if info.max <= 0 then return nil, move_bags[bag] .. ' is locked or unavailable.' end
    if info.enabled ~= true then return nil, move_bags[bag] .. ' is not accessible here.' end
    if info.count ~= used or info.max < used then return nil, 'Waiting for the bag to update.' end
    return items, nil, info.max - used
end

local function move_counts(items, job)
    local counts, total, slots = {}, 0, 0
    for slot, item in pairs(items) do
        if type(slot) == 'number' and item.id == job.item_id and (not job.ext or move_ext(item) == job.ext) then
            counts[slot] = item.count
            total, slots = total + item.count, slots + 1
        end
    end
    return counts, total, slots
end

local function move_available(items, bag, slot)
    local item = items[slot]
    if (item.bazaar or 0) > 0 then return 'That copy is in your bazaar.' end
    if item.status ~= 0 then return 'That copy is equipped or in use.' end
    local all = windower.ffxi.get_items()
    if not all or type(all.equipment) ~= 'table' then return 'Could not check your equipped gear.' end
    for _, name in pairs(SLOT_NAMES) do
        if all.equipment[name .. '_bag'] == bag and all.equipment[name] == slot then
            return 'That copy is equipped.'
        end
    end
end

local function move_finish(job, status, message)
    if not job.field and (status == 'unconfirmed' or status == 'uncertain_session') then move_needs_scan = true end
    job.pending = nil
    move_update(job, status, message, true)
end

local function move_arrival(job, pending, source, target)
    local from, from_total = move_counts(source, job)
    local to, to_total = move_counts(target, job)
    if from_total ~= pending.from_total - job.count or to_total ~= pending.to_total + job.count then return nil end
    if (from[pending.slot] or 0) ~= pending.from_count - job.count then return nil end
    for slot, count in pairs(from) do
        if slot ~= pending.slot and pending.from[slot] ~= count then return nil end
    end
    for slot, count in pairs(pending.from) do
        if slot ~= pending.slot and from[slot] ~= count then return nil end
    end
    local arrival
    for slot, count in pairs(to) do
        if pending.to[slot] ~= count then
            if arrival or count - (pending.to[slot] or 0) ~= job.count then return nil end
            arrival = slot
        end
    end
    for slot in pairs(pending.to) do
        if not to[slot] then return nil end
    end
    return arrival
end

local function move_partial_message(job, reason)
    if job.location == job.destination then
        return 'Moved to ' .. move_bags[job.location] .. '. ' .. reason
    end
    if job.location ~= job.source then
        return 'Last confirmed: ' .. job.count .. ' in ' .. move_bags[job.location] .. '. ' .. reason
    end
    return reason
end

local function stop_inventory_move(reason)
    pending_cast = nil
    if move_job and move_job.field then
        move_job = nil
    elseif move_job then
        move_job.stop = move_job.stop or reason
    end
end

local function move_observe(job, now)
    local pending = job.pending
    local target = move_read(pending.to_bag)
    if pending.merge then
        if target then
            local _, total, slots = move_counts(target, job)
            if total == pending.to_total and slots == math.ceil(total / job.stack) then
                return move_finish(job, 'moved', 'Moved to ' .. move_bags[job.location] .. ' and merged stacks.')
            end
        end
    elseif target then
        local source = move_read(pending.from_bag)
        local arrival = source and move_arrival(job, pending, source, target)
        if arrival then
            job.location, job.slot, job.pending = pending.to_bag, arrival, nil
            job.arrival_count, job.arrival_ext = target[arrival].count, move_ext(target[arrival])
            move_update(job, 'arrived', job.count .. ' confirmed in ' .. move_bags[job.location] .. '.')
            return
        end
    end
    if now >= pending.deadline then
        if pending.merge then
            move_finish(job, 'merge_unconfirmed', move_partial_message(job, 'Stacks could not be confirmed.'))
        else
            move_finish(job, 'unconfirmed', move_partial_message(job, bags_settling(pending.started) and BAGS_SETTLING
                or 'The game did not confirm the transfer. Check your bags before trying again.'))
        end
    end
end

local function move_transfer(job, now)
    local ffxi = windower.ffxi
    local from_bag, to_bag = job.location, job.destination
    if job.via_inventory and from_bag == job.source and from_bag ~= 0 then to_bag = 0 end
    local from, reason = move_read(from_bag, true)
    if not from then return move_finish(job, 'skipped', move_partial_message(job, reason)) end
    local target, target_reason, free = move_read(to_bag, true)
    if not target then return move_finish(job, 'skipped', move_partial_message(job, target_reason)) end
    if free == 0 then return move_finish(job, 'skipped', move_partial_message(job, move_bags[to_bag] .. ' is full.')) end
    local from_counts, from_total = move_counts(from, job)
    -- Pick only among slots the server confirmed (I25). from_counts stays whole for the arrival check.
    local choices, matches = {}, 0
    for candidate, count in pairs(from_counts) do
        if not ghost_slot(from_bag, candidate, job.item_id) then
            choices[candidate], matches = count, matches + 1
        end
    end
    local slot = job.slot
    if not slot and job.stack_count then
        for candidate, count in pairs(choices) do
            if count == job.stack_count and not move_available(from, from_bag, candidate) then
                if not slot or candidate < slot then slot = candidate end
            end
        end
        if not slot then return move_finish(job, 'skipped', 'The selected stack changed or is in use.') end
    elseif not slot then
        if matches ~= 1 then
            local message = matches == 0 and 'That item is no longer in ' .. move_bags[from_bag] .. '.'
                or 'More than one copy matches. Pick the exact copy.'
            return move_finish(job, 'skipped', message)
        end
        slot = next(choices)
    end
    if (from_counts[slot] or 0) < job.count or (job.slot and
        (from[slot].count ~= job.arrival_count or move_ext(from[slot]) ~= job.arrival_ext)) then
        return move_finish(job, 'skipped', move_partial_message(job, 'The selected stack changed.'))
    end
    local unavailable = move_available(from, from_bag, slot)
    if unavailable then return move_finish(job, 'skipped', move_partial_message(job, unavailable)) end
    local to_counts, to_total = move_counts(target, job)
    if job.field == 'pull' and to_total > 0 then
        -- A copy appeared since the key press. Do not claim any of that stack.
        return move_finish(job, 'already_carried', '')
    end
    job.pending = {from_bag=from_bag, to_bag=to_bag, slot=slot, from=from_counts, from_total=from_total,
        from_count=from_counts[slot], to=to_counts, to_total=to_total, deadline=now + MOVE_TIMEOUT, started=now}
    job.refresh, last_move_at = true, now
    -- A call can fail after reaching Windower. Observe the bags even if Lua raises.
    if not job.via_inventory then
        pcall(ffxi.move_item, from_bag, to_bag, slot, job.count)
    elseif to_bag == 0 then
        pcall(ffxi.get_item, from_bag, slot, job.count)
    else
        pcall(ffxi.put_item, to_bag, slot, job.count)
    end
    move_update(job, 'transferring', 'Waiting for ' .. move_bags[to_bag] .. ' to update.')
end

local function move_merge(job, now)
    if job.stack == 1 then
        return move_finish(job, 'moved', 'Moved to ' .. move_bags[job.location] .. '.')
    end
    local target = move_read(job.location, true)
    if target then
        local _, total, slots = move_counts(target, job)
        if total > 0 and slots == math.ceil(total / job.stack) then
            return move_finish(job, 'moved', 'Moved to ' .. move_bags[job.location] .. '.')
        end
        -- Windower's stack_items operates on the entire bag. Leave it alone if
        -- another item could be consolidated or its stack limit is unknown.
        local partial = {}
        for slot, item in pairs(target) do
            if type(slot) == 'number' and item.id > 0 and item.id ~= job.item_id then
                local resource = res.items[item.id]
                local limit = resource and resource.stack
                if type(limit) ~= 'number' or (item.count < limit and partial[item.id]) then
                    target = nil
                    break
                end
                if item.count < limit then partial[item.id] = true end
            elseif type(slot) == 'number' and item.id == job.item_id and item.count < job.stack
                and (item.status ~= 0 or (item.bazaar or 0) > 0) then
                target = nil
                break
            end
        end
        if target and type(windower.ffxi.stack_items) == 'function' then
            job.pending = {merge=true, to_bag=job.location, to_total=total, deadline=now + MOVE_TIMEOUT}
            last_move_at = now
            pcall(windower.ffxi.stack_items, job.location)
            return move_update(job, 'merging', 'Waiting for stacks to merge in ' .. move_bags[job.location] .. '.')
        end
    end
    move_finish(job, 'merge_unconfirmed', move_partial_message(job, 'Stacks were left as they were.'))
end

-- These gathering and lockpicking tools are classified as General in resources.
local gathering_tools = {[605]=true, [1020]=true, [1021]=true, [1022]=true, [1023]=true}
-- Utsusemi tools (owner, 2026-12-20): Shihei (1179) first, then Shikanofuda (2972). The game needs
-- them in Inventory, so a stack is fetched from Satchel/Sack/Case when none is carried.
local shadow_tools = {[1179]=1, [2972]=2}
-- With no loose tools in those bags (owner, 2026-12-20), a toolbag is pulled and opened, the rest of the
-- toolbag stack goes back where it came from, and the tools stay in Inventory for the next casts.
local shadow_toolbags = {[5314]=1, [5868]=2}
local TOOLBAG_CAST_DELAY = 2
local ninjutsu_commands = {ma=true, magic=true, nin=true, ninjutsu=true}

local function field_item(name, item)
    local resource = res.items[item.id]
    return resource and (not resource.slots or not next(resource.slots))
        and (resource.category == 'Usable' or gathering_tools[item.id])
        and ((resource.en and resource.en:lower() == name) or (resource.ja and resource.ja == name))
end

windower.register_event('outgoing text', function(original, modified, blocked)
    local game = overlay and overlay.stats_host and overlay.stats_host.game
    if not blocked and game then game:outgoing_text(original, modified) end
    if blocked or not original or modified == '' or not field_enabled or character_addons.field_items_enabled == false or not inventory_ready then return end
    if move_job and move_job.field and move_job.replay == original then
        move_job.replay = nil
        return
    end
    local command, args = original:match('^/(%a+)%s+(.+)$')
    command = command and command:lower()
    local tools = command and ninjutsu_commands[command] and shadow_tools
    if not tools and command ~= 'item' and command ~= 'i' then return end
    if original:find('[;\r\n]') then return end
    args = args:gsub('%s*<wait[%s%d%.]*>%s*$', '')
    local name = args:match('^"([^"]+)"%s+%S') or args:match("^'([^']+)'%s+%S")
        or args:match('^(.-)%s+"[^"]+"%s*$') or args:match('^(.-)%s+%S+%s*$')
    if not name then return end
    if windower.from_shift_jis then name = windower.from_shift_jis(name) end
    name = name:lower()
    if tools and not name:match('^utsusemi: %a+$') then return end
    local function wanted(item)
        if tools then return tools[item.id] ~= nil end
        return field_item(name, item)
    end
    -- Shihei before Shikanofuda, then the smallest stack.
    local function better(item, best)
        if not best then return true end
        if tools and tools[item.id] ~= tools[best.id] then return tools[item.id] < tools[best.id] end
        return item.count < best.count
    end

    local inventory, _, free = move_read(0, true)
    if not inventory then return end
    local carried
    for slot, item in pairs(inventory) do
        if type(slot) == 'number' and wanted(item) then return end
        local rank = tools and type(slot) == 'number' and shadow_toolbags[item.id]
        if rank and not move_available(inventory, 0, slot)
            and (not carried or rank < shadow_toolbags[carried.id]) then
            carried = {bag=0, slot=slot, id=item.id, count=item.count, ext=move_ext(item)}
        end
    end

    local function search()
        local best
        for bag = 5, 7 do
            local items = move_read(bag, true)
            for slot, item in pairs(items or {}) do
                if type(slot) == 'number' and wanted(item)
                    and better(item, best) and not move_available(items, bag, slot) then
                    best = {bag=bag, slot=slot, id=item.id, count=item.count, ext=move_ext(item)}
                end
            end
        end
        return best
    end
    local best = search()
    local toolbag
    if not best and tools then
        tools, toolbag = shadow_toolbags, true
        best = carried or search()
    end
    if not best then return end
    if move_job or pending_cast then
        move_chat((move_job and not move_job.field) and 'Wait for your bag moves to finish.' or 'Wait for your item to finish.')
        return true
    end
    local resource = res.items[best.id]
    -- An opened toolbag needs a free slot for its tools, and one more for the toolbag when it is pulled.
    local needed = (toolbag and 1 or 0) + (best.bag ~= 0 and 1 or 0)
    if free < needed then
        move_chat('Inventory is full: free ' .. (needed == 2 and 'two slots' or 'one slot') .. ' to use '
            .. resource.en .. (best.bag ~= 0 and ' from your ' .. field_bags[best.bag] or '') .. '.')
        return true
    end
    local character, server = move_identity()
    if not character or not move_integer(resource.stack, 1, 99) or best.count > resource.stack then return end
    move_job = {field='pull', command=original, character=character, server=server, item_id=best.id,
        source=best.bag, location=best.bag, destination=0, slot=best.slot, count=best.count,
        arrival_count=best.count, arrival_ext=best.ext, stack=resource.stack, keep=tools == shadow_tools,
        via_inventory=type(windower.ffxi.move_item) ~= 'function'}
    if toolbag then
        move_job.command, move_job.cast = ('/item "%s" <me>'):format(resource.en), original
    end
    next_move_poll = 0
    return true
end)

local function finish_field_item(job, message)
    move_job = nil
    if message then move_chat(message) end
    if job.refresh then build_and_send_state(true) end
    -- After an opened toolbag, Utsusemi waits out the item-use animation before it is cast.
    if job.cast and job.used_at then
        pending_cast = {command=job.cast, at=job.used_at + TOOLBAG_CAST_DELAY,
            character=job.character, server=job.server}
    end
end

local function tick_field_item(job, now)
    local resource = res.items[job.item_id]
    local name = resource.en
    if job.done then
        if job.status == 'already_carried' then
            move_job = nil
            return windower.send_command('input ' .. job.command)
        end
        local message = job.failure
        if job.status ~= 'moved' then message = name .. ': ' .. job.message end
        return finish_field_item(job, message)
    end
    if job.pending then return move_observe(job, now) end
    if job.field == 'pull' and job.location == 0 and job.keep then
        -- Ninja tools stay in Inventory, so the next Utsusemi casts at once.
        finish_field_item(job)
        return windower.send_command('input ' .. job.command)
    elseif job.field == 'pull' and job.location == 0 then
        job.field, job.replay = 'use', job.command
        job.deadline = now + 12 + (resource.cast_time or 0)
        -- Use the normal text path so GearSwap can run its own item handling.
        windower.send_command('input ' .. job.command)
    elseif job.field == 'use' then
        local items = move_read(0)
        local item = items and items[job.slot]
        local remaining = item and item.id == job.item_id and move_ext(item) == job.arrival_ext and item.count or 0
        if not items or remaining >= job.count then
            if now < job.deadline then return end
            job.failure = 'Could not confirm use of ' .. name .. '.'
            if not items or remaining > job.count or (item.status ~= 0 and now >= job.deadline + MOVE_TIMEOUT) then
                return finish_field_item(job, job.failure .. ' Check your Inventory.')
            end
            if item.status ~= 0 then return end
        end
        if remaining < job.count and not job.used_at then job.used_at = now end
        if remaining == 0 or not field_put_back or job.source == 0 then return finish_field_item(job, job.failure) end
        if item.status ~= 0 then
            if now >= job.deadline + MOVE_TIMEOUT then
                return finish_field_item(job, 'Could not put back ' .. name .. '. Check your Inventory.')
            end
            return
        end
        if now < last_move_at + MOVE_GAP then return end
        job.field, job.source, job.destination = 'return', 0, job.source
        job.count, job.arrival_count = remaining, remaining
        move_transfer(job, now)
    elseif now >= last_move_at + MOVE_GAP then
        if job.location == job.destination then return move_merge(job, now) end
        move_transfer(job, now)
    end
end

local function tick_inventory_move(now)
    local cast = pending_cast
    if cast and now >= cast.at then
        pending_cast = nil
        local character, server = move_identity()
        if character == cast.character and server == cast.server then
            windower.send_command('input ' .. cast.command)
        end
    end
    local job = move_job
    if not job or now < next_move_poll then return end
    next_move_poll = now + MOVE_POLL
    if not inventory_ready then return end
    local character, server = move_identity()
    if character ~= job.character or server ~= job.server then
        if job.field then move_job = nil; return end
        return move_finish(job, 'uncertain_session', move_partial_message(job, 'The character changed. Check your bags.'))
    end
    if job.field then return tick_field_item(job, now) end
    if job.pending then return move_observe(job, now) end
    if job.stop then
        local status = job.location == job.destination and 'moved' or 'stopped'
        return move_finish(job, status, move_partial_message(job, job.stop))
    end
    if now < last_move_at + MOVE_GAP then return end
    if job.location == job.destination then return move_merge(job, now) end
    move_transfer(job, now)
end

local function find_move(id)
    return (move_job and move_job.id == id and move_job) or move_results[id]
end

local function start_inventory_move(id, character, server, item_id, from_bag, to_bag, count, ext, chat, stack_count)
    local previous = find_move(id)
    if previous then
        if previous.character == character and previous.server == server and previous.challenge == bridge_challenge then
            send_move(previous)
        end
        return
    end
    local serial = tonumber(chat and id:sub(6) or id)
    if not serial or (not chat and serial <= last_move_id) then return end
    if not chat then last_move_id = serial end
    local job = {id=id, revision=0, character=character, server=server, item_id=item_id, source=from_bag,
        destination=to_bag, count=count, location=from_bag, ext=ext, chat=chat, challenge=bridge_challenge}
    if move_job then return move_finish(job, 'skipped', 'Another move is already running.') end
    if move_needs_scan then
        return move_finish(job, 'skipped', 'Scan your bags and check where the last move ended first.')
    end
    if not inventory_ready then return move_finish(job, 'skipped', 'Wait for your bags to finish loading.') end
    local resource = res.items[item_id]
    if not resource or not move_integer(resource.stack, 1, 99) or count > resource.stack then
        return move_finish(job, 'skipped', 'That item or amount cannot be moved in one step.')
    end
    job.stack = resource.stack
    if stack_count and (ext or job.stack == 1 or stack_count > job.stack) then
        return move_finish(job, 'skipped', 'That stack size is not valid for this item.')
    end
    job.stack_count = stack_count
    if job.stack == 1 and not ext then
        return move_finish(job, 'skipped', 'Pick the exact copy of that item first.')
    end
    if to_bag >= 8 and to_bag ~= 9 and not (resource.slots and next(resource.slots)) then
        return move_finish(job, 'skipped', 'Wardrobes only hold gear.')
    end
    local ffxi = windower.ffxi
    job.via_inventory = type(ffxi.move_item) ~= 'function'
    if job.via_inventory and ((from_bag ~= 0 and type(ffxi.get_item) ~= 'function')
        or (to_bag ~= 0 and type(ffxi.put_item) ~= 'function')) then
        return move_finish(job, 'skipped', 'This Windower build cannot move between those bags.')
    end
    -- Verify the final destination before pulling anything via Inventory.
    if job.via_inventory and from_bag ~= 0 and to_bag ~= 0 then
        local target, reason, free = move_read(to_bag, true)
        if not target or free == 0 then
            return move_finish(job, 'skipped', reason or (move_bags[to_bag] .. ' is full.'))
        end
    end
    move_job = job
    next_move_poll = 0
    move_update(job, 'queued', 'Preparing the move.')
end

local function move_request(action, parts)
    local character, server = move_identity()
    local serial = move_integer(parts[4], 1, 2147483647)
    if not listen_port or bridge_challenge == '' or parts[2] ~= session_id or parts[3] ~= bridge_challenge
        or not serial or not character or parts[5] ~= character or parts[6] ~= tostring(server) then return end
    local id = tostring(serial)
    if action == 'MOVE_START' and (#parts == 11 or #parts == 12) then
        local item = move_integer(parts[7], 1, 65535)
        local from, to = move_integer(parts[8], 0, 16), move_integer(parts[9], 0, 16)
        local count, ext = move_integer(parts[10], 1, 99), parts[11]
        local stack_count = count and move_integer(parts[12], count, 99)
        if item and count and (#parts == 11 or stack_count) and move_bags[from] and move_bags[to] and from ~= to
            and (ext == '-' or (#ext == 48 and ext:match('^%x+$'))) then
            start_inventory_move(id, character, server, item, from, to, count, ext ~= '-' and ext:lower() or nil, false, stack_count)
        end
    elseif action ~= 'MOVE_START' and #parts == 6 then
        local job = find_move(id)
        if not job or job.character ~= character or job.server ~= server or job.challenge ~= bridge_challenge then return end
        if action == 'MOVE_CANCEL' and not job.done then stop_inventory_move('Move cancelled.') end
        send_move(job)
    end
end

local function chat_move(args)
    local character, server = move_identity()
    if not character then return move_chat('Log in before moving an item.') end
    if args[1] == 'status' or args[1] == 'cancel' then
        local id = args[2] or ('chat-' .. last_chat_move_id)
        local job = find_move(id)
        if not job or job.character ~= character or job.server ~= server then return move_chat('Move not found.') end
        if args[1] == 'cancel' and not job.done then stop_inventory_move('Move cancelled.') end
        return send_move(job, true)
    end
    local from, to = move_integer(args[1], 5, 7), move_integer(args[2], 5, 7)
    local item, count = move_integer(args[3], 1, 65535), move_integer(args[4], 1, 99)
    if #args ~= 4 or not from or not to or from == to or not item or not count then
        return move_chat('Use //vn move <from bag> <to bag> <item ID> <count>. Satchel 5, Sack 6, Case 7.')
    end
    last_chat_move_id = last_chat_move_id + 1
    start_inventory_move('chat-' .. last_chat_move_id, character, server, item, from, to, count, nil, true)
end

windower.register_event('incoming chunk', function(id, original, modified, injected, blocked)
    if injected then return end
    local get_action
    if id == 0x028 then
        local parsed, action
        get_action = function()
            if not parsed then
                parsed = true
                action = windower.packets.parse_action(original)
            end
            return action
        end
        if combat.collector then
            local event = get_action()
            if event then combat.collector:action(event) end
        end
    end
    if overlay and overlay.stats_host and overlay.stats_host:incoming(id, original, blocked, get_action) then return true end
    -- Battlemod and others hide a message once they've shown their own version. The target bar still reads it.
    if overlay and overlay:incoming(id, original, blocked, get_action) then return true end
    if blocked then return end
    local lo, hi
    if type(original) == 'string' then lo, hi = original:byte(3, 4) end
    local sequence = lo and hi and (lo + 256 * hi) or nil
    if id == 0x01E or id == 0x01F or id == 0x020 then
        record_item_packet(id, original)
    elseif id == 0x01D and type(original) == 'string' and original:byte(5) == 1 then
        server_loaded, bags_loaded_at = true, socket.gettime()
    end
    if id == 0x00A or id == 0x00B then
        if inventory_ready then move_zone = move_zone + 1 end
        stop_inventory_move('Zone changed. The move stopped.')
        inventory_ready = false
        inventory_commit_pending = false
        server_slots, server_loaded, bags_loaded_at, zone_ready_at = {}, false, nil, nil
    elseif inventory_commit_pending and sequence and sequence ~= inventory_commit_pending then
        -- Wait for a different network sequence, not another chunk in the same
        -- packet. get_items() must see the committed 0x01D data first.
        inventory_commit_pending = false
        inventory_ready = true
        zone_ready_at = socket.gettime()
        next_move_poll = 0
        build_and_send_state(true)
    elseif id == 0x01D and not inventory_ready and sequence then
        inventory_commit_pending = sequence
    end
end)

if overlay then
    windower.register_event('ipc message', function(message) overlay:ipc(message) end)
    windower.register_event('outgoing chunk', function(id, original, modified, injected, blocked)
        overlay:outgoing(id, original, injected, blocked)
        if not blocked and overlay.stats_host and overlay.stats_host.game then
            overlay.stats_host.game:outgoing(id, original, injected)
        end
    end)
    for _, event in ipairs({'gain buff', 'lose buff'}) do
        windower.register_event(event, function()
            if overlay.stats_host then overlay.stats_host:buff_change() end
        end)
    end
end

local nexus_features = {
    enemy_target_bar=true, skillchain_box=true, burst_glow=true,
    info_line=true, player_bars=true, party_bars=true, g13_overlay=true, status_panel=true,
    azure_by_job=true, accept_invites=true, find_in_chat=true, field_items_enabled=true,
}

local function wire_parts(line)
    local parts = {}
    for part in line:gmatch('[^|]+') do parts[#parts + 1] = part end
    return parts
end

local function apply_character_features(was_azure)
    if overlay then
        local parts = wire_parts(overlay.saved or '0|1|nexus|global|100|0|0')
        -- The configure methods own teardown. Treat the masked values as already saved
        -- for this call so only the shared defaults ever reach the shared files.
        local saved = overlay.saved
        if character_addons.enemy_target_bar == false then parts[1] = '0' end
        if character_addons.skillchain_box == false and parts[8] then parts[8] = '0' end
        overlay.saved = table.concat(parts, '|')
        overlay:configure(parts)
        overlay.saved = saved

        local burst_saved = overlay.burst_saved
        local burst = wire_parts(burst_saved or 'veil|1|0|0|normal')
        if character_addons.burst_glow == false then
            burst = {'off', burst[2], '0', '0', burst[5] or 'normal'}
        end
        overlay.burst_saved = table.concat(burst, '|')
        overlay:configure_burst(unpack(burst))
        overlay.burst_saved = burst_saved
    end
    if small_addons then
        local saved = small_addons.saved
        local parts = wire_parts(saved or '0|0|0|0|0|0|0|global|-|boxes')
        if not parts[10] or parts[10]:find(',', 1, true) then
            table.insert(parts, 10, small_addons.settings.look)
        end
        if character_addons.azure_by_job == false or character_addons.azuresets ~= nil then parts[1] = '0' end
        if character_addons.accept_invites == false then parts[2] = '0' end
        if character_addons.find_in_chat == false then parts[3] = '0' end
        if character_addons.info_line == false then parts[4] = '0' end
        for i = 11, #parts do
            if character_addons.player_bars == false then parts[i] = parts[i]:gsub('^player,1,', 'player,0,') end
            if character_addons.party_bars == false then parts[i] = parts[i]:gsub('^party,1,', 'party,0,') end
        end
        local effective = table.concat(parts, '|')
        small_addons.saved = effective
        small_addons:configure(effective)
        small_addons.saved = saved
        if not was_azure and small_addons.settings.azure then
            small_addons.last_job = nil
            small_addons:job_event(2)
        end
    end
end

local function announce_g13_choice()
    windower.send_command('nexus_overlay g13_overlay ' .. (character_addons.g13_overlay == false and 'off' or 'on'))
end

local function announce_panel_choice()
    local on = character_addons.status_panel
    windower.send_command('nexus_overlay panel_character ' .. (on == nil and 'default' or on and 'on' or 'off'))
end

windower.register_event('unhandled command', function(command, topic, value, offset, span, height)
    if command == 'nexus_overlay' and topic == 'g13_overlay' and value == 'query' then
        announce_g13_choice()
        return true
    elseif command == 'nexus_overlay' and topic == 'panel_character' and value == 'query' then
        windower.send_command('nexus_overlay layout ' .. (layout.active and 'on' or 'off'))
        announce_panel_choice()
        return true
    elseif command == 'nexus_overlay' and topic == 'panel_bounds' then
        layout.panel = nil
        local x,y,w,h=tonumber(value),tonumber(offset),tonumber(span),tonumber(height)
        if x and y and w and h and w>0 and h>0 and w<=1000 and h<=1000 then
            layout.panel={id='nexus.status_panel',label='Job Status Panel',x=x,y=y,w=w,h=h}
        end
        return true
    elseif command == 'nexus_overlay' and value == 'query' and (topic == 'all' or topic == 'enemy_target_bar'
            or topic == 'skillchain' or topic == 'clean_screen') then
        -- S53: nothing drawn by Nexus (overlays off) answers "off", so the asker draws its own.
        if overlay then
            overlay:announce_state(topic)
        else
            for _, name in ipairs(topic == 'all' and {'enemy_target_bar', 'skillchain', 'clean_screen'} or {topic}) do
                windower.send_command('nexus_overlay ' .. name .. ' off')
            end
        end
        if topic == 'all' then announce_g13_choice() end
        return true
    elseif command == 'nexus_overlay' and topic == 'g13_rail' then
        combat.g13_dock_rail(value, tonumber(offset), tonumber(span))
        return true
    end
end)

local function apply_addon_characters(msg, parts)
    if #parts < 4 or parts[2] ~= session_id or bridge_challenge == '' or parts[3] ~= bridge_challenge
        or msg:find('||', 1, true) or msg:sub(-1) == '|' then return end
    local player = windower.ffxi.get_player()
    if not player or not player.name or player.name:lower() ~= parts[4] then return end
    local choices = {}
    for i = 5, #parts do
        local name, on = parts[i]:match('^([a-z0-9_][a-z0-9_.%-]*),([01])$')
        if not name or name == 'vanadielnexus' then return end
        choices[name] = on == '1'
    end
    local values = table.concat(parts, '|', 4)
    if values ~= character_addons_wire then
        local g13_changed = not character_addons_wire
            or (character_addons.g13_overlay == false) ~= (choices.g13_overlay == false)
        local panel_changed = character_addons.status_panel ~= choices.status_panel
        character_addons, character_addons_wire = choices, values
        apply_character_features(small_addons and small_addons.settings.azure)
        if g13_changed then announce_g13_choice() end
        if panel_changed then announce_panel_choice() end
    end
    -- LuaCore does not expose the loaded addons. Track only our own commands (ADDON ones too, F15).
    local changed = false
    for name, on in pairs(choices) do
        if not nexus_features[name] and addon_commands[name] ~= on then
            if not on then
                windower.send_command('lua unload ' .. name)
                addon_commands[name] = false
                changed = true
            elseif windower.addon_path and windower.file_exists and
                windower.file_exists(windower.addon_path .. '../' .. name .. '/' .. name .. '.lua') then
                windower.send_command('lua load ' .. name)
                addon_commands[name] = true
                changed = true
            end
        end
    end
    if changed then send_addon_state() end
end

-- F10 hotkey is intentionally NOT bound so F8-F12 and modifiers stay free for GearSwap.
windower.register_event('load', function()
    if overlay then
        overlay.moved = function(id, x, y)
            send_message('LAYOUT_DRAGGED', string.format(',"positions":{"%s":[%d,%d]}', id, x, y))
        end
        overlay:load()
    end
    if small_addons then small_addons:job_event(2) end
    build_and_send_state(true)
end)

windower.register_event('job change', function()
    if overlay and overlay.stats_host then overlay.stats_host:reset_context(false, true) end
    if overlay then overlay:job_change() end
    if small_addons then small_addons:job_event(2) end
    build_and_send_state(true)
end)

windower.register_event('zone change', function()
    if overlay and overlay.stats_host then overlay.stats_host:reset_context(false) end
    combat.zone()
    if small_addons then small_addons.invite = nil end
    if overlay then overlay:reset() end
    stop_inventory_move('Zone changed. The move stopped.')
    build_and_send_state(false)
end)

windower.register_event('unload', function()
    if overlay and overlay.stats_host then overlay.stats_host:reset_context(true) end
    combat.disconnect()
    if layout.active then layout_clear() end
    if overlay then overlay:unload() end
    send_presence('GOODBYE')
end)

windower.register_event('logout', function()
    if overlay and overlay.stats_host then overlay.stats_host:reset_context(true) end
    combat.disconnect()
    if layout.active then layout_clear() end
    addon_commands = {}
    if character_addons_wire then
        local g13_was_off = character_addons.g13_overlay == false
        local panel_override = character_addons.status_panel ~= nil
        character_addons, character_addons_wire = {}, nil
        apply_character_features(small_addons and small_addons.settings.azure)
        if g13_was_off then announce_g13_choice() end
        if panel_override then announce_panel_choice() end
    end
    if small_addons then small_addons:reset() end
    if overlay then
        overlay:reset()
        overlay.party_known = nil
    end
    inventory_ready = false
    inventory_commit_pending = false
    pending_cast = nil
    if move_job and move_job.field then
        move_job = nil
    elseif move_job then
        local message = move_partial_message(move_job, 'Logged out. Check your bags before trying again.')
        move_finish(move_job, move_job.pending and 'uncertain_session' or 'stopped', message)
    end
    send_presence('GOODBYE')
    -- The app retires the old ID on GOODBYE, even when LuaCore stays loaded.
    session_id = new_session_id()
    bridge_challenge = ''
end)

windower.register_event('login', function()
    if small_addons then small_addons:job_event(5) end
    build_and_send_state(false)
end)

if small_addons then
    windower.register_event('party invite', function(sender) small_addons:party_invite(sender) end)
end

windower.register_event('addon command', function(cmd, ...)
    cmd = cmd and cmd:lower() or 'help'
    local args = {...}
    if cmd == 'scan' then
        if build_and_send_state(true) then move_needs_scan = false end
        windower.add_to_chat(207, '[VanadielNexus] Scanned all 17 bags and your storage slips and sent update to overlay.')
    elseif cmd == 'find' and small_addons then
        small_addons:find(table.concat(args, ' '):match('^%s*(.-)%s*$'), bridge_challenge, function(query, id)
            send_message('INVENTORY_FIND', string.format(',"query":"%s","request_id":%d', json_escape(query), id))
        end)
    elseif cmd == 'parse' then
        if combat.collector and not combat.command(args[1] and args[1]:lower(), args[2] and args[2]:lower()) then
            windower.add_to_chat(207, '[Nexus] //vn parse start | pause | reset | report p/l/l2')
        end
    elseif cmd == 'loot' and overlay and overlay.stats_host then
        local done = overlay.stats_host:command('loot', args[1] and args[1]:lower() or 'show')
        if done == 'off' then
            windower.add_to_chat(207, '[Nexus] Loot pop-ups are off. Turn them on with //vn loot on.')
        elseif done == 'empty' then
            windower.add_to_chat(207, '[Nexus] The treasure pool is empty.')
        elseif not done then
            windower.add_to_chat(207, '[Nexus] //vn loot [show|on|off|toggle|reset]')
        end
    elseif (cmd == 'stats' or cmd == 'bags') and overlay and overlay.stats_host then
        local intent = args[1] and args[1]:lower() or 'toggle'
        if not overlay.stats_host:command(cmd, intent) then
            windower.add_to_chat(207, '[Nexus] //vn ' .. cmd .. ' [on|off|toggle|reset]')
        end
    elseif cmd == 'dock' then
        local target = args[1] and args[1]:lower()
        local intent = args[2] and args[2]:lower() or 'toggle'
        if intent ~= 'toggle' and intent ~= 'open' and intent ~= 'close' then return end
        if target == 'parser' then combat.toggle_dock(intent)
        elseif target == 'g13' then windower.send_command('nexus_overlay g13_dock ' .. intent)
        else windower.add_to_chat(207, '[Nexus] //vn dock parser | g13') end
    elseif cmd == 'move' then
        chat_move(args)
    elseif cmd == 'moved' and args[1] == 'g13' and overlay then   -- sent by the G13 overlay after a drag
        local x, y = tonumber(args[2]), tonumber(args[3])
        local player = windower.ffxi.get_player()
        if x and y and player then overlay:save_spot('g13', player.name, x, y) end
    elseif cmd == 'layout' then
        local sub = args[1] and args[1]:lower()
        if sub == 'save' or sub == 'cancel' then
            layout_finish(sub == 'save')
        elseif layout.active then
            layout_finish(false)
        else
            send_message('LAYOUT_REQUEST')
            layout.asked = socket.gettime()
            windower.add_to_chat(207, '[VanadielNexus] Asking the app for your layout. Vana\'diel Nexus must be open.')
        end
    else
        windower.add_to_chat(207, '[VanadielNexus] Commands: //vn scan | //vn layout (no keys are bound).')
    end
end)

local function wake_inventory_move()
    next_move_poll = 0
end
windower.register_event('add item', wake_inventory_move)
windower.register_event('remove item', wake_inventory_move)

local last_poll = 0
local last_heartbeat = 0
windower.register_event('prerender', function()
    if small_addons then small_addons:tick() end
    if overlay then
        overlay:frame(layout.active)
        if overlay.stats_host then overlay.stats_host:frame(layout.active, inventory_ready) end
    end
    if combat.collector then
        combat.board_visibility()
        if combat.dock then combat.dock_frame() end
        if combat.board then combat.board_frame() end
    end
    if layout.active then
        local ws = windower.get_windower_settings()
        for _, f in ipairs(layout.frames) do
            local x, y = f.box:pos()
            local px, py = layout_position(x, y, f.w, f.h, ws)
            if x ~= px or y ~= py then f.box:pos(px, py) end
            x, y = px, py
            f.label:pos(x + 4, y + 2)
        end
    end
    local wall = socket.gettime()
    local now = os.clock()
    if now - last_poll < 0.25 then
        tick_inventory_move(wall)
        return
    end
    last_poll = now
    if last_mog_access ~= nil and last_mog_access ~= mog_bags_open() then build_and_send_state(false) end
    if wall - last_heartbeat >= HEARTBEAT_SECONDS or wall < last_heartbeat then
        last_heartbeat = wall
        send_presence('HEARTBEAT')
    end

    for _ = 1, 32 do
        local msg = udp_in:receive()
        if not msg then break end
        local parts = wire_parts(msg)
        local action = parts[1]
        if action == 'SCAN' then
            if not parts[2] then
                build_and_send_state(true)
            elseif parts[3] == session_id and #parts[2] == 32 and parts[2]:match('^%x+$') then
                if bridge_challenge ~= parts[2] and move_job and not move_job.chat and not move_job.field then
                    stop_inventory_move('The app connection changed. The move stopped.')
                end
                if bridge_challenge ~= parts[2] then
                    combat.disconnect()
                    if overlay then overlay.party_casts = nil end
                    if overlay and overlay.stats_host then overlay.stats_host:reset_buff_casters() end
                end
                bridge_challenge = parts[2]
                local token = parts[4]
                if token and (#token ~= 16 or not token:match('^%x+$')) then token = nil end
                if build_and_send_state(true, token) then move_needs_scan = false end
                if next(addon_commands) ~= nil then send_addon_state() end
            elseif parts[3] ~= session_id then
                -- A bridge still targeting the prior load needs discovery,
                -- never adoption of a nonce meant for another Lua instance.
                build_and_send_state(false)
            end
        elseif action == 'PARSER_COMMAND' and combat.collector then
            if parts[2] == session_id and parts[3] == bridge_challenge and bridge_challenge ~= ''
                and tonumber(parts[4]) == combat.generation and #msg <= 256
                and not msg:find('||', 1, true) and msg:sub(-1) ~= '|'
                and ((#parts == 5 and parts[5] ~= 'report') or (#parts == 6 and parts[5] == 'report')) then
                combat.command(parts[5], parts[6])
            end
        elseif action == 'ADDON_CHARACTERS' then
            apply_addon_characters(msg, parts)
        elseif action == 'BUFF_CASTERS' and overlay and overlay.stats_host then
            if #parts == 7 and #msg <= 1300 and parts[2] == session_id
                and bridge_challenge ~= '' and parts[3] == bridge_challenge
                and not msg:find('||', 1, true) and msg:sub(-1) ~= '|' then
                overlay.stats_host:receive_buff_casters(parts[4], parts[5], parts[6], parts[7])
            end
        elseif action == 'STAT_OVERLAYS' and small_addons then
            if #parts == 4 and #msg <= 1300 and parts[2] == session_id
                and bridge_challenge ~= '' and parts[3] == bridge_challenge
                and not msg:find('||', 1, true) and msg:sub(-1) ~= '|' then
                local kind, opts = small_addons:configure_stat_overlay(parts[4])
                if kind and overlay and overlay.stats_host then overlay.stats_host:configure(kind, opts) end
            end
        elseif action == 'PARTY_BARS' and overlay then
            if (#parts == 8 or #parts == 9) and #msg <= 256 and parts[2] == session_id
                and bridge_challenge ~= '' and parts[3] == bridge_challenge
                and not msg:find('||', 1, true) and msg:sub(-1) ~= '|' then
                overlay:configure_party_bars(unpack(parts, 4))
            end
        elseif action == 'PARTY_EXTRAS' and overlay then
            if (#parts == 7 or #parts == 12) and #msg <= 1300 and parts[2] == session_id
                and bridge_challenge ~= '' and parts[3] == bridge_challenge
                and not msg:find('||', 1, true) and msg:sub(-1) ~= '|' then
                overlay:configure_party_extras(unpack(parts, 4))
            end
        elseif action == 'INFO_PILLS' and overlay then
            if #parts == 6 and #msg <= 256 and parts[2] == session_id
                and bridge_challenge ~= '' and parts[3] == bridge_challenge
                and not msg:find('||', 1, true) and msg:sub(-1) ~= '|' then
                overlay:configure_info_pills(table.concat(parts, '|', 4, 6))
            end
        elseif action == 'OVERLAY_LOOK' and overlay then
            if (#parts == 12 or #parts == 14 or #parts == 15 or #parts == 18 or #parts == 19) and parts[2] == session_id and bridge_challenge ~= ''
                and parts[3] == bridge_challenge and #msg <= 256
                and not msg:find('||', 1, true) and msg:sub(-1) ~= '|' then
                overlay:configure({unpack(parts, 4)})
                if character_addons_wire then
                    apply_character_features(small_addons and small_addons.settings.azure)
                end
            end
        elseif action == 'OVERLAY_FONTS' and overlay then
            -- F22 + parser: target|skillchain|info|player|party[|parser] font names chosen in the app.
            if (#parts == 8 or #parts == 9) and parts[2] == session_id and bridge_challenge ~= ''
                and parts[3] == bridge_challenge and #msg <= 256
                and not msg:find('||', 1, true) and msg:sub(-1) ~= '|' then
                local fonts, kinds = {}, {'target', 'skillchain', 'info', 'player', 'party', 'parser'}
                for i = 1, #parts - 3 do
                    local font = parts[i + 3]
                    if #font > 32 or not font:match('^%a[%w %-]*$') then fonts = nil; break end
                    fonts[kinds[i]] = font
                end
                if fonts then
                    overlay:set_fonts(fonts)
                    if combat.board then combat.board_settings_changed() end
                end
            end
        elseif action == 'BURST_LOOK' and overlay then
            if (#parts == 6 or #parts == 8) and parts[2] == session_id and bridge_challenge ~= ''
                and parts[3] == bridge_challenge and #msg <= 256
                and not msg:find('||', 1, true) and msg:sub(-1) ~= '|' then
                overlay:configure_burst(unpack(parts, 4))
                if character_addons_wire then
                    apply_character_features(small_addons and small_addons.settings.azure)
                end
            end
        elseif (action == 'SMALL_ADDONS' or action == 'INVENTORY_FIND_RESULT') and small_addons then
            if parts[2] == session_id and bridge_challenge ~= '' and parts[3] == bridge_challenge
                and not msg:find('||', 1, true) and msg:sub(-1) ~= '|' then
                if action == 'SMALL_ADDONS' and #msg <= 1300 and #parts >= 12 and #parts <= 28 then
                    local board_line, dock_line, g13_dock_line
                    local sizes_line
                    if parts[#parts]:match('^overlaysizes,') then sizes_line = table.remove(parts) end
                    if parts[#parts]:match('^g13dock,') then g13_dock_line = table.remove(parts) end
                    if parts[#parts]:match('^parserdock,') then dock_line = table.remove(parts) end
                    if parts[#parts]:match('^parserboard,') then
                        board_line = table.remove(parts)
                    end
                    local name, generation = parts[#parts]:match('^parser,([%l%-]+),(%d+)$')
                    if name and #generation <= 10 and (name == '-' or (#name <= 16 and name:match('^%l+$'))) then
                        parts[#parts] = nil
                        generation = tonumber(generation)
                    else
                        name = nil
                    end
                    local values = table.concat(parts, '|', 4)
                    local wire_changed = #parts <= 23 and small_addons_wire ~= values
                    if wire_changed then
                        small_addons_wire = values
                        local was_enabled = small_addons.settings.azure
                        small_addons:configure(values)
                        if character_addons_wire then
                            apply_character_features(was_enabled)
                        elseif not was_enabled and small_addons.settings.azure then
                            small_addons.last_job = nil
                            small_addons:job_event(2)
                        end
                    end
                    if #parts <= 23 then
                        small_addons:configure_g13_dock(g13_dock_line)
                        if overlay then overlay:configure_overlay_sizes(sizes_line) end
                    end
                    if #parts <= 23 and name and generation >= combat.generation then
                        local changed = board_line and small_addons:configure_parser_board(board_line)
                        local dock_changed = small_addons:configure_parser_dock(dock_line)
                        local follows_player = wire_changed and small_addons.parser_board and small_addons.parser_board.look == 'same'
                        if generation > combat.generation then
                            combat.configure(name, generation)
                        elseif changed or dock_changed or follows_player then
                            combat.board_settings_changed()
                        end
                    end
                elseif action == 'INVENTORY_FIND_RESULT' and #msg <= 8192 and #parts <= 25 then
                    small_addons:find_result(tonumber(parts[4]), table.concat(parts, '|', 5))
                end
            end
        elseif action == 'FIELD_ITEMS' then
            if msg:match('^FIELD_ITEMS|[^|]+|[^|]+|[01]|[01]$') then field_settings(parts) end
        elseif action == 'MOVE_START' or action == 'MOVE_STATUS' or action == 'MOVE_CANCEL' then
            if #msg <= 512 and not msg:find('||', 1, true) and msg:sub(-1) ~= '|' then
                move_request(action, parts)
            end
        elseif action == 'SCAN_GS' then
            windower.send_command('gs validate')
            build_and_send_state(true)
        elseif action == 'GS' and parts[2] then
            windower.send_command('gs c ' .. parts[2])
        elseif action == 'WARP' and parts[2] then
            windower.send_command(parts[2])
        elseif action == 'ADDON' and parts[2] and parts[3] then
            windower.send_command('lua ' .. parts[2] .. ' ' .. parts[3])
            -- Keep the per-character memory true when the app loads or unloads an addon directly.
            if parts[2] == 'load' or parts[2] == 'unload' then
                addon_commands[parts[3]:lower()] = parts[2] == 'load'
                send_addon_state()
            end
        elseif action == 'CMD' and parts[2] then
            windower.send_command(parts[2])
        elseif action == 'LAYOUT_BEGIN' then
            layout.items = {}
        elseif action == 'LAYOUT_ITEM' and #parts >= 7 then
            local x, y, w, h = tonumber(parts[3]), tonumber(parts[4]), tonumber(parts[5]), tonumber(parts[6])
            if x and y and w and h then
                table.insert(layout.items, {id = parts[2], x = x, y = y, w = w, h = h, label = parts[7]})
            end
        elseif action == 'LAYOUT_SHOW' then
            layout.asked = nil
            layout_show()
        end
    end
    if layout.asked and socket.gettime() - layout.asked > 3 then
        layout.asked = nil
        local player = windower.ffxi.get_player()
        windower.add_to_chat(207, '[VanadielNexus] No layout came back. Open Vana\'diel Nexus, pick '
            .. (player and player.name or 'this character') .. ' at the top, then try again.')
    end
    tick_inventory_move(wall)
end)
