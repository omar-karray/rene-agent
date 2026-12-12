"use client";

import type { MouseEvent, Ref } from "react";
import { ArrowRight, Flag } from "lucide-react";
import { useLocale, useT } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import { StateGlyph, StateMark, type MarkState } from "@/components/kit/panel/state-mark";
import { Checkbox } from "@/components/ui/checkbox";
import type { FeedItem } from "@/lib/flux";
import { agoOf, type Density } from "@/lib/flux-inbox";
import { formatDateMinute, formatDayMonth } from "@/lib/i18n/locale";
import { formatKey } from "@/lib/keys";
import { cn } from "@/lib/utils";
import { AiText } from "../_components/ai";
import { BacklogKey } from "../_components/backlog-key";
import { PANEL_TRIGGER } from "../_components/feedback-sheet";
import { Num } from "../_components/text";
import { ChannelIcon } from "./channel-icon";

/*
 * One feedback of the feed, as a mail in an inbox (design-2/flux/spec.md § 0 and § 4, the owner's pick « A · Courrier »).
 * Two states that never mix: the left gutter is the PO's (a neutral dot and medium text while they have not opened it;
 * on hover, and once a row is checked, its checkbox), René's line is René's (his mark first: R0 not read in the info
 * ink, R1 a need to decide, R2 partial, R3 his reading in the AI style, R4 out, R5 another person's session, and the
 * live mark while he reads it now). « Signalé » is an overlay on the first line whatever the state.
 * Customer text is data (rule 11): every string from the API is a React text node. Ids and times are code's, in Plex
 * Mono; the time is relative to the demo clock (the page's `now`), the exact date in its title.
 * Comfortable: three lines (who and when, the words, René). Compact: one 36 px line, the key in the tooltip.
 * States: hover tint; the keyboard's cursor (j/k) a ring; open (its panel shows it) a neutral rule on the left;
 * checked a tint and its box on.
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
  onOpen: () => void;
  /** Its box clicked; `range`: with Shift. */
  onCheck: (range: boolean) => void;
  buttonRef?: Ref<HTMLButtonElement>;
};

export function FeedRow({ item, now, density, mark, open, cursor, checked, selecting, onOpen, onCheck, buttonRef }: Props) {
  const t = useT();
  const i = t.flux.inbox;
  const unseen = !item.seen;
  const key = formatKey("feedback", item.id);
  const compact = density === "compact";
  const boxShown = selecting || checked;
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
      <button
        ref={buttonRef}
        type="button"
        data-feed-row={item.id}
        aria-haspopup="dialog"
        aria-current={open || undefined}
        title={compact ? key : undefined}
        onClick={onOpen}
        {...{ [PANEL_TRIGGER]: "" }}
        className={cn(
          "w-full pr-4 pl-7 text-left outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset",
          cursor && "ring-2 ring-ring ring-inset",
          compact ? "flex h-9 items-center gap-2 text-xs" : "flex flex-col gap-1.5 py-3",
        )}
      >
        <span className="sr-only">{unseen ? i.unopened : i.opened}</span>
        {compact ? <CompactLine item={item} now={now} mark={mark} /> : <ComfortableLines item={item} now={now} mark={mark} />}
      </button>
    </li>
  );
}

function ComfortableLines({ item, now, mark }: { item: FeedItem; now: Date; mark: MarkState }) {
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
      <span className="flex min-h-4 min-w-0 items-center gap-x-2 text-xs">
        <span className="flex min-w-0">
          <ReneLine item={item} mark={mark} />
        </span>
        <Links item={item} />
      </span>
    </>
  );
}

function CompactLine({ item, now, mark }: { item: FeedItem; now: Date; mark: MarkState }) {
  const t = useT();
  const unseen = !item.seen;
  const first = item.requests[0];
  return (
    <>
      <ChannelIcon channel={item.channel} className="text-muted-foreground" />
      <span className={cn("w-37 shrink-0 truncate", unseen ? "font-medium text-foreground" : "text-muted-foreground")}>
        {item.account?.name ?? t.flux.feed.noAccount}
      </span>
      <span title={markLabel(item, mark, t)} className="flex shrink-0">
        <StateGlyph state={mark} size={12} />
        <span className="sr-only">{markLabel(item, mark, t)}</span>
      </span>
      <span lang="fr" className={cn("min-w-0 flex-1 truncate text-sm text-foreground", unseen && "font-medium")}>
        {item.excerpt}
      </span>
      {item.reading.suspicious_instruction && <FlaggedPill />}
      {first && (
        <span className="shrink-0 @max-[35rem]/feed:hidden">
          <RequestChip id={first.id} />
        </span>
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
      return f.partial;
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

/** René's line: his mark first, then his reading (R3), the need to decide (R1), or the state's words. */
function ReneLine({ item, mark }: { item: FeedItem; mark: MarkState }) {
  const t = useT();
  if (mark === "done") {
    return (
      <AiText className="block min-w-0 truncate">
        <span className="sr-only">{t.feedback.reading} — </span>
        {readingParts(item, t).join(" · ")}
      </AiText>
    );
  }
  const need = item.reading.needs[0];
  if (mark === "to_decide" && need) {
    return (
      <span className="flex min-w-0 items-center gap-1.5 text-foreground">
        <StateGlyph state="to_decide" size={12} />
        {/* the need is René's words: AI text, plain (it reads as the state's own sentence) */}
        <span className="truncate">{t.flux.inbox.pendingNeed(need)}</span>
      </span>
    );
  }
  return <StateMark state={mark} label={markLabel(item, mark, t)} size={12} className="min-w-0 max-w-full [&>span:last-child]:truncate" />;
}

/** The requests it backs, then the work items it leads to. */
function Links({ item }: { item: FeedItem }) {
  const t = useT();
  if (item.requests.length === 0 && item.backlog_refs.length === 0) return null;
  return (
    <span className="ml-auto flex shrink-0 items-center gap-2">
      {item.requests.map((r) => (
        <RequestChip key={r.id} id={r.id} />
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

function RequestChip({ id }: { id: number }) {
  return (
    <span className="inline-flex h-[18px] items-center rounded-md border bg-muted/60 px-1.5 text-[11px]">
      <ObjectKey type="request" id={id} />
    </span>
  );
}
