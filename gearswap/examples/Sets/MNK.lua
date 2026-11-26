return {
    schema = 1, kind = 'sets', job = 'MNK',
    definitions = {
        idle = { path = {'idle'}, slots = {} },
        engaged = { path = {'engaged'}, slots = {} },
        idleDefensive = { path = {'idle', 'Defensive'}, slots = {} },
        engagedDefensive = { path = {'engaged', 'Defensive'}, slots = {} },
        engagedAccuracy = { path = {'engaged', 'Accuracy'}, slots = {} },
        engagedSubtleBlow = { path = {'engaged', 'SubtleBlow'}, slots = {} },
        victorySmite = { path = {'precast', 'WS', 'Victory Smite'}, slots = {} },
        howlingFist = { path = {'precast', 'WS', 'Howling Fist'}, slots = {} },
        tornadoKick = { path = {'precast', 'WS', 'Tornado Kick'}, slots = {} },
        shijinSpiral = { path = {'precast', 'WS', 'Shijin Spiral'}, slots = {} },
        footwork = { path = {'precast', 'JA', 'Footwork'}, slots = {} },
        chakra = { path = {'precast', 'JA', 'Chakra'}, slots = {} },
    },
}
