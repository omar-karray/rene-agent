"use client";

import { useEffect, useId, useState, type FormEvent, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Check,
  ChevronDown,
  ChevronRight,
  Circle,
  CircleAlert,
  CircleDashed,
  ExternalLink,
  Loader2,
  PenLine,
  RefreshCw,
  Send,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { useLocale, useT } from "@/components/locale";
import { PersonChip } from "@/components/kit/person-mark";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { GEN_ACTION, GeneratorMark, GenModelChip } from "@/components/generated";
import { api } from "@/lib/api";
import { formatDateMinute } from "@/lib/i18n/locale";
import type { Channel, FeedbackKind } from "@/lib/product";
import { ANALYZE_STEPS, summarize, useRunTrace, type AnalyzeStep } from "@/lib/run-trace";
import {
  MAX_TEXT,
  SAMPLE_KEY,
  canSend,
  delivering,
  hasSubject,
  othersBusy,
  stages,
  writeMissing,
  type After,
  type GeneratorModel,
  type SampleItem,
  type SampleOptions,
  type SamplePreview,
  type SampleSettings,
  type SampleView,
  type StageId,
  type StageState,
  type WriteDraft,
} from "@/lib/sample";
import { cn } from "@/lib/utils";
import { analysisOutcome } from "../analyse/analysis-run";
import { ErrorNote } from "../_components/error-note";
import { useFeedbackSheet } from "../_components/feedback-sheet";
import { progressText, RunPanel } from "../_components/run-panel";
import { Num } from "../_components/text";
import type { SampleFlow, SampleMode } from "./sample-flow";

/*
 * The modal of « Recevoir un retour client » (ADR-109, owner's report R4): the one place admins and reviewers make a
 * fictional customer feedback to test the assistant with. Centred in the viewport above the assistant's window, at
 * every width (z-70, as today). Two ways in, one review and one send:
 * - « Générer »: the settings code drew (each one editable), the model (a chip: the models the console's catalog
 *   verified for JSON) and, folded, « Ce qui est envoyé au modèle »: the prompt as the call sends it, after the
 *   canon guard's masking on a cloud model (`GET /flux/sample/preview`, the call's own functions);
 * - « Écrire »: the tester's own text, channel, account (or none), author and kind; no model at all.
 * The review shows the text (editable) and what was chosen, the writer's chip (the generator's amber and its model, or
 * « Vous » in neutral ink: never the assistant's violet) and « Après l'envoi : Lancer l'analyse | Laisser non lu ».
 * Once sent, the modal follows it to its channel and its read, then the analysis run when one was asked for (its
 * trace, as the pages show runs). The text is customer data: rendered as text, never as HTML (rule 11).
 */

export function SampleDialog({ flow }: { flow: SampleFlow }) {
  const t = useT();
  const s = t.flux.sample;
  const view = flow.view;
  const own = view?.yours ? view : null;
  const item = own?.step === "review" ? own.item : null;
  // What the header shows of who writes: the review's (and later) item, else the compose step's choice.
  const shown = own?.item ?? null;

  let body: ReactNode;
  if (own?.step === "generating") body = <Generating flow={flow} />;
  else if (item) body = <Review key={item.id} item={item} flow={flow} />;
  else if (own && delivering(own)) body = <OnItsWay view={own} flow={flow} />;
  else if (own?.step === "error") body = <Failed view={own} flow={flow} />;
  else if (flow.ended && own) body = <Ended view={own} flow={flow} />;
  else body = <Compose flow={flow} />;

  return (
    <Dialog open={flow.open} onOpenChange={(next) => !next && flow.dismiss()}>
      <DialogContent
        closeLabel={s.cancel}
        overlayClassName="z-[70]"
        className="z-[70] max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-3xl"
      >
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <GeneratorMark className="size-4" />
            {s.title}
          </DialogTitle>
          <DialogDescription>{s.description}</DialogDescription>
          {shown && <Writer item={shown} models={flow.options?.models ?? []} />}
        </DialogHeader>
        {body}
      </DialogContent>
    </Dialog>
  );
}

/** Who wrote it: the generator (amber, its model) or the tester (« Vous », neutral). */
function Writer({ item, models }: { item: SampleItem; models: GeneratorModel[] }) {
  const s = useT().flux.sample;
  // Where it ran, as the model chip names it (« Cloud », « Serveur local »); the provider's id when not offered now.
  const where = models.find((m) => m.provider === item.provider && m.model === item.model)?.label ?? item.provider;
  if (item.origin === "tester")
    return (
      <p className="flex flex-wrap items-center justify-between gap-2 text-xs font-medium text-muted-foreground">
        {s.bylineTester}
        <PersonChip word={s.you} />
      </p>
    );
  return (
    <p className="flex flex-wrap items-center justify-between gap-2 text-xs font-medium text-gen">
      {s.byline}
      <span className="flex items-center gap-2 font-normal text-muted-foreground">
        {s.model.label}
        <GenModelChip provider={where || null} model={item.model} />
      </span>
    </p>
  );
}

// ── Before: « Générer » or « Écrire » ─────────────────────────────────────────────────────────────

function Compose({ flow }: { flow: SampleFlow }) {
  const t = useT();
  const s = t.flux.sample;
  const options = flow.options;
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Segmented<SampleMode>
          label={s.modes.label}
          value={flow.mode}
          onChange={flow.setMode}
          choices={[
            { value: "generate", label: s.modes.generate, icon: <Sparkles aria-hidden className="text-gen" /> },
            { value: "write", label: s.modes.write, icon: <PenLine aria-hidden /> },
          ]}
        />
        {flow.mode === "generate" && options && options.models.length > 0 && <ModelChip flow={flow} options={options} />}
      </div>
      {flow.optionsError ? (
        <ErrorNote error={flow.optionsError} />
      ) : !options || !flow.settings ? (
        <p role="status" className="flex items-center gap-2 py-6 text-sm text-muted-foreground">
          <Loader2 className="size-4 animate-spin" aria-hidden />
          {s.loading}
        </p>
      ) : flow.mode === "generate" ? (
        <GenerateForm flow={flow} options={options} settings={flow.settings} />
      ) : (
        <WriteForm flow={flow} options={options} />
      )}
    </div>
  );
}

