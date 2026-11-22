return {
    schema = 1, kind = 'sets', job = 'SCH',
    definitions = {
        idle = { path = {'idle'}, slots = {} },
        engaged = { path = {'engaged'}, slots = {} },
        fastCast = { path = {'precast', 'FC'}, slots = {} },
        cure = { path = {'midcast', 'Cure'}, slots = {} },
        regen = { path = {'midcast', 'Regen'}, slots = {} },
        elemental = { path = {'midcast', 'Elemental'}, slots = {} },
        helix = { path = {'midcast', 'Helix'}, slots = {} },
    },
}
