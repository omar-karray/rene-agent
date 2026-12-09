"use client";

import { useId, useState, type FormEvent, type ReactNode } from "react";
import { Check, Circle, CircleAlert, Loader2, RefreshCw, Send, ShieldAlert } from "lucide-react";
import { useLocale, useT } from "@/components/locale";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { GEN_ACTION, GeneratorMark, GenModelChip } from "@/components/generated";
import { formatDateMinute } from "@/lib/i18n/locale";
import { MAX_TEXT, canSend, delivering, inModal, othersBusy, stages, type SampleItem, type SampleView, type StageState } from "@/lib/sample";
import { cn } from "@/lib/utils";
import { useChat } from "../_components/chat/chat-context";
import { ErrorNote } from "../_components/error-note";
import { Num } from "../_components/text";
import type { SampleFlow } from "./sample-flow";

/*
 * The review modal of « Recevoir un retour client » (ADR-109): the generator agent writes the feedback (the console's
 * dataset generator, so the generators' amber and its model's chip, never René's violet), then the PO reads it, edits
 * its text if she wishes, and sees beside it what code chose (channel, customer, author, kind, date, and whether it
 * carries an instruction addressed to the AI). « Valider et envoyer » sends it; « Régénérer » asks for another one;
 * « Annuler » (or Esc) sends nothing. The text is customer data: rendered as text, never as HTML (rule 11).
 */

export function SampleDialog({ flow }: { flow: SampleFlow }) {
  const t = useT();
  const s = t.flux.sample;
  const view = flow.view;
  const item = view?.yours && view.step === "review" ? view.item : null;
  const failed = view?.yours && view.step === "error" && inModal(view) ? view.error : null;
  // The modal sits above René's window (z-60), never under it; docked, René's panel holds the left edge, so the modal
  // centres in the room beside it, as the feedback panel keeps beside it (feedback-sheet.tsx).
  const chat = useChat();
  const dock = chat?.layout.kind === "docked" ? chat.layout.width : 0;
  const beside = dock
    ? { left: `calc(${dock}px + (100vw - ${dock}px) / 2)`, width: `calc(100vw - ${dock}px - 2rem)` }
    : undefined;

  return (
    <Dialog open={flow.open} onOpenChange={(next) => !next && flow.dismiss()}>
      <DialogContent closeLabel={s.cancel} style={beside} overlayClassName="z-[70]" className="z-[70] sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <GeneratorMark className="size-4" />
            {s.title}
          </DialogTitle>
          <p className="flex flex-wrap items-center gap-2 text-xs font-medium text-gen">
            {s.byline}
            {item && <GenModelChip provider={item.provider || null} model={item.model} />}
          </p>
          <DialogDescription>{s.description}</DialogDescription>
        </DialogHeader>
        {flow.startError ? (
          <Retry flow={flow}>
            <ErrorNote
              error={flow.startError}
              tone="warn"
              byStatus={{ 409: othersBusy(view) ? s.othersBusy : s.busy, 503: s.notConfigured }}
            />
          </Retry>
        ) : item ? (
          <Review key={item.id} item={item} flow={flow} />
        ) : view?.yours && delivering(view) ? (
          <Progress view={view} />
        ) : failed ? (
          <Retry flow={flow}>
            {view && <Progress view={view} />}
            <div role="alert" className="rounded-md border border-bad-line bg-bad-subtle px-3 py-2 text-sm text-bad">
              <p>{s.errors[failed]}</p>
              {view?.detail && (
                <p className="mt-0.5 text-xs opacity-75" lang="en">
                  {t.common.technicalDetail} {view.detail}
                </p>
              )}
            </div>
          </Retry>
        ) : (
          <>
            <p role="status" aria-live="polite" className="flex items-center gap-2 py-6 text-sm text-gen">
              <Loader2 className="size-4 animate-spin" aria-hidden />
              {s.preparing}
            </p>
            <DialogFooter>
              <Button variant="ghost" onClick={flow.dismiss}>
                {s.cancel}
              </Button>
            </DialogFooter>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}

const ICONS: Record<StageState, typeof Check> = { done: Check, current: Loader2, waiting: Circle, failed: CircleAlert };

/**
 * The sent feedback on its way, in the modal (the page behind never changes): written, travelling to its channel,
 * read. Once ingest has saved it, the modal closes and René's chat takes it.
 */
function Progress({ view }: { view: SampleView }) {
  const s = useT().flux.sample;
  const channel = view.item?.channel;
  const label = (stage: "prepare" | "deliver") =>
    stage === "deliver" ? s.steps.deliver(channel ? s.by[channel] : "") : s.steps[stage];
  return (
    <ol className="flex flex-col gap-2.5 py-2" aria-live="polite">
      {stages(view).map(({ id: stage, state }) => {
        const Icon = ICONS[state];
        return (
          <li
            key={stage}
            className={cn(
              "flex items-center gap-2 text-sm",
              state === "current" && "font-medium text-foreground",
              state === "waiting" && "text-muted-foreground",
              state === "failed" && "text-bad",
            )}
          >
            <Icon className={cn("size-4 shrink-0", state === "current" && "animate-spin")} aria-hidden />
            <span>
              {label(stage)}
              {state === "current" && "…"}
            </span>
            <span className="sr-only">({s.stepStates[state]})</span>
          </li>
        );
      })}
    </ol>
  );
}

/** A refusal or a failure, with « Annuler » and « Réessayer ». */
function Retry({ flow, children }: { flow: SampleFlow; children: ReactNode }) {
  const s = useT().flux.sample;
  return (
    <>
      {children}
      <DialogFooter>
        <Button variant="ghost" onClick={flow.dismiss}>
          {s.cancel}
        </Button>
        <Button onClick={flow.receive} disabled={flow.starting}>
          <RefreshCw aria-hidden />
          {s.retry}
        </Button>
      </DialogFooter>
    </>
  );
}

/** The text, editable, and what code chose beside it. */
function Review({ item, flow }: { item: SampleItem; flow: SampleFlow }) {
  const t = useT();
  const s = t.flux.sample;
  const textId = useId();
  const [text, setText] = useState(item.text);
  const ready = canSend(text);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (ready && !flow.sending) flow.send(text);
  };

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_13rem]">
        <div className="flex min-w-0 flex-col gap-1.5">
          {item.subject && (
            <p className="text-sm">
              <span className="text-xs text-muted-foreground">{s.subject}</span>{" "}
              <span className="font-medium">{item.subject}</span>
            </p>
          )}
          <label htmlFor={textId} className="text-xs font-medium text-muted-foreground">
            {s.text}
          </label>
          <Textarea
            id={textId}
            value={text}
            onChange={(event) => setText(event.target.value)}
            maxLength={MAX_TEXT}
            aria-invalid={!ready}
            className="max-h-[45vh] min-h-40 border-l-2 border-l-gen/60"
            autoFocus
          />
          <Num className="self-end text-xs text-muted-foreground">{s.length(text.length, MAX_TEXT)}</Num>
        </div>
        <Facts item={item} />
      </div>
      {flow.sendError && (
        <ErrorNote error={flow.sendError} byStatus={{ 409: s.sendRefused, 422: t.common.errors.invalid }} />
      )}
      <DialogFooter>
        <Button type="button" variant="ghost" onClick={flow.dismiss}>
          {s.cancel}
        </Button>
        <Button type="button" variant="outline" onClick={flow.receive} disabled={flow.starting || flow.sending}>
          <RefreshCw aria-hidden />
          {s.regenerate}
        </Button>
        <Button type="submit" className={GEN_ACTION} disabled={!ready || flow.sending}>
          {flow.sending ? <Loader2 className="animate-spin" aria-hidden /> : <Send aria-hidden />}
          {s.send}
        </Button>
      </DialogFooter>
    </form>
  );
}

