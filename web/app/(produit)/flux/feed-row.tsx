"use client";

import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Flag } from "lucide-react";
import { AiLabel, AiText } from "../_components/ai";
import { useLocale, useT } from "@/components/locale";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import type { FeedItem } from "@/lib/flux";
import { formatDate } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";
import { ErrorNote } from "../_components/error-note";
import { Num } from "../_components/text";
import { ChannelIcon } from "./channel-icon";

/*
 * One feedback of the feed. Customer text is data (rule 11): every string from the API is a React text node,
 * never HTML or Markdown. What René read (kind, urgency, theme, needs) is AI-produced and set in the AI style;
 * ids and counts are code's, in Plex Mono.
 */

type Props = {
  item: FeedItem;
  open: boolean;
  onToggle: () => void;
  onShowInBacklog: (workItemId: string) => void;
};

export function FeedRow({ item, open, onToggle, onShowInBacklog }: Props) {
  const t = useT();
  const locale = useLocale();
  const f = t.flux.feed;
  const r = item.reading;
  const refs = item.backlog_refs.map((ref) => ref.ref ?? f.unknownRef).join(", ");
  return (
    // Chosen: a quiet tint and a neutral rule on the left (violet stays for what the model wrote).
    <li
      className={cn(
        "border-l-2 border-l-transparent transition-colors",
        open && "border-l-foreground bg-muted/50",
      )}
    >
      <button
        type="button"
        aria-expanded={open}
        onClick={onToggle}
        className={cn(
          "flex w-full flex-col gap-1.5 py-3 pr-4 pl-3.5 text-left outline-none focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:ring-inset",
          !open && "hover:bg-muted/40",
        )}
      >
        <span className="flex min-h-4 flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
          <ChannelIcon channel={item.channel} />
          <span>{t.common.channels[item.channel]}</span>
          <span aria-hidden>·</span>
          <time dateTime={item.received_at} className="font-mono tabular-nums">{formatDate(item.received_at, locale)}</time>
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
          <Num className="ml-auto text-muted-foreground">#{item.id}</Num>
        </span>
        <span lang="fr" className={cn("text-sm leading-5 text-foreground", !open && "line-clamp-2")}>
          {item.excerpt}
        </span>
        <span className="flex min-h-4 flex-wrap items-center gap-x-2 text-xs">
          <Reading item={item} />
          {item.backlog_refs.length > 0 && (
            <span className="ml-auto inline-flex items-center gap-1 text-muted-foreground">
              <ArrowRight aria-hidden className="size-3" />
              <Num>{refs}</Num>
            </span>
          )}
        </span>
      </button>
      {open && <FeedDetail item={item} onShowInBacklog={onShowInBacklog} />}
    </li>
  );
}

/** René's reading on one quiet line: kind · urgency · theme. */
function Reading({ item }: { item: FeedItem }) {
  const t = useT();
  const f = t.flux.feed;
  const r = item.reading;
  if (!r.analysed) return <span className="text-muted-foreground">{f.unanalysed}</span>;
  const parts = [
    r.kind ? t.feedback.kinds[r.kind] : null,
    r.urgency !== null ? f.urgency(r.urgency) : null,
    ...item.themes.map((theme) => theme.label),
  ].filter((p): p is string => p !== null);
  return (
    <AiText>
      <span className="sr-only">{f.reading} — </span>
      {parts.join(" · ")}
    </AiText>
  );
}

// ── Inline detail ───────────────────────────────────────────────────────────────────────────────────

function FeedDetail({ item, onShowInBacklog }: { item: FeedItem; onShowInBacklog: (id: string) => void }) {
  const t = useT();
  const f = t.flux.feed;
  // The same query (and cache) as the side sheet on other screens: the whole text, up to 4 000 characters.
  const detail = useQuery({ queryKey: ["feedback", item.id], queryFn: () => api.feedback(item.id) });
  const r = item.reading;
  return (
    <div className="flex flex-col gap-4 pt-1 pr-4 pb-4 pl-3.5 text-sm">
      {r.suspicious_instruction && (
        <p className="flex items-start gap-2 rounded-md border px-3 py-2 text-xs text-muted-foreground">
          <Flag aria-hidden className="mt-0.5 size-3 shrink-0" />
          {f.flaggedHint}
        </p>
      )}
      <Block label={f.text}>
        {detail.isPending ? (
          <span className="flex flex-col gap-2">
            <Skeleton className="h-3 w-full" />
            <Skeleton className="h-3 w-5/6" />
          </span>
        ) : detail.isError ? (
          <ErrorNote error={detail.error} />
        ) : (
          <p lang="fr" className="whitespace-pre-wrap">
            {detail.data.text}
          </p>
        )}
      </Block>
      {r.analysed && (r.needs.length > 0 || r.key_quote) && (
        <Block label={f.reading}>
          {r.needs.length > 0 && (
            <ul className="flex flex-col gap-0.5">
              {r.needs.map((need) => (
                <li key={need} lang="fr">
                  <AiText lang="fr">{need}</AiText>
                </li>
              ))}
            </ul>
          )}
          {r.key_quote && (
            <p className="mt-1 flex flex-col gap-0.5">
              <span className="text-xs text-muted-foreground">{f.keyQuote}</span>
              <q lang="fr">{r.key_quote}</q>
            </p>
          )}
        </Block>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        <Block label={f.themes}>
          {item.themes.length ? (
            <ul className="flex flex-wrap gap-1">
              {item.themes.map((theme) => (
                <li key={theme.id}>
                  <AiLabel>{theme.label}</AiLabel>
                </li>
              ))}
            </ul>
          ) : (
            <span className="text-muted-foreground">{f.none}</span>
          )}
        </Block>
        <Block label={f.request}>
          {item.request ? (
            <span>
              <Num className="text-muted-foreground">#{item.request.id}</Num> <AiText lang="fr">{item.request.title}</AiText>
            </span>
          ) : (
            <span className="text-muted-foreground">{f.none}</span>
          )}
        </Block>
      </div>
      <Block label={f.backlog}>
        {item.backlog_refs.length === 0 ? (
          <span className="text-muted-foreground">{f.noBacklogRef}</span>
        ) : (
          <ul className="flex flex-col gap-1.5">
            {item.backlog_refs.map((ref) => (
              <li key={ref.id} className="flex flex-wrap items-baseline gap-x-2">
                <button
                  type="button"
                  onClick={() => onShowInBacklog(ref.id)}
                  aria-label={f.showInBacklog(ref.ref ?? f.unknownRef)}
                  className="rounded font-mono text-xs underline-offset-4 hover:underline focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:outline-none"
                >
                  {ref.ref ?? f.unknownRef}
                </button>
                {ref.title && <span className="min-w-0 truncate">{ref.title}</span>}
                <span className="text-xs text-muted-foreground">{ref.via.map((v) => f.via[v]).join(" · ")}</span>
              </li>
            ))}
          </ul>
        )}
      </Block>
    </div>
  );
}

function Block({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1">
      <span className="text-xs text-muted-foreground">{label}</span>
      {children}
    </div>
  );
}
