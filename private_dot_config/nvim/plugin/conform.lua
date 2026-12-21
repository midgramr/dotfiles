vim.pack.add({
  { src = utils.gh 'stevearc/conform.nvim', name = 'conform' },
}, { confirm = false })

local conform = require 'conform'
conform.setup {
  formatters_by_ft = {
    bash = { 'shfmt' },
    sh = { 'shfmt' },
    zsh = { 'shfmt' },
    c = { 'clang-format' },
    cpp = { 'clang-format' },
    cs = { 'csharpier' },
    java = { 'palantir-java-format' },
    python = { 'ruff' },
    tex = { 'tex-fmt' },
    lua = { 'stylua' },
    make = { 'bake' },
    sql = { 'sqlfmt' },
    js = { 'prettier' },
    jsx = { 'prettier' },
    ts = { 'prettier' },
    tsx = { 'prettier' },
    css = { 'prettier' },
    html = { 'prettier' },
    json = { 'prettier' },
    yaml = { 'prettier' },
    markdown = { 'prettier' },
  },
  format_on_save = nil,
}

vim.keymap.set({'n', 'v'}, '<Leader>cf', function()
  conform.format { async = true, lsp_format = 'fallback' }
end, { desc = '[C][F]ormat buffer' })