/** A start refused: someone else's flow or another run (409), no model (503), a model or settings refused (422). */
function Refusal({ flow }: { flow: SampleFlow }) {
  const s = useT().flux.sample;
  if (!flow.startError) return null;
  return (
    <ErrorNote
      error={flow.startError}
      tone="warn"
      byStatus={{
        409: othersBusy(flow.view) ? s.othersBusy : s.busy,
        503: s.notConfigured,
        422: flow.mode === "write" ? s.write.refused : s.notOffered,
      }}
    />
  );
}

/** « Modèle »: the generator's models the catalog verified for JSON; where each runs says whether it is masked. */
function ModelChip({ flow, options }: { flow: SampleFlow; options: SampleOptions }) {
  const s = useT().flux.sample;
  const key = (m: GeneratorModel) => `${m.provider}\u0000${m.model}`;
  const chosen = flow.model;
  return (
    <div className="flex items-center gap-2 text-xs text-muted-foreground">
      {s.model.label}
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <button
            type="button"
            className="inline-flex h-6 items-center gap-1 rounded-full bg-gen-muted px-2 text-[11px] font-medium text-gen ring-1 ring-gen/40 ring-inset hover:ring-gen focus-visible:ring-2 focus-visible:outline-none"
          >
            <Sparkles className="size-3" aria-hidden />
            {chosen ? `${chosen.label} · ${chosen.model}` : "…"}
            <ChevronDown className="size-3" aria-hidden />
          </button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="z-[80] w-80">
          <DropdownMenuLabel className="text-xs text-muted-foreground">{s.model.menu}</DropdownMenuLabel>
          <DropdownMenuRadioGroup
            value={chosen ? key(chosen) : ""}
            onValueChange={(value) => flow.setModel(options.models.find((m) => key(m) === value) ?? null)}
          >
            {options.models.map((m) => (
              <DropdownMenuRadioItem key={key(m)} value={key(m)} className="items-start">
                <span className="flex flex-col gap-0.5">
                  <span className="font-medium">
                    {m.label} · {m.model}
                  </span>
                  <span className="text-xs text-muted-foreground">{m.self_hosted ? s.model.selfHosted : s.model.cloud}</span>
                </span>
              </DropdownMenuRadioItem>
            ))}
          </DropdownMenuRadioGroup>
          <DropdownMenuSeparator />
          <p className="px-2 py-1.5 text-xs text-muted-foreground">{s.model.verified}</p>
        </DropdownMenuContent>
      </DropdownMenu>
    </div>
  );
}

