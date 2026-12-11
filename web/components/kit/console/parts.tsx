"use client";

import { useQueries, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, MoreHorizontal } from "lucide-react";
import { useState, type ComponentProps, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { READ_ONLY_TITLE } from "@/lib/account";
import { cn } from "@/lib/utils";
import { llmApi, type CatalogModel, type Connection } from "./api";
import { ActionHint } from "./hint";
import { failedSteps, readStatus, toggled, type CardTone, type ReadStatus, type Served, type TestReading } from "./views";
import { COMMON, MARKS, MODELS, TEST_LINE } from "./words";

/*
 * The pieces the kit's pages share (ADR-121): the query keys a write refreshes and « Test »'s query; a page's section;
 * a fact on a grid; the small marks (a chip, a verification, a state dot with its word); a card's fold; a write button
 * greyed with why (ADR-107); a mutation's error; a row's « ⋯ » menu. The modal and the fields have their own files
 * (`modal.tsx`, `fields.tsx`).
 */

/** The query keys of the catalog: every write refreshes them, and the assignments' greyed options with them. */
export const LLM_KEYS = {
  providers: ["console", "llm", "providers"],
  models: ["console", "llm", "models"],
  model: (id: string) => ["console", "llm", "model", id],
  connection: (provider: string) => ["console", "llm", "connection", provider],
  quirks: ["console", "llm", "quirks"],
} as const;

/**
 * A provider's connection read (`GET {base}/models` through the API: no text sent) as a query, one per provider: the
 * Providers page, the Models page and « Add models » read each enabled provider's on open, and « Test » reads it
 * again; the assignment picker reads the same entry. A result younger than a minute is reused, never retried, never
 * re-read on window focus; a write to the catalog marks it stale (its « in the catalog » marks move). A read that
 * brought windows up to date (`refreshed`) marks the catalog stale in turn, never the connections (no loop).
 */
export function connectionQuery(provider: string, queryClient?: QueryClient) {
  return {
    queryKey: LLM_KEYS.connection(provider),
    queryFn: async () => {
      const connection = await llmApi.connection(provider);
      if (queryClient && (connection.refreshed?.length ?? 0) > 0) void refreshWindows(queryClient);
      return connection;
    },
    retry: false,
    staleTime: 60_000,
    refetchOnWindowFocus: false,
  } as const;
}

/** One provider's connection read, on open when `enabled` (a provider card, « Add models »); « Test » refetches it. */
export function useConnection(provider: string, enabled: boolean) {
  const queryClient = useQueryClient();
  return useQuery({ ...connectionQuery(provider, queryClient), enabled });
}

/** One provider's read as a page shows it: its status (« checking » while it runs) and its answer when there is one. */
export type ProviderRead = { status: ReadStatus; data: Connection | undefined };

/** Reads the connection of each provider given (pass the enabled ones only) on open, one shared query each. */
export function useConnections(providers: readonly string[]): Map<string, ProviderRead> {
  const queryClient = useQueryClient();
  const results = useQueries({ queries: providers.map((p) => connectionQuery(p, queryClient)) });
  const read = new Map<string, ProviderRead>();
  providers.forEach((p, i) => {
    const q = results[i];
    if (q) read.set(p, { status: readStatus(q), data: q.data });
  });
  return read;
}

/** The last read of each provider this session, from the cache only: never a request (what was not read is absent). */
export function useCachedConnections(providers: readonly string[]): Map<string, Connection> {
  const results = useQueries({ queries: providers.map((p) => ({ ...connectionQuery(p), enabled: false })) });
  const read = new Map<string, Connection>();
  providers.forEach((p, i) => {
    const data = results[i]?.data;
    if (data) read.set(p, data);
  });
  return read;
}

/** After « Test » moved a window: the catalog, each model's page, and the assignments (their window warning). */
function refreshWindows(queryClient: QueryClient) {
  return Promise.all([
    queryClient.invalidateQueries({ queryKey: LLM_KEYS.models }),
    queryClient.invalidateQueries({ queryKey: ["console", "llm", "model"] }),
    queryClient.invalidateQueries({ queryKey: ["console", "models"] }),
  ]);
}

/** After a write: the providers, the catalog, one model's page, and the assignments (`GET /console/models`). */
export function useRefreshCatalog() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["console", "llm"] }),
      queryClient.invalidateQueries({ queryKey: ["console", "models"] }),
    ]);
}

/** A page's section: its title and one-line lead, then its content. */
export function PageSection({ title, lead, children, ...props }: Omit<ComponentProps<"section">, "title"> & { title: string; lead?: string }) {
  return (
    <section aria-label={title} className="space-y-2.5" {...props}>
      <header className="space-y-0.5">
        <h2 className="text-sm font-medium">{title}</h2>
        {lead && <p className="text-xs text-muted-foreground">{lead}</p>}
      </header>
      {children}
    </section>
  );
}

