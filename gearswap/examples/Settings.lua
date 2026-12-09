return {
    schema = 1, kind = 'settings',
    shared = {
        features = {
            town_idle = true,
            kiting = {movement_detect = false, engaged = false},
            sleep_wakeup = {enabled = false, hp_floor = 300, cancel_stoneskin = true},
            received = {enabled = true, timeout = 6},
            elemental_belt = true,
            moonshade = {enabled = true, threshold = 2750, tp_bonus = {}},
            lugra = {enabled = true, engaged = false},
            th = {enabled = true, tag_ttl = 180},
            weakness = {enabled = true},
            cp = {enabled = false},
            aftermath = {enabled = true},
            dw_receiver = {source = 'Off', timeout = 5},
            utsu_guard = {enabled = false, min_shadows = 3},
            ammo_tp_guard = {enabled = true},
            skillchain_observer = {enabled = false},
            required_gear = {enabled = true, allow_weapon_swap = true},
            enchantment = {enabled = false, timeout = 45, allowed_items = {}},
            ammo_warning = {enabled = false, threshold = 15},
            no_swap_gear = {enabled = true, items = {
                'Warp Ring', 'Dim. Ring (Holla)', 'Dim. Ring (Dem)', 'Dim. Ring (Mea)',
                'Capacity Ring', 'Trizek Ring', 'Echad Ring', 'Facility Ring', 'Caliber Ring',
                "Emporox's Ring", 'Nexus Cape', 'Mecistopins Mantle',
            }},
            transport_lock = {enabled = false, window = 180},
            lockstyle = {enabled = false, delay = 4},
            macros = {enabled = false},
            unpack = {enabled = false},
        },
    },
    jobs = {
        -- Add job records here for jobs in Profile.lua. For example:
        -- COR = {
        --     default_modes = {RollMode = 'Adaptive'},
        --     features = {cor = {roll_tp_ceiling = 300, roll_restore_timeout = 3}},
        -- },
    },
}
