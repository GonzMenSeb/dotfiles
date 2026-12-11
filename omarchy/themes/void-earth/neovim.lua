-- void-earth for LazyVim, built on Omarchy's aether.nvim with the
-- Earth token colors pinned so they match the picker exactly.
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

        fg = "#d5c4a1",
        dark_fg = "#7c6f64",
        light_fg = "#a89984",
        bright_fg = "#ebdbb2",
        muted = "#7c6f64",

        red = "#fb4934",
        yellow = "#fabd2f",
        orange = "#fe8019",
        green = "#b8bb26",
        cyan = "#8ec07c",
        blue = "#83a598",
        magenta = "#d3869b",
        brown = "#7c4a1e",

        bright_red = "#fc7161",
        bright_yellow = "#fbcc5d",
        bright_green = "#c8ca56",
        bright_cyan = "#a7ce99",
        bright_blue = "#9eb9af",
        bright_magenta = "#dda1b1",

        accent = "#e68e0d",
        cursor = "#ededed",
        foreground = "#d5c4a1",
        background = "#000000",
        selection = "#2b1e0a",
      },
      on_highlights = function(hl)
        local red, aqua, olive, pink, gold = "#fb4934", "#8ec07c", "#b8bb26", "#d3869b", "#fabd2f"
        local var, plain, comment = "#ebdbb2", "#d5c4a1", "#7c6f64"

        for _, g in ipairs({ "Keyword", "Statement", "Conditional", "Repeat", "@keyword", "@keyword.return", "@keyword.function" }) do
          hl[g] = { fg = red }
        end
        for _, g in ipairs({ "Function", "@function", "@function.call", "@function.method" }) do
          hl[g] = { fg = aqua }
        end
        for _, g in ipairs({ "String", "@string" }) do
          hl[g] = { fg = olive }
        end
        for _, g in ipairs({ "Number", "Boolean", "Constant", "@constant" }) do
          hl[g] = { fg = pink }
        end
        for _, g in ipairs({ "Type", "@type", "@property", "@variable.member" }) do
          hl[g] = { fg = gold }
        end
        for _, g in ipairs({ "Identifier", "@variable", "@variable.parameter" }) do
          hl[g] = { fg = var }
        end
        hl.Operator = { fg = plain }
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
