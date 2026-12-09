return {
    schema = 1, kind = 'sets', job = 'WHM',
    definitions = {
        idle = { path = {'idle'}, slots = {} },
        engaged = { path = {'engaged'}, slots = {} },
        engagedDW = { path = {'engaged', 'DW'}, slots = {} },
        fastCast = { path = {'precast', 'FC'}, slots = {} },
        cure = { path = {'midcast', 'Cure'}, slots = {} },
        curaga = { path = {'midcast', 'Curaga'}, slots = {} },
        cursna = { path = {'midcast', 'Cursna'}, slots = {} },
        statusRemoval = { path = {'midcast', 'StatusRemoval'}, slots = {} },
        barElement = { path = {'midcast', 'BarElement'}, slots = {} },
    },
}
