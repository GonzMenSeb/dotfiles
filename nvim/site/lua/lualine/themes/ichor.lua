local c = require('ichor.palette')
local inactive = { fg = c.mute, bg = c.crypt }

return {
  normal = {
    a = { fg = c.bone, bg = c.smoke, gui = 'bold' },
    b = { fg = c.fog, bg = c.ash },
    c = { fg = c.fog, bg = c.crypt },
  },
  insert = { a = { fg = c.ivory, bg = c.ox, gui = 'bold' } },
  visual = { a = { fg = c.ivory, bg = c.clot, gui = 'bold' } },
  replace = { a = { fg = c.void, bg = c.copper, gui = 'bold' } },
  command = { a = { fg = c.void, bg = c.bone, gui = 'bold' } },
  inactive = { a = inactive, b = inactive, c = inactive },
}