export function Fact({ term, mono, children }: { term: string; mono?: boolean; children: ReactNode }) {
  return (
    <>
      <dt className="text-muted-foreground">{term}</dt>
      <dd className={mono ? "min-w-0 font-mono break-all" : "min-w-0"}>{children}</dd>
    </>
  );
}

// ── marks ───────────────────────────────────────────────────────────────────────────────────────────

type Tone = "neutral" | "ok" | "bad" | "warn" | "muted";
const TONE: Record<Tone, string> = {
  neutral: "border-border text-foreground",
  ok: "border-ok-line bg-ok-subtle text-ok",
  bad: "border-bad-line bg-bad-subtle text-bad",
  warn: "border-warn-line bg-warn-subtle text-warn",
  muted: "border-border text-muted-foreground",
};

/** A small mark: a capability, a provider, a verification, « current ». */
export function Chip({ tone = "neutral", className, ...props }: ComponentProps<"span"> & { tone?: Tone }) {
  return (
    <span
      data-chip={tone}
      className={cn(
        "inline-flex h-5 shrink-0 items-center gap-1 rounded-md border px-1.5 text-[11px] leading-none font-medium whitespace-nowrap",
        TONE[tone],
        className,
      )}
      {...props}
    />
  );
}

/**
 * A model's verification as a dot and its words (verified and its date, failed and its date, not verified), what it
 * means on hover; a failure says what it missed on a second line. The dot reads the status signals, never a chip.
 */
export function VerificationMark({ model: m }: { model: Pick<CatalogModel, "status" | "verified_at" | "passed"> }) {
  const date = m.verified_at?.slice(0, 10) ?? "";
  const missed = failedSteps(m).map((s) => MARKS.step[s]).join(", ");
  const [tone, words, hint]: [CardTone, string, string] =
    m.status === "passed"
      ? ["ok", MARKS.verified(date), MARKS.passedHint(date)]
      : m.status === "failed"
        ? ["down", `${MARKS.failed} ${date}`, MARKS.failedHint(missed, date)]
        : ["degraded", MODELS.notVerified, MARKS.neverHint];
  return (
    <>
      <ActionHint hint={hint}>
        <span tabIndex={0} className="rounded-sm outline-none focus-visible:ring-2 focus-visible:ring-ring/25" data-verification={m.status}>
          <StateMark tone={tone} words={[words]} />
        </span>
      </ActionHint>
      {m.status === "failed" && <span className="mt-0.5 block text-xs text-muted-foreground">{MODELS.missed(missed)}</span>}
    </>
  );
}

const DOT: Record<CardTone, string> = {
  ok: "bg-ok-dot",
  degraded: "bg-warn-dot",
  down: "bg-bad-dot",
  idle: "bg-muted-foreground/40",
  off: "bg-dot-off",
};

/** A state's dot and its words (« connected · key set »), as a card and « Add models » show it. */
export function StateMark({ tone, words, className }: { tone: CardTone; words: readonly string[]; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-1.5 text-xs text-muted-foreground", className)} data-state={tone}>
      <span className={cn("size-1.5 shrink-0 rounded-full", DOT[tone])} aria-hidden />
      {words.join(" · ")}
    </span>
  );
}

/** The test line's dot and words for a reading; `note` follows the idle words (what the test does, or what it needs). */
export function testLineMark(reading: TestReading, note?: string): { tone: CardTone; words: string[] } {
  switch (reading.kind) {
    case "idle":
      return { tone: "idle", words: [TEST_LINE.idle, note ?? TEST_LINE.reads] };
    case "testing":
      return { tone: "idle", words: [TEST_LINE.testing] };
    case "ok":
    case "slow":
      return {
        tone: reading.kind === "ok" ? "ok" : "degraded",
        words: [reading.kind === "ok" ? TEST_LINE.answers : TEST_LINE.slowly, TEST_LINE.served(reading.served), TEST_LINE.ms(reading.ms)],
      };
    case "not_openai":
      return { tone: "degraded", words: TEST_LINE.not_openai };
    default:
      return { tone: "down", words: TEST_LINE[reading.kind] };
  }
}

/**
 * A connection test in one calm line (a dot and its words, no coloured block) and its button: « Test » before the
 * first run, « Test again » after; no button without `onTest`, and a disabled one while it cannot run or runs.
 */
export function TestLine({
  reading,
  note,
  onTest,
  canTest = true,
  className,
}: {
  reading: TestReading;
  note?: string;
  onTest?: () => void;
  canTest?: boolean;
  className?: string;
}) {
  const { tone, words } = testLineMark(reading, note);
  return (
    <div className={cn("flex min-h-11 items-center gap-3 rounded-lg bg-muted px-3 py-2.5", className)} data-test-line={reading.kind}>
      <StateMark tone={tone} words={words} className="min-w-0 flex-1" />
      {onTest && (
        <Button type="button" variant="outline" size="xs" disabled={!canTest || reading.kind === "testing"} onClick={onTest}>
          {reading.kind === "idle" ? TEST_LINE.test : TEST_LINE.again}
        </Button>
      )}
    </div>
  );
}

