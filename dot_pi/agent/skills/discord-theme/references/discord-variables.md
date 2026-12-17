# Discord theme variable checklist

Current Discord (visual-refresh) groups and legacy equivalents. Override under
`.visual-refresh.theme-dark, .visual-refresh .theme-dark, html.theme-dark, .theme-dark`
and put `!important` on every declaration.

## Brand scale

`--brand-100` through `--brand-900` plus `--brand-500` (main accent).
Alpha variants: `--brand-05a`, `--brand-10a`, ... `--brand-95a` (alpha = number / 100).
Related: `--brand-experiment`, `--blurple-50`, `--blurple-60`,
`--opacity-blurple-8/16/24/32/60`, `--control-brand-foreground`,
`--control-brand-foreground-new`, `--text-brand`.

## Legacy primary/neutral scale

`--primary-100` ... `--primary-900`, each with the same value and a matching
`--primary-XXX-hsl` (`H S% L%`, no `hsl()` wrapper). Discord uses the `-hsl`
form inside `hsl(var(--primary-XXX-hsl)/alpha)` for translucent overlays.
Also `--white`, `--white-500`, `--black-500`.

Legacy semantic aliases: `--background-primary`, `--background-secondary`,
`--background-secondary-alt`, `--background-tertiary`, `--background-floating`,
`--background-nested-floating`, `--background-accent`.

## Current surfaces

- `--app-frame-background` (outer frame/server list)
- `--background-base-lowest`, `--background-base-lower`, `--background-base-low`
- `--background-surface-high`, `--background-surface-higher`, `--background-surface-highest`
- `--bg-base-primary`, `--bg-base-secondary`, `--bg-base-tertiary`
- `--bg-surface-overlay`, `--bg-surface-overlay-tmp`, `--bg-surface-raised`
- `--background-gradient-highest`
- `--chat-background`, `--chat-background-default`, `--chat-border`
- `--channeltextarea-background`, `--chat-input-container-background`
- `--home-background`, `--modal-background`, `--modal-footer-background`
- `--card-background-default`, `--card-primary-bg`, `--card-secondary-bg`
- `--custom-channel-members-bg`, `--custom-status-bubble-background`,
  `--custom-status-bubble-background-color`
- `--user-profile-overlay-background`, `--user-profile-overlay-background-hover`
- `--activity-card-background`, `--background-code`, `--plum-23`
- `--__header-bar-background`, `--card-gradient-bg`, `--card-gradient-pressed-bg`

## Background modifiers / interaction states

New style:

- `--background-mod-muted`, `--background-mod-normal`, `--background-mod-subtle`, `--background-mod-strong`
- `--interactive-background-hover`, `--interactive-background-selected`, `--interactive-background-active`
- `--interactive-text-default`, `--interactive-text-hover`, `--interactive-text-active`
- `--interactive-icon-default`, `--interactive-icon-hover`, `--interactive-icon-active`
- `--interactive-muted`

Classic aliases still used in places:

- `--background-modifier-hover`, `--background-modifier-active`,
  `--background-modifier-selected`, `--background-modifier-accent`,
  `--background-modifier-accent-2`
- `--interactive-normal`, `--interactive-hover`, `--interactive-active`
- `--__adaptive-focus-ring-color`, `--focus-primary`

## Text

- `--text-default` (body), `--text-strong` (bold/high emphasis), `--text-muted`, `--text-subtle`
- `--text-normal`, `--text-primary`, `--text-secondary`
- `--text-link`, `--text-link-low-saturation`
- `--text-positive`, `--text-warning`, `--text-danger`, `--text-low-contrast`
- `--text-feedback-positive`, `--text-feedback-critical`, `--text-feedback-warning`, `--text-feedback-info`
- `--header-primary`, `--header-secondary`, `--header-muted`
- `--channels-default`, `--channel-icon`, `--channel-text-area-placeholder`
- `--chat-text-muted`, `--textbox-markdown-syntax`
- `--text-status-online`, `--text-status-idle`, `--text-status-dnd`, `--text-status-offline`

## Icons

