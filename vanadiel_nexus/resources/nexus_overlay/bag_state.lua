-- Read Windower's local capacity and occupancy, including owned bags inaccessible in this zone.
local Bags = {}
Bags.__index = Bags

-- Shown in the order of the game's View House menu, after Inventory. The menu leaves out the last two.
-- Keep in step with bag_view.lua and core/bag_overlay.py.
local definitions = {
    {0, 'inventory', 'Inventory'}, {1, 'safe', 'Mog Safe'}, {9, 'safe2', 'Mog Safe 2'},
    {2, 'storage', 'Storage'}, {4, 'locker', 'Mog Locker'}, {5, 'satchel', 'Mog Satchel'},
    {6, 'sack', 'Mog Sack'}, {7, 'case', 'Mog Case'}, {8, 'wardrobe', 'Mog Wardrobe'},
}
for n = 2, 8 do
    definitions[#definitions + 1] = {n + 8, 'wardrobe' .. n, 'Mog Wardrobe ' .. n}
end
definitions[#definitions + 1] = {3, 'temporary', 'Temporary'}
definitions[#definitions + 1] = {17, 'recycle', 'Recycle'}

local function whole(value)
    return type(value) == 'number' and value >= 0 and value < math.huge and value % 1 == 0
end

function Bags.new(ffxi, clock)
    return setmetatable({ffxi=ffxi, clock=clock, dirty=true}, Bags)
end

function Bags:invalidate()
    self.dirty = true
end

function Bags:reset()
    self.snapshot, self.next_read, self.dirty = nil, nil, true
end

function Bags:read(options)
    local now = self.clock()
    if self.options ~= options then
        self.options = options
        self:invalidate()
    end
    if not self.dirty or (self.next_read and now < self.next_read) then return self.snapshot end
    self.next_read, self.dirty = now + 1, false
    local snapshot = {bags={}}
    if options.gil and self.ffxi.get_items then
        local all = self.ffxi.get_items()
        if all and whole(all.gil) then snapshot.gil = all.gil end
    end
    for _, bag in ipairs(definitions) do
        if not options.hidden[bag[2]] then
            local info = self.ffxi.get_bag_info and self.ffxi.get_bag_info(bag[1])
            if info and whole(info.max) and info.max > 0 then
                local used = info.count
                if not whole(used) and self.ffxi.get_items then
                    local items = self.ffxi.get_items(bag[1])
                    used = items and items.count
                end
                if not whole(used) or used > info.max then used = nil end
                snapshot.bags[#snapshot.bags + 1] = {id=bag[2], label=bag[3], used=used, max=info.max}
            end
        end
    end
    self.snapshot = snapshot
    return snapshot
end

return Bags
