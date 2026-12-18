--[[
Game status icon extraction for the Nexus target bar. See NOTICES.md.

Reads the game's status icon DAT (ROM\119\57) and writes one PNG per status ID.
For example, 2.png is Sleep.

The DAT holds 640 entries of 0x1800 bytes. Entry N is status id N: a 32x32 bitmap whose
BITMAPINFOHEADER sits at 0x295, rows bottom-up, either 32-bit BGRA or 8-bit with a 256-color BGRA
palette. Game icons use alpha 0..0x80 (doubled here).
PNGs are written uncompressed (stored deflate block), which needs no zlib.
--]]

local status_icons = {}

local ENTRY = 0x1800
local HEADER_AT = 0x295
local PIXELS_AT = HEADER_AT + 40
local SIZE = 32
local ROW = SIZE * 4

local byte, char, sub = string.byte, string.char, string.sub
local band, bxor, rshift, bnot
local crc_table

local function ensure_crc()
    if crc_table then return end
    local bit = require('bit')
    band, bxor, rshift, bnot = bit.band, bit.bxor, bit.rshift, bit.bnot
    crc_table = {}
    for n = 0, 255 do
        local c = n
        for _ = 1, 8 do
            c = band(c, 1) == 1 and bxor(0xEDB88320, rshift(c, 1)) or rshift(c, 1)
        end
        crc_table[n] = c
    end
end

local function u16(s, at) local a, b = byte(s, at + 1, at + 2) return a + b * 0x100 end
local function u32(s, at) return u16(s, at) + u16(s, at + 2) * 0x10000 end

local function crc32(s)
    ensure_crc()
    local c = 0xFFFFFFFF
    for i = 1, #s do
        c = bxor(crc_table[band(bxor(c, byte(s, i)), 0xFF)], rshift(c, 8))
    end
    return bnot(c)
end

local function adler32(s)
    local a, b = 1, 0
    for i = 1, #s do
        a = (a + byte(s, i)) % 65521
        b = (b + a) % 65521
    end
    return b * 65536 + a
end

local function be32(n)
    ensure_crc()
    return char(band(rshift(n, 24), 0xFF), band(rshift(n, 16), 0xFF), band(rshift(n, 8), 0xFF), band(n, 0xFF))
end

