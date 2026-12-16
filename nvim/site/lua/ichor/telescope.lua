local M = {}

local makers = {}

local function display(entry)
  local path = entry.filename
  local position = (':%s:%s:'):format(entry.lnum, entry.col)
  local text = entry.text:gsub('^%s+', '')
  return path .. position .. text, {
    { { 0, #path }, 'IchorGrepPath' },
    { { #path, #path + #position }, 'IchorGrepPos' },
  }
end

function M.entry_maker(line)
  local cwd = vim.uv.cwd()
  if not makers[cwd] then
    local base = require('telescope.make_entry').gen_from_vimgrep({ cwd = cwd })
    makers[cwd] = function(text)
      local entry = base(text)
      if entry then entry.display = display end
      return entry
    end
  end
  return makers[cwd](line)
end

local function live_grep_query()
  local prompts = require('telescope.state').get_existing_prompt_bufnrs()
  local picker = require('telescope.actions.state').get_current_picker(prompts[#prompts])
  if picker and picker.prompt_title == 'Live Grep' then
    return picker:_get_prompt()
  end
end

function M.previewer_maker(path, buffer, opts)
  local jump = opts.callback
  opts.callback = function(...)
    if jump then jump(...) end
    local query = live_grep_query()
    if opts.winid and vim.api.nvim_win_is_valid(opts.winid) then
      vim.fn.clearmatches(opts.winid)
      if query and query ~= '' then
        local case = query:lower() == query and '\\c' or '\\C'
        pcall(vim.fn.matchadd, 'TelescopePreviewMatch', '\\v' .. case .. query, 10, -1, { window = opts.winid })
      end
    end
  end
  return require('telescope.previewers').buffer_previewer_maker(path, buffer, opts)
end

return M
