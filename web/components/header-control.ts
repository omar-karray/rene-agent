/**
 * The look of a small control in a top bar (language and theme menus, the screens menu, the model chip): quiet grey
 * until hovered or open, a full-strength focus ring (≥ 3:1 in both themes, WCAG 2.2 focus appearance).
 */
export const HEADER_CONTROL =
  "inline-flex h-8 shrink-0 items-center justify-center gap-1 rounded-md px-2 text-xs font-medium text-muted-foreground transition-colors outline-none hover:bg-muted hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring data-[state=open]:bg-muted data-[state=open]:text-foreground";
