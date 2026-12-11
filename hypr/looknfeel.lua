-- Mendo's look'n'feel. Goes to ~/.config/hypr/looknfeel.lua.
-- Islands: no borders, rounded windows floating on black,
-- slightly tighter inner gaps than the picker's 10.
-- The focus glow color comes from the theme's hyprland.lua.

hl.config({
  general = {
    gaps_in = 7,
    gaps_out = 22,
    border_size = 0,
  },

  decoration = {
    rounding = 12,
    active_opacity = 1.0,
    inactive_opacity = 1.0,

    shadow = {
      enabled = true,
    },

    blur = {
      enabled = false,
    },
  },
})

-- Snappy motion: short ease-out curves, about twice as fast as Omarchy's default.
hl.curve("snap", { type = "bezier", points = { { 0.2, 0.9 }, { 0.1, 1 } } })
hl.animation({ leaf = "global", enabled = true, speed = 4, bezier = "snap" })
hl.animation({ leaf = "border", enabled = true, speed = 2, bezier = "snap" })
hl.animation({ leaf = "windows", enabled = true, speed = 2, bezier = "snap" })
hl.animation({ leaf = "windowsIn", enabled = true, speed = 2.2, bezier = "snap", style = "popin 92%" })
hl.animation({ leaf = "windowsOut", enabled = true, speed = 1, bezier = "linear", style = "popin 92%" })
hl.animation({ leaf = "fade", enabled = true, speed = 1.6, bezier = "snap" })
hl.animation({ leaf = "layers", enabled = true, speed = 2, bezier = "snap" })
hl.animation({ leaf = "layersIn", enabled = true, speed = 2, bezier = "snap", style = "fade" })
hl.animation({ leaf = "layersOut", enabled = true, speed = 1, bezier = "linear", style = "fade" })
hl.animation({ leaf = "workspaces", enabled = true, speed = 2.5, bezier = "snap", style = "slide" })
