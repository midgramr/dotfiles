vim.pack.add({
  { src = utils.gh 'williamboman/mason.nvim', name = 'mason' },
  {
    src = utils.gh 'WhoIsSethDaniel/mason-tool-installer.nvim',
    name = 'mason-tool-installer',
  },
}, { confirm = false })

require('mason').setup {
  registries = {
    'github:mason-org/mason-registry',
    'github:Crashdummyy/mason-registry', -- roslyn
  },
}
require('mason-tool-installer').setup {
  auto_update = true,
  ensure_installed = {
    -- language servers
    'bash-language-server',
    'clangd',
    'docker-compose-language-service',
    'docker-language-server',
    'eslint-lsp',
    'fish-lsp',
    'groovy-language-server',
    'html-lsp',
    'json-lsp',
    'jsonnet-language-server',
    'lua-language-server',
    'marksman',
    'pyright',
    'typescript-language-server',
    'roslyn',

    -- debug adapters
    'netcoredbg',

    -- formatters
    'clang-format',
    'csharpier',
    'mbake',
    'palantir-java-format',
    'prettier',
    'ruff',
    'shfmt',
    'sqlfmt',
    'stylua',
    'tex-fmt',
  },
}