/** Waits `ms` after the last change: the preview follows the instruction as it is typed, not at each key. */
function useSettled<T>(value: T, ms: number): T {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), ms);
    return () => clearTimeout(timer);
  }, [value, ms]);
  return settled;
}

function GenerateForm({ flow, options, settings }: { flow: SampleFlow; options: SampleOptions; settings: SampleSettings }) {
  const t = useT();
  const s = t.flux.sample;
  const ids = { instruction: useId(), newCompany: useId(), injection: useId() };
  const model = flow.model;
  const asked = useSettled(settings, 400);
  const preview = useQuery({
    queryKey: ["flux-sample", "preview", asked, model],
    queryFn: () => api.previewSample(asked, model as GeneratorModel),
    enabled: model !== null,
    retry: false,
  });
  const set = (change: Partial<SampleSettings>) => flow.setSettings({ ...settings, ...change });
  const planned = preview.data?.item;
  const busy = othersBusy(flow.view);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!flow.starting) flow.generate();
  };

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      {options.models.length === 0 && (
        <p role="alert" className="rounded-md border border-warn-line bg-warn-subtle px-3 py-2 text-sm text-warn">
          {s.model.none}
        </p>
      )}
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-xs font-medium">{s.settings}</h3>
        <Button type="button" variant="ghost" size="sm" onClick={flow.redraw} disabled={flow.redrawing}>
          <RefreshCw className={cn(flow.redrawing && "animate-spin")} aria-hidden />
          {s.redraw}
        </Button>
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        <Field label={s.channel}>
          {(id) => (
            <Choice
              id={id}
              value={settings.channel}
              onChange={(channel) => set({ channel: channel as Channel })}
              choices={options.channels.map((c) => ({ value: c, label: t.common.channels[c] }))}
            />
          )}
        </Field>
        <Field label={s.kind}>
          {(id) => (
            <Choice
              id={id}
              value={settings.kind}
              onChange={(kind) => set({ kind: kind as FeedbackKind })}
              choices={options.kinds.map((k) => ({ value: k, label: t.feedback.kinds[k] }))}
            />
          )}
        </Field>
        <Field label={s.module}>
          {(id) => (
            <Choice
              id={id}
              value={settings.module ?? ANY}
              onChange={(module) => set({ module: module === ANY ? null : module })}
              choices={[{ value: ANY, label: s.anyModule }, ...options.modules.map((m) => ({ value: m.id, label: m.name }))]}
            />
          )}
        </Field>
      </div>
      {model && (
      <dl className="grid gap-3 text-sm sm:grid-cols-2" aria-busy={preview.isFetching}>
        <div className="flex flex-col gap-0.5">
          <dt className="text-xs text-muted-foreground">{s.customer}</dt>
          <dd>
            {planned
              ? [
                  planned.company ?? s.invented,
                  t.common.segments[planned.segment],
                  s.seats(planned.seats),
                ].join(" · ")
              : "…"}
          </dd>
        </div>
        <div className="flex flex-col gap-0.5">
          <dt className="text-xs text-muted-foreground">{s.author}</dt>
          <dd>{planned ? (planned.author ? [planned.author, planned.role].filter(Boolean).join(" · ") : s.invented) : "…"}</dd>
        </div>
      </dl>
      )}
      <div className="flex flex-col gap-3">
        <Toggle
          id={ids.newCompany}
          checked={settings.new_company}
          onChange={(new_company) => set({ new_company })}
          label={s.newCompany}
          hint={s.newCompanyHint}
        />
        <Toggle
          id={ids.injection}
          checked={settings.injection}
          onChange={(injection) => set({ injection })}
          label={s.injectionSwitch}
          hint={s.injectionHint}
        />
      </div>
      <div className="flex flex-col gap-1.5">
        <label htmlFor={ids.instruction} className="text-xs font-medium text-muted-foreground">
          {s.instruction}
        </label>
        <Input
          id={ids.instruction}
          value={settings.instruction ?? ""}
          maxLength={options.max_instruction}
          placeholder={s.instructionPlaceholder}
          onChange={(event) => set({ instruction: event.target.value === "" ? null : event.target.value })}
        />
      </div>
      <PromptBlock preview={preview.data} loading={preview.isLoading} error={preview.error} />
      <Refusal flow={flow} />
      <DialogFooter className="items-center sm:justify-between">
        <p className="text-xs text-muted-foreground">{s.oneAtATime}</p>
        <div className="flex flex-col-reverse gap-2 sm:flex-row">
          <Button type="button" variant="ghost" onClick={flow.dismiss}>
            {s.cancel}
          </Button>
          <Button
            type="submit"
            className={GEN_ACTION}
            disabled={!model || flow.starting || busy}
            title={busy ? s.othersBusy : undefined}
          >
            {flow.starting ? <Loader2 className="animate-spin" aria-hidden /> : <Sparkles aria-hidden />}
            {s.generate}
          </Button>
        </div>
      </DialogFooter>
    </form>
  );
}

