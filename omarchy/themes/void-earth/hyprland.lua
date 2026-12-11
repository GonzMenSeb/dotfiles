-- void-earth: no visible borders (Islands), focus shown as an amber glow.
-- Gaps, rounding and animations live in ~/.config/hypr/looknfeel.lua.

local active_border_color = "rgba(e68e0d33)"
local inactive_border_color = "rgba(00000000)"
local active_shadow_color = "rgba(e68e0d55)"
local inactive_shadow_color = "rgba(00000099)"

hl.config({
  general = {
    col = {
      active_border = active_border_color,
      inactive_border = inactive_border_color,
    },
  },

  group = {
    col = {
      border_active = active_border_color,
      border_inactive = inactive_border_color,
    },
  },

  decoration = {
    shadow = {
      enabled = true,
      range = 22,
      render_power = 3,
      color = active_shadow_color,
      color_inactive = inactive_shadow_color,
    },
  },
})
