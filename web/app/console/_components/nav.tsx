"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ArrowUpRight, Check, ChevronDown, Menu } from "lucide-react";
import { Fragment, type ReactNode } from "react";
import { HEADER_CONTROL } from "@/components/header-control";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { BRAND } from "@/lib/brand";
import { cn } from "@/lib/utils";
import { STAGES, UTILITIES_HREF } from "../runs/actions";
import { GeneratorMark } from "@/components/generated";

/*
 * The console's sections, by job (TC.23, ADR-080): « Architecture », a plain link; « Pipeline », one page per stage
 * (`STAGES`, the order the data flows), then what the runs left (Runs, Activity) and the stack's checks (Utilities);
 * « Agent », René's chat and the prompts his graphs send; the dataset generator and the assistant workbench behind
 * « Playground » (TC.13, TC.25, in the generators' amber); « Settings » (Providers, Models, Assignments). The playground and the reference pages once behind « More » were dropped on
 * 2026-12-08 (ADR-077). « René » on the right opens the product. Below 1024 px all of them sit in one menu, grouped
 * the same way. Same build as René's top bar (the active link underlined on the bar's hairline, a menu's trigger while
 * one of its pages is open), its own mark so the two are never confused.
 */

type Section = { href: string; label: string; also?: readonly string[] };
/** A menu's items, in groups drawn apart by a separator. */
type Groups = readonly (readonly Section[])[];

const ARCHITECTURE: Section = { href: "/console", label: "Architecture" };
const PIPELINE: Groups = [
  STAGES.map((s) => ({ href: s.href, label: s.label })),
  [
    { href: "/console/runs", label: "Runs", also: ["/console/graphs"] }, // the old « Graphs & runs » address
    { href: "/console/activity", label: "Activity" }, // who did what, when (ADR-064)
    { href: UTILITIES_HREF, label: "Utilities" }, // the stack's checks, the console's `make *-check`
  ],
];
const AGENT: Groups = [
  [
    { href: "/console/assistant", label: "Assistant" },
    { href: "/console/prompts", label: "Prompts" },
  ],
];
// Dev tools in the generators' amber (TC.25, ADR-083, was « Generators »); their addresses predate the menu (TC.7,
// TC.8) and are kept as they are.
const PLAYGROUND: Groups = [
  [
    { href: "/console/generate", label: "Dataset generator" }, // fictional feedback, from the canon
    { href: "/console/questions", label: "Assistant workbench" }, // question sets asked to René's chat, scored
  ],
];
// Settings (ADR-121): where models run (Providers), the verified catalog (Models), and which model each graph calls
// (Assignments, TC.14's page; `/console/settings` opens on it).
const SETTINGS: Groups = [
  [
    { href: "/console/settings/providers", label: "Providers" },
    { href: "/console/settings/models", label: "Models" },
    { href: "/console/settings/assignments", label: "Assignments", also: ["/console/settings"] },
  ],
];

/**
 * A section is active on its page and the pages under it, and on its other addresses (`also`) exactly: an old
 * address such as `/console/settings` must not light it on every settings page.
 */
function useActive() {
  const pathname = usePathname();
  return (s: Section) =>
    (s.href === "/console" ? pathname === s.href : pathname === s.href || pathname.startsWith(`${s.href}/`)) ||
    (s.also ?? []).includes(pathname);
}

/** « René / console » and a « dev · local » tag: the console is the owner's tool, on 127.0.0.1 only. */
export function ConsoleMark() {
  return (
    <Link
      href={ARCHITECTURE.href}
      className="-mx-1.5 flex shrink-0 items-center gap-2 rounded-md px-1.5 py-1 whitespace-nowrap outline-none focus-visible:ring-1 focus-visible:ring-ring/40"
    >
      <span className="text-[15px] leading-none font-semibold tracking-tight">{BRAND.name}</span>
      <span aria-hidden className="text-muted-foreground/50">
        /
      </span>
      <span className="font-mono text-[13px] leading-none font-medium">console</span>
      <span className="hidden rounded border border-dashed px-1.5 py-0.5 font-mono text-[10px] leading-none text-muted-foreground sm:inline">
        dev · local
      </span>
    </Link>
  );
}

const LINK = "group relative flex items-center px-0.5 text-sm font-medium whitespace-nowrap outline-none";
const LINK_FACE =
  "flex items-center gap-1 rounded-md px-2.5 py-1.5 transition-colors group-hover:text-foreground group-focus-visible:ring-1 group-focus-visible:ring-ring/40 group-data-[state=open]:text-foreground";

/** The 2 px rule on the bar's bottom hairline under the active section; `className` gives it another ink. */
function Underline({ on, className }: { on: boolean; className?: string }) {
  return (
    <span
      aria-hidden
      className={cn(
        "absolute inset-x-3 -bottom-px h-0.5 rounded-full bg-foreground transition-opacity",
        on ? "opacity-100" : "opacity-0",
        className,
      )}
    />
  );
}