/** « Ce qui est envoyé au modèle »: folded, monospace, read-only; the call's own rendering, masked on a cloud model. */
function PromptBlock({ preview, loading, error }: { preview?: SamplePreview; loading: boolean; error: Error | null }) {
  const s = useT().flux.sample;
  const p = s.prompt;
  const last = preview?.calls.at(-1);
  return (
    <details className="group rounded-md border bg-muted/30">
      <summary className="flex cursor-pointer list-none items-center gap-2 px-3 py-2 text-xs font-medium [&::-webkit-details-marker]:hidden">
        <ChevronRight className="size-3.5 transition-transform group-open:rotate-90" aria-hidden />
        {p.title}
        {last && preview && (
          <span className="ml-auto flex items-center gap-1.5 font-normal text-muted-foreground">
            <code className="font-mono">{last.prompt}</code>·<code className="font-mono">{last.version}</code>·
            <span>{preview.masked ? p.masked : p.selfHosted}</span>
          </span>
        )}
      </summary>
      <div className="flex flex-col gap-3 border-t px-3 py-3">
        {error ? (
          <p className="text-xs text-warn">{p.refused}</p>
        ) : loading || !preview ? (
          <p className="flex items-center gap-2 text-xs text-muted-foreground">
            <Loader2 className="size-3.5 animate-spin" aria-hidden />
            {p.loading}
          </p>
        ) : (
          <>
            <p className="text-xs text-muted-foreground">{p.lead}</p>
            {preview.calls.map((call, n) => (
              <section key={call.step} className="flex flex-col gap-2">
                {preview.calls.length > 1 && (
                  <h4 className="text-xs font-medium">
                    {n + 1}. {p.calls[call.step]}{" "}
                    <code className="font-mono font-normal text-muted-foreground">
                      {call.prompt} · {call.version}
                    </code>
                  </h4>
                )}
                {call.messages.length === 0 ? (
                  <p className="text-xs text-muted-foreground italic">{p.afterFirst}</p>
                ) : (
                  call.messages.map((message, i) => (
                    <div key={i} className="flex flex-col gap-1">
                      <p className="font-mono text-[10px] tracking-wide text-muted-foreground uppercase">
                        {p.roles[message.role]}
                      </p>
                      <pre className="scroll-thin max-h-72 overflow-auto rounded border bg-background p-2 font-mono text-[11px] leading-relaxed break-words whitespace-pre-wrap">
                        {message.text}
                      </pre>
                    </div>
                  ))
                )}
              </section>
            ))}
          </>
        )}
      </div>
    </details>
  );
}

