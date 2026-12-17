local palette = require('ichor.palette')

local M = {}

local caps = { left = '\u{e0b6}', right = '\u{e0b4}' }

local function modified()
  return vim.bo.modified and '●' or ''
end

local function position()
  return ('%d:%d'):format(vim.fn.line('.'), vim.fn.virtcol('.'))
end

function M.config()
  return {
    options = {
      theme = 'ichor',
      globalstatus = true,
      component_separators = '',
      section_separators = { left = caps.right, right = caps.left },
    },
    sections = {
      lualine_a = { { 'mode', separator = caps } },
      lualine_b = { { 'branch', icon = '\u{f418}' } },
      lualine_c = {
        { 'filename', path = 1, padding = { left = 1, right = 0 }, symbols = { modified = '', readonly = '', unnamed = '' } },
        { modified, color = { fg = palette.bone }, padding = 0 },
      },
      lualine_x = {
        { 'diagnostics', sources = { 'nvim_diagnostic' }, sections = { 'error', 'warn' }, symbols = { error = '✕ ', warn = '▲ ' } },
        { 'filetype', icons_enabled = false },
        'encoding',
      },
      lualine_y = { 'progress' },
      lualine_z = { { position, separator = caps } },
    },
  }
end

return M
