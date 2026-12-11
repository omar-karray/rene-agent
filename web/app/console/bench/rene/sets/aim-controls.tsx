"use client";

import { X } from "lucide-react";
import { useRef, useState, type ReactNode } from "react";
import { MentionList, useMentionPicker } from "@/app/(produit)/_components/chat/mention-picker";
import { ObjectKey } from "@/components/object-key";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { parseKey } from "@/lib/keys";
import { cn } from "@/lib/utils";
import type { Category, CategoryOption, GroupOption, Layer, LayerOption, ToolOption } from "./api";
import { countOf, dealCounts, noCounts, sameCounts, SLIDER_MAX, toggled } from "./aim";
import { RENE_SETS } from "./words";
import { ActionHint } from "@/components/bench/action-hint";

/*
 * The four ways René's generator aims a set; they intersect. Categories: the golden sets' areas as chips (« All » by
 * default; picked, a layer none of them serves is held at 0). Layers: one slider each, with « Auto » presets in the
 * eval's own mix and « None »; the follow-ups have their own slider. Tools: René's tools by group (none ticked: all
 * but the opt-in ones). Subjects: objects picked with the chat's own `@` picker. Code-made and neutral: nothing here
 * is written by a model.
 */

const W = RENE_SETS.generator;
const SECTION = "min-w-0 space-y-2";
const LEGEND = "flex w-full items-center gap-2 text-[11px] tracking-wide text-muted-foreground uppercase";
const CHIP =
  "rounded-md border px-1.5 py-0.5 text-[11px] text-muted-foreground hover:bg-muted aria-pressed:border-foreground/40 aria-pressed:bg-muted aria-pressed:text-foreground disabled:cursor-not-allowed disabled:opacity-50";
const PRESET = "rounded-md border px-1.5 py-0.5 text-[11px] tabular-nums";

/** A labelled field, its hint under it (the console's generator forms' look). */
export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="flex min-w-0 flex-col gap-1">
      <span className="text-[11px] tracking-wide text-muted-foreground uppercase">{label}</span>
      {children}
      {hint && <span className="text-[11px] text-muted-foreground">{hint}</span>}
    </label>
  );
}

function Clear({ text, onClear }: { text: string; onClear: () => void }) {
  return (
    <button type="button" className="underline-offset-2 hover:underline" onClick={onClear}>
      {text}
    </button>
  );
}

function Slider({ label, help, value, max, disabled = false, onChange }: {
  label: string;
  help: string;
  value: number;
  max: number;
  disabled?: boolean;
  onChange: (v: number) => void;
}) {
  return (
    <label className={cn("grid grid-cols-[minmax(0,1fr)_7rem_1.5rem] items-center gap-x-3 gap-y-0.5", disabled && "opacity-50")}>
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
        disabled={disabled}
        onChange={(e) => onChange(Number(e.target.value))}
        className="accent-foreground disabled:cursor-not-allowed"
        aria-label={label}
      />
      <span className={cn("text-right text-xs tabular-nums", value === 0 && "text-muted-foreground")}>{value}</span>
    </label>
  );
}

/** One slider per layer, the « Auto » and « None » presets, the follow-ups slider and the live total. */
export function LayerSliders({
  layers,
  served,
  counts,
  followUps,
  maxFollowUps,
  maxTotal,
  sameObjectFollowUps,
  onCounts,
  onFollowUps,
}: {
  layers: LayerOption[];
  /** The layers the picked categories serve; null: all. The others stay at 0, their sliders disabled. */
  served: Set<Layer> | null;
  counts: Record<Layer, number>;
  followUps: number;
  maxFollowUps: number;
  maxTotal: number;
  /** Follow-ups may ask another thing about the same object (conversation picked, or no category picked). */
  sameObjectFollowUps: boolean;
  onCounts: (counts: Record<Layer, number>) => void;
  onFollowUps: (n: number) => void;
}) {
  const open = layers.filter((l) => served === null || served.has(l.id));
  const auto = Object.fromEntries(open.map((l) => [l.id, l.auto])) as Record<Layer, number>;
  const full = open.reduce((a, l) => a + l.auto, 0);
  const presets = [...new Set([10, 20, full])].filter((n) => n <= full);
  const total = countOf(counts);
  const over = total + followUps > maxTotal;
  const none = noCounts(layers);
  const empty = total === 0 && followUps === 0;
  return (
    <fieldset className={SECTION}>
      <legend className={LEGEND}>
        {W.layers.legend}
        <span className="ml-auto inline-flex items-center gap-1 normal-case">
          <span className="tracking-normal">{W.layers.auto}</span>
          {presets.map((n) => {
            const preset = { ...none, ...dealCounts(auto, n) };
            const on = sameCounts(counts, preset);
            return (
              <ActionHint key={n} hint={open.map((l) => `${l.label} ${preset[l.id]}`).join(" · ")}>
                <button
                  type="button"
                  aria-pressed={on}
                  onClick={() => onCounts(preset)}
                  className={cn(PRESET, on ? "bg-muted font-medium text-foreground" : "hover:bg-muted/60")}
                >
                  {n === full ? W.layers.full(served !== null, n) : n}
                </button>
              </ActionHint>
            );
          })}
          <span aria-hidden className="text-muted-foreground/60">
            ·
          </span>
          <ActionHint hint={W.layers.noneHint}>
            <button
              type="button"
              aria-pressed={empty}
              onClick={() => {
                onCounts(none);
                onFollowUps(0);
              }}
              className={cn(PRESET, empty ? "bg-muted font-medium text-foreground" : "hover:bg-muted/60")}
            >
              {W.layers.none}
            </button>
          </ActionHint>
        </span>
      </legend>
      <div className="space-y-2">
        {layers.map((l) => {
          const off = served !== null && !served.has(l.id);
          return (
            <Slider
              key={l.id}
              label={l.label}
              help={off ? W.layers.held : l.help}
              value={off ? 0 : (counts[l.id] ?? 0)}
              max={SLIDER_MAX}
              disabled={off}
              onChange={(v) => onCounts({ ...counts, [l.id]: v })}
            />
          );
        })}
      </div>
      <div className="border-t pt-2">
        <Slider
          label={W.layers.followUps}
          help={sameObjectFollowUps ? W.layers.followUpsHint : W.layers.followUpsOther}
          value={followUps}
          max={maxFollowUps}
          onChange={onFollowUps}
        />
      </div>
      <p className={cn("text-xs tabular-nums", over || total === 0 ? "text-bad" : "text-muted-foreground")} aria-live="polite">
        {W.layers.total(total + followUps, total, followUps)}
        {over && W.layers.over(maxTotal)}
        {total === 0 && W.layers.empty}
      </p>
    </fieldset>
  );
}

