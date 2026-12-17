local M = {}

local servers = { gopls = 'gopls', golangci_lint_ls = 'golangci-lint-langserver' }

local function hover_below_the_cursor()
  local open = vim.lsp.util.open_floating_preview
  vim.lsp.util.open_floating_preview = function(contents, syntax, opts)
    opts = opts or {}
    if opts.anchor_bias == nil then opts.anchor_bias = 'below' end
    return open(contents, syntax, opts)
  end
end

function M.setup()
  hover_below_the_cursor()
  for name, command in pairs(servers) do
    if vim.fn.executable(command) == 1 then
      vim.lsp.enable(name)
    end
  end
end

return M
