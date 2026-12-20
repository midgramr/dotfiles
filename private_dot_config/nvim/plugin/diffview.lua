vim.pack.add({
  { src = utils.gh 'sindrets/diffview.nvim', name = 'diffview' },
}, { confirm = false })

require('diffview').setup()

vim.keymap.set('n', '<Leader>gv', '<Cmd>DiffviewOpen<CR>', { desc = 'Git [v]iew diff' })
vim.keymap.set('n', '<Leader>gV', '<Cmd>DiffviewClose<CR>', { desc = 'Git close diff [v]iew' })
vim.keymap.set('n', '<Leader>gh', '<Cmd>DiffviewFileHistory %<CR>', { desc = 'Git file [h]istory' })
