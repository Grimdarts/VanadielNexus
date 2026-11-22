return {
    schema = 1, kind = 'sets', job = 'SMN',
    definitions = {
        idle = { path = {'idle'}, slots = {} },
        perpetuation = { path = {'idle', 'Perpetuation'}, slots = {} },
        engaged = { path = {'engaged'}, slots = {} },
        fastCast = { path = {'precast', 'FC'}, slots = {} },
        bpPrecast = { path = {'precast', 'BP'}, slots = {} },
        physicalPact = { path = {'pet_midcast', 'Physical'}, slots = {} },
        magicalPact = { path = {'pet_midcast', 'Magical'}, slots = {} },
        ward = { path = {'pet_midcast', 'Ward'}, slots = {} },
    },
}
