return {
    schema = 1, kind = 'sets', job = 'GEO',
    definitions = {
        idle = { path = {'idle'}, slots = {} },
        idlePet = { path = {'idle', 'Pet'}, slots = {} },
        engaged = { path = {'engaged'}, slots = {} },
        engagedDW = { path = {'engaged', 'DW'}, slots = {} },
        fastCast = { path = {'precast', 'FC'}, slots = {} },
        geomancy = { path = {'midcast', 'Geomancy'}, slots = {} },
        indicolure = { path = {'midcast', 'Indicolure'}, slots = {} },
        cure = { path = {'midcast', 'Cure'}, slots = {} },
        elemental = { path = {'midcast', 'Elemental'}, slots = {} },
    },
}
