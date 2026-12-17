---
name: discord-theme
description: Create or fix a Discord/Vencord theme CSS matching a local colorscheme (cendre, everforest, etc.). Use when asked to theme Discord/Vencord, add a Discord theme, or debug a theme that loads but doesn't change Discord's colors.
---

# Discord / Vencord themes

A Vencord theme is a plain `.css` file in the Vencord themes folder. Discord's UI is styled almost entirely through CSS custom properties; a theme should override those variables and avoid brittle class-name selectors.

## Do not use Firefox MCP

Never use any Firefox MCP / browser automation tools when creating or debugging a Discord theme. Inspect Discord/Vencord files on disk, the theme's local CSS, and the reference links below instead.

## 1. Get the palette from the local source of truth

Do not invent hex codes. Find an existing theme for the colorscheme — e.g. for cendre look at `~/.config/wezterm/colors/<name>.toml`, `~/.config/kitty/<name>.conf`, `~/.config/nvim/plugin/colorscheme.lua`, or the Obsidian/pi theme JSON/CSS in the chezmoi repo (`~/.local/share/chezmoi`). Prefer the variant already used elsewhere in the dotfiles (cendre uses `hard`).

Map by meaning, not position:

- deep background / lowest surface
- base / chat background
- panels (sidebar, member list, floating popovers)
- raised/highest surfaces, borders, hover/selected overlays
- primary text, muted text, comments/placeholders
- accent (links, buttons, brand), hover accent
- success / warning / error / info
- selection background, code background

## 2. Write the theme with current Discord variables

Discord's current (visual-refresh) palette lives under the selector

```css
.visual-refresh.theme-dark,
.visual-refresh .theme-dark
```

so overrides at `:root` or even `html.theme-dark` lose on specificity. Always use the visual-refresh selector and `!important` on every variable. Older names (`--background-primary`, `--text-normal`, `--primary-*`, `--brand-*`) still exist in parts of the app, so override both the current and legacy sets.

Symptom → cause: if a theme loads but backgrounds stay Discord grey while some text goes dark/unreadable, the theme is overriding legacy variables while current Discord reads newer names such as `--background-base-lowest`, `--background-base-low`, `--text-default`, `--chat-background`, `--app-frame-background`, `--control-*`, `--interactive-*`.

Use `references/cord-variables.md` as the checklist of variable groups and semantic mappings. When in doubt about current names, check the live reference:

```bash
curl -sL https://raw.githubusercontent.com/catppuccin/discord/main/src/components/_variables.scss
```

Do not rely on the BetterDiscord CSS variables page alone; it lists the classic variable set and misses the visual-refresh variables.

Keep the file to variables plus `::selection` and scrollbar rules. Do not write class-name selectors targeting Discord's hashed class names — they break on updates and can make text unreadable.

## 3. Place and enable the theme

Vencord data dirs:

- macOS: `~/Library/Application Support/Vencord/`
- Linux: `~/.config/Vencord/`
- Windows: `%APPDATA%/Vencord/`

Theme file goes in `<data>/themes/<name>.css`; any `.css` filename works (`.theme.css` is only a BetterDiscord convention). Vencord reads it via `@import url("vencord:///themes/<name>.css")`.

Enable it in `<data>/settings/settings.json` by adding the filename to `enabledThemes`:

```json
"enabledThemes": ["<name>.css"]
```

If the config is tracked in chezmoi, write the file in the chezmoi source (`private_Library/private_Application Support/Vencord/themes/...` on macOS) and run `chezmoi apply <target>`; re-run `chezmoi add` after editing live `settings.json`.

Vencord watches the themes folder and reloads automatically; otherwise press `Ctrl+R` or restart Discord. A Discord app update changing class names does not affect variable-only themes.

## 4. Minimal template

```css
/* <name> for Vencord */
.visual-refresh.theme-dark,
.visual-refresh .theme-dark,
html.theme-dark,
.theme-dark {
  --background-base-lowest: <bg-deep> !important;
  --background-base-lower: <bg-lower> !important;
  --background-base-low: <bg0> !important;
  --background-surface-high: <bg1> !important;
  --background-surface-higher: <bg2> !important;
  --background-surface-highest: <bg3> !important;
  --chat-background: <bg0> !important;
  --app-frame-background: <bg-deep> !important;
  --text-default: <fg> !important;
  --text-strong: <fg> !important;
  --text-muted: <fg-dim> !important;
  --text-subtle: <fg-subtle> !important;
  --text-link: <accent-alt> !important;
  --text-brand: <accent> !important;
  --brand-500: <accent> !important;
  --control-primary-background-default: <accent> !important;
  --control-primary-background-hover: <accent-bright> !important;
  --border-subtle: <bg3> !important;
  --border-normal: <bg4> !important;
  --border-strong: <bg5> !important;
  /* ...see references/cord-variables.md */
}

::selection {
  background-color: <selection> !important;
  color: <fg> !important;
}
```
