"use client";

import { Dices, LoaderCircle, Play } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { READ_ONLY_HOVER } from "@/app/console/_components/can-act";
import { cn } from "@/lib/utils";
import type { BenchMode, ModelOption, NewSessions } from "../api";
import { BENCH } from "../dictionary";
import { setName, type SetQuestion, type SetSummary } from "../sets/api";
import { DESCRIPTION_CHARS, defaultModel, launchBody, MAX_REPEAT, modelLabel, parseModel, type Draft, type Pick } from "./listing";
import { hex, newName, normalised, passes } from "./naming";

const W = BENCH.sessions.launch;
const MODES: BenchMode[] = ["alone", "conversation"];
const SELECT = "h-8 w-full min-w-0 rounded-md border bg-background px-2 text-xs";
const LEGEND = "text-[11px] tracking-wide text-muted-foreground uppercase";

function Row({ label, hint, children }: { label: string; hint?: ReactNode; children: ReactNode }) {
  return (
    <div className="grid gap-1 sm:grid-cols-[7rem_minmax(0,1fr)] sm:items-start sm:gap-3">
      <span className={cn(LEGEND, "sm:pt-2")}>{label}</span>
      <div className="min-w-0 space-y-1">
        {children}
        {hint && <p className="text-[11px] text-muted-foreground">{hint}</p>}
      </div>
    </div>
  );
}

const optionText = (m: ModelOption) => `${modelLabel(m)}${m.default ? W.isDefault : ""}${m.refused ? W.refused(m.refused) : ""}`;

/** What the name field says under it: the passes a repeat makes, how a typed name is saved, or why it is refused. */
function nameHint(name: string, repeat: number): string {
  const found = normalised(name);
  if ("refused" in found) return W.nameRefused[found.refused];
  if (repeat > 1) return W.passes(passes(found.name, repeat));
  return found.name === name ? W.nameHint : W.savedAs(found.name);
}

