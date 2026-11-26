return {
    schema = 1, kind = 'settings',
    shared = {
        protections = {doom_hold = true, buff_cancel = {monomi = false}},
        -- Café before the first span.
        features = {
            town_idle = true,
            kiting = {movement_detect = false, engaged = false},
            sleep_wakeup = {enabled = false, hp_floor = 300, cancel_stoneskin = true},
            received = {enabled = true, timeout = 6},
            elemental_belt = true,
            moonshade = {enabled = true, threshold = 2750, tp_bonus = {}},
            lugra = {enabled = true, engaged = false},
            th = {enabled = true},
            no_swap_gear = {enabled = true, items = {
                'Warp Ring', 'Dim. Ring (Holla)', 'Dim. Ring (Dem)', 'Dim. Ring (Mea)',
                'Capacity Ring', 'Trizek Ring', 'Echad Ring', 'Facility Ring', 'Caliber Ring',
                "Emporox's Ring", 'Nexus Cape', 'Mecistopins Mantle',
            }},
            transport_lock = {enabled = false, window = 180},
            lockstyle = {enabled = false, delay = 4},
            macros = {enabled = false},
        },
    },
    jobs = {
        THF = {
            protections = {crisis_defense = true},
            features = {kiting = {engaged = true}, moonshade = {tp_bonus = {Dagger = 250}}},
            lockstyle = 12,
            macros = {book = 3, set = 1, subjobs = {NIN = {book = 4, set = 2}}},
        },
    },
}
