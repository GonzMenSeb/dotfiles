-- void-amber for LazyVim, built on Omarchy's aether.nvim with the
-- amber-and-teal token colors pinned so they match the picker exactly.
return {
  {
    "omacom/aether.nvim",
    branch = "v3",
    name = "aether",
    priority = 1000,
    opts = {
      colors = {
        bg = "#000000",
        dark_bg = "#0a0a0a",
        darker_bg = "#050505",
        lighter_bg = "#161616",

        fg = "#bdbdbd",
        dark_fg = "#4f4f4f",
        light_fg = "#8a8a8a",
        bright_fg = "#ededed",
        muted = "#4f4f4f",

        red = "#d9624f",
        yellow = "#e68e0d",
        orange = "#d9a35a",
        green = "#3fb5a3",
        cyan = "#7ad1c3",
        blue = "#5f9ec7",
        magenta = "#c58f6b",
        brown = "#6b4a1a",

        bright_red = "#e18576",
        bright_yellow = "#eca742",
        bright_green = "#69c5b7",
        bright_cyan = "#97dbd0",
        bright_blue = "#82b3d3",
        bright_magenta = "#d2a88c",

        accent = "#e68e0d",
        cursor = "#ededed",
        foreground = "#bdbdbd",
        background = "#000000",
        selection = "#2b1e0a",
      },
      on_highlights = function(hl)
        local amber, light_amber, tan = "#e68e0d", "#f2c27a", "#d9a35a"
        local teal, light_teal = "#3fb5a3", "#7ad1c3"
        local fg, comment = "#bdbdbd", "#4f4f4f"

        hl.Keyword = { fg = amber, bold = true }
        hl.Statement = { fg = amber, bold = true }
        hl.Conditional = { fg = amber, bold = true }
        hl.Repeat = { fg = amber, bold = true }
        hl["@keyword"] = { fg = amber, bold = true }
        hl["@keyword.return"] = { fg = amber, bold = true }
        hl["@keyword.function"] = { fg = amber, bold = true }

        hl.Function = { fg = light_amber }
        hl["@function"] = { fg = light_amber }
        hl["@function.call"] = { fg = light_amber }
        hl["@function.method"] = { fg = light_amber }

        hl.String = { fg = teal }
        hl["@string"] = { fg = teal }
        hl.Number = { fg = light_teal }
        hl.Boolean = { fg = light_teal }
        hl.Constant = { fg = light_teal }
        hl["@constant"] = { fg = light_teal }

        hl.Type = { fg = tan }
        hl["@type"] = { fg = tan }
        hl["@property"] = { fg = tan }
        hl["@variable.member"] = { fg = tan }

        hl.Identifier = { fg = fg }
        hl["@variable"] = { fg = fg }
        hl["@variable.parameter"] = { fg = fg }
        hl.Operator = { fg = fg }

        hl.Comment = { fg = comment, italic = true }
        hl["@comment"] = { fg = comment, italic = true }
      end,
    },
  },
  {
    "LazyVim/LazyVim",
    opts = {
      colorscheme = "aether",
    },
  },
}
