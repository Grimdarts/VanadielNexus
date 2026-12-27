-- Retail base seconds keyed by Windower spell ID. False marks variable duration.
local spell = {
    [23]=60, [24]=120, [25]=180,                   -- Dia
    [230]=60, [231]=120, [232]=180,               -- Bio (III updated in August 2019)
    [56]=180, [79]=180, [58]=120, [80]=120,       -- Slow, Paralyze
    [254]=180, [276]=180, [59]=120,               -- Blind, Silence
    [216]=false, [217]=false, [258]=false,        -- Gravity, Bind
    [253]=60, [259]=90, [273]=60, [274]=90,       -- Sleep and Sleepga
    [220]=90, [221]=120,                          -- Poison
    [286]=180, [884]=180,                         -- Addle
    [841]=300, [842]=300, [882]=300,              -- Distract
    [843]=300, [844]=300, [883]=300,              -- Frazzle
    [879]=300,                                    -- Inundation
    [376]=30, [377]=60, [463]=30, [471]=60,       -- Lullaby
    [421]=120, [422]=180, [423]=240,              -- Elegy
    [368]=60, [472]=120,                          -- Requiem I, Nocturne
}

local function fill(first, last, seconds)
    for id = first, last do spell[id] = seconds end
end

fill(235, 240, 90)    -- Elemental damage over time
fill(278, 285, false) -- Helix I varies with level and Arts
fill(885, 892, false) -- Helix II also varies with Arts and caster bonuses
fill(454, 461, 60)    -- Threnody I
fill(871, 878, 90)    -- Threnody II
fill(369, 375, 120)   -- Requiem II–VIII

local damage_spell = {[23]=true,[24]=true,[25]=true,[230]=true,[231]=true,[232]=true}
for id = 278, 285 do damage_spell[id] = true end
for id = 885, 892 do damage_spell[id] = true end

return {
    spell = spell,
    -- Damage messages alone confirm these spells' attached debuff.
    damage_spell = damage_spell,
    -- Some spell results report a general status instead of the resource's icon.
    status_alias = {[235]=140,[236]=139,[237]=138,[238]=137,[239]=141,[240]=136,[472]=21},
    ability = {[170]={[149]=30}, [156]={[343]=30}}, -- Angon and explicitly reported enemy Feint
    steps = {[519]=386, [520]=391, [521]=396, [591]=448},
    step_duration = 60, step_extension = 30, step_cap = 120,
    -- The Feint self buff is merely preparation. Timing requires the enemy effect.
    feint_status = 343, feint_duration = 30,
}
