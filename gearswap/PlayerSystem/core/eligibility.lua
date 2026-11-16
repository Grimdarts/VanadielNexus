-- Resource eligibility only. Never infers ownership, augments, race, rank or level.
-- Level is GearSwap's own per-piece check at equip time (check_wearable): a piece above the
-- current level (level sync, a capped fight) is skipped there, and the rest of the set equips.
-- Several item IDs can share one name (every relic, mythic and empyrean stage does), so a name
-- is accepted when any item with that name fits the slot and the job.
local M={}
local bits={main=0,sub=1,range=2,ammo=3,head=4,body=5,hands=6,legs=7,feet=8,neck=9,waist=10,
    ear1=11,ear2=12,ring1=13,ring2=14,back=15}
function M.validator(items,bags,band,job_id)
    assert(type(items)=='table' and next(items),'item resources unavailable; cannot validate profile gear')
    local by_name,shared,by_bag={},{},{}
    local function index(name,row)
        if not name then return end
        local key=name:lower()
        local first=by_name[key]
        if first==nil then by_name[key]=row
        elseif first~=row then
            local rows=shared[key]
            if not rows then rows={first}; shared[key]=rows end
            for _,seen in ipairs(rows) do if seen==row then return end end
            rows[#rows+1]=row
        end
    end
    for _,row in pairs(items) do
        index(row.en or row.english,row)
        index(row.enl or row.english_log,row)
    end
    for _,row in pairs(bags or {}) do
        local name=row.en or row.english
        if name and row.equippable then by_bag[name:lower():gsub('%s+','')]=true end
    end
    local function contains(value,index)
        if type(value)=='table' then return value[index]==true end -- Windower resources Set
        return type(value)=='number' and band(value,2^index)~=0 -- raw res bitmask
    end
    local function check(row,slot,name)
        if not row.slots or not row.jobs then return false,'item has no equipment eligibility '..name end
        local allowed=contains(row.slots,bits[slot])
        if slot=='ear1' or slot=='ear2' then allowed=contains(row.slots,11) or contains(row.slots,12) end
        if slot=='ring1' or slot=='ring2' then allowed=contains(row.slots,13) or contains(row.slots,14) end
        if not allowed then return false,name..' cannot equip in '..slot end
        if not contains(row.jobs,job_id) then return false,name..' is not eligible for this job' end
        return true
    end
    return function(item,slot)
        local name=type(item)=='table' and item.name or item
        local key=name:lower()
        local row=by_name[key]
        if not row then return false,'unknown item resource '..name end
        local accepted,reason=check(row,slot,name)
        if not accepted and shared[key] then
            for i=2,#shared[key] do
                if check(shared[key][i],slot,name) then accepted=true; break end
            end
        end
        if not accepted then return false,reason end
        if type(item)=='table' and item.bag then
            if not next(by_bag) then return false,'bag resources unavailable' end
            local bag=item.bag:lower():gsub('%s+','')
            if bag=='wardrobe1' then bag='wardrobe' end
            if not by_bag[bag] then return false,'unknown equipment bag '..item.bag end
        end
        return true
    end
end
return M
