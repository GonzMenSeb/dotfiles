local M = {}

local function bufferline()
  require('bufferline').setup({
    options = {
      indicator = { style = 'underline' },
      separator_style = 'thin',
      buffer_close_icon = '×',
      modified_icon = '●',
      color_icons = false,
      offsets = { { filetype = 'neo-tree', text = 'Explorer', text_align = 'center', separator = true, highlight = 'BufferLineOffset' } },
    },
  })
end

local edited

local function name_component(config, node, state)
  local result = require('neo-tree.sources.common.components').name(config, node, state)
  if node:get_depth() == 1 then
    result.text = vim.fn.fnamemodify(node.path, ':t')
  elseif node.type == 'file' and node.path == edited then
    result.highlight = 'NeoTreeFileNameOpened'
  end
  return result
end

local function devicon_glyph(icon, node)
  local ok, devicons = pcall(require, 'nvim-web-devicons')
  if ok and node.type == 'file' then
    icon.text = devicons.get_icon(node.name) or icon.text
  end
end

local function neotree()
  vim.api.nvim_create_autocmd({ 'BufWinEnter', 'WinEnter' }, {
    group = vim.api.nvim_create_augroup('IchorEditedFile', {}),
    callback = function()
      if vim.bo.buftype == '' and vim.api.nvim_win_get_config(0).relative == '' then
        edited = vim.api.nvim_buf_get_name(0)
      end
    end,
  })
  require('neo-tree').setup({
    log_to_file = false,
    sort_case_insensitive = true,
    window = { width = 32 },
    filesystem = {
      follow_current_file = { enabled = true },
      filtered_items = { hide_dotfiles = false, never_show = { '.git' } },
      components = { name = name_component },
      renderers = {
        directory = { { 'indent' }, { 'icon' }, { 'name' } },
        file = { { 'indent' }, { 'icon' }, { 'container', content = { { 'name', zindex = 10 }, { 'git_status', zindex = 10, align = 'right' } } } },
      },
    },
    default_component_configs = {
      icon = { provider = devicon_glyph, use_filtered_colors = false },
      name = { use_filtered_colors = false, use_git_status_colors = false },
      git_status = {
        symbols = { modified = 'M', untracked = 'U', added = '', deleted = '', renamed = '', ignored = '', unstaged = '', staged = '', conflict = '' },
      },
    },
  })
end

local function indent_blankline()
  require('ibl').setup({ indent = { char = '▏' }, scope = { show_start = false, show_end = false } })
end

local function telescope()
  require('telescope').setup({
    defaults = {
      prompt_prefix = '❯ ',
      layout_config = { horizontal = { preview_width = 0.55, height = 0.8 } },
      buffer_previewer_maker = require('ichor.telescope').previewer_maker,
    },
    pickers = {
      live_grep = {
        disable_devicons = true,
        entry_maker = require('ichor.telescope').entry_maker,
        fzy_mod = require('ichor.telescope').matcher,
      },
    },
  })
end

local plugins = {
  { 'plenary' },
  { 'nui' },
  { 'web-devicons' },
  { 'lualine', function() require('lualine').setup(require('ichor.statusline').config()) end },
  { 'bufferline', bufferline },
  { 'neo-tree', neotree },
  { 'telescope', telescope },
  { 'gitsigns', function() require('gitsigns').setup({}) end },
  { 'indent-blankline', indent_blankline },
  { 'lspconfig' },
}

function M.setup()
  for _, plugin in ipairs(plugins) do
    local name, configure = plugin[1], plugin[2]
    local ok, err = pcall(function()
      vim.cmd.packadd(name)
      if configure then configure() end
    end)
    if not ok then
      local reason = vim.split(tostring(err), '\n')[1]:gsub('^.-:%d+: ', '')
      vim.notify((('ichor: %s did not load: %s'):format(name, reason)):sub(1, vim.o.columns - 12), vim.log.levels.WARN)
    end
  end
  require('ichor.lsp').setup()
end

return M
