local M = {}

function M.setup()
  local severity = vim.diagnostic.severity
  vim.diagnostic.config({
    virtual_text = { spacing = 1, prefix = '●' },
    signs = { text = { [severity.ERROR] = '✕', [severity.WARN] = '▲' } },
    underline = true,
  })
end

return M