/** The golden sets' areas as toggle chips; « All » (none picked) deals every question. */
export function CategoryFilter({
  categories,
  value,
  onChange,
}: {
  categories: CategoryOption[];
  value: Category[] | null;
  onChange: (categories: Category[] | null) => void;
}) {
  const picked = new Set(value ?? []);
  const order = categories.map((c) => c.id);
  return (
    <fieldset className={SECTION}>
      <legend className={LEGEND}>
        {W.categories.legend}
        <span className="ml-auto normal-case tracking-normal">
          {value === null ? W.categories.all : <Clear text={W.categories.picked(picked.size)} onClear={() => onChange(null)} />}
        </span>
      </legend>
      <div className="flex flex-wrap gap-1">
        <button type="button" aria-pressed={value === null} onClick={() => onChange(null)} className={CHIP}>
          {W.categories.allChip}
        </button>
        {categories.map((c) => (
          <ActionHint key={c.id} hint={[c.help, c.available ? null : W.categories.unavailable(c.why), c.golden_only ? W.categories.goldenOnly(c.golden_only) : null]
              .filter(Boolean)
              .join(" ")} wrap>
            <button
              type="button"
              aria-pressed={picked.has(c.id)}
              disabled={!c.available}
              onClick={() => onChange(toggled(value, c.id, order))}
              className={CHIP}
            >
              {c.label}
            </button>
          </ActionHint>
        ))}
      </div>
      <p className="text-[11px] text-muted-foreground">{W.categories.help}</p>
    </fieldset>
  );
}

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
  const order = tools.map((t) => t.name);
  return (
    <fieldset className={SECTION}>
      <legend className={LEGEND}>
        {W.tools.legend}
        <span className="ml-auto normal-case tracking-normal">
          {value === null ? W.tools.all : <Clear text={W.tools.ticked(ticked.size)} onClear={() => onChange(null)} />}
        </span>
      </legend>
      <ul className="space-y-1.5">
        {groups.map((g) => (
          <li key={g.id} className="grid grid-cols-[8rem_minmax(0,1fr)] gap-x-3">
            <ActionHint hint={g.help}>
              <span className="text-xs font-medium">
                {g.label}
              </span>
            </ActionHint>
            <span className="flex flex-wrap gap-1">
              {tools
                .filter((t) => t.group === g.id)
                .map((t) => (
                  <ActionHint key={t.name} hint={`${t.name}: ${W.tools.setTitle(t.sets)}${t.opt_in ? W.tools.optIn : ""}`}>
                    <button
                      type="button"
                      aria-pressed={ticked.has(t.name)}
                      onClick={() => onChange(toggled(value, t.name, order))}
                      className={cn(CHIP, "inline-flex items-center gap-1 font-mono")}
                    >
                      {t.name}
                      <span className="font-sans text-[10px] text-muted-foreground/80">{W.tools.setBadge(t.sets)}</span>
                    </button>
                  </ActionHint>
                ))}
            </span>
          </li>
        ))}
      </ul>
      <p className="text-[11px] text-muted-foreground">{W.tools.help}</p>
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
        {W.subjects.legend}
        <span className="ml-auto normal-case tracking-normal">{value.length === 0 ? W.subjects.codePicks : W.subjects.count(value.length, max)}</span>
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
          aria-label={W.subjects.label}
          placeholder={full ? W.subjects.full(max) : W.subjects.placeholder}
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
                <button
                  type="button"
                  aria-label={W.subjects.remove(key)}
                  onClick={() => onChange(value.filter((k) => k !== key))}
                  className="text-muted-foreground hover:text-foreground"
                >
                  <X className="size-3" aria-hidden />
                </button>
              </li>
            );
          })}
        </ul>
      )}
      <p className="text-[11px] text-muted-foreground">{W.subjects.help}</p>
    </fieldset>
  );
}
