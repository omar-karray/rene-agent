"use client";

import { ArrowRight, Flag, UserRound } from "lucide-react";
import { AiText } from "../_components/ai";
import { useLocale, useT } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import type { FeedItem } from "@/lib/flux";
import { formatDateMinute } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";
import { BacklogKey } from "../_components/backlog-key";
import { PANEL_TRIGGER } from "../_components/feedback-sheet";
import { Num } from "../_components/text";
import { ChannelIcon } from "./channel-icon";

/*
 * One feedback of the feed. Customer text is data (rule 11): every string from the API is a React text node,
 * never HTML or Markdown. What René read (kind, urgency, theme, needs) is AI-produced and set in the AI style;
 * ids and counts are code's, in Plex Mono. A click opens the product's one feedback view in the side panel, over the
 * backlog column (with Flux's own backlog links); the row stays selected, its backlog items lit on the right.
 * A feedback René has not read yet is marked like an unread mail: a sky dot in the margin, its excerpt in medium
 * weight, its reading line in the info colour (a signal colour, always with its text: « Pas encore lu par René »).
 * Its state (code's, neutral): « Partiel » or « Hors analyse » as a chip; « En cours d'analyse par … » while another
 * person's session holds it (ADR-116).
 */

type Props = {
  item: FeedItem;
  selected: boolean;
  onOpen: () => void;
};

export function FeedRow({ item, selected, onOpen }: Props) {
  const t = useT();
  const locale = useLocale();
  const f = t.flux.feed;
  const r = item.reading;
  const unread = !r.analysed;
  return (
    // Chosen: a quiet tint and a neutral rule on the left (violet stays for what the model wrote).
    <li
      className={cn(
        "relative border-l-2 border-l-transparent transition-colors",
        selected && "border-l-foreground bg-muted/50",
      )}
    >
      {unread && <span aria-hidden className="absolute top-[1.1rem] left-1 size-1.5 rounded-full bg-info-dot" />}
      <button
        type="button"
        aria-haspopup="dialog"
        aria-current={selected || undefined}
        onClick={onOpen}
        {...{ [PANEL_TRIGGER]: "" }}
        className={cn(
          "flex w-full flex-col gap-1.5 py-3 pr-4 pl-3.5 text-left outline-none focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:ring-inset",
          !selected && "hover:bg-muted/40",
        )}
      >
        <span className="flex min-h-4 flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
          <ChannelIcon channel={item.channel} />
          <span>{t.common.channels[item.channel]}</span>
          <span aria-hidden>·</span>
          <time dateTime={item.received_at} className="font-mono tabular-nums">{formatDateMinute(item.received_at, locale)}</time>
          <span aria-hidden>·</span>
          {item.account ? (
            <span className="text-foreground">
              {item.account.name}
              <span className="text-muted-foreground"> · {t.common.segments[item.account.segment]}</span>
            </span>
          ) : (
            <span>{f.noAccount}</span>
          )}
          {item.internal_author && <span>· {f.relayed}</span>}
          {r.suspicious_instruction && (
            <span className="inline-flex items-center gap-1 rounded-full border px-1.5 text-foreground">
              <Flag aria-hidden className="size-3" />
              {f.flagged}
            </span>
          )}
          {(item.status === "partial" || item.status === "excluded") && (
            <span className="rounded-full border px-1.5 text-foreground">{f[item.status]}</span>
          )}
          {item.claimed_by && (
            <span className="inline-flex items-center gap-1 rounded-full border px-1.5 text-foreground">
              <UserRound aria-hidden className="size-3" />
              {f.claimedBy(item.claimed_by)}
            </span>
          )}
          <ObjectKey type="feedback" id={item.id} className="ml-auto" />
        </span>
        <span lang="fr" className={cn("line-clamp-2 text-sm leading-5 text-foreground", unread && "font-medium")}>
          {item.excerpt}
        </span>
        <span className="flex min-h-4 flex-wrap items-center gap-x-2 text-xs">
          <Reading item={item} />
          {item.backlog_refs.length > 0 && (
            <span className="ml-auto inline-flex items-center gap-1 text-muted-foreground">
              <ArrowRight aria-hidden className="size-3" />
              {item.backlog_refs.map((ref, i) => (
                <span key={ref.id}>
                  {ref.ref ? (
                    <BacklogKey refText={ref.ref} link={false} />
                  ) : (
                    <Num>{t.feedback.unknownRef}</Num>
                  )}
                  {i < item.backlog_refs.length - 1 && ","}
                </span>
              ))}
            </span>
          )}
        </span>
      </button>
    </li>
  );
}

/** René's reading on one quiet line: kind · urgency · theme. */
function Reading({ item }: { item: FeedItem }) {
  const t = useT();
  const f = t.flux.feed;
  const r = item.reading;
  if (!r.analysed) return <span className="text-info">{f.unanalysed}</span>;
  const parts = [
    r.kind ? t.feedback.kinds[r.kind] : null,
    r.urgency !== null ? f.urgency(r.urgency) : null,
    ...item.themes.map((theme) => theme.label),
  ].filter((p): p is string => p !== null);
  return (
    <AiText>
      <span className="sr-only">{t.feedback.reading} — </span>
      {parts.join(" · ")}
    </AiText>
  );
}
