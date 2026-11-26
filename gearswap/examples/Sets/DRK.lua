return {
    schema = 1, kind = 'sets', job = 'DRK',
    definitions = {
        idle = { path = {'idle'}, slots = {} },
        engaged = { path = {'engaged'}, slots = {} },
        idleDefensive = { path = {'idle', 'Defensive'}, slots = {} },
        engagedDefensive = { path = {'engaged', 'Defensive'}, slots = {} },
        engagedAccuracy = { path = {'engaged', 'Accuracy'}, slots = {} },
        crossReaper = { path = {'precast', 'WS', 'Cross Reaper'}, slots = {} },
        torcleaver = { path = {'precast', 'WS', 'Torcleaver'}, slots = {} },
        resolution = { path = {'precast', 'WS', 'Resolution'}, slots = {} },
        fastCast = { path = {'precast', 'FC'}, slots = {} },
        drain = { path = {'midcast', 'Drain'}, slots = {} },
        aspir = { path = {'midcast', 'Aspir'}, slots = {} },
        dreadSpikes = { path = {'midcast', 'Dread Spikes'}, slots = {} },
        endark = { path = {'midcast', 'Endark'}, slots = {} },
        absorb = { path = {'midcast', 'Absorb'}, slots = {} },
    },
}
