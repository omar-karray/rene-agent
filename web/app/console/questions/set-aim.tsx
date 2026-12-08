"use client";

import { X } from "lucide-react";
import { useRef, useState } from "react";
import { MentionList, useMentionPicker } from "@/app/(produit)/_components/chat/mention-picker";
import { ObjectKey } from "@/components/object-key";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { parseKey } from "@/lib/keys";
import { cn } from "@/lib/utils";
import type { GroupOption, Layer, LayerOption, ToolGroup, ToolOption } from "./api";

/*
 * The three ways the generator card aims a set (lane F); they intersect.
 * - Layers: one slider per layer of the eval, with what its questions test; « Auto » presets set them to the eval's own
 *   mix (shown on the buttons), moving a slider is custom. Follow-ups, conversation only, have their own slider.
 * - Tools: René's tools as his live sets bind them (`GET …/options`), grouped by what they do; none ticked is every
 *   tool but the opt-in ones (draft_story starts a real draft).
 * - Subjects: objects picked with the chat's own `@` picker (`GET /assistant/refs`); the questions are about them.
 * Code-made and neutral: nothing here is written by a model.
 */

export const SLIDER_MAX = 10; // per layer

/** `n` questions in proportion to the eval's mix, by largest remainder (as the API deals weights). */
export function dealCounts(auto: Record<Layer, number>, n: number): Record<Layer, number> {
  const entries = Object.entries(auto) as [Layer, number][];
  const total = entries.reduce((a, [, w]) => a + w, 0);
  const shares = entries.map(([k, w]) => [k, (n * w) / total] as const);
  const counts = Object.fromEntries(shares.map(([k, s]) => [k, Math.floor(s)])) as Record<Layer, number>;
  const left = n - Object.values(counts).reduce((a, b) => a + b, 0);
  [...shares]
    .sort((a, b) => b[1] - Math.floor(b[1]) - (a[1] - Math.floor(a[1])))
    .slice(0, left)
    .forEach(([k]) => (counts[k] += 1));
  return counts;
}

const sameCounts = (a: Record<Layer, number>, b: Record<Layer, number>) => (Object.keys(b) as Layer[]).every((k) => (a[k] ?? 0) === b[k]);

const SECTION = "min-w-0 space-y-2";
const LEGEND = "flex w-full items-center gap-2 text-[11px] tracking-wide text-muted-foreground uppercase";

function Slider({ label, help, value, max, onChange }: { label: string; help: string; value: number; max: number; onChange: (v: number) => void }) {
  return (
    <label className="grid grid-cols-[minmax(0,1fr)_7rem_1.5rem] items-center gap-x-3 gap-y-0.5">
      <span className="min-w-0">
        <span className="block text-xs font-medium">{label}</span>
        <span className="block text-[11px] leading-snug text-muted-foreground">{help}</span>
      </span>
      <input
        type="range"
        min={0}
        max={max}
        step={1}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="accent-foreground"
        aria-label={label}
      />
      <span className={cn("text-right text-xs tabular-nums", value === 0 && "text-muted-foreground")}>{value}</span>
    </label>
  );
}

/** One slider per layer, the « Auto » presets, the follow-ups slider and the live total. */
export function LayerSliders({
  layers,
  counts,
  followUps,
  maxFollowUps,
  maxTotal,
  onCounts,
  onFollowUps,
}: {
  layers: LayerOption[];
  counts: Record<Layer, number>;
  followUps: number;
  maxFollowUps: number;
  maxTotal: number;
  onCounts: (counts: Record<Layer, number>) => void;
  onFollowUps: (n: number) => void;
}) {
  const auto = Object.fromEntries(layers.map((l) => [l.id, l.auto])) as Record<Layer, number>;
  const full = layers.reduce((a, l) => a + l.auto, 0);
  const presets = [...new Set([10, 20, full])].filter((n) => n <= full);
  const total = Object.values(counts).reduce((a, b) => a + b, 0);
  const over = total + followUps > maxTotal;
  return (
    <fieldset className={SECTION}>
      <legend className={LEGEND}>
        Layers
        <span className="ml-auto inline-flex items-center gap-1 normal-case">
          <span className="tracking-normal">Auto, the eval&apos;s mix:</span>
          {presets.map((n) => {
            const preset = dealCounts(auto, n);
            const on = sameCounts(counts, preset);
            return (
              <button
                key={n}
                type="button"
                aria-pressed={on}
                title={layers.map((l) => `${l.label} ${preset[l.id]}`).join(" · ")}
                onClick={() => onCounts(preset)}
                className={cn("rounded-md border px-1.5 py-0.5 text-[11px] tabular-nums", on ? "bg-muted font-medium text-foreground" : "hover:bg-muted/60")}
              >
                {n === full ? `${n} (as the eval)` : n}
              </button>
            );
          })}
        </span>
      </legend>
      <div className="space-y-2">
        {layers.map((l) => (
          <Slider key={l.id} label={l.label} help={l.help} value={counts[l.id] ?? 0} max={SLIDER_MAX} onChange={(v) => onCounts({ ...counts, [l.id]: v })} />
        ))}
      </div>
      <div className="border-t pt-2">
        <Slider
          label="Follow-ups (conversation)"
          help="Asked right after another question, in the same thread: « et ses retours ? », « et REQ-12 ? ». Only meaningful in conversation mode; the eval skips them."
          value={followUps}
          max={maxFollowUps}
          onChange={onFollowUps}
        />
      </div>
      <p className={cn("text-xs tabular-nums", over || total === 0 ? "text-bad" : "text-muted-foreground")} aria-live="polite">
        {total + followUps} question{total + followUps === 1 ? "" : "s"}
        {followUps > 0 && ` (${total} + ${followUps} follow-up${followUps === 1 ? "" : "s"})`}
        {over && ` · at most ${maxTotal}`}
        {total === 0 && " · move one layer above 0"}
      </p>
    </fieldset>
  );
}

