-- A glow owns the image primitives for one visible burst only.
local Glow = {}
Glow.__index = Glow

local quadrants = {'tl', 'tr', 'bl', 'br'}
local clockwise = {1, 2, 4, 3}
local white = {255, 255, 255}
local tints = {
    Fire={{255,136,62},{255,224,152},{78,18,12},.41},
    Ice={{135,220,255},{226,248,255},{18,48,78},.41},
    Wind={{82,230,142},{208,255,224},{12,54,34},.41},
    Earth={{236,188,98},{255,234,172},{66,42,16},.41},
    Lightning={{198,138,255},{240,214,255},{46,18,86},.41},
    Water={{96,174,255},{204,238,255},{14,38,88},.41},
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
    local self = setmetatable({look=look, motion=motion, started=started, ends=ends,
        sprites={}, glyphs={}, next_tick=0}, Glow)
    local total = #elements
    local function add(path, quadrant, layer, rgb, alpha)
        local image = images.new{visible=false, draggable=false, texture={fit=false},
            size={width=1,height=1}}
        image:color(unpack(rgb))
        self.sprites[#self.sprites + 1] = {image=image, quadrant=quadrant, layer=layer, alpha=alpha, path=path}
    end
    for _, element in ipairs(elements) do
        local path = root .. 'shared/glyph_' .. element:lower() .. '.png'
        if Glow.exists(path) then self.glyphs[element] = path end
    end
    local function element_for_quadrant(i)
        return elements[total == 4 and clockwise[i] or total == 2 and math.ceil(i / 2) or 1]
    end
    -- Reserve the drawing order before creating the box. Set each texture only when
    -- its frame or layer first has visible alpha.
    if look == 'astral' then
        for frame = 0, motion and 5 or 0 do
            for i, quadrant in ipairs(quadrants) do
                local path = root .. 'astral/aura_' .. element_for_quadrant(i):lower() .. '_' .. quadrant .. '_f'
                add(path .. frame .. '.png', i, frame, white, 1)
            end
        end
    else
        local primary, bright = 'veil_glow_', 'veil_mist_'
        if look == 'lattice' then primary, bright = 'lattice_base_', 'lattice_glint_' end
        local paths = {root .. 'shared/backing_', root .. look .. '/' .. primary, root .. look .. '/' .. bright}
        for layer, path in ipairs(paths) do
            for i, quadrant in ipairs(quadrants) do
                local tint = tints[element_for_quadrant(i)]
                add(path .. quadrant .. '.png', i, layer, tint[layer == 1 and 3 or layer - 1], tint[4])
            end
        end
    end
    return self
end

function Glow:update(now, x, y, width, height, scale)
    local moved = x ~= self.x or y ~= self.y or height ~= self.height or scale ~= self.scale
    if moved then
        self.x, self.y, self.height, self.scale = x, y, height, scale
        local margin = 58 * scale
        local w, h = (width / 2 + 84) * scale, (height / 2 + 84) * scale
        local left, top = x - margin, y - margin
        local right, bottom = x + width * scale + margin - w, y + height * scale + margin - h
        for _, sprite in ipairs(self.sprites) do
            local side = sprite.quadrant
            sprite.image:pos(math.floor(side % 2 == 1 and left or right),
                math.floor(side <= 2 and top or bottom))
            sprite.image:size(math.floor(w), math.floor(h))
        end
    end
    if self.painted and (not self.motion or now < self.next_tick) then return end
    self.painted = true
    local astral, veil = self.look == 'astral', self.look == 'veil'
    self.next_tick = now + (astral and .05 or .10)
    local elapsed = math.max(0, now - self.started)
    local fade, frame, blend, primary, bright = 1, 0, 0, .96, .78
    if self.motion then
        fade = (1 - (1 - math.min(1, elapsed / .22)) ^ 3)
            * math.max(0, 1 - math.max(0, now - self.ends) / .30)
        if astral then
            local step = elapsed / .2
            frame = math.floor(step) % 6
            blend = math.max(0, (step % 1 - .4) / .6)
        else
            local angle = 2 * math.pi * elapsed / 1.8
            if veil then primary = .86 + .14 * (.5 + .5 * math.cos(angle)) end
            bright = (veil and .45 or .55) + .45 * (.5 + .5 * math.sin(angle))
        end
    end
    for _, sprite in ipairs(self.sprites) do
        local layer = sprite.layer
        local alpha
        if astral then
            alpha = layer == frame and (1 - blend) or layer == (frame + 1) % 6 and blend or 0
        else
            alpha = layer == 1 and sprite.alpha or layer == 2 and primary or bright
        end
        alpha = math.floor(alpha * fade * 255 + .5)
        if alpha > 0 and not sprite.checked then
            sprite.checked = true
            sprite.missing = not Glow.exists(sprite.path)
            -- Windower forwards each path change to prim.set_texture.
            if not sprite.missing then sprite.image:path(sprite.path) end
        end
        if sprite.missing then alpha = 0 end
        if alpha ~= sprite.shown then
            if alpha > 0 then
                sprite.image:alpha(alpha)
                if not sprite.shown or sprite.shown == 0 then sprite.image:show() end
            elseif sprite.shown and sprite.shown > 0 then
                sprite.image:hide()
            end
            sprite.shown = alpha
        end
    end
    return true
end

function Glow:destroy()
    for _, sprite in ipairs(self.sprites) do sprite.image:destroy() end
    self.sprites = {}
end

return Glow
