"use client";

import { useId, type MouseEvent, type ReactElement, type Ref } from "react";
import { ArrowRight, Flag } from "lucide-react";
import { Tooltip as TooltipPrimitive } from "radix-ui";
import { useLocale, useT } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import { STATE_LOOK, StateGlyph, StateMark, type MarkState } from "@/components/kit/panel/state-mark";
import { Checkbox } from "@/components/ui/checkbox";
import type { FeedItem, FeedNeed } from "@/lib/flux";
import { agoOf, looseRequests, needChipState, needChips, toSettle, type Density, type NeedChipState } from "@/lib/flux-inbox";
import { formatDateMinute, formatDayMonth } from "@/lib/i18n/locale";
import { formatKey } from "@/lib/keys";
import { cn } from "@/lib/utils";
import { statementByPo } from "@/lib/written-by";
import { outcomeLine, queueOf, workingLabel, type ObjectWork } from "@/lib/live-work";
import { AiText } from "../_components/ai";
import { LiveSwap } from "../_components/live/live-text";
import { useJudging, useReneOn } from "../_components/live/live-work";
import { ReneFound, ReneWorking } from "../_components/live/rene-work";
import { BacklogKey } from "../_components/backlog-key";
import { PANEL_TRIGGER } from "../_components/feedback-sheet";
import { HOVER_CARD, OPEN_DELAY_MS } from "../_components/object-hover";
import { Num } from "../_components/text";
import { ChannelIcon } from "./channel-icon";

/*
 * One feedback of the feed, as a mail in an inbox (design-2/flux/spec.md § 0 and § 4, the owner's pick « A · Courrier »).
 * Two states that never mix: the left gutter is the PO's (a neutral dot and medium text while they have not opened it;
 * on hover, and once a row is checked, its checkbox), René's line is René's (his mark first: R0 not read in the info
 * ink, R1 a need to decide, R2 partial, R3 his reading, R4 out, R5 another person's session, and the live mark while he
 * reads it now). « Signalé » is an overlay on the first line whatever the state.
 * René's line, once he has read it (owner, 2026-12-12): his mark, the need count from 2 needs on, the kind and urgency,
 * then one chip per need saying where it stands (its request's key, « à décider », « plus tard », « sans suite »), 3 at
 * most then « +N ». A chip's card says the need's sentence; a click opens the panel on that need's card. A request a
 * need names sits in its chip, never again on the right; the Plane link stays there. Flagged: no chip (no quote either).
 * The row is one button stretched over the whole row (its `after`), so the chips can be buttons of their own above it.
 * Customer text is data (rule 11): every string from the API is a React text node. Ids and times are code's, in Plex
 * Mono; the time is relative to the demo clock (the page's `now`), the exact date in its title.
 * Comfortable: three lines (who and when, the words, René). Compact: one 36 px line (no reading sentence: the count and
 * the chips), the key and the exact time in the tooltip.
 * States: hover tint; the keyboard's cursor (j/k) a ring; open (its panel shows it) a neutral rule on the left;
 * checked a tint and its box on.
 * René at work on it (R7 board 1, A; the run work log, `useReneOn`): his line is the place. While a step works, the step
 * replaces the line (his working mark, the step in violet, code's count and time); the result becomes the line for the
 * API's 30 s, then today's line comes back, read again (the feed is refetched on the rows that save: `feed-column`).
 * Queued in a run: today's « Non analysé », then « en file, 3e sur 12 » muted. Compact: the same words in the tail.
 */

type Props = {
  item: FeedItem;
  /** The demo clock the times count from. */
  now: Date;
  density: Density;
  /** René's mark (`rowMark`). */
  mark: MarkState;
  /** Its panel shows it. */
  open: boolean;
  /** The keyboard's cursor is on it. */
  cursor: boolean;
  checked: boolean;
  /** Some row is checked: every row shows its box. */
  selecting: boolean;
  /** Opens it in the panel; `need`: on that need's card (a chip clicked, by its position). */
  onOpen: (need?: number) => void;
  /** Its box clicked; `range`: with Shift. */
  onCheck: (range: boolean) => void;
  buttonRef?: Ref<HTMLButtonElement>;
};

