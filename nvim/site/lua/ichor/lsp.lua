local M = {}

local servers = { gopls = 'gopls', golangci_lint_ls = 'golangci-lint-langserver' }

function M.setup()
  for name, command in pairs(servers) do
    if vim.fn.executable(command) == 1 then
      vim.lsp.enable(name)
    end
  end
end

return M
