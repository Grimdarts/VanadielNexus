-- A glow makes its image primitives once, under the skillchain box, and reuses them for every burst.
local Glow = {}
Glow.__index = Glow

local quadrants = {'tl', 'tr', 'bl', 'br'}
local clockwise = {1, 2, 4, 3}
local white = {255, 255, 255}
-- Sizes and horizontal anchors for the crystal clusters around the four corners.
local ice_crystals = {{42,.20}, {34,.79}, {28,.30}, {38,.74}}
local tints = {
    Fire={{255,136,62},{255,224,152},{78,18,12},.41},
    Ice={{135,220,255},{226,248,255},{18,48,78},.41},
    Wind={{82,230,142},{208,255,224},{12,54,34},.41},
    Earth={{236,188,98},{255,234,172},{66,42,16},.41},
    Lightning={{198,138,255},{240,214,255},{46,18,86},.41},
    Water={{68,125,230},{151,185,250},{16,31,82},.41},
    Light={{255,251,240},{255,255,255},{30,26,22},.86},
    Dark={{144,86,224},{196,148,252},{24,10,44},.70},
}

function Glow.exists(path)
    local file = io.open(path, 'rb')
    if not file then return false end
    file:close()
    return true
end

function Glow.new(root, images, look, motion, elements, started, ends)
    local self = setmetatable({root=root, look=look, motion=motion, sprites={}, crystals={}, glyphs={}}, Glow)
    for layer = 1, look ~= 'astral' and 3 or motion and 6 or 1 do
        for i, quadrant in ipairs(quadrants) do
            local image = images.new{visible=false, draggable=false, texture={fit=false},
                size={width=1,height=1}}
            self.sprites[#self.sprites + 1] = {image=image, quadrant=i, side=quadrant,
                layer=look == 'astral' and layer - 1 or layer, shown=0}
        end
    end
    local crystal_path = root .. 'shared/ice_crystal_cluster.png'
    if look == 'astral' and Glow.exists(crystal_path) then
        for i, spec in ipairs(ice_crystals) do
            local image = images.new{visible=false, draggable=false, texture={fit=false},
                size={width=1,height=1}}
            image:path(crystal_path)
            self.crystals[i] = {image=image, size=spec[1], anchor=spec[2], shown=0}
        end
    end
    if elements then self:start(elements, started, ends) end
    return self
end

-- Point the sprites at the pictures for one burst. Each picture is loaded later, in update.
function Glow:start(elements, started, ends)
    self.started, self.ends = started, ends
    self.glyphs, self.painted, self.x = {}, nil, nil
    local root, look, total = self.root, self.look, #elements
    for _, element in ipairs(elements) do
        local path = root .. 'shared/glyph_' .. element:lower() .. '.png'
        if Glow.exists(path) then self.glyphs[element] = path end
    end
    local folders = {root .. 'shared/backing_', root .. 'veil/veil_glow_', root .. 'veil/veil_mist_'}
    if look == 'lattice' then
        folders[2], folders[3] = root .. 'lattice/lattice_base_', root .. 'lattice/lattice_glint_'
    end
    for _, sprite in ipairs(self.sprites) do
        local i, layer = sprite.quadrant, sprite.layer
        local element = elements[total == 4 and clockwise[i] or total == 2 and math.ceil(i / 2) or 1]
        local path, rgb
        if look == 'astral' then
            path = root .. 'astral/aura_' .. element:lower() .. '_' .. sprite.side .. '_f' .. layer .. '.png'
            rgb, sprite.alpha = white, 1
            sprite.dark = element == 'Dark'
            local crystal = layer == 0 and self.crystals[i]
            if crystal then crystal.enabled = element == 'Ice' end
        else
            local tint = tints[element]
            path = folders[layer] .. sprite.side .. '.png'
            rgb, sprite.alpha = tint[layer == 1 and 3 or layer - 1], tint[4]
        end
        if path ~= sprite.path then sprite.path, sprite.checked, sprite.missing = path, nil, nil end
        if rgb ~= sprite.rgb then
            sprite.rgb = rgb
            sprite.image:color(rgb[1], rgb[2], rgb[3])
        end
    end
end

function Glow:load(sprite)
    sprite.checked = true
    sprite.missing = not Glow.exists(sprite.path)
    -- Windower forwards each path change to prim.set_texture.
    if not sprite.missing then sprite.image:path(sprite.path) end
end