const SET_BADGE: Record<string, string> = { classic: "classic", six: "six", both: "both sets" };

/** René's tools by group, each a toggle; none ticked: every tool but the opt-in ones. */
export function ToolFilter({
  tools,
  groups,
  value,
  onChange,
}: {
  tools: ToolOption[];
  groups: GroupOption[];
  value: string[] | null;
  onChange: (tools: string[] | null) => void;
}) {
  const ticked = new Set(value ?? []);
  const toggle = (name: string) => {
    const next = new Set(ticked);
    if (next.has(name)) next.delete(name);
    else next.add(name);
    onChange(next.size ? [...next] : null);
  };
  const byGroup = (g: ToolGroup) => tools.filter((t) => t.group === g);
  return (
    <fieldset className={SECTION}>
      <legend className={LEGEND}>
        Tools to test
        <span className="ml-auto normal-case tracking-normal">
          {value === null ? (
            "all (draft_story only when ticked)"
          ) : (
            <button type="button" className="underline-offset-2 hover:underline" onClick={() => onChange(null)}>
              {ticked.size} ticked · clear
            </button>
          )}
        </span>
      </legend>
      <ul className="space-y-1.5">
        {groups.map((g) => (
          <li key={g.id} className="grid grid-cols-[8rem_minmax(0,1fr)] gap-x-3">
            <span className="text-xs font-medium" title={g.help}>
              {g.label}
            </span>
            <span className="flex flex-wrap gap-1">
              {byGroup(g.id).map((t) => {
                const sets = t.sets.length > 1 ? "both" : t.sets[0];
                return (
                  <button
                    key={t.name}
                    type="button"
                    aria-pressed={ticked.has(t.name)}
                    title={`${t.name}: ${SET_BADGE[sets]}${t.opt_in ? " · opt-in, starts a real draft" : ""}`}
                    onClick={() => toggle(t.name)}
                    className="inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 font-mono text-[11px] text-muted-foreground hover:bg-muted aria-pressed:border-foreground/40 aria-pressed:bg-muted aria-pressed:text-foreground"
                  >
                    {t.name}
                    <span className="font-sans text-[10px] text-muted-foreground/80">{sets === "both" ? "·2" : sets === "six" ? "·6" : ""}</span>
                  </button>
                );
              })}
            </span>
          </li>
        ))}
      </ul>
      <p className="text-[11px] text-muted-foreground">·6: the six tools only · ·2: in both sets · plain: classic only. A question is kept when one of its tools, in either set, is ticked.</p>
    </fieldset>
  );
}

/** Objects picked with the chat's `@` picker: their keys, as chips. */
export function SubjectPicker({ value, max, onChange }: { value: string[]; max: number; onChange: (keys: string[]) => void }) {
  const [text, setText] = useState("");
  const input = useRef<HTMLTextAreaElement>(null);
  const picker = useMentionPicker(text, setText, input, (option) => {
    if (!value.includes(option.ref) && value.length < max) onChange([...value, option.ref]);
    setText("");
  });
  const full = value.length >= max;
  return (
    <fieldset className={SECTION}>
      <legend className={LEGEND}>
        Subjects
        <span className="ml-auto normal-case tracking-normal">{value.length === 0 ? "code picks" : `${value.length}/${max}`}</span>
      </legend>
      <div className="relative">
        <textarea
          ref={input}
          rows={1}
          value={text}
          disabled={full}
          onChange={(e) => {
            setText(e.target.value);
            picker.track(e.currentTarget);
          }}
          onSelect={(e) => picker.track(e.currentTarget)}
          onBlur={picker.leave}
          onKeyDown={(e) => {
            if (picker.onKeyDown(e)) return;
            if (e.key === "Enter") e.preventDefault(); // one line: Enter never submits the form from here
          }}
          role="combobox"
          aria-expanded={picker.open}
          aria-controls={picker.open ? picker.listId : undefined}
          aria-activedescendant={picker.activeId}
          aria-label="Pick an object with @"
          placeholder={full ? `At most ${max} objects` : "Type @ to pick a request, theme, feedback, story or account"}
          className="h-8 w-full resize-none rounded-md border bg-background px-2 py-1.5 text-xs outline-none placeholder:text-muted-foreground focus-visible:ring-2 focus-visible:ring-ring/50"
        />
        <MentionList picker={picker} t={DICTIONARIES.en} placement="below" />
      </div>
      {value.length > 0 && (
        <ul className="flex flex-wrap gap-1">
          {value.map((key) => {
            const parsed = parseKey(key);
            return (
              <li key={key} className="inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-[11px]">
                {parsed ? <ObjectKey type={parsed.type} label={key} /> : <span className="font-mono">{key}</span>}
                <button type="button" aria-label={`Remove ${key}`} onClick={() => onChange(value.filter((k) => k !== key))} className="text-muted-foreground hover:text-foreground">
                  <X className="size-3" aria-hidden />
                </button>
              </li>
            );
          })}
        </ul>
      )}
      <p className="text-[11px] text-muted-foreground">The questions are about these objects (follow-ups included); a layer with no question about them says so.</p>
    </fieldset>
  );
}
