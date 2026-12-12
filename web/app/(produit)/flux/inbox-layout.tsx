"use client";

import { LayoutList } from "lucide-react";
import { useT } from "@/components/locale";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import {
  DENSITIES,
  DEFAULT_PREFS,
  INBOX_LAYOUTS,
  INBOX_PREFS_KEY,
  parseInboxPrefs,
  type Density,
  type InboxLayout,
  type InboxPrefs,
} from "@/lib/flux-inbox";
import { createLayoutStore } from "@/lib/layout-store";

/*
 * The feed pane's layout, the PO's pick (owner, 2026-12-12): the view bar (F1, the default) or the rail of views (F2),
 * comfortable rows (the default) or compact ones. One small control in the pane's header; remembered per browser
 * (localStorage, `po-copilot.flux-inbox.v1`, a versioned key).
 */

const PREFS = createLayoutStore<InboxPrefs>(INBOX_PREFS_KEY, parseInboxPrefs, DEFAULT_PREFS);

export function useInboxPrefs(): [InboxPrefs, (change: Partial<InboxPrefs>) => void] {
  const prefs = PREFS.useLayout();
  return [prefs, (change) => PREFS.write({ ...PREFS.read(), ...change })];
}

export function InboxLayoutMenu({ prefs, onChange }: { prefs: InboxPrefs; onChange: (change: Partial<InboxPrefs>) => void }) {
  const t = useT();
  const l = t.flux.inbox.layout;
  return (
    <DropdownMenu modal={false}>
      <Tooltip>
        <TooltipTrigger asChild>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="icon-sm" aria-label={l.label} className="text-muted-foreground hover:text-foreground">
              <LayoutList aria-hidden />
            </Button>
          </DropdownMenuTrigger>
        </TooltipTrigger>
        <TooltipContent side="bottom">{l.label}</TooltipContent>
      </Tooltip>
      <DropdownMenuContent align="end" className="w-48">
        <DropdownMenuLabel>{l.arrangement}</DropdownMenuLabel>
        <DropdownMenuRadioGroup value={prefs.layout} onValueChange={(v) => onChange({ layout: v as InboxLayout })}>
          {INBOX_LAYOUTS.map((layout) => (
            <DropdownMenuRadioItem key={layout} value={layout}>
              {l.arrangements[layout]}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
        <DropdownMenuSeparator />
        <DropdownMenuLabel>{l.density}</DropdownMenuLabel>
        <DropdownMenuRadioGroup value={prefs.density} onValueChange={(v) => onChange({ density: v as Density })}>
          {DENSITIES.map((density) => (
            <DropdownMenuRadioItem key={density} value={density}>
              {l.densities[density]}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
