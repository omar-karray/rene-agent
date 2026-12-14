"use client";

import { useCallback, useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { createLayoutStore, useMediaQuery, type LayoutStore } from "@/lib/layout-store";
import { cn } from "@/lib/utils";
import {
  clampShare,
  defaultLayout,
  parseLayout,
  revealPane,
  toggleFold,
  type PanePair,
  type SplitLimits,
  type TwoPaneLayout,
} from "@/lib/workspace-layout";
import { SplitDivider } from "./split-divider";

/*
 * A two-pane workspace (Flux's feed and backlog), one behaviour for every screen that uses it:
 * - ≥ 1100 px, the panes side by side; a divider sets the split, either pane folds to a rail (a key each, if the
 *   screen gives them). Split and fold persist per browser, under the screen's own versioned key.
 * - below, one pane at a time under tabs.
 * The screen decides the frame's height: Flux fills the viewport (its panes scroll); a frame may also grow with its rows
 * (the page scrolls). Width changes animate only once the PO acts: the stored layout lands on first paint, no slide.
 */

/** The two-pane workspace (below it, one pane at a time under tabs). Keep in step with the `min-[1100px]:` classes. */
export const WIDE_QUERY = "(min-width: 1100px)";
/** A folded pane's rail. */
const RAIL = "2.75rem";

/** One screen's workspace: its panes, its divider's limits, its stored layout. Defined once, at module level. */
export type TwoPaneWorkspaceDef<P extends string> = {
  panes: PanePair<P>;
  limits: SplitLimits;
  store: LayoutStore<TwoPaneLayout<P>>;
  /** The fold, kept for the visit only (`persistFold: false`); null: stored with the split, per browser. */
  foldStore: LayoutStore<P | null> | null;
};

export type TwoPaneOptions = {
  /**
   * false: the split is stored per browser, the fold lasts only for the visit (sessionStorage), so every new visit
   * opens both panes (Flux, owner's pick 2026-12-12). Default true: both per browser.
   */
  persistFold?: boolean;
  /** An older key whose split the new one starts from (a key's shape changed). */
  legacyKey?: string;
};

export function defineTwoPaneWorkspace<P extends string>(
  key: string,
  panes: PanePair<P>,
  limits: SplitLimits,
  { persistFold = true, legacyKey }: TwoPaneOptions = {},
): TwoPaneWorkspaceDef<P> {
  // Without a stored fold the split's key never holds one: an old key's fold is dropped as it is read.
  const parse = (raw: string | null) => {
    const layout = parseLayout(raw, panes, limits);
    return persistFold ? layout : { ...layout, collapsed: null };
  };
  const store = createLayoutStore(key, parse, defaultLayout<P>(limits), { legacyKey });
  const foldStore = persistFold
    ? null
    : createLayoutStore<P | null>(`${key}.fold`, (raw) => parseFold(raw, panes), null, { storage: "session" });
  return { panes, limits, store, foldStore };
}

/** A visit's fold, read back: one of the panes, else none. */
function parseFold<P extends string>(raw: string | null, panes: PanePair<P>): P | null {
  try {
    const value: unknown = raw === null ? null : JSON.parse(raw);
    return panes.find((pane) => pane === value) ?? null;
  } catch {
    return null;
  }
}

export type TwoPaneWorkspace<P extends string> = {
  def: TwoPaneWorkspaceDef<P>;
  /** The side-by-side layout is on screen (≥ 1100 px). */
  wide: boolean;
  /** The pane folded now (none below 1100 px: tabs show one pane at a time). */
  collapsed: P | null;
  /** The first pane's share: the dragged one while the divider moves, else the stored one. */
  split: number;
  preview: number | null;
  setPreview: (split: number | null) => void;
  setSplit: (split: number) => void;
  toggle: (pane: P) => void;
  /** Unfolds `pane` if it is folded (a selection needs it in view). */
  reveal: (pane: P) => void;
  animated: boolean;
};

/** The workspace's state for one screen: the stored layout, the drag preview, folding with its animation. */
export function useTwoPaneWorkspace<P extends string>(def: TwoPaneWorkspaceDef<P>): TwoPaneWorkspace<P> {
  const { read, write, useLayout } = def.store;
  const layout = useLayout();
  const fold = useFold(def.foldStore);
  const collapsed = def.foldStore ? fold : layout.collapsed;
  const wide = useMediaQuery(WIDE_QUERY, true);
  const [preview, setPreview] = useState<number | null>(null); // the split while dragging, stored on release
  const [animated, setAnimated] = useState(false);
  const setSplit = useCallback(
    (split: number) => write({ ...read(), split: clampShare(def.limits, split) }),
    [read, write, def.limits],
  );
  // The layout as it stands (the split, the fold wherever it is kept), and where a new one goes.
  const current = useCallback(
    (): TwoPaneLayout<P> => ({ ...read(), collapsed: def.foldStore ? def.foldStore.read() : read().collapsed }),
    [read, def.foldStore],
  );
  const store = useCallback(
    (next: TwoPaneLayout<P>) => {
      if (def.foldStore) def.foldStore.write(next.collapsed);
      else write(next);
    },
    [write, def.foldStore],
  );
  const toggle = useCallback(
    (pane: P) => {
      setAnimated(true);
      store(toggleFold(current(), pane));
    },
    [current, store],
  );
  const reveal = useCallback(
    (pane: P) => {
      setAnimated(true);
      store(revealPane(current(), pane));
    },
    [current, store],
  );
  return {
    def,
    wide,
    collapsed: wide ? collapsed : null,
    split: preview ?? layout.split,
    preview,
    setPreview,
    setSplit,
    toggle,
    reveal,
    animated,
  };
}

/** The visit's fold, as a hook (no store: none, the layout's own is read). */
const NO_FOLD = { useLayout: () => null };
function useFold<P extends string>(foldStore: LayoutStore<P | null> | null): P | null {
  return (foldStore ?? NO_FOLD).useLayout();
}

/** What a pane's column needs to show its fold button and its rail. */
export type PaneFold = { collapsible: boolean; collapsed: boolean; onToggle: () => void };

export type PaneSlot<P extends string> = {
  pane: P;
  /** The pane body's id (the tabs' and the divider's aria-controls). */
  id: string;
  /** Its tab below 1100 px. */
  tab: ReactNode;
  /** Below this width, in px, the pane stops being readable: the divider stops there. */
  minPx: number;
  render: (fold: PaneFold) => ReactNode;
};

export function TwoPanes<P extends string>({
  workspace,
  slots,
  tab,
  onTab,
  tabsLabel,
  resizeLabel,
  resizeHint,
  shortcuts,
  className,
}: {
  workspace: TwoPaneWorkspace<P>;
  slots: readonly [PaneSlot<P>, PaneSlot<P>];
  /** The pane shown below 1100 px. */
  tab: P;
  onTab: (pane: P) => void;
  tabsLabel: string;
  resizeLabel: string;
  resizeHint: string;
  /** Keys that fold or unfold a pane on wide screens (`[` and `]`), never while typing or with a modifier. */
  shortcuts?: Readonly<Record<string, P>>;
  /** The frame's height and extras (the screen's: viewport-filling, or growing with its rows). */
  className?: string;
}) {
  const frame = useRef<HTMLDivElement>(null);
  const { wide, collapsed, split, toggle } = workspace;
  const [first, second] = slots;

  useEffect(() => {
    if (!wide || !shortcuts) return;
    function onKey(event: globalThis.KeyboardEvent) {
      const pane = shortcuts?.[event.key];
      if (!pane || event.defaultPrevented || event.metaKey || event.ctrlKey || event.altKey || isTyping(event.target)) return;
      event.preventDefault();
      toggle(pane);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [wide, shortcuts, toggle]);

  const firstWidth =
    collapsed === first.pane
      ? RAIL
      : collapsed === second.pane
        ? `calc(100% - ${RAIL} - 1px)`
        : `calc((100% - 1px) * ${split})`;
  const transition =
    workspace.animated && workspace.preview === null && "transition-[width] duration-200 ease-out motion-reduce:transition-none";
  const fold = (pane: P): PaneFold => ({ collapsible: wide, collapsed: collapsed === pane, onToggle: () => toggle(pane) });
  const minWidth = (slot: PaneSlot<P>) => ({ "--pane-min": `${slot.minPx}px` }) as CSSProperties;

  return (
    <div className="flex flex-col gap-3 md:min-h-0 md:flex-1">
      <div
        role="tablist"
        aria-label={tabsLabel}
        className="inline-flex shrink-0 self-start rounded-lg border bg-muted/60 p-0.5 min-[1100px]:hidden"
      >
        {slots.map((slot) => (
          <button
            key={slot.pane}
            type="button"
            role="tab"
            aria-selected={tab === slot.pane}
            aria-controls={slot.id}
            onClick={() => onTab(slot.pane)}
            className={cn(
              "inline-flex h-7 items-center gap-1.5 rounded-md px-3 text-sm font-medium transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/50",
              tab === slot.pane ? "bg-background text-foreground shadow-xs" : "text-muted-foreground hover:text-foreground",
            )}
          >
            {slot.tab}
          </button>
        ))}
      </div>
      <div ref={frame} className={cn("flex flex-col rounded-xl border bg-background min-[1100px]:flex-row", className)}>
        <div
          style={{ "--first-w": firstWidth, ...minWidth(first) } as CSSProperties}
          className={cn(
            "min-w-0 md:min-h-0 md:max-[1099px]:flex-1 min-[1100px]:w-(--first-w)",
            collapsed === null && "min-[1100px]:min-w-(--pane-min)",
            tab !== first.pane && "max-[1099px]:hidden",
            transition,
          )}
        >
          {first.render(fold(first.pane))}
        </div>
        <SplitDivider
          orientation="vertical"
          frame={frame}
          controls={first.id}
          split={split}
          limits={workspace.def.limits}
          minFirstPx={first.minPx}
          minSecondPx={second.minPx}
          onPreview={workspace.setPreview}
          onCommit={workspace.setSplit}
          disabled={collapsed !== null}
          label={resizeLabel}
          hint={resizeHint}
          className="hidden min-[1100px]:block"
        />
        <div
          style={minWidth(second)}
          className={cn(
            "min-w-0 md:min-h-0 md:flex-1",
            collapsed === null && "min-[1100px]:min-w-(--pane-min)",
            tab !== second.pane && "max-[1099px]:hidden",
          )}
        >
          {second.render(fold(second.pane))}
        </div>
      </div>
    </div>
  );
}

/** Whether a key goes to a field the PO types in (an input, a list's choices): a screen's shortcuts stay out of it. */
export function isTyping(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  return (
    target.isContentEditable ||
    ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName) ||
    target.closest('[role="combobox"], [role="listbox"], [role="menu"]') !== null
  );
}
