return {
    schema = 1, kind = 'sets', job = 'PUP',
    definitions = {
        idle = { path = {'idle'}, slots = {} },
        engaged = { path = {'engaged'}, slots = {} },
        idleDefensive = { path = {'idle', 'Defensive'}, slots = {} },
        engagedDefensive = { path = {'engaged', 'Defensive'}, slots = {} },
        engagedHybrid = { path = {'engaged', 'Hybrid'}, slots = {} },
        engagedPet = { path = {'engaged', 'Pet'}, slots = {} },
        idlePetTank = { path = {'idle', 'PetTank'}, slots = {} },
        petWs = { path = {'pet_midcast', 'WS'}, slots = {} },
        petMagic = { path = {'pet_midcast', 'Magic'}, slots = {} },
        maneuver = { path = {'precast', 'JA', 'Maneuver'}, slots = {} },
        stringingPummel = { path = {'precast', 'WS', 'Stringing Pummel'}, slots = {} },
    },
}