/** The questions a launch asks: all, the first N, or those ticked (the set's, read by the page). */
function QuestionsPick({ pick, questions, onPick }: { pick: Pick; questions: SetQuestion[] | null; onPick: (pick: Pick) => void }) {
  const total = questions?.length ?? 0;
  const radio = (kind: Pick["kind"], label: ReactNode) => (
    <label className="inline-flex items-center gap-1.5">
      <input
        type="radio"
        name="pick"
        checked={pick.kind === kind}
        onChange={() =>
          onPick(kind === "all" ? { kind } : kind === "first" ? { kind, n: Math.min(5, total || 1) } : { kind, ids: questions?.map((q) => q.id) ?? [] })
        }
        className="accent-foreground"
      />
      {label}
    </label>
  );
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
        {radio("all", W.all(total))}
        {radio(
          "first",
          <>
            {W.first}
            {pick.kind === "first" && (
              <Input
                type="number"
                min={1}
                max={total || undefined}
                value={pick.n}
                aria-label={W.first}
                onChange={(e) => onPick({ kind: "first", n: Math.max(1, Math.trunc(e.target.valueAsNumber) || 1) })}
                className="h-7 w-16 tabular-nums"
              />
            )}
          </>,
        )}
        {radio("some", pick.kind === "some" ? W.picked(pick.ids.length, total) : W.some)}
      </div>
      {questions === null && <p className="text-[11px] text-muted-foreground">{W.loadingQuestions}</p>}
      {pick.kind === "some" && questions && (
        <ul className="max-h-48 space-y-0.5 overflow-y-auto rounded-md border p-2">
          {questions.map((q) => (
            <li key={q.id}>
              <label className="flex items-start gap-2 text-xs">
                <input
                  type="checkbox"
                  checked={pick.ids.includes(q.id)}
                  aria-label={W.pickedLabel(q.id)}
                  onChange={() =>
                    onPick({
                      kind: "some",
                      ids: questions.map((x) => x.id).filter((id) => (id === q.id ? !pick.ids.includes(id) : pick.ids.includes(id))),
                    })
                  }
                  className="mt-0.5 accent-foreground"
                />
                <span className="font-mono text-muted-foreground">{q.id}</span>
                <span lang="fr" className="min-w-0 flex-1 truncate">
                  {q.text}
                </span>
                {q.follows && <span className="text-[11px] text-muted-foreground">{W.follows(q.follows)}</span>}
              </label>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/**
 * The « New session » form: the set, the model (one the bench offers, those that cannot answer greyed with why, the
 * default preselected), the mode, the questions, the repeat, the writes opt-in, the name (drawn from the model, yours
 * to change before launch) and the description. Its values are its own until launch; the page fetches the chosen
 * set's questions (`onSetId`) and sends the body.
 */
export function NewSessionForm({
  sets,
  models,
  initialSet,
  questions,
  canAct,
  pending,
  error,
  onSetId,
  onLaunch,
}: {
  sets: SetSummary[];
  models: ModelOption[];
  initialSet: string | null;
  /** The chosen set's questions; null while they load. */
  questions: SetQuestion[] | null;
  canAct: boolean;
  pending: boolean;
  error: string | null;
  onSetId: (setId: string) => void;
  onLaunch: (body: NewSessions) => void;
}) {
  const firstModel = defaultModel(models) ?? "";
  const startSet = sets.find((s) => s.set === initialSet);
  const [digits, setDigits] = useState(() => hex());
  const [typed, setTyped] = useState<string | null>(null);
  const [d, setD] = useState<Omit<Draft, "name">>({
    setId: startSet?.set ?? "",
    model: firstModel,
    mode: startSet?.thread ? "conversation" : "alone",
    pick: { kind: "all" },
    repeat: 1,
    writes: false,
    description: "",
  });
  const draft: Draft = { ...d, name: typed ?? (d.model ? newName(parseModel(d.model)?.model ?? d.model, digits) : "") };
  const set = (patch: Partial<Omit<Draft, "name">>) => setD((old) => ({ ...old, ...patch }));
  const chosen = sets.find((s) => s.set === d.setId);
  const recorded = Boolean(chosen?.thread);
  const launch = launchBody(draft);
  const nameOk = !("refused" in normalised(draft.name));
  const blocked = !canAct ? BENCH.common.readOnly : "blocked" in launch ? W.blocked[launch.blocked] : null;

  return (
    <form
      className="space-y-3"
      onSubmit={(e) => {
        e.preventDefault();
        if ("body" in launch && canAct && nameOk) onLaunch(launch.body);
      }}
    >
      <Row label={W.set}>
        <select
          aria-label={W.set}
          className={SELECT}
          value={d.setId}
          onChange={(e) => {
            const next = sets.find((s) => s.set === e.target.value);
            set({ setId: e.target.value, pick: { kind: "all" }, writes: false, mode: next?.thread ? "conversation" : d.mode });
            onSetId(e.target.value);
          }}
        >
          <option value="" disabled>
            {W.setPlaceholder}
          </option>
          {sets.map((s) => (
            <option key={s.set} value={s.set}>
              {setName(s)} · {s.set}
            </option>
          ))}
        </select>
      </Row>
      <Row label={W.model} hint={firstModel === "" ? W.noModel : undefined}>
        <select aria-label={W.model} className={cn(SELECT, "font-mono")} value={d.model} onChange={(e) => set({ model: e.target.value })}>
          {models.map((m) => (
            <option key={modelLabel(m)} value={modelLabel(m)} disabled={Boolean(m.refused)}>
              {optionText(m)}
            </option>
          ))}
        </select>
      </Row>
      <Row label={W.mode} hint={recorded ? W.recordedOnly : BENCH.common.modeHint[d.mode]}>
        <div className="flex gap-4 pt-1.5 text-xs">
          {MODES.map((mode) => (
            <label key={mode} className={cn("inline-flex items-center gap-1.5", recorded && mode === "alone" && "opacity-50")}>
              <input
                type="radio"
                name="mode"
                checked={d.mode === mode}
                disabled={recorded && mode === "alone"}
                onChange={() => set({ mode })}
                className="accent-foreground"
              />
              {BENCH.common.mode[mode]}
            </label>
          ))}
        </div>
      </Row>
      <Row label={W.questions}>
        <QuestionsPick pick={d.pick} questions={d.setId ? questions : []} onPick={(pick) => set({ pick })} />
        {(chosen?.writes ?? 0) > 0 && (
          <label className="flex items-start gap-2 pt-1 text-xs" title={W.writesHint}>
            <input type="checkbox" checked={d.writes} onChange={(e) => set({ writes: e.target.checked })} className="mt-0.5 accent-foreground" />
            {W.writes(chosen?.writes ?? 0)}
          </label>
        )}
      </Row>
      <Row label={W.repeat} hint={W.repeatHint}>
        <Input
          type="number"
          min={1}
          max={MAX_REPEAT}
          aria-label={W.repeat}
          value={d.repeat}
          onChange={(e) => set({ repeat: Math.min(Math.max(Math.trunc(e.target.valueAsNumber) || 1, 1), MAX_REPEAT) })}
          className="h-8 w-20 tabular-nums"
        />
      </Row>
      <Row label={W.name} hint={<span className={cn(!nameOk && "text-bad")}>{nameHint(draft.name, d.repeat)}</span>}>
        <span className="flex gap-1">
          <Input
            aria-label={W.name}
            value={draft.name}
            onChange={(e) => setTyped(e.target.value)}
            className="h-8 font-mono text-xs"
          />
          <Button
            type="button"
            variant="outline"
            size="icon-sm"
            title={W.redraw}
            aria-label={W.redraw}
            onClick={() => {
              setDigits(hex());
              setTyped(null);
            }}
          >
            <Dices aria-hidden />
          </Button>
        </span>
      </Row>
      <Row label={W.descriptionLabel}>
        <Textarea
          aria-label={W.descriptionLabel}
          rows={2}
          maxLength={DESCRIPTION_CHARS}
          placeholder={W.descriptionPlaceholder}
          value={d.description}
          onChange={(e) => set({ description: e.target.value })}
          className="min-h-14 text-xs"
        />
      </Row>
      {error && (
        <p role="alert" className="text-xs text-bad">
          {error}
        </p>
      )}
      <div className="flex flex-wrap items-center justify-end gap-3 border-t pt-3">
        {blocked && <p className="mr-auto text-xs text-muted-foreground">{blocked}</p>}
        <Button type="submit" size="sm" disabled={blocked !== null || !nameOk || pending} className={READ_ONLY_HOVER}>
          {pending ? <LoaderCircle className="animate-spin" aria-hidden /> : <Play aria-hidden />} {W.submit(d.repeat)}
        </Button>
      </div>
    </form>
  );
}