export function FeedRow({ item, now, density, mark, open, cursor, checked, selecting, onOpen, onCheck, buttonRef }: Props) {
  const t = useT();
  const locale = useLocale();
  const reneId = useId();
  const i = t.flux.inbox;
  const unseen = !item.seen;
  const key = formatKey("feedback", item.id);
  const compact = density === "compact";
  const boxShown = selecting || checked;
  const live = useLiveLine(item.id);
  // His mark waves on the row while a step works on it (the compact line's glyph, the line's own mark)
  const shownMark: MarkState = live?.kind === "working" ? "live" : mark;
  return (
    <li
      data-checked={checked || undefined}
      data-cursor={cursor || undefined}
      className={cn(
        "group/row relative border-l-2 border-l-transparent transition-colors",
        open && "border-l-foreground bg-muted/50",
        checked && !open && "bg-muted/50",
        !open && !checked && "hover:bg-muted/40",
      )}
    >
      {/* The PO's gutter: the dot while unopened, the box on hover and while checking. */}
      {unseen && (
        <span
          aria-hidden
          className={cn(
            "absolute left-3 size-1.5 rounded-full bg-foreground",
            compact ? "top-1/2 -translate-y-1/2" : "top-[1.1rem]",
            boxShown ? "hidden" : "group-hover/row:hidden group-focus-within/row:hidden",
          )}
        />
      )}
      <span
        className={cn(
          "absolute left-2 z-[1] flex",
          compact ? "top-1/2 -translate-y-1/2" : "top-[0.85rem]",
          !boxShown && "opacity-0 group-hover/row:opacity-100 group-focus-within/row:opacity-100",
        )}
      >
        <Checkbox
          checked={checked}
          aria-label={i.check(key)}
          tabIndex={-1}
          onClick={(e: MouseEvent) => {
            e.preventDefault();
            onCheck(e.shiftKey);
          }}
        />
      </span>
      <div className={cn("pr-4 pl-7", compact ? "flex h-9 items-center gap-2 text-xs" : "flex flex-col gap-1.5 py-3")}>
        <button
          ref={buttonRef}
          type="button"
          data-feed-row={item.id}
          aria-haspopup="dialog"
          aria-current={open || undefined}
          aria-describedby={compact ? undefined : reneId}
          title={compact ? `${key} · ${formatDateMinute(item.received_at, locale) ?? ""}` : undefined}
          onClick={() => onOpen()}
          {...{ [PANEL_TRIGGER]: "" }}
          className={cn(
            // Stretched over the whole row: a click anywhere but on a chip opens it.
            "text-left outline-none after:absolute after:inset-0 focus-visible:after:ring-2 focus-visible:after:ring-ring focus-visible:after:ring-inset",
            cursor && "after:ring-2 after:ring-ring after:ring-inset",
            // Compact: the words give way to the chips down to 4 rem; past that the line is clipped, never overflows
            // (the stretched `after` belongs to the row, it is not clipped).
            compact ? "flex min-w-0 flex-1 items-center gap-2 overflow-hidden" : "flex min-w-0 flex-col gap-1.5",
          )}
        >
          <span className="sr-only">{unseen ? i.unopened : i.opened}</span>
          {compact ? <CompactLine item={item} mark={shownMark} /> : <ComfortableLines item={item} now={now} />}
        </button>
        {compact ? (
          <CompactTail item={item} now={now} live={live} onOpen={onOpen} />
        ) : (
          <span id={reneId} className="flex min-h-[18px] min-w-0 items-center gap-x-2 text-xs">
            {live === null || live.kind === "queue" ? (
              <>
                <ReneLine item={item} mark={mark} onOpen={onOpen} />
                {live?.kind === "queue" && <span className="shrink-0 text-muted-foreground">· {live.label}</span>}
              </>
            ) : (
              <LiveLineView live={live} />
            )}
            <Links item={item} />
          </span>
        )}
      </div>
    </li>
  );
}

/** Who and when, then the words: the button's own lines (René's line sits under them, outside the button). */
function ComfortableLines({ item, now }: { item: FeedItem; now: Date }) {
  const unseen = !item.seen;
  return (
    <>
      <span className="flex min-h-4 min-w-0 items-center gap-x-2 text-xs text-muted-foreground">
        <Who item={item} unseen={unseen} />
        <span className="ml-auto flex shrink-0 items-center gap-2">
          <Ago at={item.received_at} now={now} />
          <ObjectKey type="feedback" id={item.id} />
        </span>
      </span>
      <span lang="fr" className={cn("line-clamp-2 text-sm leading-5 text-foreground", unseen && "font-medium")}>
        {item.excerpt}
      </span>
    </>
  );
}

