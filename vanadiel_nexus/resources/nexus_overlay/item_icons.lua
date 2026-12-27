-- One item icon at a time: EquipViewer's copy when it is installed, else read from the player's own game files
-- and kept in data/item-icons. The same record layout as core/item_icon_dat.py. See NOTICES.md.
local Icons = {}

local files = {
    {0x0000, 0x0FFF, '118/106'}, {0x1000, 0x1FFF, '118/107'}, {0x2000, 0x21FF, '118/110'},
    {0x2200, 0x27FF, '301/115'}, {0x2800, 0x3FFF, '118/109'}, {0x4000, 0x59FF, '118/108'},
    {0x5A00, 0x6FFF, '286/73'}, {0x7000, 0x73FF, '217/21'}, {0x7400, 0x77FF, '288/80'},
    {0xF000, 0xF1FF, '288/67'}, {0xFFFF, 0xFFFF, '174/48'},
}
local RECORD, PALETTE = 0x1400, 0x2BD
local char, floor = string.char, math.floor

local function le32(n)
    return char(n % 256, floor(n / 256) % 256, floor(n / 65536) % 256, floor(n / 16777216) % 256)
end

-- Every byte is stored turned by three bits.
local function turned(byte) return (byte % 32) * 8 + floor(byte / 32) end

function Icons.bitmap(record, item)
    if #record ~= RECORD or turned(record:byte(1)) + turned(record:byte(2)) * 256 ~= item then return end
    local palette, seen = {}, false
    for i = 0, 255 do
        local b, g, r, a = record:byte(PALETTE + i * 4 + 1, PALETTE + i * 4 + 4)
        palette[i] = char(turned(b), turned(g), turned(r), math.min(255, turned(a) * 2))
    end
    local pixels = {}
    for i = 1, 1024 do
        local color = palette[turned(record:byte(PALETTE + 1024 + i))]
        pixels[i], seen = color, seen or color:byte(4) > 0
    end
    if not seen then return end
    -- BITMAPV4HEADER with the masks spelled out, which keeps the see-through parts.
    return 'BM' .. le32(122 + 4096) .. '\0\0\0\0' .. le32(122) .. le32(108) .. le32(32) .. le32(32)
        .. '\1\0\32\0' .. le32(3) .. le32(4096) .. ('\0'):rep(16)
        .. '\0\0\255\0' .. '\0\255\0\0' .. '\255\0\0\0' .. '\0\0\0\255' .. 'BGRs' .. ('\0'):rep(48)
        .. table.concat(pixels)
end

local function extract(item, out)
    for _, entry in ipairs(files) do
        if item >= entry[1] and item <= entry[2] then
            local dat = io.open(windower.ffxi_path .. '/ROM/' .. entry[3] .. '.DAT', 'rb')
            if not dat then return end
            dat:seek('set', (item - entry[1]) * RECORD)
            local record = dat:read(RECORD)
            dat:close()
            local bitmap = record and Icons.bitmap(record, item)
            local file = bitmap and io.open(out, 'wb')
            if not file then return end
            local written = file:write(bitmap)
            return file:close() and written and out
        end
    end
end

function Icons.path(item, data_dir)
    local shared = (windower.windower_path or windower.addon_path .. '../../') .. 'addons/equipviewer/icons/'
    for _, name in ipairs{'32/' .. item .. '.png', item .. '.png', item .. '.bmp'} do
        if windower.file_exists(shared .. name) then return shared .. name end
    end
    local dir = data_dir .. 'item-icons/'
    local own = dir .. item .. '.bmp'
    if windower.file_exists(own) then return own end
    if not windower.dir_exists(data_dir) then windower.create_dir(data_dir) end
    if not windower.dir_exists(dir) then windower.create_dir(dir) end
    return extract(item, own)
end

return Icons
