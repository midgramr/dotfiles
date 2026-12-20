if status is-interactive
    bind -M insert \cf fzf_nvim
    bind -M insert \cz fzf_z
    bind -M insert \cg 'nvim +DiffviewOpen'
end