/** A section of the bar that opens a menu: its trigger is underlined while one of its sections is open. */
function SectionMenu({
  label,
  groups,
  isActive,
  mark,
  underline,
}: {
  label: string;
  groups: Groups;
  isActive: (s: Section) => boolean;
  mark?: ReactNode;
  underline?: string;
}) {
  const open = groups.some((sections) => sections.some(isActive));
  return (
    <DropdownMenu>
      <DropdownMenuTrigger className={LINK}>
        <span className={cn(LINK_FACE, open ? "text-foreground" : "text-muted-foreground")}>
          {mark}
          {label}
          <ChevronDown className="size-3.5 opacity-60" aria-hidden />
        </span>
        <Underline on={open} className={underline} />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" className="min-w-48">
        <GroupItems groups={groups} isActive={isActive} />
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

/** A section of the bar that is a plain link, underlined while open. */
function SectionLink({ section, active }: { section: Section; active: boolean }) {
  return (
    <Link href={section.href} aria-current={active ? "page" : undefined} className={LINK}>
      <span className={cn(LINK_FACE, active ? "text-foreground" : "text-muted-foreground")}>{section.label}</span>
      <Underline on={active} />
    </Link>
  );
}

/** The row: « Architecture », « Pipeline ⌄ », « Agent ⌄ », « Playground ⌄ », then « Settings ⌄ ». */
export function ConsoleNav({ className }: { className?: string }) {
  const isActive = useActive();
  return (
    <nav className={cn("h-full items-stretch", className)} aria-label="Console sections">
      <SectionLink section={ARCHITECTURE} active={isActive(ARCHITECTURE)} />
      <SectionMenu label="Pipeline" groups={PIPELINE} isActive={isActive} />
      <SectionMenu label="Agent" groups={AGENT} isActive={isActive} />
      <SectionMenu label="Playground" groups={PLAYGROUND} isActive={isActive} mark={<GeneratorMark />} underline="bg-gen" />
      <SectionMenu label="Settings" groups={SETTINGS} isActive={isActive} />
    </nav>
  );
}

function SectionItems({ sections, isActive }: { sections: readonly Section[]; isActive: (s: Section) => boolean }) {
  return sections.map((s) => {
    const active = isActive(s);
    return (
      <DropdownMenuItem key={s.href} asChild>
        <Link href={s.href} aria-current={active ? "page" : undefined} className={cn(active && "font-medium")}>
          {s.label}
          {active && <Check className="ml-auto" aria-hidden />}
        </Link>
      </DropdownMenuItem>
    );
  });
}

/** A menu's groups, a separator between two. */
function GroupItems({ groups, isActive }: { groups: Groups; isActive: (s: Section) => boolean }) {
  return groups.map((sections, i) => (
    <Fragment key={sections[0]?.href ?? i}>
      {i > 0 && <DropdownMenuSeparator />}
      <SectionItems sections={sections} isActive={isActive} />
    </Fragment>
  ));
}

/** Below 1024 px: every section in one menu, grouped as on the bar, the current one checked. */
export function ConsoleMenu({ className }: { className?: string }) {
  const isActive = useActive();
  return (
    <DropdownMenu>
      <DropdownMenuTrigger aria-label="Console sections" title="Console sections" className={cn(HEADER_CONTROL, "w-8 px-0", className)}>
        <Menu className="size-4" aria-hidden />
      </DropdownMenuTrigger>
      <DropdownMenuContent className="min-w-52">
        <DropdownMenuLabel>Console</DropdownMenuLabel>
        <SectionItems sections={[ARCHITECTURE]} isActive={isActive} />
        <DropdownMenuSeparator />
        <DropdownMenuLabel>Pipeline</DropdownMenuLabel>
        <GroupItems groups={PIPELINE} isActive={isActive} />
        <DropdownMenuSeparator />
        <DropdownMenuLabel>Agent</DropdownMenuLabel>
        <GroupItems groups={AGENT} isActive={isActive} />
        <DropdownMenuSeparator />
        <DropdownMenuLabel className="flex items-center gap-1.5">
          <GeneratorMark /> Playground
        </DropdownMenuLabel>
        <GroupItems groups={PLAYGROUND} isActive={isActive} />
        <DropdownMenuSeparator />
        <DropdownMenuLabel>Settings</DropdownMenuLabel>
        <GroupItems groups={SETTINGS} isActive={isActive} />
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

/** René's app, from its home page, in a new tab: the console stays where it is. */
export function ReneAppLink({ className }: { className?: string }) {
  return (
    <a
      href="/"
      target="_blank"
      rel="noreferrer"
      className={cn(HEADER_CONTROL, "gap-1.5 px-2.5 text-sm font-medium", className)}
      title={`Open ${BRAND.name} in a new tab`}
    >
      Open {BRAND.name}
      <ArrowUpRight className="size-3.5 opacity-60" aria-hidden />
    </a>
  );
}
