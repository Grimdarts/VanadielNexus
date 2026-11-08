-- Fictional items. The same coat is declared in two sets.
return {
    schema = 1, kind = 'equipment',
    items = {
        cureCoat = {
            label = 'Cure coat · exact copy',
            name = 'Fableweave Coat',
            augments = {'Cure potency +7%', 'Healing magic skill +3'},
        },
        lightSash = {
            label = 'Light sash in Wardrobe 2',
            name = 'Dayglass Sash',
            augments = {}, bag = 'Wardrobe 2', priority = 2,
        },
    },
}
