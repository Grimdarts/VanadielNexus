return {
    schema = 1, kind = 'sets', job = 'RUN',
    definitions = {
        idle = { path = {'idle'}, slots = {} },
        idleDefensive = { path = {'idle', 'Defensive'}, slots = {} },
        engaged = { path = {'engaged'}, slots = {} },
        fastCast = { path = {'precast', 'FC'}, slots = {} },
        dimidiation = { path = {'precast', 'WS', 'Dimidiation'}, slots = {} },
        enmity = { path = {'midcast', 'Enmity'}, slots = {} },
        phalanx = { path = {'midcast', 'Phalanx'}, slots = {} },
    },
}