- `--icon-default`, `--icon-strong`, `--icon-subtle`, `--icon-muted`
- `--icon-primary`, `--icon-secondary`, `--icon-voice-muted`
- `--icon-status-online`, `--icon-status-idle`, `--icon-status-dnd`, `--icon-status-offline`

## Borders

- `--border-subtle`, `--border-normal`, `--border-strong`, `--border-muted`
- `--divider-subtle`, `--divider-strong`, `--shadow-border`

## Message states

- `--message-mentioned-background-default`, `--message-mentioned-background-hover`
- `--message-background-hover`
- `--message-highlight-background-default`, `--message-highlight-background-hover`
- `--message-automod-background-default`, `--message-automod-background-hover`
- `--message-reacted-background-default`, `--message-reacted-text-default`
- classic: `--background-mentioned`, `--background-mentioned-hover`,
  `--background-message-hover`, `--background-message-highlight`,
  `--background-message-highlight-hover`

## Mentions, badges, spoilers

- `--mention-foreground`, `--mention-background`
- `--badge-background`, `--badge-text`, `--badge-text-brand`, `--badge-notification-background`
- `--spoiler-revealed-background`, `--spoiler-hidden-background`,
  `--__spoiler-background-color--hidden`, `--__spoiler-warning-background-color`

## Controls and buttons

- `--control-primary-background-default/hover/active`
- `--control-secondary-background-default/hover/active`,
  `--control-secondary-border-default`,
  `--control-secondary-text-default/hover`
- `--control-critical-primary-background-default/hover/active`,
  `--control-critical-primary-text-default/hover`
- `--control-critical-secondary-background-default/hover/active`,
  `--control-critical-secondary-border-default/hover/active`,
  `--control-critical-secondary-text-default/hover/active`
- `--control-connected-background-default/hover/active`,
  `--control-connected-border-default/hover/active`
- classic: `--primary-button-background`, `--secondary-button-background*`,
  `--button-secondary-background*`, `--button-danger-background*`,
  `--button-positive-background*`, `--button-outline-brand-*`,
  `--button-outline-danger-*`, `--button-outline-positive-*`

## Inputs

- `--input-background-default`, `--input-text-default`,
  `--input-placeholder-text-default`, `--input-border-default`
- classic: `--input-background`, `--input-placeholder-text`,
  `--input-pressed-background`, `--deprecated-text-input-*`
- `--checkbox-icon-active`, `--checkbox-border-default`,
  `--radio-thumb-background-active`

## Status and feedback

- `--status-online`, `--status-idle`, `--status-dnd`, `--status-offline`,
  `--status-streaming`, `--status-speaking`
- `--status-positive`, `--status-positive-background`, `--status-positive-text`
- `--status-warning`, `--status-warning-background`, `--status-warning-text`
- `--status-danger`, `--status-danger-background`, `--status-danger-text`
- `--background-feedback-positive/warning/critical/info`, `--icon-feedback-*`
- `--background-feedback-notification`, `--icon-feedback-notification`
- classic: `--info-danger-*`, `--info-positive-*`, `--info-warning-*`, `--info-help-*`
- `--notice-background-*`, `--notice-text-*`

## Scrollbars

- `--scrollbar-thin-thumb`, `--scrollbar-thin-track`
- `--scrollbar-auto-thumb`, `--scrollbar-auto-track`
- `--scrollbar-auto-scrollbar-color-thumb`,
  `--scrollbar-auto-scrollbar-color-track`

## Named colors referenced by specific UI

- `--green-360`, `--green-300`, `--yellow-360`, `--yellow-300`,
  `--red-400`, `--red-430`, `--red-500`, `--blue-500`, `--blue-530`
- `--logo-primary`, `--twitch`, `--playstation`, `--spotify`
- `--guild-boosting-pink/blue/purple`, `--premium-perk-*`, `--premium-tier-*`

## Alpha colors

Any `rgb(...)`/`rgba(...)` value works in CSS custom properties. For translucent
hover/selected/mention values derive them from the palette rather than leaving
Discord's built-in bluish rgba values.
