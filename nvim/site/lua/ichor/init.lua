local M = {}

local function follow_focus()
  local group = vim.api.nvim_create_augroup('IchorCursorline', {})
  local function plain() return vim.bo.buftype == '' end
  vim.api.nvim_create_autocmd({ 'WinEnter', 'BufWinEnter' }, {
    group = group,
    callback = function() if plain() then vim.wo.cursorline = not vim.wo.diff end end,
  })
  vim.api.nvim_create_autocmd('WinLeave', {
    group = group,
    callback = function() if plain() then vim.wo.cursorline = false end end,
  })
end

function M.setup()
  local options = require('ichor.options')
  local owns_cursorline = not options.was_set('cursorline')
  require('ichor.foldtext')
  options.apply(options.defaults)
  require('ichor.diagnostics').setup()
  vim.api.nvim_create_autocmd('FileType', {
    group = vim.api.nvim_create_augroup('IchorTreesitter', {}),
    callback = function(args) pcall(vim.treesitter.start, args.buf) end,
  })
  if owns_cursorline then follow_focus() end
  local plugins = pcall(require, 'ichor.plugins') and require('ichor.plugins')
  if plugins then plugins.setup() end
end

return M
