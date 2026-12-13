-- Player-facing estimates measured from action finish packets.
return {
    wait = 3,              -- Slice 2 design and Skillchains 1.8.0.
    first_close = 10,      -- Skillchains 1.8.0 includes the initial wait in these 10 seconds.
    shrink = 1,            -- Skillchains 1.8.0 subtracts one second after each step.
    last_step = 6,        -- Skillchains 1.8.0 stops suggesting another link here.
    burst_window = 8,     -- FFXIclopedia Magic Burst: around 3 seconds plus a 5-second window.
    fade = 0.45,          -- UI fade after the last countdown.
    immanence = 60,       -- Remote spell status estimates from Skillchains 1.8.0.
    affinity = 30,
    azure = 40,
    publish = 2,           -- Refresh local weapon skills and aftermath across Windower clients.
    peer_lifetime = 5,
    own_rows = 10,         -- The most of your own weapon skills to list at once.
}
