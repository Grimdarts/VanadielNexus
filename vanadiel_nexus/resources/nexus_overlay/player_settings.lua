-- Keep a first-use copy of the old XML in Nexus's own addon data.
local Settings = {classic = {ffxiv = true, ffxi = true, ['ffxiv-legacy'] = true}}

local function read(path)
    local file = io.open(path, 'rb')
    if not file then return end
    local data = file:read(65538)
    file:close()
    return data and #data <= 65537 and data or nil
end

local function tree(node)
    local result = {}
    for _, child in ipairs(node.children) do
        if child.type == 'tag' then result[child.name:lower()] = tree(child) end
        if child.type == 'text' then return child.value end
    end
    return result
end

local function merge(base, overrides)
    for key, value in pairs(type(overrides) == 'table' and overrides or {}) do
        if type(value) == 'table' then
            base[key] = merge(type(base[key]) == 'table' and base[key] or {}, value)
        else
            base[key] = value
        end
    end
    return base
end

local function section(t, key)
    return type(t[key]) == 'table' and t[key] or {}
end

local function number(value, default, lo, hi)
    return math.max(lo, math.min(hi, tonumber(value) or default))
end

local function rgb(t, r, g, b)
    return {number(t.red, r, 0, 255), number(t.green, g, 0, 255), number(t.blue, b, 0, 255)}
end

local function flag(value, default)
    if type(value) == 'string' then value = value:lower() end
    if value == 'true' or value == '1' then return true end
    if value == 'false' or value == '0' then return false end
    return default
end

local function load_xml(source, target, id, xml, exists, make_dir, directory)
    local raw = read(target)
    if not raw then
        local original = read(source .. 'data/settings.xml')
        raw = (exists(source) and '1' or '0') .. (original and #original <= 65536 and original or '')
        make_dir(directory)
        local file = io.open(target, 'wb')
        if file then file:write(raw); file:close() end
    end
    local ok, root = pcall(xml.parse, raw:sub(2))
    local found = raw:sub(1, 1) == '1'
    if not ok or not root or root.name:lower() ~= 'settings' then return {}, found end
    local values = tree(root)
    if type(values) ~= 'table' then return {}, found end
    return merge(merge({}, values.global), values[id]), found
end

function Settings.load(path, addons, character, xml, exists, make_dir)
    local id = character:lower()
    local player, pet, has_player, has_pet = {}, {}, false, false
    if id:match('^[a-z]+$') then
        player, has_player = load_xml(addons .. 'xivbar/', path .. 'player-bars-player-' .. id .. '.backup',
            id, xml, exists, make_dir, path)
        pet, has_pet = load_xml(addons .. 'XIVPetBar/', path .. 'player-bars-pet-' .. id .. '.backup',
            id, xml, exists, make_dir, path)
    end
    local bars, theme, texts = section(player, 'bars'), section(player, 'theme'), section(player, 'texts')
    local bar = section(theme, 'bar')
    local stroke, color = section(texts, 'stroke'), section(texts, 'color')
    return {
        look = Settings.classic[theme.name] and theme.name or (has_player and 'ffxiv' or 'framed'),
        compact = flag(theme.compact, false),
        x = number(bars.offsetx, 0, -8192, 8192), y = number(bars.offsety, 0, -8192, 8192),
        full = bar, compact_bar = section(bar, 'compact'), dim = flag(theme.dimtpbar, true),
        font = type(texts.font) == 'string' and texts.font:sub(1, 64) or 'sans-serif',
        size = number(texts.size, 14, 6, 48), text_offset = number(texts.offset, 0, -100, 100),
        color = rgb(color, 253, 252, 250), text_alpha = number(color.alpha, 255, 0, 255),
        stroke = rgb(stroke, 50, 50, 50), stroke_alpha = number(stroke.alpha, 200, 0, 255),
        stroke_width = number(stroke.width, 2, 0, 6), full_tp = rgb(section(texts, 'fulltpcolor'), 80, 180, 250),
        pet_look = Settings.classic[pet.theme] and pet.theme or 'same', pet_compact = flag(pet.compact, false),
        pet_size = number(pet.scale, 1, 0.5, 2), pet_name_size = number(pet.namesize, 11, 6, 32),
        pet_x = number(pet.offsetx, 0, -8192, 8192), pet_y = number(pet.offsety, 0, -8192, 8192),
        extras = flag(pet.extras, true), charge = number(pet.readychargeseconds, 30, 1, 300),
        has_pet_settings = has_pet,
    }
end

function Settings.geometry(legacy, compact, pet)
    local width, bar, gap = compact and 422 or 472, compact and 116 or 132, compact and 16 or 18
    local custom = not pet and (compact and legacy.compact_bar or legacy.full) or {}
    return width, number(custom.width, bar, 1, 600), number(custom.spacing, gap, 0, 100),
        number(custom.offset, 0, -100, 100)
end

return Settings
