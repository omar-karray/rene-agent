"use client";

import type { ReactElement, ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Tooltip as TooltipPrimitive } from "radix-ui";
import { useLocale } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import { api } from "@/lib/api";
import { isSection, keyTypeOf, refLabel, type Ref } from "@/lib/assistant";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, formatDate, type Locale } from "@/lib/i18n/locale";
import { titleByPo } from "@/lib/written-by";
import { formatKey } from "@/lib/keys";
import { AiText, PoChip } from "./ai";
import { useTriage } from "./bug-triage";
import { useBacklogItem, useKnowledgeSection, useRequests, useStoryCatalog, useThemes } from "./catalog";
import { PANEL_TRIGGER, useFeedbackSheet, useOpenPanel } from "./feedback-sheet";
import { RequestBacklogState, RequestKindBadge } from "./request-detail";
import { SignalBadge } from "./status";
import { Num } from "./text";

/*
 * The card an object's chip shows on hover and on keyboard focus (TU.9), in place of the browser's own tooltip: what
 * the PO needs to decide whether to open it. A request: its full title, kind, where it stands in the backlog, its
 * evidence; a theme: its full name and size; a story: its title and status; a work item: its reference and title; a
 * feedback: its channel, date and account (a company, never a person) and the first words of its text, fetched only
 * once the card opens (`GET /feedback/{id}`, the panel's own cache entry). A flagged feedback (its words were
 * addressed to an AI) says so and shows no extract, as the evidence rows do. Customer words are data: plain, never
 * René's violet. René's titles carry his mark; the PO's own (ADR-063) the PO's mark and « Vous ».
 *
 * Radix's tooltip, not its hover card: it opens on keyboard focus too. The chip stays the click target; in the card,
 * the key opens the object in the side panel too (owner, 2026-12-08). No card for the object the panel already shows:
 * the PO is reading it.
 */

/** How long the pointer rests on a chip before its card opens (the app's plain tooltips wait 200 ms). */
export const OPEN_DELAY_MS = 350;
/** The card's box: every chip's hover card looks the same (Flux's need chips borrow it). */
export const HOVER_CARD =
  "z-[70] flex w-72 max-w-[calc(100vw-1rem)] flex-col gap-1.5 rounded-lg border bg-popover p-3 text-xs text-popover-foreground shadow-md data-[state=delayed-open]:animate-in data-[state=delayed-open]:fade-in-0 data-closed:animate-out data-closed:fade-out-0";
/** The length of a feedback's extract, in characters. */
const EXTRACT_CHARS = 200;

export function ObjectHover({
  value,
  hint = null,
  children,
}: {
  value: Ref;
  /** One muted line under the card: what a click does (« Ouvrir dans Plane »), when the chip says it nowhere else. */
  hint?: string | null;
  /** The chip: one element that takes a ref (a button, a link, a span). */
  children: ReactElement;
}) {
  const sheet = useFeedbackSheet();
  const shown = sheet?.view;
  if (shown && shown.kind === value.type && shown.id === value.id) return children; // open in the panel already
  return (
    <TooltipPrimitive.Root delayDuration={OPEN_DELAY_MS}>
      <TooltipPrimitive.Trigger asChild>{children}</TooltipPrimitive.Trigger>
      <TooltipPrimitive.Portal>
        <TooltipPrimitive.Content
          side="bottom"
          align="start"
          sideOffset={6}
          collisionPadding={8}
          className={HOVER_CARD}
        >
          {/* Mounted only while open: a feedback's text is fetched when its card opens, not when its chip renders. */}
          <CardBody value={value} />
          {hint && <p className="border-t pt-1.5 text-muted-foreground">{hint}</p>}
        </TooltipPrimitive.Content>
      </TooltipPrimitive.Portal>
    </TooltipPrimitive.Root>
  );
}

function CardBody({ value }: { value: Ref }) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  switch (value.type) {
    case "request":
      return <RequestCard id={value.id} t={t} />;
    case "theme":
      return <ThemeCard id={value.id} t={t} />;
    case "story":
      return <StoryCard id={value.id} t={t} />;
    case "backlog":
      return <WorkItemCard value={value} t={t} />;
    case "feedback":
      return <FeedbackCard id={value.id} locale={locale} t={t} />;
    case "wiki":
    case "doc":
      return <SectionCard value={value} t={t} />;
    default:
      return <Head value={value} />;
  }
}

/** The card's first line: the object's key in its type's ink, then what follows it (a kind, a status). */
function Head({ value, children }: { value: Ref; children?: ReactNode }) {
  const keyType = keyTypeOf(value.type);
  const openPanel = useOpenPanel();
  const t = DICTIONARIES[useLocale()];
  const type = value.type;
  const key = keyType ? <ObjectKey type={keyType} id={value.id} className="text-[11px]" /> : refLabel(value);
  // The key opens the object in the side panel, for the objects that have a panel view.
  const opens = openPanel && (type === "feedback" || type === "theme" || type === "request" || type === "story");
  return (
    <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-muted-foreground">
      {opens ? (
        <button
          type="button"
          aria-haspopup="dialog"
          aria-label={t.chat.refTitles[type](value.id)}
          onClick={() => openPanel({ kind: type, id: value.id })}
          {...{ [PANEL_TRIGGER]: "" }}
          className="cursor-pointer rounded underline-offset-2 outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring/50"
        >
          {key}
        </button>
      ) : (
        key
      )}
      {children}
    </p>
  );
}

/**
 * A René-named title, whole: his mark, or the PO's mark and their « Vous » chip when the words are theirs. It follows
 * a change as it lands (`AiText live`, its object's key).
 */
