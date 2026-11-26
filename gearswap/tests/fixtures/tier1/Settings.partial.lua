return {
    schema = 1,
    kind = 'settings',
    shared = {
        features = {
            -- Keep this profile comment through both edits.
            town_idle = false;
            kiting = { movement_detect = true };
        },
    },
    jobs = {
        THF = {
            features = {
                kiting = { engaged = false },
                no_swap_gear = { items = {'Warp Ring'} },
            },
        },
    },
}
