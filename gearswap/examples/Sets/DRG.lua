return {
    schema = 1, kind = 'sets', job = 'DRG',
    definitions = {
        idle = { path = {'idle'}, slots = {} },
        engaged = { path = {'engaged'}, slots = {} },
        idleDefensive = { path = {'idle', 'Defensive'}, slots = {} },
        engagedDefensive = { path = {'engaged', 'Defensive'}, slots = {} },
        engagedAccuracy = { path = {'engaged', 'Accuracy'}, slots = {} },
        stardiver = { path = {'precast', 'WS', 'Stardiver'}, slots = {} },
        impulseDrive = { path = {'precast', 'WS', 'Impulse Drive'}, slots = {} },
        jump = { path = {'precast', 'JA', 'Jump'}, slots = {} },
        spiritJump = { path = {'precast', 'JA', 'Spirit Jump'}, slots = {} },
        soulJump = { path = {'precast', 'JA', 'Soul Jump'}, slots = {} },
        callWyvern = { path = {'precast', 'JA', 'Call Wyvern'}, slots = {} },
        spiritLink = { path = {'precast', 'JA', 'Spirit Link'}, slots = {} },
        petHealingBreath = { path = {'pet_midcast', 'HealingBreath'}, slots = {} },
    },
}
