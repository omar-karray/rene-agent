"use client";

import { useQueryClient } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, Lock, MoreHorizontal, Server } from "lucide-react";
import { useRef, useState, type ComponentProps, type PointerEvent as ReactPointerEvent, type ReactNode } from "react";
import { StatusDot } from "@/app/console/_components/status";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { READ_ONLY_TITLE } from "@/lib/account";
import { cn } from "@/lib/utils";
import { llmApi, type CatalogModel, type Capability, type Connection, type ConnectionStatus } from "./api";
import { ActionHint } from "./hint";
import { failedSteps, servedCounts, toggled } from "./views";
import { COMMON, CONNECTION, MARKS } from "./words";

/*
 * The pieces the kit's pages share (ADR-121): the query keys a write refreshes; the form grid every form sits on (labels
 * aligned, fields the same width); the small marks (privacy, key, verification, capabilities) as chips with their
 * hint; a section's fold (a provider's card, a catalog group); « Test connection »'s answer; a write button greyed for
 * a reader with why (ADR-107); a row's « ⋯ » menu; a deletion confirmed in a dialog; and the side panel the lists and
 * forms open in (up to half the screen, its left edge dragged).
 */

/** The query keys of the catalog: every write refreshes them, and the assignments' greyed options with them. */
export const LLM_KEYS = {
  providers: ["console", "llm", "providers"],
  models: ["console", "llm", "models"],
  model: (id: string) => ["console", "llm", "model", id],
  connection: (provider: string) => ["console", "llm", "connection", provider],
} as const;

/**
 * « Test connection » as a query, one per provider: the card's button and « Add from provider » read the same entry,
 * so the panel opened from a card shows the ids the card just read. A result younger than a minute is reused; a write
 * to the catalog marks it stale (its « in the catalog » marks move), and an open panel reads it again.
 */