local function chunk(kind, data)
    return be32(#data)..kind..data..be32(crc32(kind..data))
end

local function png(raw)
    local len = #raw   -- 32 rows of 129 bytes, well under one stored block's 65535
    local zlib = '\120\1\1'..char(len % 256, math.floor(len / 256), 255 - len % 256, 255 - math.floor(len / 256))
        ..raw..be32(adler32(raw))
    return '\137PNG\r\n\26\n'
        ..chunk('IHDR', be32(SIZE)..be32(SIZE)..'\8\6\0\0\0')
        ..chunk('IDAT', zlib)
        ..chunk('IEND', '')
end

-- BGRA pixels (bottom-up) to PNG scanlines (top-down RGBA, filter byte 0); nil if fully transparent
local function scanlines(bgra)
    local max_alpha = 0
    for i = 4, #bgra, 4 do
        local a = byte(bgra, i)
        if a > max_alpha then max_alpha = a end
    end
    if max_alpha == 0 then return nil end
    local scale = max_alpha <= 0x80 and 2 or 1
    local rows = {}
    for y = SIZE - 1, 0, -1 do
        local src = sub(bgra, y * ROW + 1, (y + 1) * ROW)
        rows[#rows + 1] = '\0'..src:gsub('(.)(.)(.)(.)', function(b, g, r, a)
            return r..g..b..char(math.min(255, byte(a) * scale))
        end)
    end
    return table.concat(rows)
end

local function entry_pixels(entry)
    if u32(entry, HEADER_AT) ~= 40 or u32(entry, HEADER_AT + 4) ~= SIZE or u32(entry, HEADER_AT + 8) ~= SIZE then
        return nil
    end
    local bpp = u16(entry, HEADER_AT + 14)
    if bpp == 32 then
        return sub(entry, PIXELS_AT + 1, PIXELS_AT + SIZE * ROW)
    elseif bpp == 8 then
        local palette = {}
        for i = 0, 255 do
            palette[char(i)] = sub(entry, PIXELS_AT + i * 4 + 1, PIXELS_AT + i * 4 + 4)
        end
        return (sub(entry, PIXELS_AT + 1024 + 1, PIXELS_AT + 1024 + SIZE * SIZE):gsub('.', palette))
    end
end

local function exists(file)
    local f = io.open(file, 'rb')
    if f then f:close() end
    return f ~= nil
end

local function clean_path(path)
    local norm = path:gsub('\\', '/'):gsub('/+$', '')
    local parts = {}
    local prefix = ''
    local rest = norm
    local drive, after = norm:match('^([A-Za-z]:)(/.*)$')
    if drive then
        prefix, rest = drive, after
    elseif norm:sub(1, 1) == '/' then
        prefix = '/'
    end
    for seg in rest:gmatch('[^/]+') do
        if seg == '..' then
            if #parts > 0 and parts[#parts] ~= '..' then
                table.remove(parts)
            elseif prefix == '' then
                parts[#parts + 1] = seg
            end
        elseif seg ~= '.' then
            parts[#parts + 1] = seg
        end
    end
    if prefix == '/' then
        return '/' .. table.concat(parts, '/')
    elseif prefix ~= '' then
        return prefix .. '/' .. table.concat(parts, '/')
    end
    return table.concat(parts, '/')
end

local function trim(s)
    return (s:gsub('^%s+', ''):gsub('%s+$', ''))
end

-- Reads XIPivot's data/settings.xml and returns the <overlays> list in configured order.
function status_icons.xipivot_overlays(xml_path)
    local f = io.open(xml_path, 'rb')
    if not f then return {} end
    local raw = f:read(65536)
    f:close()
    if type(raw) ~= 'string' or raw == '' then return {} end
    local lower = raw:lower()
    local g_start, g_end = lower:find('<global>', 1, true)
    local scope = raw
    if g_start then
        local close_start = lower:find('</global>', g_end + 1, true)
        if close_start then scope = raw:sub(g_end + 1, close_start - 1) end
    end
    local s_lower = scope:lower()
    local o_start, o_end = s_lower:find('<overlays>', 1, true)
    if not o_start then return {} end
    local o_close = s_lower:find('</overlays>', o_end + 1, true)
    if not o_close then return {} end
    local list_text = scope:sub(o_end + 1, o_close - 1)
    local overlays = {}
    for entry in list_text:gmatch('[^,]+') do
        local name = trim(entry)
        if name ~= '' and not name:find('[/\\]') and not name:find('..', 1, true) then
            overlays[#overlays + 1] = name
        end
    end
    return overlays
end

local function default_addons_root()
    if type(windower) ~= 'table' then return nil end
    if type(windower.addon_path) == 'string' and windower.addon_path ~= '' then
        return clean_path(windower.addon_path .. '/..')
    end
    if type(windower.windower_path) == 'string' and windower.windower_path ~= '' then
        return clean_path(windower.windower_path .. '/addons')
    end
end

function status_icons.find_dat(addons_root)
    local addons = type(addons_root) == 'string' and addons_root ~= '' and clean_path(addons_root) or default_addons_root()
    if addons then
        local pivot = addons .. '/XIPivot'
        local overlays = status_icons.xipivot_overlays(pivot .. '/data/settings.xml')
        for _, overlay in ipairs(overlays) do
            local candidate = pivot .. '/data/DATs/' .. overlay .. '/ROM/119/57.DAT'
            if exists(candidate) then return candidate end
        end
    end
    local root = type(windower) == 'table' and windower.ffxi_path or nil
    if type(root) ~= 'string' or root == '' then return nil end
    local dat = clean_path(root) .. '/ROM/119/57.DAT'
    if exists(dat) then return dat end
end

-- Lightweight cache fingerprint for a DAT file: normalized path + byte size + sampled content hash.
function status_icons.fingerprint(dat)
    if type(dat) ~= 'string' or dat == '' then return nil end
    local f = io.open(dat, 'rb')
    if not f then return nil end
    local size = f:seek('end') or 0
    local chunks = {}
    local offsets = {0, math.floor(size / 2), math.max(0, size - 4096)}
    for _, pos in ipairs(offsets) do
        f:seek('set', pos)
        chunks[#chunks + 1] = f:read(4096) or ''
    end
    f:close()
    local hash = adler32(table.concat(chunks))
    return string.format('v2|%s|%d|%u', clean_path(dat):lower(), size, hash)
end

-- Writes <out_dir><id>.png for every icon in the DAT; returns the count, or nil and an error
function status_icons.extract(dat, out_dir)
    local f, err = io.open(dat, 'rb')
    if not f then return nil, err end
    local data = f:read('*a')
    f:close()
    if #data < ENTRY then return nil, dat..' is not a status icon DAT' end
    local written = 0
    for id = 0, math.floor(#data / ENTRY) - 1 do
        local pixels = entry_pixels(sub(data, id * ENTRY + 1, (id + 1) * ENTRY))
        local raw = pixels and scanlines(pixels)
        if raw then
            local out, werr = io.open(out_dir..id..'.png', 'wb')
            if not out then return nil, werr end
            out:write(png(raw))
            out:close()
            written = written + 1
        end
    end
    return written
end

return status_icons