function Title({ text, po, target }: { text: string; po: boolean; target: string }) {
  return (
    <p className="text-sm leading-snug font-medium text-foreground">
      <AiText lang="fr" po={po} live={{ target }}>
        {text}
      </AiText>
      {po && <PoChip className="ml-1.5 align-middle" />}
    </p>
  );
}

function Loading({ t }: { t: Dictionary }) {
  return <p className="text-muted-foreground">{t.common.loading}</p>;
}

function RequestCard({ id, t }: { id: number; t: Dictionary }) {
  const requests = useRequests();
  const triage = useTriage();
  const request = requests.data?.find((r) => r.id === id);
  const value: Ref = { type: "request", id };
  if (!request)
    return (
      <>
        <Head value={value} />
        {requests.isPending && <Loading t={t} />}
      </>
    );
  return (
    <>
      <Head value={value}>
        <RequestKindBadge kind={request.kind} bug={triage?.get(id)} t={t} />
      </Head>
      <Title text={request.title} po={titleByPo(request)} target={formatKey("request", id)} />
      <p className="flex flex-col gap-0.5 text-muted-foreground">
        <RequestBacklogState request={request} t={t} />
        <span>
          {t.objects.evidence.link(request.evidence_count)} · {t.themes.accounts(request.accounts)}
        </span>
      </p>
    </>
  );
}

function ThemeCard({ id, t }: { id: number; t: Dictionary }) {
  const themes = useThemes();
  const theme = themes.data?.find((th) => th.id === id);
  const value: Ref = { type: "theme", id };
  if (!theme)
    return (
      <>
        <Head value={value} />
        {themes.isPending && <Loading t={t} />}
      </>
    );
  return (
    <>
      <Head value={value}>{theme.trend.spike && <SignalBadge signal="attention">{t.themes.rising}</SignalBadge>}</Head>
      <Title text={theme.label} po={titleByPo(theme)} target={formatKey("theme", id)} />
      <p className="text-muted-foreground">{t.themes.volume(theme.size, theme.accounts)}</p>
    </>
  );
}

function StoryCard({ id, t }: { id: number; t: Dictionary }) {
  const stories = useStoryCatalog();
  const story = stories.data?.find((s) => s.story_id === id);
  const value: Ref = { type: "story", id };
  if (!story)
    return (
      <>
        <Head value={value} />
        {stories.isPending && <Loading t={t} />}
      </>
    );
  return (
    <>
      <Head value={value}>
        <span>{t.stories.statusShort[story.status]}</span>
      </Head>
      <Title text={story.title} po={titleByPo(story)} target={formatKey("story", id)} />
      <p className="text-muted-foreground">
        {t.stories.request} <ObjectKey type="request" id={story.request_id} />
      </p>
    </>
  );
}

/** A work item: Plane's reference and title, written in Plane by anyone with access (plain, never violet). */
function WorkItemCard({ value, t }: { value: Ref; t: Dictionary }) {
  const item = useBacklogItem(value);
  return (
    <>
      <p className="flex flex-wrap items-center gap-x-2 text-muted-foreground">
        <ObjectKey type="backlog" label={item?.ref ?? refLabel(value)} className="text-[11px]" />
        {item?.state.name && <span>{item.state.name}</span>}
      </p>
      {item ? <p className="text-sm leading-snug font-medium text-foreground">{item.title}</p> : <Loading t={t} />}
    </>
  );
}

function SectionCard({ value, t }: { value: Ref; t: Dictionary }) {
  const section = useKnowledgeSection(value);
  if (!isSection(value)) return null;
  return (
    <>
      <p className="text-muted-foreground">
        {t.chat.sectionTag[value.type]}
        {section && ` · ${section.page_title}`}
      </p>
      {section && <p className="text-sm leading-snug font-medium text-foreground">{section.heading}</p>}
    </>
  );
}

/** The first words of a customer's text, on one line of reading: whitespace folded, cut at a word with « … ». */
export function extract(text: string, max = EXTRACT_CHARS): string {
  const flat = text.replace(/\s+/g, " ").trim();
  if (flat.length <= max) return flat;
  const cut = flat.slice(0, max);
  const space = cut.lastIndexOf(" ");
  return `${(space > max * 0.6 ? cut.slice(0, space) : cut).trimEnd()}…`;
}

function FeedbackCard({ id, locale, t }: { id: number; locale: Locale; t: Dictionary }) {
  const query = useQuery({ queryKey: ["feedback", id], queryFn: () => api.feedback(id), retry: false });
  const value: Ref = { type: "feedback", id };
  const feedback = query.data;
  if (!feedback) {
    return (
      <>
        <Head value={value} />
        {query.isPending ? <Loading t={t} /> : <p className="text-muted-foreground">{t.feedback.notFound}</p>}
      </>
    );
  }
  const e = t.objects.evidence;
  return (
    <>
      <Head value={value}>
        <span>{t.common.channels[feedback.channel]}</span>
        <span aria-hidden>·</span>
        <Num>{formatDate(feedback.received_at, locale)}</Num>
      </Head>
      <p className="text-muted-foreground">
        {feedback.account ? (
          <>
            <span className="text-foreground">{feedback.account.name}</span> ·{" "}
            {t.common.segments[feedback.account.segment]}
          </>
        ) : (
          e.noAccount
        )}
        {feedback.internal_author && ` · ${e.relayed}`}
      </p>
      {feedback.suspicious_instruction ? (
        // Words addressed to an AI: named, never quoted here (the panel shows them whole, as data).
        <p className="flex flex-wrap items-center gap-2 text-muted-foreground">
          <SignalBadge signal="attention">{t.themes.flagged}</SignalBadge>
          {e.flaggedHint}
        </p>
      ) : (
        <p lang="fr" className="leading-relaxed text-foreground">
          {extract(feedback.text)}
        </p>
      )}
    </>
  );
}
