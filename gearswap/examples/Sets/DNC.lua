return {
    schema = 1, kind = 'sets', job = 'DNC',
    definitions = {
        idle = { path = {'idle'}, slots = {} },
        engaged = { path = {'engaged'}, slots = {} },
        idleDefensive = { path = {'idle', 'Defensive'}, slots = {} },
        engagedDefensive = { path = {'engaged', 'Defensive'}, slots = {} },
        engagedAccuracy = { path = {'engaged', 'Accuracy'}, slots = {} },
        rudrasStorm = { path = {'precast', 'WS', "Rudra's Storm"}, slots = {} },
        pyrrhicKleos = { path = {'precast', 'WS', 'Pyrrhic Kleos'}, slots = {} },
        waltz = { path = {'precast', 'JA', 'Waltz'}, slots = {} },
        step = { path = {'precast', 'JA', 'Step'}, slots = {} },
        samba = { path = {'precast', 'JA', 'Samba'}, slots = {} },
        jig = { path = {'precast', 'JA', 'Jig'}, slots = {} },
        climacticFlourish = { path = {'precast', 'JA', 'Climactic Flourish'}, slots = {} },
    },
}