export function connectionQuery(provider: string) {
  return {
    queryKey: LLM_KEYS.connection(provider),
    queryFn: () => llmApi.connection(provider),
    retry: false,
    staleTime: 60_000,
  } as const;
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

/** The console's small native select and inputs (same as the workbench's). */
export const SELECT =
  "h-7 rounded-md border bg-background px-1.5 text-xs outline-none focus-visible:ring-2 focus-visible:ring-ring/50 disabled:opacity-50";
export const FIELD = "h-7 text-xs md:text-xs";
/** Every field of a form the same width, so the right edges align too. */
export const FIELD_WIDTH = "w-full max-w-80";
/** The grid every kit form sits on: labels in one column, fields in the other. */
export const FORM_GRID = "grid gap-x-4 gap-y-3 text-xs sm:grid-cols-[9rem_minmax(0,1fr)]";

export function Fact({ term, mono, children }: { term: string; mono?: boolean; children: ReactNode }) {
  return (
    <>
      <dt className="text-muted-foreground">{term}</dt>
      <dd className={mono ? "min-w-0 font-mono break-all" : "min-w-0"}>{children}</dd>
    </>
  );
}

/** A form's row on `FORM_GRID`: its label on the left, the field and its hint (red when it says what is wrong). */
export function FormRow({ label, hint, bad, children }: { label: string; hint?: string; bad?: boolean; children: ReactNode }) {
  return (
    <>
      <span className="pt-1.5 font-medium text-muted-foreground">{label}</span>
      <div className="min-w-0 space-y-1">
        {children}
        {hint && <p className={bad ? "text-[11px] text-bad" : "text-[11px] text-muted-foreground"}>{hint}</p>}
      </div>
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

/** A small mark: a capability, a privacy class, a key's state, a verification. */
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

/** Third-party: a padlock and « masked » (rule 12); self-hosted: a server mark. */
export function PrivacyChip({ masked }: { masked: boolean }) {
  return (
    <ActionHint hint={masked ? MARKS.maskedHint : MARKS.selfHostedHint}>
      <Chip tone="muted" tabIndex={0}>
        {masked ? <Lock className="size-3" aria-hidden /> : <Server className="size-3" aria-hidden />}
        {masked ? MARKS.masked : MARKS.selfHosted}
      </Chip>
    </ActionHint>
  );
}

export function KeyChip({ set }: { set: boolean }) {
  return <Chip tone={set ? "ok" : "muted"}>{set ? MARKS.keySet : MARKS.noKey}</Chip>;
}

export function CapabilityChips({ capabilities }: { capabilities: readonly Capability[] }) {
  if (capabilities.length === 0) return <span className="text-muted-foreground">{COMMON.none}</span>;
  return (
    <span className="flex flex-wrap gap-1">
      {capabilities.map((c) => (
        <Chip key={c} tone="muted">
          {MARKS.capability[c]}
        </Chip>
      ))}
    </span>
  );
}

/** Verified with its date, failed (what it did not pass, on hover), or never verified. */
export function VerificationChip({ model: m }: { model: Pick<CatalogModel, "status" | "verified_at" | "passed"> }) {
  const date = m.verified_at?.slice(0, 10) ?? "";
  if (m.status === "passed") {
    return (
      <ActionHint hint={MARKS.passedHint(date)}>
        <Chip tone="ok" tabIndex={0}>
          {MARKS.verified(date)}
        </Chip>
      </ActionHint>
    );
  }
  if (m.status === "failed") {
    const steps = failedSteps(m).map((s) => MARKS.step[s]).join(", ");
    return (
      <ActionHint hint={MARKS.failedHint(steps, date)}>
        <Chip tone="bad" tabIndex={0}>
          {MARKS.failed} {date}
        </Chip>
      </ActionHint>
    );
  }
  return (
    <ActionHint hint={MARKS.neverHint}>
      <Chip tone="warn" tabIndex={0}>
        {MARKS.never}
      </Chip>
    </ActionHint>
  );
}

const CONNECTION_STATUS: Record<ConnectionStatus, "ok" | "degraded" | "down"> = {
  ok: "ok",
  not_openai: "degraded",
  refused: "down",
  unreachable: "down",
};

/**
 * « Test connection »'s answer: status, latency, why, and when it answered, the counts « N served · N in the catalog ·
 * N new ». No list of ids: the PO picks them in « Add from provider », the one place to choose. `addModels` (the card's
 * « Add models… ») shows only when the provider serves an id the catalog does not hold.
 */
export function ConnectionResult({ result: r, addModels }: { result: Connection; addModels?: ReactNode }) {
  const counts = servedCounts(r.served);
  return (
    <div className="w-full space-y-1.5 text-xs" aria-live="polite" data-connection={r.status}>
      <p className="flex flex-wrap items-center gap-x-2">
        <StatusDot status={CONNECTION_STATUS[r.status]} className="size-2" />
        <span className="font-medium">{CONNECTION.status[r.status]}</span>
        {r.latency_ms !== null && <span className="text-muted-foreground tabular-nums">{r.latency_ms} ms</span>}
        {r.detail && <span className="text-muted-foreground">{r.detail}</span>}
      </p>
      {r.status === "ok" && (
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
          <span className="text-muted-foreground tabular-nums">
            {CONNECTION.counts(counts.served, counts.inCatalog, counts.added)}
          </span>
          {counts.added > 0 && addModels}
        </div>
      )}
    </div>
  );
}

// ── folds ───────────────────────────────────────────────────────────────────────────────────────────

/** Which sections of a page are flipped from their default (open or folded), for the page's life only. */
export function useToggleSet() {
  const [ids, setIds] = useState<ReadonlySet<string>>(new Set());
  return { has: (id: string) => ids.has(id), toggle: (id: string) => setIds((current) => toggled(current, id)) };
}

/** A section's fold: a chevron and its title, `aria-expanded` saying whether it is open. */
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
 * A console write: what it does in the kit's hint; greyed for a reader with why (ADR-107), the API refuses it anyway.
 * `title` is the hint, never the browser's tooltip.
 */
export function WriteButton({
  canAct,
  title,
  disabled,
  ...props
}: ComponentProps<typeof Button> & { canAct: boolean }) {
  return (
    <ActionHint hint={title ?? null} why={canAct ? null : READ_ONLY_TITLE} wrap={!canAct || !!disabled}>
      <Button size="sm" variant="outline" {...props} disabled={!canAct || disabled} />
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
 * modal: an item that opens a dialog or a side panel would otherwise leave the page without pointer events.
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
      <DropdownMenuContent align="end" className="w-52">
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

/** A deletion's question and answer: what goes, the API's refusal when it gives one, « Delete » and « Cancel ». */
export function ConfirmBody({
  title,
  body,
  pending,
  error,
  onConfirm,
  onCancel,
}: {
  title: string;
  body: string;
  pending: boolean;
  error: Error | null;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  return (
    <>
      <DialogHeader>
        <DialogTitle>{title}</DialogTitle>
        <DialogDescription>{body}</DialogDescription>
      </DialogHeader>
      <ErrorLine error={error} />
      <DialogFooter>
        <Button variant="ghost" size="sm" onClick={onCancel} disabled={pending}>
          {COMMON.cancel}
        </Button>
        <Button variant="destructive" size="sm" onClick={onConfirm} disabled={pending}>
          {pending ? COMMON.deleting : COMMON.delete}
        </Button>
      </DialogFooter>
    </>
  );
}

/** A deletion confirmed in a dialog (no browser pop-up); it stays open on a refusal, which it shows. */
export function ConfirmDialog({ open, onOpenChange, ...body }: ComponentProps<typeof ConfirmBody> & { open: boolean; onOpenChange: (open: boolean) => void }) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent closeLabel={COMMON.close} className="sm:max-w-md">
        <ConfirmBody {...body} />
      </DialogContent>
    </Dialog>
  );
}

// ── the side panel ──────────────────────────────────────────────────────────────────────────────────

const MIN_PX = 448;

/** The panel's width while dragged: its left edge follows the pointer, held between 28rem and half the screen. */
function useDragWidth() {
  const [width, setWidth] = useState<number | null>(null);
  const dragging = useRef(false);
  const onPointerDown = (e: ReactPointerEvent<HTMLDivElement>) => {
    dragging.current = true;
    e.currentTarget.setPointerCapture(e.pointerId);
  };
  const onPointerMove = (e: ReactPointerEvent<HTMLDivElement>) => {
    if (!dragging.current) return;
    const half = window.innerWidth / 2;
    setWidth(Math.round(Math.min(half, Math.max(MIN_PX, window.innerWidth - e.clientX))));
  };
  const onPointerUp = () => {
    dragging.current = false;
  };
  return { width, handle: { onPointerDown, onPointerMove, onPointerUp, onPointerCancel: onPointerUp } };
}

/** The kit's side panel (the bench's sets panel family): a title, a lead, a body that scrolls, a footer that stays. */
export function SidePanel({
  open,
  onOpenChange,
  title,
  lead,
  footer,
  children,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  lead?: string;
  footer?: ReactNode;
  children: ReactNode;
}) {
  const { width, handle } = useDragWidth();
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent
        side="right"
        style={width ? { width, maxWidth: "50vw" } : undefined}
        className="w-full gap-0 data-[side=right]:w-full data-[side=right]:sm:w-[40rem] data-[side=right]:sm:max-w-[50vw]"
      >
        <div
          role="separator"
          aria-orientation="vertical"
          aria-label={COMMON.resize}
          {...handle}
          className="absolute inset-y-0 left-0 z-10 hidden w-1.5 cursor-col-resize hover:bg-ring/20 sm:block"
        />
        <SheetHeader className="border-b pr-12">
          <SheetTitle>{title}</SheetTitle>
          {lead && <SheetDescription>{lead}</SheetDescription>}
        </SheetHeader>
        <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4">{children}</div>
        {footer && <div className="border-t px-5 py-3">{footer}</div>}
      </SheetContent>
    </Sheet>
  );
}
