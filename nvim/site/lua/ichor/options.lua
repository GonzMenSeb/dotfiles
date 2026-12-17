local M = {}

local function items(option)
  return vim.split(vim.o[option], ',', { trimempty = true })
end

M.defaults = {
  termguicolors = true,
  number = true,
  numberwidth = 4,
  signcolumn = 'yes:1',
  cursorline = true,
  laststatus = 3,
  showmode = false,
  cmdheight = 0,
  winborder = 'rounded',
  wrap = false,
  tabstop = 4,
  shiftwidth = 4,
  guicursor = 'n-v-c-sm:block,i-ci-ve:ver25,r-cr-o:hor20,t:block-TermCursor',
  foldtext = 'v:lua.ichor_foldtext()',
  fillchars = function()
    local replaced = { diff = '╱', fold = ' ' }
    local kept = vim.tbl_filter(function(item) return replaced[item:match('^[^:]*')] == nil end, items('fillchars'))
    for key, value in pairs(replaced) do table.insert(kept, key .. ':' .. value) end
    return table.concat(kept, ',')
  end,
  diffopt = function()
    local kept = vim.tbl_filter(function(item) return item ~= 'inline:char' end, items('diffopt'))
    return table.concat(vim.list_extend(kept, { 'inline:simple', 'foldcolumn:0' }), ',')
  end,
}

function M.was_set(name)
  return vim.api.nvim_get_option_info2(name, {}).was_set
end

function M.apply(options)
  for name, value in pairs(options) do
    if not M.was_set(name) then
      vim.o[name] = type(value) == 'function' and value() or value
    end
  end
end

return M
