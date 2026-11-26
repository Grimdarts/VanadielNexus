return {
    schema = 1, kind = 'sets', job = 'WAR',
    definitions = {
        idle = { path = {'idle'}, slots = {} },
        engaged = { path = {'engaged'}, slots = {} },
        idleDefensive = { path = {'idle', 'Defensive'}, slots = {} },
        engagedDefensive = { path = {'engaged', 'Defensive'}, slots = {} },
        engagedAccuracy = { path = {'engaged', 'Accuracy'}, slots = {} },
        upheaval = { path = {'precast', 'WS', 'Upheaval'}, slots = {} },
        savageBlade = { path = {'precast', 'WS', 'Savage Blade'}, slots = {} },
        fastCast = { path = {'precast', 'FC'}, slots = {} },
        provoke = { path = {'precast', 'JA', 'Provoke'}, slots = {} },
    },
}