/** The compact line's button part: the channel, the account, René's mark, the words, the flag. */
function CompactLine({ item, mark }: { item: FeedItem; mark: MarkState }) {
  const t = useT();
  const unseen = !item.seen;
  return (
    <>
      <ChannelIcon channel={item.channel} className="text-muted-foreground" />
      <span className={cn("w-37 shrink-0 truncate @max-[40rem]/feed:w-28", unseen ? "font-medium text-foreground" : "text-muted-foreground")}>
        {item.account?.name ?? t.flux.feed.noAccount}
      </span>
      <span title={markLabel(item, mark, t)} className="flex shrink-0">
        <StateGlyph state={mark} size={12} />
        <span className="sr-only">{markLabel(item, mark, t)}</span>
      </span>
      <span lang="fr" className={cn("min-w-16 flex-1 truncate text-sm text-foreground", unseen && "font-medium")}>
        {item.excerpt}
      </span>
      {item.reading.suspicious_instruction && <FlaggedPill />}
    </>
  );
}

/** The compact line's end, above the row's button: René's step or result while there is one, else the need count
 * and chips (else a request apart), then the time. */
function CompactTail({
  item,
  now,
  live,
  onOpen,
}: {
  item: FeedItem;
  now: Date;
  live: LiveLine | null;
  onOpen: (need?: number) => void;
}) {
  const chips = needChips(item);
  const loose = looseRequests(item)[0];
  return (
    <>
      {live !== null ? (
        <span className="flex max-w-64 min-w-0 shrink items-center text-xs @max-[35rem]/feed:hidden">
          {live.kind === "queue" ? <span className="truncate text-muted-foreground">{live.label}</span> : <LiveLineView live={live} />}
        </span>
      ) : chips.shown.length > 0 ? (
        <span className="flex shrink-0 items-center gap-1.5 @max-[35rem]/feed:hidden">
          <NeedChips item={item} onOpen={onOpen} compact />
        </span>
      ) : (
        loose && (
          <span className="shrink-0 @max-[35rem]/feed:hidden">
            <RequestKeyChip id={loose.id} />
          </span>
        )
      )}
      <span className="shrink-0 text-muted-foreground">
        <Ago at={item.received_at} now={now} />
      </span>
    </>
  );
}

/** Who and from where: the channel, the account (the company, never a person), its segment, the overlays. */
function Who({ item, unseen }: { item: FeedItem; unseen: boolean }) {
  const t = useT();
  const f = t.flux.feed;
  return (
    <span className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1">
      <ChannelIcon channel={item.channel} />
      <span className="sr-only">{t.common.channels[item.channel]}</span>
      {item.account ? (
        <span className="min-w-0 truncate">
          <span className={cn("text-foreground", unseen && "font-medium")}>{item.account.name}</span>
          <span> · {t.common.segments[item.account.segment]}</span>
        </span>
      ) : (
        <span className={cn(unseen && "font-medium text-foreground")}>{f.noAccount}</span>
      )}
      {item.internal_author && <span>· {f.relayed}</span>}
      {item.reading.suspicious_instruction && <FlaggedPill />}
    </span>
  );
}

function FlaggedPill() {
  const t = useT();
  return (
    <span className="inline-flex h-[18px] shrink-0 items-center gap-1 rounded-full border px-1.5 text-xs text-foreground">
      <Flag aria-hidden className="size-3" />
      {t.flux.feed.flagged}
    </span>
  );
}

/** « 12 min », « 2 h », « hier », « 9 déc. »: counted from the demo clock; the exact time in its title. */
function Ago({ at, now }: { at: string; now: Date }) {
  const t = useT();
  const locale = useLocale();
  const a = t.flux.inbox.ago;
  const ago = agoOf(new Date(at), now);
  const text =
    ago.unit === "minutes"
      ? a.minutes(ago.n)
      : ago.unit === "hours"
        ? a.hours(ago.n)
        : ago.unit === "yesterday"
          ? a.yesterday
          : formatDayMonth(at, locale);
  return (
    <time dateTime={at} title={formatDateMinute(at, locale) ?? undefined} className="font-mono text-[11px] whitespace-nowrap tabular-nums">
      {text}
    </time>
  );
}