local function set_alpha(sprite, alpha)
    if alpha == sprite.shown then return end
    if alpha > 0 then
        sprite.image:alpha(alpha)
        if sprite.shown == 0 then sprite.image:show() end
    else
        sprite.image:hide()
    end
    sprite.shown = alpha
end

function Glow:hide()
    for _, sprite in ipairs(self.sprites) do set_alpha(sprite, 0) end
    for _, crystal in ipairs(self.crystals) do set_alpha(crystal, 0) end
    self.painted = nil
end

function Glow:update(now, x, y, width, height, scale, glow_size)
    glow_size = glow_size or 1
    local moved = x ~= self.x or y ~= self.y or width ~= self.width or height ~= self.height
        or scale ~= self.scale or glow_size ~= self.glow_size
    if moved then
        self.x, self.y, self.width, self.height = x, y, width, height
        self.scale, self.glow_size = scale, glow_size
        local margin = 58 * scale * glow_size
        local overlap = 84 * glow_size
        local w, h = (width / 2 + overlap) * scale, (height / 2 + overlap) * scale
        local left, top = x - margin, y - margin
        local right, bottom = x + width * scale + margin - w, y + height * scale + margin - h
        for _, sprite in ipairs(self.sprites) do
            local side = sprite.quadrant
            -- Extend Dark outward and keep the inner edge aligned with the other quadrants.
            local extra = sprite.dark and 9 * scale * glow_size or 0
            sprite.image:pos(math.floor(side % 2 == 1 and left - extra or right),
                math.floor(side <= 2 and top - extra or bottom))
            sprite.image:size(math.floor(w + extra), math.floor(h + extra))
        end
        for side, crystal in ipairs(self.crystals) do
            local size = crystal.size * scale * glow_size
            local offset = side <= 2 and 5 * scale - size or height * scale
            crystal.image:pos(math.floor(x + width * scale * crystal.anchor - size / 2),
                math.floor(y + offset))
            crystal.image:size(math.floor(size), math.floor(size))
        end
    end
    if self.painted and (not self.motion and self.loaded or now < self.next_tick) then return end
    self.painted = true
    local astral, veil = self.look == 'astral', self.look == 'veil'
    local elapsed = math.max(0, now - self.started)
    local fade, frame, blend, primary, bright = 1, 0, 0, .96, .78
    if self.motion then
        fade = (1 - (1 - math.min(1, elapsed / .22)) ^ 3)
            * math.max(0, 1 - math.max(0, now - self.ends) / .30)
        if astral then
            local step = elapsed / .2
            frame = math.floor(step) % 6
            blend = step % 1
        else
            local angle = 2 * math.pi * elapsed / 1.8
            if veil then primary = .86 + .14 * (.5 + .5 * math.cos(angle)) end
            bright = (veil and .45 or .55) + .45 * (.5 + .5 * math.sin(angle))
        end
    end
    -- Load one layer of pictures a draw, bottom first, so a landing chain never waits for all of them.
    local spare = 4
    self.loaded = true
    for _, sprite in ipairs(self.sprites) do
        if not sprite.checked then
            if spare == 0 then self.loaded = false; break end
            spare = spare - 1
            self:load(sprite)
            sprite.since = now
        end
    end
    self.next_tick = now + ((astral or not self.loaded) and .05 or .10)
    -- Two half-faded pictures on top of each other look thinner than one, so lift them a little midway.
    local lift = 1 + .6 * blend * (1 - blend)
    for _, sprite in ipairs(self.sprites) do
        local layer = sprite.layer
        local alpha
        if astral then
            alpha = layer == frame and (1 - blend) * lift or layer == (frame + 1) % 6 and blend * lift or 0
        else
            alpha = layer == 1 and sprite.alpha or layer == 2 and primary or bright
        end
        if self.motion and sprite.checked then alpha = alpha * math.min(1, .25 + (now - sprite.since) / .15) end
        alpha = math.min(255, math.floor(alpha * fade * 255 + .5))
        if sprite.missing or not sprite.checked then alpha = 0 end
        set_alpha(sprite, alpha)
    end
    local crystal_alpha = math.floor(235 * fade + .5)
    for _, crystal in ipairs(self.crystals) do
        set_alpha(crystal, crystal.enabled and crystal_alpha or 0)
    end
    return true
end

function Glow:destroy()
    for _, sprite in ipairs(self.sprites) do sprite.image:destroy() end
    for _, crystal in ipairs(self.crystals) do crystal.image:destroy() end
    self.sprites, self.crystals = {}, {}
end

return Glow
