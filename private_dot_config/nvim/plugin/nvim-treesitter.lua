vim.api.nvim_create_autocmd('PackChanged', {
  callback = function(ev)
    local name, kind = ev.data.spec.name, ev.data.kind
    if name == 'nvim-treesitter' and kind == 'update' then
      vim.cmd 'TSUpdate'
    end
  end,
})

vim.pack.add({
  { src = utils.gh 'nvim-treesitter/nvim-treesitter' },
}, { confirm = false })

require('nvim-treesitter').install {
  'bash',
  'c',
  'c_sharp',
  'cmake',
  'cpp',
  'css',
  'diff',
  'dockerfile',
  'editorconfig',
  'fish',
  'git_config',
  'go',
  'html',
  'java',
  'javascript',
  'json',
  'jsonnet',
  'jsx',
  'latex',
  'lua',
  'luadoc',
  'make',
  'markdown',
  'markdown_inline',
  'properties',
  'python',
  'query',
  'regex',
  'scala',
  'toml',
  'typescript',
  'tsx',
  'vim',
  'vimdoc',
  'xml',
  'yaml',
  'zsh',
}

vim.api.nvim_create_autocmd('FileType', {
  callback = function(args)
    local lang = vim.treesitter.language.get_lang(args.match)
    if lang and vim.treesitter.language.add(lang) then
      vim.treesitter.start()
      -- vim.wo.foldexpr = 'v:lua.vim.treesitter.foldexpr()'
      -- vim.wo.foldmethod = 'expr'
      vim.bo.indentexpr = "v:lua.require'nvim-treesitter'.indentexpr()"
    end
  end,
})

vim.api.nvim_create_autocmd('FileType', {
  pattern = 'scala',
  callback = function()
    vim.bo.indentexpr = ''
  end,
})
