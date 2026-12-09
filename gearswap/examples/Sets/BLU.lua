return {
    schema = 1, kind = 'sets', job = 'BLU',
    definitions = {
        idle = { path = {'idle'}, slots = {} },
        engaged = { path = {'engaged'}, slots = {} },
        engagedDW = { path = {'engaged', 'DW'}, slots = {} },
        fastCast = { path = {'precast', 'FC'}, slots = {} },
        physical = { path = {'midcast', 'BlueMagic', 'Physical'}, slots = {} },
        magical = { path = {'midcast', 'BlueMagic', 'Magical'}, slots = {} },
        stunAccuracy = { path = {'midcast', 'BlueMagic', 'Stun', 'Accuracy'}, slots = {} },
        cure = { path = {'midcast', 'Cure'}, slots = {} },
        savageBlade = { path = {'precast', 'WS', 'Savage Blade'}, slots = {} },
    },
}
