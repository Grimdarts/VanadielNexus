function get_sets()
    sets.Idle = {
        main = "Briarspell Sword",
        sub = "Frostglass Buckler",
        head = "Wayfarer's Chapeau +2",
        body = "Duelweald Tabard +1",
        feet = "Wyrdweaver's Boots",
        ring1 = "Embervine Ring",
    }
    sets.FastCast = {
        head = "Wayfarer's Chapeau +2",
        body = "Duelweald Tabard +1",
        ring1 = "Embervine Ring",
        ring2 = "Embervine Ring",
    }
    sets.Enfeebling = {
        main = "Gloamfang",
        head = "Wayfarer's Chapeau +2",
        body = "Duelweald Tabard +1",
        neck = "Starfall Torque",
    }
    windower.send_command('bind ^f9 gs c cycle CastingMode')
end