/** The words René's mark stands for on this row. */
function markLabel(item: FeedItem, mark: MarkState, t: ReturnType<typeof useT>): string {
  const f = t.flux.feed;
  switch (mark) {
    case "unread":
      return f.unanalysed;
    case "to_decide":
      return t.flux.inbox.states.pending;
    case "partial":
      return f.partial(toSettle(item.reading.needs));
    case "out":
      return f.excluded;
    case "claimed":
      return f.claimedBy(item.claimed_by ?? "");
    case "live":
      return t.feedback.readingState.live;
    case "failed":
      return t.feedback.readingState.failed;
    case "done":
      return readingParts(item, t).join(" · ") || t.feedback.reading;
  }
}

/** René's reading on one line: kind · urgency · themes (AI-produced). */
function readingParts(item: FeedItem, t: ReturnType<typeof useT>): string[] {
  const r = item.reading;
  return [
    r.kind ? t.feedback.kinds[r.kind] : null,
    r.urgency !== null ? t.flux.feed.urgency(r.urgency) : null,
    ...item.themes.map((theme) => theme.label),
  ].filter((p): p is string => p !== null);
}

/**
 * The marks that keep their words on the line even with chips: they say something of the feedback no chip says
 * (`partial`, board 6: « 1 besoin à traiter », the count of what is left to settle).
 */
const WORDED: ReadonlySet<MarkState> = new Set(["out", "claimed", "partial"]);

/**
 * René's line. Not read yet, being read now, a failed reading, or a flagged feedback: as before (his mark and its
 * words, or his reading). Read: his mark, the need count, the kind and urgency, then a chip per need.
 */
function ReneLine({ item, mark, onOpen }: { item: FeedItem; mark: MarkState; onOpen: (need?: number) => void }) {
  const t = useT();
  const r = item.reading;
  const asBefore = mark === "unread" || mark === "live" || mark === "failed" || !r.analysed || r.suspicious_instruction;
  if (asBefore) {
    if (mark === "done") {
      return (
        <AiText className="block min-w-0 truncate">
          <span className="sr-only">{t.feedback.reading} — </span>
          {readingParts(item, t).join(" · ")}
        </AiText>
      );
    }
    return <StateMark state={mark} label={markLabel(item, mark, t)} size={12} className="min-w-0 max-w-full [&>span:last-child]:truncate" />;
  }
  const chips = needChips(item);
  const words = [
    WORDED.has(mark) ? markLabel(item, mark, t) : null,
    chips.count !== null ? t.flux.inbox.needs.count(chips.count) : null,
    r.kind ? t.feedback.kinds[r.kind] : null,
    r.urgency !== null ? t.flux.feed.urgency(r.urgency) : null,
  ].filter((p): p is string => p !== null);
  return (
    <span className="flex min-w-0 items-center gap-1.5">
      <StateGlyph state={mark} size={12} />
      <span className="sr-only">{markLabel(item, mark, t)} — </span>
      {words.length > 0 && <span className={cn("min-w-0 truncate", STATE_LOOK[mark].labelInk)}>{words.join(" · ")}</span>}
      {chips.shown.length > 0 && (
        <span className="ml-1 flex shrink-0 items-center gap-1.5">
          <NeedChips item={item} onOpen={onOpen} />
        </span>
      )}
    </span>
  );
}

/**
 * One chip per need, in reading order, 3 at most then « +N » (`needChips`). `compact`: the count leads them (the
 * compact line has no reading sentence), and a state chip is its mark alone (its words in its name and its card), so
 * the customer's words keep their room.
 */
function NeedChips({ item, onOpen, compact = false }: { item: FeedItem; onOpen: (need?: number) => void; compact?: boolean }) {
  const t = useT();
  const chips = needChips(item);
  const total = item.reading.needs.length;
  return (
    <>
      {compact && chips.count !== null && <span className="text-muted-foreground">{t.flux.inbox.needs.count(chips.count)}</span>}
      {chips.shown.map((need) => (
        <NeedChip
          key={need.position}
          need={need}
          total={total}
          compact={compact}
          feedback={formatKey("feedback", item.id)}
          onOpen={() => onOpen(need.position)}
        />
      ))}
      {chips.hidden.length > 0 && <MoreNeeds needs={chips.hidden} total={total} onOpen={() => onOpen(chips.hidden[0].position)} />}
    </>
  );
}

/** A chip's box: the row's request chip, interactive (the row's button lies under it). */
const CHIP =
  "relative z-[1] inline-flex h-[18px] shrink-0 cursor-pointer items-center gap-1 rounded-md border px-1.5 text-[11px] whitespace-nowrap transition-colors outline-none hover:border-foreground/40 hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring/50";