function freshDraft(options: SampleOptions): WriteDraft {
  return {
    channel: options.channels[0] ?? "email",
    kind: options.kinds[0] ?? "bug",
    account_id: null,
    author: null,
    subject: "",
    comment_on: null,
    text: "",
  };
}

function WriteForm({ flow, options }: { flow: SampleFlow; options: SampleOptions }) {
  const t = useT();
  const s = t.flux.sample;
  const w = s.write;
  const ids = { subject: useId(), text: useId() };
  const draft = flow.draft ?? freshDraft(options);
  const set = (change: Partial<WriteDraft>) => flow.setDraft({ ...draft, ...change });
  const account = options.accounts.find((a) => a.id === draft.account_id) ?? null;
  const missing = writeMissing(draft, options.max_text);
  const busy = othersBusy(flow.view);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (missing.length === 0 && !flow.starting) flow.submitWritten(draft);
  };

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label={s.channel}>
          {(id) => (
            <Choice
              id={id}
              value={draft.channel}
              onChange={(channel) => set({ channel: channel as Channel })}
              choices={options.channels.map((c) => ({ value: c, label: t.common.channels[c] }))}
            />
          )}
        </Field>
        <Field label={w.kind}>
          {(id) => (
            <Choice
              id={id}
              value={draft.kind}
              onChange={(kind) => set({ kind: kind as FeedbackKind })}
              choices={options.kinds.map((k) => ({ value: k, label: t.feedback.kinds[k] }))}
            />
          )}
        </Field>
        <Field label={w.account}>
          {(id) => (
            <Choice
              id={id}
              value={draft.account_id ?? NONE}
              onChange={(value) => set({ account_id: value === NONE ? null : value, author: null })}
              choices={[
                { value: NONE, label: w.noAccount },
                ...options.accounts.map((a) => ({ value: a.id, label: `${a.name} · ${t.common.segments[a.segment]}` })),
              ]}
            />
          )}
        </Field>
        <Field label={w.author}>
          {(id) => (
            <Choice
              id={id}
              value={draft.author ?? ""}
              placeholder={account ? w.choose : w.noAccount}
              disabled={!account}
              onChange={(author) => set({ author })}
              choices={(account?.contacts ?? []).map((c) => ({
                value: c.name,
                label: c.role ? `${c.name} · ${c.role}` : c.name,
              }))}
            />
          )}
        </Field>
      </div>
      {hasSubject(draft.channel) && (
        <div className="flex flex-col gap-1.5">
          <label htmlFor={ids.subject} className="text-xs font-medium text-muted-foreground">
            {s.subject}
          </label>
          <Input id={ids.subject} value={draft.subject} maxLength={200} onChange={(e) => set({ subject: e.target.value })} />
        </div>
      )}
      {draft.channel === "comment" && (
        <Field label={w.commentOn}>
          {(id) => (
            <Choice
              id={id}
              value={draft.comment_on ?? ""}
              placeholder={w.choose}
              onChange={(comment_on) => set({ comment_on })}
              choices={options.backlog.map((b) => ({ value: b.id, label: `${b.id} · ${b.title}` }))}
            />
          )}
        </Field>
      )}
      <div className="flex flex-col gap-1.5">
        <label htmlFor={ids.text} className="text-xs font-medium text-muted-foreground">
          {s.text}
        </label>
        <Textarea
          id={ids.text}
          value={draft.text}
          onChange={(e) => set({ text: e.target.value })}
          maxLength={options.max_text}
          className="max-h-[40vh] min-h-36"
        />
        <Num className="self-end text-xs text-muted-foreground">{s.length(draft.text.length, options.max_text)}</Num>
      </div>
      <Refusal flow={flow} />
      <DialogFooter className="items-center sm:justify-between">
        <p className="text-xs text-muted-foreground">{w.noModel}</p>
        <div className="flex flex-col-reverse gap-2 sm:flex-row">
          <Button type="button" variant="ghost" onClick={flow.dismiss}>
            {s.cancel}
          </Button>
          <Button type="submit" disabled={missing.length > 0 || flow.starting || busy}>
            {flow.starting ? <Loader2 className="animate-spin" aria-hidden /> : <Check aria-hidden />}
            {w.submit}
          </Button>
        </div>
      </DialogFooter>
    </form>
  );
}

