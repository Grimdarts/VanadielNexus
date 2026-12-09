return {
    schema = 1, kind = 'sets', job = 'BST',
    definitions = {
        idle = { path = {'idle'}, slots = {} },
        engaged = { path = {'engaged'}, slots = {} },
        idleDefensive = { path = {'idle', 'Defensive'}, slots = {} },
        engagedDefensive = { path = {'engaged', 'Defensive'}, slots = {} },
        engagedAccuracy = { path = {'engaged', 'Accuracy'}, slots = {} },
        rampage = { path = {'precast', 'WS', 'Rampage'}, slots = {} },
        mistralAxe = { path = {'precast', 'WS', 'Mistral Axe'}, slots = {} },
        ready = { path = {'precast', 'Ready'}, slots = {} },
        idlePetDT = { path = {'idle', 'PetDT'}, slots = {} },
        petReadyPhysical = { path = {'pet_midcast', 'Ready', 'Physical'}, slots = {} },
        petReadyMultiHit = { path = {'pet_midcast', 'Ready', 'MultiHit'}, slots = {} },
        petReadyMagic = { path = {'pet_midcast', 'Ready', 'Magic'}, slots = {} },
        utilityFallbackShield = { path = {'utility', 'FallbackShield'}, slots = {} },
    },
}
