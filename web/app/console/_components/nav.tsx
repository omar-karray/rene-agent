"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Check, ChevronDown, Menu } from "lucide-react";
import type { ReactNode } from "react";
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
import { GeneratorMark } from "./generated";

/*
 * The console's sections, from three lists: the ones used every day in the bar, in the owner's order (the runner
 * first), the two generators behind « Generators » (TC.13, in their amber), « Settings » (one page today, Models,
 * TC.14: a plain link until it holds a second one), the reference pages behind « More ».
 * Below 1024 px (seven entries no longer fit at 768) all of them sit in one menu. Same build as René's top bar
 * (the active link underlined on the bar's hairline), its own mark so the two are never confused.
 */

type Section = { href: string; label: string; also?: readonly string[] };

const PRIMARY: readonly Section[] = [
  { href: "/console/runs", label: "Runs", also: ["/console/graphs"] }, // the old « Graphs & runs » address
  { href: "/console/activity", label: "Activity" }, // who did what, when (ADR-064)
  { href: "/console/prompts", label: "Prompts" },
  { href: "/console", label: "Architecture" },
  { href: "/console/assistant", label: "Assistant" },
  { href: "/console/playground", label: "Playground" },
];
// Dev tools outside René; their addresses predate the menu (TC.7, TC.8) and are kept as they are.
const GENERATORS: readonly Section[] = [
  { href: "/console/generate", label: "Dataset generator" }, // fictional feedback, from the canon
  { href: "/console/questions", label: "Question generator" }, // questions to evaluate René's chat, from the data
];
// One page today (TC.14): a plain link; it becomes a menu like « Generators » when a second page joins it.
const SETTINGS: Section = { href: "/console/settings/models", label: "Settings", also: ["/console/settings"] };
const MORE: readonly Section[] = [
  { href: "/console/review", label: "Dataset review" },
  { href: "/console/tasks", label: "Tasks" },
  { href: "/console/journal", label: "Journal" },
  { href: "/console/docs", label: "Plan & docs" },
];

function useActive() {
  const pathname = usePathname();
  return (s: Section) =>
    [s.href, ...(s.also ?? [])].some((href) =>
      href === "/console" ? pathname === href : pathname === href || pathname.startsWith(`${href}/`),
    );
}

/** « René / console » and a « dev · local » tag: the console is the owner's tool, on 127.0.0.1 only. */
export function ConsoleMark() {
  return (
    <Link
      href="/console/runs"
      className="-mx-1.5 flex shrink-0 items-center gap-2 rounded-md px-1.5 py-1 whitespace-nowrap outline-none focus-visible:ring-2 focus-visible:ring-ring"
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
  "flex items-center gap-1 rounded-md px-2.5 py-1.5 transition-colors group-hover:bg-muted group-hover:text-foreground group-focus-visible:ring-2 group-focus-visible:ring-ring group-data-[state=open]:bg-muted group-data-[state=open]:text-foreground";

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
  sections,
  isActive,
  mark,
  underline,
}: {
  label: string;
  sections: readonly Section[];
  isActive: (s: Section) => boolean;
  mark?: ReactNode;
  underline?: string;
}) {
  const open = sections.some(isActive);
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
        <SectionItems sections={sections} isActive={isActive} />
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

/** The row: the daily sections, « Generators ⌄ », « Settings », then « More ⌄ » (named after its open section). */
export function ConsoleNav({ className }: { className?: string }) {
  const isActive = useActive();
  const inMore = MORE.find(isActive);
  return (
    <nav className={cn("h-full items-stretch", className)} aria-label="Console sections">
      {PRIMARY.map((s) => (
        <SectionLink key={s.href} section={s} active={isActive(s)} />
      ))}
      <SectionMenu label="Generators" sections={GENERATORS} isActive={isActive} mark={<GeneratorMark />} underline="bg-gen" />
      <SectionLink section={SETTINGS} active={isActive(SETTINGS)} />
      <SectionMenu label={inMore?.label ?? "More"} sections={MORE} isActive={isActive} />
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

/** Below 1024 px: every section in one menu, the daily ones first, the current one checked. */
export function ConsoleMenu({ className }: { className?: string }) {
  const isActive = useActive();
  return (
    <DropdownMenu>
      <DropdownMenuTrigger aria-label="Console sections" title="Console sections" className={cn(HEADER_CONTROL, "w-8 px-0", className)}>
        <Menu className="size-4" aria-hidden />
      </DropdownMenuTrigger>
      <DropdownMenuContent className="min-w-52">
        <DropdownMenuLabel>Console</DropdownMenuLabel>
        <SectionItems sections={PRIMARY} isActive={isActive} />
        <DropdownMenuSeparator />
        <DropdownMenuLabel className="flex items-center gap-1.5">
          <GeneratorMark /> Generators
        </DropdownMenuLabel>
        <SectionItems sections={GENERATORS} isActive={isActive} />
        <DropdownMenuSeparator />
        <SectionItems sections={[SETTINGS]} isActive={isActive} />
        <DropdownMenuSeparator />
        <DropdownMenuLabel>More</DropdownMenuLabel>
        <SectionItems sections={MORE} isActive={isActive} />
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
