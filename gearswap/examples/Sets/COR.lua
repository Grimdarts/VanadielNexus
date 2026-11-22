return {
    schema = 1, kind = 'sets', job = 'COR',
    definitions = {
        idle = { path = {'idle'}, slots = {} },
        engaged = { path = {'engaged'}, slots = {} },
        fastCast = { path = {'precast', 'FC'}, slots = {} },
        preshot = { path = {'precast', 'RA'}, slots = {} },
        ranged = { path = {'midcast', 'RA'}, slots = {} },
        phantomRoll = { path = {'precast', 'JA', 'Phantom Roll'}, slots = {} },
        quickDraw = { path = {'precast', 'JA', 'Quick Draw'}, slots = {} },
        leadenSalute = { path = {'precast', 'WS', 'Leaden Salute'}, slots = {} },
    },
}