/** The kit's mark for each need state that has one; a placed need shows its request's key, an answered one its verdict. */
const NEED_MARK: Partial<Record<NeedChipState, MarkState>> = { to_decide: "to_decide", later: "partial", excluded: "out" };

/** The words a need's state goes by, on its chip and in its card. */
function useNeedWords(): (need: FeedNeed) => string {
  const t = useT();
  return (need) => {
    const state = needChipState(need);
    if (state === "placed") return need.request ? formatKey("request", need.request.id) : "";
    if (state === "answered") return need.resolution ? t.feedback.resolutions[need.resolution] : "";
    return t.flux.inbox.needs.states[state];
  };
}

/**
 * A need's chip. Its state changed live (placed, « plus tard », « sans suite », another request): the old face fades
 * out under the new one (`LiveSwap`, matched by its feedback's key: the need's own key is not in the feed).
 */
function NeedChip({
  need,
  total,
  compact,
  feedback,
  onOpen,
}: {
  need: FeedNeed;
  total: number;
  compact: boolean;
  feedback: string;
  onOpen: () => void;
}) {
  const t = useT();
  const wordsOf = useNeedWords();
  const state = needChipState(need);
  const mark = NEED_MARK[state];
  const words = wordsOf(need);
  return (
    <NeedCard needs={[need]} total={total} feedback={feedback}>
      <button
        type="button"
        aria-haspopup="dialog"
        aria-label={t.flux.inbox.needs.label(need.position + 1, words)}
        data-need-chip={state}
        onClick={onOpen}
        {...{ [PANEL_TRIGGER]: "" }}
        className={cn(
          CHIP,
          state === "placed" && "bg-muted/60",
          state === "to_decide" && "border-dashed border-foreground/40 text-foreground",
          (state === "later" || state === "excluded" || state === "answered") && "text-muted-foreground",
        )}
      >
        <LiveSwap target={feedback} value={`${state}:${need.request?.id ?? ""}`}>
          {state === "placed" && need.request ? (
            <ObjectKey type="request" id={need.request.id} />
          ) : (
            <span className="inline-flex items-center gap-1">
              {mark && <StateGlyph state={mark} size={12} />}
              {!(compact && mark) && <span>{words}</span>}
            </span>
          )}
        </LiveSwap>
      </button>
    </NeedCard>
  );
}

/** « +1 »: the needs past the third; its card lists them, a click opens the panel on the first of them. */
function MoreNeeds({ needs, total, onOpen }: { needs: FeedNeed[]; total: number; onOpen: () => void }) {
  const t = useT();
  const i = t.flux.inbox.needs;
  return (
    <NeedCard needs={needs} total={total}>
      <button
        type="button"
        aria-haspopup="dialog"
        aria-label={i.moreLabel(needs.length)}
        onClick={onOpen}
        {...{ [PANEL_TRIGGER]: "" }}
        className={cn(CHIP, "font-mono text-muted-foreground tabular-nums")}
      >
        {i.more(needs.length)}
      </button>
    </NeedCard>
  );
}

/**
 * A need chip's card, on hover and on keyboard focus, as every object chip's (object-hover.tsx): which need of how
 * many and where it stands, its sentence (René's, or the PO's), the request's title for a placed need; what a click
 * does under it. « +N »: one block per need it holds.
 */
