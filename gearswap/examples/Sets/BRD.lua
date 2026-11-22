return {
    schema = 1, kind = 'sets', job = 'BRD',
    definitions = {
        idle = { path = {'idle'}, slots = {} },
        engaged = { path = {'engaged'}, slots = {} },
        fastCast = { path = {'precast', 'FC'}, slots = {} },
        songPrecast = { path = {'precast', 'FC', 'Song'}, slots = {} },
        song = { path = {'midcast', 'Song'}, slots = {} },
        songDummy = { path = {'midcast', 'Song', 'Dummy'}, slots = {} },
        songDebuff = { path = {'midcast', 'Song', 'Debuff'}, slots = {} },
        savageBlade = { path = {'precast', 'WS', 'Savage Blade'}, slots = {} },
    },
}
