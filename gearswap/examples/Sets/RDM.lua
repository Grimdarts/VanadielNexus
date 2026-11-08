return {
    schema = 1, kind = 'sets', job = 'RDM',
    definitions = {
        idle = { path = {'idle'}, slots = {} },
        engaged = { path = {'engaged'}, slots = {} },
        fastCast = { path = {'precast', 'FC'}, slots = {} },
        cure = {
            path = {'midcast', 'Cure'},
            slots = {
                -- body = { ref = 'cure_body' },
            },
        },
        lightCure = { path = {'midcast', 'Cure', 'LightDayWeather'}, slots = {} },
    },
}
