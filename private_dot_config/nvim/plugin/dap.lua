vim.pack.add({
  { src = utils.gh 'mfussenegger/nvim-dap' },
  { src = utils.gh 'igorlfs/nvim-dap-view' },
}, { confirm = false })

local dap = require 'dap'
require('dap-view').setup {
  auto_toggle = true,
}

dap.adapters.coreclr = {
  type = 'executable',
  command = vim.fn.exepath 'netcoredbg' ~= '' and 'netcoredbg'
    or vim.fn.stdpath 'data' .. '/mason/bin/netcoredbg',
  args = { '--interpreter=vscode' },
}

local function pick_dll()
  local dlls = vim.fs.find(function(name, path)
    return name:match '%.dll$' and path:match '/bin/Debug/'
  end, { path = vim.fn.getcwd(), type = 'file', limit = math.huge })
  if #dlls == 0 then
    return vim.fn.input('Path to dll: ', vim.fn.getcwd() .. '/bin/Debug/', 'file')
  end
  local co = coroutine.running()
  vim.ui.select(dlls, { prompt = 'Select dll' }, function(choice)
    coroutine.resume(co, choice or dap.ABORT)
  end)
  return coroutine.yield()
end

dap.configurations.cs = {
  {
    type = 'coreclr',
    name = 'Launch',
    request = 'launch',
    program = pick_dll,
    cwd = '${workspaceFolder}',
    stopAtEntry = false,
  },
  {
    type = 'coreclr',
    name = 'Attach',
    request = 'attach',
    processId = require('dap.utils').pick_process,
  },
}

vim.fn.sign_define('DapBreakpoint', { text = '●', texthl = 'DiagnosticError' })
vim.fn.sign_define('DapBreakpointCondition', { text = '◆', texthl = 'DiagnosticWarn' })
vim.fn.sign_define('DapStopped', { text = '▶', texthl = 'DiagnosticOk', linehl = 'Visual' })

local map = vim.keymap.set
map('n', '<F5>', dap.continue, { desc = 'Debug: Start/Continue' })
map('n', '<F10>', dap.step_over, { desc = 'Debug: Step Over' })
map('n', '<F11>', dap.step_into, { desc = 'Debug: Step Into' })
map('n', '<F12>', dap.step_out, { desc = 'Debug: Step Out' })
map('n', '<Leader>Db', dap.toggle_breakpoint, { desc = '[D]ebug [B]reakpoint' })
map('n', '<Leader>DB', function()
  dap.set_breakpoint(vim.fn.input 'Condition: ')
end, { desc = '[D]ebug conditional [B]reakpoint' })
map('n', '<Leader>Dr', dap.restart, { desc = '[D]ebug [R]estart' })
map('n', '<Leader>Dt', dap.terminate, { desc = '[D]ebug [T]erminate' })
map('n', '<Leader>Dl', dap.run_last, { desc = '[D]ebug run [L]ast' })
map('n', '<Leader>Dv', '<Cmd>DapViewToggle<CR>', { desc = '[D]ebug toggle [V]iew' })
map({ 'n', 'v' }, '<Leader>Dw', '<Cmd>DapViewWatch<CR>', { desc = '[D]ebug [W]atch' })