function NeedCard({
  needs,
  total,
  feedback,
  children,
}: {
  needs: FeedNeed[];
  total: number;
  /** The feedback's key: a need's corrected sentence plays here as it lands. */
  feedback?: string;
  children: ReactElement;
}) {
  const t = useT();
  const i = t.flux.inbox.needs;
  const wordsOf = useNeedWords();
  return (
    <TooltipPrimitive.Root delayDuration={OPEN_DELAY_MS}>
      <TooltipPrimitive.Trigger asChild>{children}</TooltipPrimitive.Trigger>
      <TooltipPrimitive.Portal>
        <TooltipPrimitive.Content side="bottom" align="start" sideOffset={6} collisionPadding={8} className={HOVER_CARD}>
          {needs.map((need) => {
            const state = needChipState(need);
            const mark = NEED_MARK[state];
            return (
              <div key={need.position} className="flex flex-col gap-1 [&+&]:border-t [&+&]:pt-1.5">
                <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-muted-foreground">
                  <span>{i.nth(need.position + 1, total)}</span>
                  {state === "placed" && need.request ? (
                    <ObjectKey type="request" id={need.request.id} className="text-[11px]" />
                  ) : mark ? (
                    <StateMark state={mark} label={wordsOf(need)} size={12} />
                  ) : (
                    <span>{wordsOf(need)}</span>
                  )}
                </p>
                <p className="text-sm leading-snug text-foreground">
                  <AiText lang="fr" po={statementByPo(need)} poTitle={t.ai.rewordedByYou} live={feedback ? { target: feedback, field: "statement" } : undefined}>
                    {need.statement}
                  </AiText>
                </p>
                {state === "placed" && need.request && (
                  <p lang="fr" className="font-medium text-foreground">
                    {need.request.title}
                  </p>
                )}
              </div>
            );
          })}
          <p className="border-t pt-1.5 text-muted-foreground">{i.open}</p>
        </TooltipPrimitive.Content>
      </TooltipPrimitive.Portal>
    </TooltipPrimitive.Root>
  );
}

/** The requests no need names (a flagged feedback's), then the work items it leads to. */
function Links({ item }: { item: FeedItem }) {
  const t = useT();
  const loose = looseRequests(item);
  if (loose.length === 0 && item.backlog_refs.length === 0) return null;
  return (
    <span className="ml-auto flex shrink-0 items-center gap-2">
      {loose.map((r) => (
        <RequestKeyChip key={r.id} id={r.id} />
      ))}
      {item.backlog_refs.length > 0 && (
        <span className="inline-flex items-center gap-1 text-muted-foreground">
          <ArrowRight aria-hidden className="size-3" />
          {item.backlog_refs.map((ref, n) => (
            <span key={ref.id} className="font-mono text-[11px]">
              {ref.ref ? <BacklogKey refText={ref.ref} link={false} /> : <Num>{t.feedback.unknownRef}</Num>}
              {n < item.backlog_refs.length - 1 && ","}
            </span>
          ))}
        </span>
      )}
    </span>
  );
}

function RequestKeyChip({ id }: { id: number }) {
  return (
    <span className="inline-flex h-[18px] items-center rounded-md border bg-muted/60 px-1.5 text-[11px]">
      <ObjectKey type="request" id={id} />
    </span>
  );
}

// ── René at work on the row (R7, board 1) ───────────────────────────────────────────────────────────

/** What René's line says of a step on the feedback: waiting in the queue, a step going on, a result, a failure. */
type LiveLine =
  | { kind: "queue"; label: string }
  | { kind: "working"; label: string; count: number | null; since: number }
  | { kind: "found"; text: string }
  | { kind: "failed"; text: string };

/** The reading's steps: their result is the reading's (its needs and bugs), whichever of them ended last. */
const READING_STEPS: ReadonlySet<string> = new Set(["read_feedback", "check_readings", "save_readings"]);

function foundOf(work: ObjectWork, words: ReturnType<typeof useT>["live"]): string | null {
  if (work.phase === "end" && READING_STEPS.has(work.step)) {
    return outcomeLine({ step: "read_feedback", phase: "end", outcome: work.facts }, words);
  }
  return outcomeLine(work, words);
}

/** The row's live line, from the work log: its needs judged (rows of its needs), else its own latest row. */
function useLiveLine(feedbackId: number): LiveLine | null {
  const t = useT();
  const work = useReneOn("feedback", feedbackId);
  const judging = useJudging(feedbackId);
  if (judging !== null) {
    return { kind: "working", label: t.live.steps.judge_needs, count: judging.needs, since: judging.since };
  }
  if (work === null) return null;
  if (work.phase === "start") {
    if (queueOf(work) !== null) return { kind: "queue", label: workingLabel(work, t.live) };
    return { kind: "working", label: workingLabel(work, t.live), count: null, since: work.since };
  }
  const text = foundOf(work, t.live);
  if (text === null) return null;
  return work.phase === "fail" ? { kind: "failed", text } : { kind: "found", text };
}

function LiveLineView({ live }: { live: LiveLine }) {
  switch (live.kind) {
    case "queue":
      return <span className="truncate text-muted-foreground">{live.label}</span>;
    case "working":
      return <ReneWorking label={live.label} count={live.count} since={live.since} />;
    case "found":
      return <ReneFound text={live.text} />;
    case "failed":
      return <ReneFound text={live.text} failed />;
  }
}