/** Whether a provider served the model at its last « Test »: a dot and its word; nothing when not read. */
export function ServedMark({ served }: { served: Served | null }) {
  if (served === null) return null;
  return (
    <span className="inline-flex items-center gap-1.5 text-xs" data-served={served}>
      <span className={cn("size-1.5 rounded-full", served === "served" ? "bg-ok-dot" : "bg-dot-off")} aria-hidden />
      <span className={served === "served" ? "text-foreground" : "text-muted-foreground"}>
        {served === "served" ? MODELS.served : MODELS.notServed}
      </span>
    </span>
  );
}

// ── folds ───────────────────────────────────────────────────────────────────────────────────────────

/** Which cards of a page are flipped from their default (open or folded), for the page's life only. */
export function useToggleSet() {
  const [ids, setIds] = useState<ReadonlySet<string>>(new Set());
  return { has: (id: string) => ids.has(id), toggle: (id: string) => setIds((current) => toggled(current, id)) };
}

/** A card's fold: a chevron and its title, `aria-expanded` saying whether it is open. */
export function FoldButton({
  open,
  label,
  onToggle,
  children,
  className,
}: {
  open: boolean;
  /** What it shows or hides, for a screen reader. */
  label: string;
  onToggle: () => void;
  children: ReactNode;
  className?: string;
}) {
  return (
    <Button
      size="xs"
      variant="ghost"
      aria-expanded={open}
      aria-label={label}
      onClick={onToggle}
      className={cn("gap-1.5 px-1.5 text-xs font-medium", className)}
    >
      {open ? <ChevronDown aria-hidden /> : <ChevronRight aria-hidden />}
      {children}
    </Button>
  );
}

// ── actions ─────────────────────────────────────────────────────────────────────────────────────────

/**
 * A console write: what it does in the kit's hint; greyed for a reader with why (ADR-107), the API refuses it anyway;
 * greyed with `why` when it cannot go now. `title` is the hint, never the browser's tooltip.
 */
export function WriteButton({
  canAct,
  title,
  why = null,
  disabled,
  ...props
}: ComponentProps<typeof Button> & { canAct: boolean; why?: string | null }) {
  const reason = !canAct ? READ_ONLY_TITLE : disabled ? why : null;
  return (
    <ActionHint hint={title ?? null} why={reason} wrap={!canAct || !!disabled}>
      <Button size="sm" variant="outline" {...props} disabled={!canAct || disabled} />
    </ActionHint>
  );
}

/** « Set in .env », where the console cannot change a thing: its hint says where it is changed. */
export function SetInEnv({ hint }: { hint: string }) {
  return (
    <ActionHint hint={hint}>
      <span tabIndex={0} className="px-1.5 text-xs text-muted-foreground outline-none focus-visible:underline">
        {COMMON.setInEnv}
      </span>
    </ActionHint>
  );
}

/** A mutation's error, in the console's red. */
export function ErrorLine({ error }: { error: Error | null }) {
  return error ? (
    <p role="alert" className="text-xs text-bad">
      {error.message}
    </p>
  ) : null;
}

export type MenuAction = {
  label: string;
  onSelect: () => void;
  /** A write: off for a reader. */
  write?: boolean;
  destructive?: boolean;
  disabled?: boolean;
};

/**
 * A row's actions behind one « ⋯ »: each a menu item; the writes off for a reader, who reads why at the foot. Not
 * modal: an item that opens a modal would otherwise leave the page without pointer events.
 */
export function RowMenu({ what, actions, canAct }: { what: string; actions: readonly MenuAction[]; canAct: boolean }) {
  const destructive = actions.filter((a) => a.destructive);
  const rest = actions.filter((a) => !a.destructive);
  const item = (a: MenuAction) => (
    <DropdownMenuItem
      key={a.label}
      disabled={a.disabled || (a.write && !canAct)}
      onSelect={a.onSelect}
      className={cn("text-xs", a.destructive && "text-bad focus:text-bad")}
    >
      {a.label}
    </DropdownMenuItem>
  );
  return (
    <DropdownMenu modal={false}>
      <DropdownMenuTrigger asChild>
        <Button size="icon-sm" variant="ghost" aria-label={COMMON.more(what)} className="text-muted-foreground">
          <MoreHorizontal aria-hidden />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-48">
        {rest.map(item)}
        {destructive.length > 0 && <DropdownMenuSeparator />}
        {destructive.map(item)}
        {!canAct && (
          <>
            <DropdownMenuSeparator />
            <DropdownMenuLabel className="text-[11px] font-normal text-muted-foreground">{COMMON.readOnly}</DropdownMenuLabel>
          </>
        )}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