// ── The review: the same for both ways in ─────────────────────────────────────────────────────────

function Review({ item, flow }: { item: SampleItem; flow: SampleFlow }) {
  const t = useT();
  const s = t.flux.sample;
  const textId = useId();
  const [text, setText] = useState(item.text);
  const ready = canSend(text);
  const generated = item.origin === "generator";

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
            className={cn("max-h-[45vh] min-h-40 border-l-2", generated ? "border-l-gen/60" : "border-l-border")}
            autoFocus
          />
          <Num className="self-end text-xs text-muted-foreground">{s.length(text.length, MAX_TEXT)}</Num>
        </div>
        <Facts item={item} />
      </div>
      <AfterSwitch value={flow.after} onChange={flow.setAfter} />
      {flow.sendError && (
        <ErrorNote error={flow.sendError} byStatus={{ 409: s.sendRefused, 422: t.common.errors.invalid }} />
      )}
      {flow.startError && <Refusal flow={flow} />}
      <DialogFooter className="items-center sm:justify-between">
        <Button type="button" variant="ghost" onClick={flow.backToSettings} disabled={flow.sending}>
          {s.editSettings}
        </Button>
        <div className="flex flex-col-reverse gap-2 sm:flex-row">
          <Button type="button" variant="ghost" onClick={flow.dismiss}>
            {s.cancel}
          </Button>
          {generated && (
            <Button type="button" variant="outline" onClick={flow.generate} disabled={flow.starting || flow.sending}>
              <RefreshCw aria-hidden />
              {s.regenerate}
            </Button>
          )}
          <Button type="submit" className={GEN_ACTION} disabled={!ready || flow.sending}>
            {flow.sending ? <Loader2 className="animate-spin" aria-hidden /> : <Send aria-hidden />}
            {s.send}
          </Button>
        </div>
      </DialogFooter>
    </form>
  );
}

/** « Après l'envoi : Lancer l'analyse | Laisser non lu », kept per browser. */
function AfterSwitch({ value, onChange }: { value: After; onChange: (next: After) => void }) {
  const a = useT().flux.sample.after;
  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex flex-wrap items-center gap-3">
        <span className="text-xs font-medium">{a.label}</span>
        <Segmented<After>
          label={a.label}
          value={value}
          onChange={onChange}
          choices={[
            { value: "analyse", label: a.analyse, icon: <Sparkles aria-hidden /> },
            { value: "unread", label: a.unread, icon: <CircleDashed aria-hidden /> },
          ]}
        />
      </div>
      <p className="text-xs text-muted-foreground">{value === "analyse" ? a.analyseHint : a.unreadHint}</p>
    </div>
  );
}

