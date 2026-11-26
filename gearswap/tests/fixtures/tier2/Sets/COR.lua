return {
    schema = 1, kind = 'sets', job = 'COR',
    definitions = {
        idle = {path = {'idle'}, slots = {head = {ref = 'head'}}},
        melee = {path = {'weapons','Melee'}, slots = {main = {ref = 'sword'}}},
        roll = {path = {'precast','JA','Phantom Roll','Weapon'}, slots = {main = {ref = 'dagger'}}},
    },
}
