-- Copy the lines you want into ~/.config/hypr/bindings.lua.
-- Change the chords if your keymap already uses them.
o.bind("SUPER + ALT + O", "Open RYNDAI", "opensky")
o.bind("SUPER + ALT + ESCAPE", "Stop RYNDAI", "opensky --stop")

hl.window_rule({
    name = "opensky-bar",
    match = { title = "^RYNDAI$" },
    float = true,
    pin = true,
    move = { "monitor_w * 0.5 - window_w * 0.5", 40 },
})
hl.window_rule({
    name = "opensky-annotations",
    match = { title = "^RYNDAI Overlay$" },
    float = true,
    no_focus = true,
    no_initial_focus = true,
    move = { 0, 0 },
    size = { "monitor_w", "monitor_h" },
})
-- They have a round edge of their own, and blur would cover the whole screen.
hl.window_rule({
    name = "opensky-plain",
    match = { title = "^RYNDAI( Overlay)?$" },
    border_size = 0,
    no_shadow = true,
    no_blur = true,
})
