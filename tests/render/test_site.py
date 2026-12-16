import unittest

from tests.render import pinned
from tests.render.nvimui import run_scene
from tests.render.site import built_site

CHECK = """
for _, language in ipairs({'go', 'printf', 'hcl', 'terraform'}) do
  assert(vim.treesitter.language.add(language), language)
end
assert(vim.treesitter.query.get('go', 'highlights'))
assert(vim.treesitter.query.get('go', 'injections'))
local files = vim.treesitter.query.get_files('go', 'highlights')
assert(files[#files]:find('/after/queries/go/highlights.scm', 1, true), 'the generated queries extend the stock ones')
vim.fn.setline(1, 'parsers and queries loaded')
"""


class BuiltSite(unittest.TestCase):
    def test_real_parsers_and_queries_load(self):
        share = built_site()
        scene = {"rows": 4, "cols": 40, "setup": [{"lua": CHECK}]}
        grid = run_scene(scene, pinned.host_nvim(), env={"XDG_DATA_DIRS": str(share)})
        self.assertTrue(any("parsers and queries loaded" in grid.text(row) for row in range(grid.rows)))


if __name__ == "__main__":
    unittest.main()
