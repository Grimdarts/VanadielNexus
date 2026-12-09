return {
    schema = 1, kind = 'sets', job = 'THF',
    definitions = {
        idle = { path = {'idle'}, slots = {} },
        engaged = { path = {'engaged'}, slots = {} },
        idleDefensive = { path = {'idle', 'Defensive'}, slots = {} },
        engagedDefensive = { path = {'engaged', 'Defensive'}, slots = {} },
        engagedAccuracy = { path = {'engaged', 'Accuracy'}, slots = {} },
        evisceration = { path = {'precast', 'WS', 'Evisceration'}, slots = {} },
        rudrasStorm = { path = {'precast', 'WS', "Rudra's Storm"}, slots = {} },
        aeolianEdge = { path = {'precast', 'WS', 'Aeolian Edge'}, slots = {} },
        fcUtsusemi = { path = {'precast', 'FC', 'Utsusemi'}, slots = {} },
        midcastUtsusemi = { path = {'midcast', 'Utsusemi'}, slots = {} },
        utilityTH = { path = {'utility', 'TH'}, slots = {} },
    },
}
