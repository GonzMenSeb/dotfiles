local M = {}

function M.text()
  local count = vim.v.foldend - vim.v.foldstart + 1
  return string.format('+---%3d lines: %s', count, vim.fn.getline(vim.v.foldstart))
end

_G.ichor_foldtext = M.text

return M
