-- Fictional RDM Cure family. Preserve this comment when editing.
return {
    schema = 1, kind = 'sets', job = 'RDM',
    definitions = {
        idle = {
            path = {'idle'},
            slots = {head = 'Stillwind Hood', body = {ref = 'cureCoat'}},
        },
        engaged = { path = {'engaged'}, slots = {main = 'Fableblade'} },
        fastCast = { path = {'precast', 'FC'}, slots = {head = 'Swiftspell Hood'} },
        healingBase = {
            path = {'midcast', 'HealingMagic'},
            slots = {
                head = 'Mendercloth Hood', neck = 'Menderglass Chain',
                sub = {empty = true}, waist = 'Stillwind Sash',
            },
        },
        cure = {
            path = {'midcast', 'Cure'},
            aliases = {{'midcast', 'CureByTier', 1}},
            bases = {'healingBase'},
            slots = {
                body = {ref = 'cureCoat'}, -- Keep the shared coat comment.
                neck = {omit = true},
                left_ring = 'Menderglass Ring',
                ring2 = 'Stillwind Ring',
            },
        },
        lightCure = {
            path = {'midcast', 'Cure', 'LightDayWeather'},
            slots = {waist = {ref = 'lightSash', priority = 4}},
        },
    },
}
