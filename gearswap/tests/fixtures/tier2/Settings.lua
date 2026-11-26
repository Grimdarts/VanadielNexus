return {
    schema = 1, kind = 'settings',
    shared = {
        features = {
            enchantment = {allowed_items = {26176}},
            dw_receiver = {source = 'HasteInfo', timeout = 5},
        },
    },
    jobs = {
        COR = {
            default_modes = {RollMode = 'Adaptive', DWTier = 'Auto'},
            features = {cor = {roll_tp_ceiling = 300, roll_restore_timeout = 3},
                aftermath = {weapon_ids = {22112}}, ammo = {reserve = 2}},
        },
        RDM = {features = {rdm = {enspell_tp_ceiling = 500}}},
        -- Deliberately invalid values for a job retired from this Profile.lua.
        SMN = {lockstyle = 999, macros = false, default_modes = {Pact = 'Legacy'}, features = {old = true}},
    },
}
