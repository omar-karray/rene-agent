/**
 * The look of a small control in a top bar (language, theme and account menus, the screens menu, the settings gear):
 * plain, as a navbar's controls are: grey, the foreground's ink when hovered, open or current; no background. A focus
 * ring only from the keyboard (`focus-visible`), thin and faint (owner, 2026-12-08: no boxes in the bar).
 */
export const HEADER_CONTROL =
  "inline-flex h-8 shrink-0 items-center justify-center gap-1 rounded-md px-2 text-xs font-medium text-muted-foreground transition-colors outline-none hover:text-foreground focus-visible:ring-1 focus-visible:ring-ring/40 data-[state=open]:text-foreground";
