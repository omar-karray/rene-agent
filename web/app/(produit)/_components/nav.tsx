"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ArrowUpRight, Check, Menu, Settings } from "lucide-react";
import { HEADER_CONTROL } from "@/components/header-control";
import { useLocale, useT } from "@/components/locale";
import { docsHref } from "@/lib/brand";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { cn } from "@/lib/utils";
import { BRAND } from "@/lib/brand";
import { ReneMark } from "@/components/kit/rene-mark";
import { NAV, SYSTEM, isCurrent, type ScreenId } from "../_lib/screens";
import { useGraphsAtWork } from "./live/live-work";

/*
 * The chain's screens, from one list (_lib/screens.ts): from 1024 px a row of links in the top bar; narrower, the
 * same links in a menu. Settings is the gear beside the model chip, the system status is the chip itself.
 */

/**
 * The row of links. The active one is in full ink with a 2 px rule sitting on the bar's bottom hairline (no filled
 * pill: it reads the same in both themes); the others are grey and take a light tint under the pointer.
 */
export function ProductNav({ className }: { className?: string }) {
  const pathname = usePathname();
  const t = useT();
  const working = useScreensAtWork();
  return (
    <nav className={cn("h-full items-stretch", className)} aria-label={t.shell.nav}>
      {NAV.map((s) => {
        const active = isCurrent(pathname, s.href);
        return (
          <Link
            key={s.href}
            href={s.href}
            aria-current={active ? "page" : undefined}
            className="group relative flex items-center px-0.5 text-sm font-medium whitespace-nowrap outline-none"
          >
            <span
              className={cn(
                "flex items-center gap-1.5 rounded-md px-2.5 py-1.5 transition-colors",
                "group-hover:text-foreground group-focus-visible:ring-1 group-focus-visible:ring-ring/40",
                active ? "text-foreground" : "text-muted-foreground",
              )}
            >
              {t.screens[s.id].label}
              {/* A run of this page's is on (R7 board 7, B): René's mark after its name, findable from anywhere. */}
              {working.has(s.id) && <ReneMark size={12} motion="working" label={`${BRAND.name} ${t.live.runOn}`} />}
            </span>
            <span
              aria-hidden
              className={cn(
                "absolute inset-x-3 -bottom-px h-0.5 rounded-full bg-foreground transition-opacity",
                active ? "opacity-100" : "opacity-0",
              )}
            />
          </Link>
        );
      })}
    </nav>
  );
}

/** The page each graph's run belongs to: where its run panel or status lives. */
const SCREEN_OF_GRAPH: Readonly<Record<string, ScreenId>> = {
  analyze: "analyse",
  prioritize: "priorisation",
  stories: "stories",
};

/** The screens whose run is on now, from the work log (`useGraphsAtWork`): no poll. */
function useScreensAtWork(): ReadonlySet<ScreenId> {
  const graphs = useGraphsAtWork();
  const screens = new Set<ScreenId>();
  for (const graph of graphs) {
    const screen = SCREEN_OF_GRAPH[graph];
    if (screen) screens.add(screen);
  }
  return screens;
}

/** Below 1024 px: the same screens in a menu behind one button, the current one checked. */
export function ScreensMenu({ className }: { className?: string }) {
  const pathname = usePathname();
  const t = useT();
  return (
    <DropdownMenu>
      <DropdownMenuTrigger aria-label={t.shell.menu} title={t.shell.menu} className={cn(HEADER_CONTROL, "w-8 px-0", className)}>
        <Menu className="size-4" aria-hidden />
      </DropdownMenuTrigger>
      <DropdownMenuContent className="min-w-52">
        <DropdownMenuLabel>{t.shell.nav}</DropdownMenuLabel>
        {NAV.map((s) => {
          const active = isCurrent(pathname, s.href);
          return (
            <DropdownMenuItem key={s.href} asChild>
              <Link href={s.href} aria-current={active ? "page" : undefined} className={cn(active && "font-medium")}>
                {t.screens[s.id].label}
                {active && <Check className="ml-auto" aria-hidden />}
              </Link>
            </DropdownMenuItem>
          );
        })}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

/** The gear in the header: the settings page (model, storage). Its name is the page's, for screen readers too. */
export function SettingsLink() {
  const pathname = usePathname();
  const t = useT();
  const active = isCurrent(pathname, SYSTEM.reglages.href);
  return (
    <Link
      href={SYSTEM.reglages.href}
      aria-label={t.shell.settings}
      title={t.shell.settings}
      aria-current={active ? "page" : undefined}
      className={cn(HEADER_CONTROL, "w-8 px-0", active && "text-foreground")}
    >
      <Settings className="size-4" aria-hidden />
    </Link>
  );
}

/** René's documentation, in the reader's language, in a new tab: the screen stays where it is (as the console's
 * « Open René »). */
export function DocsLink() {
  const t = useT();
  const locale = useLocale();
  return (
    <a
      href={docsHref(locale)}
      target="_blank"
      rel="noreferrer"
      title={t.shell.docsTitle}
      className={cn(HEADER_CONTROL, "gap-1 px-2.5 text-sm")}
    >
      {t.shell.docs}
      <ArrowUpRight className="size-3.5 opacity-60" aria-hidden />
    </a>
  );
}
