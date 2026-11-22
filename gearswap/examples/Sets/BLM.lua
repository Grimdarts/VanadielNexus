return {
    schema = 1, kind = 'sets', job = 'BLM',
    definitions = {
        idle = { path = {'idle'}, slots = {} },
        idleManaWall = { path = {'idle', 'ManaWall'}, slots = {} },
        engaged = { path = {'engaged'}, slots = {} },
        fastCast = { path = {'precast', 'FC'}, slots = {} },
        elemental = { path = {'midcast', 'Elemental'}, slots = {} },
        magicBurst = { path = {'midcast', 'Elemental', 'MagicBurst'}, slots = {} },
        death = { path = {'midcast', 'Death'}, slots = {} },
        drainAspir = { path = {'midcast', 'DrainAspir'}, slots = {} },
    },
}
