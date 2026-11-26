return {
    schema = 1, kind = 'sets', job = 'SAM',
    definitions = {
        idle = { path = {'idle'}, slots = {} },
        engaged = { path = {'engaged'}, slots = {} },
        idleDefensive = { path = {'idle', 'Defensive'}, slots = {} },
        engagedDefensive = { path = {'engaged', 'Defensive'}, slots = {} },
        engagedAccuracy = { path = {'engaged', 'Accuracy'}, slots = {} },
        tachiFudo = { path = {'precast', 'WS', 'Tachi: Fudo'}, slots = {} },
        tachiFudoAccuracy = { path = {'precast', 'WS', 'Tachi: Fudo', 'Accuracy'}, slots = {} },
        tachiShoha = { path = {'precast', 'WS', 'Tachi: Shoha'}, slots = {} },
        tachiKasha = { path = {'precast', 'WS', 'Tachi: Kasha'}, slots = {} },
        tachiGekko = { path = {'precast', 'WS', 'Tachi: Gekko'}, slots = {} },
        tachiJinpu = { path = {'precast', 'WS', 'Tachi: Jinpu'}, slots = {} },
        meditate = { path = {'precast', 'JA', 'Meditate'}, slots = {} },
    },
}