/** What code chose: read-only. */
function Facts({ item }: { item: SampleItem }) {
  const t = useT();
  const locale = useLocale();
  const s = t.flux.sample;
  const rows: [string, ReactNode][] = [
    [s.channel, t.common.channels[item.channel]],
    [
      s.customer,
      <>
        {item.company}
        {item.new_company && <span className="text-xs text-muted-foreground"> · {s.newCustomer}</span>}
      </>,
    ],
    [
      s.author,
      <>
        {item.author}
        {item.role && <span className="text-xs text-muted-foreground"> · {item.role}</span>}
      </>,
    ],
    [s.kind, t.feedback.kinds[item.kind]],
  ];
  if (item.comment_on) rows.push([s.commentOn, item.comment_on]);
  rows.push([s.date, formatDateMinute(item.received_at, locale)]);
  return (
    <section aria-label={s.facts} className="flex flex-col gap-3 rounded-md border bg-muted/40 p-3">
      <h3 className="text-xs font-medium text-muted-foreground">{s.facts}</h3>
      <dl className="flex flex-col gap-2 text-sm">
        {rows.map(([label, value]) => (
          <div key={label} className="flex flex-col">
            <dt className="text-xs text-muted-foreground">{label}</dt>
            <dd className="break-words">{value}</dd>
          </div>
        ))}
      </dl>
      <p
        className={cn(
          "flex items-start gap-1.5 text-xs",
          item.injection ? "rounded-md border border-warn-line bg-warn-subtle px-2 py-1.5 text-warn" : "text-muted-foreground",
        )}
      >
        {item.injection && <ShieldAlert className="mt-px size-3.5 shrink-0" aria-hidden />}
        {item.injection ? s.injection : s.noInjection}
      </p>
    </section>
  );
}