/** What was chosen for it: by code (generated) or by the tester (written). Read-only. */
function Facts({ item }: { item: SampleItem }) {
  const t = useT();
  const locale = useLocale();
  const s = t.flux.sample;
  const generated = item.origin === "generator";
  const rows: [string, ReactNode][] = [
    [s.channel, t.common.channels[item.channel]],
    [
      s.customer,
      item.company ? (
        <>
          {item.company}
          {item.new_company && <span className="text-xs text-muted-foreground"> · {s.newCustomer}</span>}
        </>
      ) : (
        <span className="text-muted-foreground">{s.noAccount}</span>
      ),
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
  const heading = generated ? s.facts : s.factsTester;
  return (
    <section aria-label={heading} className="flex flex-col gap-3 rounded-md border bg-muted/40 p-3">
      <h3 className="text-xs font-medium text-muted-foreground">{heading}</h3>
      <dl className="flex flex-col gap-2 text-sm">
        {rows.map(([label, value]) => (
          <div key={label} className="flex flex-col">
            <dt className="text-xs text-muted-foreground">{label}</dt>
            <dd className="break-words">{value}</dd>
          </div>
        ))}
      </dl>
      {generated && (
        <p
          className={cn(
            "flex items-start gap-1.5 text-xs",
            item.injection ? "rounded-md border border-warn-line bg-warn-subtle px-2 py-1.5 text-warn" : "text-muted-foreground",
          )}
        >
          {item.injection && <ShieldAlert className="mt-px size-3.5 shrink-0" aria-hidden />}
          {item.injection ? s.injection : s.noInjection}
        </p>
      )}
    </section>
  );
}

// ── After: writing, on its way, failed, found ─────────────────────────────────────────────────────

function Generating({ flow }: { flow: SampleFlow }) {
  const s = useT().flux.sample;
  return (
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
  );
}

const ICONS: Record<StageState, typeof Check> = { done: Check, current: Loader2, waiting: Circle, failed: CircleAlert };

/** The sent feedback's lines: written, travelling to its channel, read, and the analysis when one was asked for. */
function Stages({ view }: { view: SampleView }) {
  const s = useT().flux.sample;
  const channel = view.item?.channel;
  const label = (stage: StageId) =>
    stage === "deliver"
      ? s.steps.deliver(channel ? s.by[channel] : "")
      : stage === "prepare" && view.item?.origin === "tester"
        ? s.steps.prepareTester
        : s.steps[stage];
  return (
    <ol className="flex flex-col gap-2.5 py-1" aria-live="polite">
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
              state === "done" && "[&>svg]:text-ok",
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

function OnItsWay({ view, flow }: { view: SampleView; flow: SampleFlow }) {
  const s = useT().flux.sample;
  return (
    <>
      <Stages view={view} />
      <p className="text-xs text-muted-foreground">{s.gone}</p>
      <DialogFooter>
        <Button variant="ghost" onClick={flow.dismiss}>
          {s.close}
        </Button>
      </DialogFooter>
    </>
  );
}

function Failed({ view, flow }: { view: SampleView; flow: SampleFlow }) {
  const t = useT();
  const s = t.flux.sample;
  const failed = view.error;
  return (
    <>
      {failed !== "generation" && failed !== "dropped" && <Stages view={view} />}
      {failed && (
        <div role="alert" className="rounded-md border border-bad-line bg-bad-subtle px-3 py-2 text-sm text-bad">
          <p>{s.errors[failed]}</p>
          {view.detail && (
            <p className="mt-0.5 text-xs opacity-75" lang="en">
              {t.common.technicalDetail} {view.detail}
            </p>
          )}
        </div>
      )}
      <Refusal flow={flow} />
      <DialogFooter>
        <Button variant="ghost" onClick={flow.dismiss}>
          {s.cancel}
        </Button>
        <Button onClick={flow.retry} disabled={flow.starting}>
          <RefreshCw aria-hidden />
          {s.retry}
        </Button>
      </DialogFooter>
    </>
  );
}

/** Found: the lines done, where it landed, and the analysis run the switch started (or why it did not). */
function Ended({ view, flow }: { view: SampleView; flow: SampleFlow }) {
  const t = useT();
  const s = t.flux.sample;
  const sheet = useFeedbackSheet();
  const key = view.feedback_key ?? "";
  const id = view.feedback_id;
  return (
    <>
      <Stages view={view} />
      <p className="flex items-center gap-2 text-sm font-medium">
        <Check className="size-4 text-ok" aria-hidden />
        {s.arrived(key)}
      </p>
      {view.after === "analyse" && view.analysis_run_id !== null ? (
        <AnalysisFollow runId={view.analysis_run_id} feedbackId={id} />
      ) : view.after === "analyse" ? (
        <div role="alert" className="rounded-md border border-warn-line bg-warn-subtle px-3 py-2 text-sm text-warn">
          <p>{s.analysisRefused}</p>
          {view.analysis_refused && (
            <p className="mt-0.5 text-xs opacity-75" lang="en">
              {t.common.technicalDetail} {view.analysis_refused}
            </p>
          )}
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">{s.unreadLanded}</p>
      )}
      <DialogFooter>
        <Button variant="ghost" onClick={flow.dismiss}>
          {s.close}
        </Button>
        {id !== null && sheet && (
          <Button
            variant="outline"
            onClick={() => {
              flow.dismiss();
              sheet.open({ kind: "feedback", id });
            }}
          >
            <ExternalLink aria-hidden />
            {s.open(key)}
          </Button>
        )}
      </DialogFooter>
    </>
  );
}

/** The analysis run, followed by its trace as Analyse shows it; the feedback's reading reloads when it ends. */
function AnalysisFollow({ runId, feedbackId }: { runId: number; feedbackId: number | null }) {
  const t = useT();
  const locale = useLocale();
  const queryClient = useQueryClient();
  const trace = useRunTrace(runId, () => {
    for (const key of [["feed"], ["feedback", feedbackId], ["themes"], ["analysis-run"], SAMPLE_KEY]) {
      void queryClient.invalidateQueries({ queryKey: key });
    }
  });
  const summary = summarize(trace.events, ANALYZE_STEPS);
  const a = t.analysisRun;
  const outcome = analysisOutcome(summary, trace.lost, t, locale);
  return (
    <RunPanel
      title={a.title(runId)}
      summary={summary}
      elapsed={trace.elapsed}
      text={progressText(a, (step) => a.steps[step as AnalyzeStep] ?? step, locale)}
      outcome={outcome.tone === "info" ? { ...outcome, text: t.flux.sample.analysisRunning } : outcome}
      technicalDetail={t.common.technicalDetail}
    />
  );
}

// ── Small parts ───────────────────────────────────────────────────────────────────────────────────

const ANY = "__any";
const NONE = "__none";

function Field({ label, children }: { label: string; children: (id: string) => ReactNode }) {
  const id = useId();
  return (
    <div className="flex min-w-0 flex-col gap-1.5">
      <label htmlFor={id} className="text-xs font-medium text-muted-foreground">
        {label}
      </label>
      {children(id)}
    </div>
  );
}

function Choice({
  id,
  value,
  onChange,
  choices,
  placeholder,
  disabled,
}: {
  id: string;
  value: string;
  onChange: (value: string) => void;
  choices: { value: string; label: string }[];
  placeholder?: string;
  disabled?: boolean;
}) {
  return (
    <Select value={value || undefined} onValueChange={onChange} disabled={disabled}>
      <SelectTrigger id={id} className="w-full min-w-0">
        <SelectValue placeholder={placeholder} />
      </SelectTrigger>
      <SelectContent className="z-[80]">
        {choices.map((c) => (
          <SelectItem key={c.value} value={c.value}>
            {c.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

function Toggle({
  id,
  checked,
  onChange,
  label,
  hint,
}: {
  id: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
  label: string;
  hint: string;
}) {
  return (
    <div className="flex items-start gap-2.5">
      <Checkbox id={id} checked={checked} onCheckedChange={(next) => onChange(next === true)} className="mt-0.5" />
      <label htmlFor={id} className="flex flex-col gap-0.5 text-sm">
        {label}
        <span className="text-xs text-muted-foreground">{hint}</span>
      </label>
    </div>
  );
}

/** A small segmented choice (the inbox's quick views' look): one of two or three, as radio buttons. */
function Segmented<T extends string>({
  label,
  value,
  onChange,
  choices,
}: {
  label: string;
  value: T;
  onChange: (value: T) => void;
  choices: { value: T; label: string; icon: ReactNode }[];
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex shrink-0 rounded-lg border bg-muted/60 p-0.5">
      {choices.map((choice) => {
        const on = choice.value === value;
        return (
          <button
            key={choice.value}
            type="button"
            role="radio"
            aria-checked={on}
            onClick={() => onChange(choice.value)}
            className={cn(
              "inline-flex h-7 items-center gap-1.5 rounded-md px-2.5 text-xs font-medium transition-colors [&_svg]:size-3.5",
              on ? "bg-background text-foreground shadow-sm" : "text-muted-foreground hover:text-foreground",
            )}
          >
            {choice.icon}
            {choice.label}
          </button>
        );
      })}
    </div>
  );
}

