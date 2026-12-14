"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { CAPABILITIES, llmApi, type Capability, type CatalogModel, type EditModel, type Quirk, type Scope } from "./api";
import { parseCount } from "./catalog";
import { CheckRow, Field, FieldSet, INPUT, Select, TEXTAREA } from "./fields";
import { ModalFrame, ModalShell } from "./modal";
import { LLM_KEYS, useRefreshCatalog } from "./parts";
import { quirkRows, windowSource, type QuirkRow } from "./views";
import { COMMON, DEFAULT_HOST_WORDS, MARKS, MODEL_EDITOR as W, MODELS, PROVIDER_FORM, type HostWords } from "./words";

/*
 * « Edit » of a catalog model (`PATCH /console/llm/models/{id}`), an `md` modal of the console's standard: its label,
 * limits, capabilities, quirks, price per million tokens, scope, the parameters sent with each call, and whether it
 * may run. Code checks each number under its field before the API checks it again; « Save model » waits while nothing
 * changed. Under the window, where it comes from (the provider's reading or the PO's own); the quirk boxes and their
 * help are the API registry's (`GET /console/llm/quirks`), the model's own shown until the list loads. The host words
 * whom each scope serves.
 */

const DECIMAL = /^\d+(\.\d+)?$/;
const CURRENCY = /^[A-Z]{3}$/;

export function ModelEditModal({
  model,
  open,
  onOpenChange,
  words = DEFAULT_HOST_WORDS,
}: {
  /** The model edited; kept by the host while the modal closes. */
  model: CatalogModel | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  words?: HostWords;
}) {
  return (
    <ModalShell open={open} onOpenChange={onOpenChange} size="md">
      {model && <ModelEditor key={model.id} model={model} words={words} onDone={() => onOpenChange(false)} />}
    </ModalShell>
  );
}

const text = (value: string | number | null) => (value === null ? "" : String(value));

/** The parameters typed as JSON: an object, `{}` when empty, undefined when it is not one. */
function readParams(value: string): Record<string, unknown> | undefined {
  if (value.trim() === "") return {};
  try {
    const parsed: unknown = JSON.parse(value);
    return typeof parsed === "object" && parsed !== null && !Array.isArray(parsed) ? (parsed as Record<string, unknown>) : undefined;
  } catch {
    return undefined;
  }
}

/** The editor's frame, inside the host's open modal. Exported for the render test (a closed modal draws nothing). */
export function ModelEditor({ model: m, words, onDone }: { model: CatalogModel; words: HostWords; onDone: () => void }) {
  const refresh = useRefreshCatalog();
  const [label, setLabel] = useState(m.label);
  const [context, setContext] = useState(text(m.context));
  const [maxOutput, setMaxOutput] = useState(text(m.max_output));
  const [capabilities, setCapabilities] = useState<ReadonlySet<Capability>>(new Set(m.capabilities));
  const [quirks, setQuirks] = useState<ReadonlySet<Quirk>>(new Set(m.quirks));
  const [priceIn, setPriceIn] = useState(text(m.price_in));
  const [priceOut, setPriceOut] = useState(text(m.price_out));
  const [currency, setCurrency] = useState(m.currency);
  const [scope, setScope] = useState<Scope>(m.scope);
  const [params, setParams] = useState(Object.keys(m.params).length ? JSON.stringify(m.params, null, 2) : "");
  const [enabled, setEnabled] = useState(m.enabled);

  const known = useQuery({ queryKey: LLM_KEYS.quirks, queryFn: llmApi.quirks, staleTime: Infinity });
  const quirkBoxes = quirkRows(known.data, m.quirks);
  // the quirks sent in the boxes' order, so a list loaded mid-edit changes no comparison
  const ordered = (has: (quirk: Quirk) => boolean) => quirkBoxes.map((q) => q.name).filter(has);
  const ctx = parseCount(context);
  const out = parseCount(maxOutput);
  const parsedParams = readParams(params);
  const why = {
    context: ctx !== null && (Number.isNaN(ctx) || ctx < 1) ? W.problems.count : null,
    maxOutput: out !== null && (Number.isNaN(out) || out < 1) ? W.problems.count : null,
    priceIn: priceIn.trim() !== "" && !DECIMAL.test(priceIn.trim()) ? W.problems.price : null,
    priceOut: priceOut.trim() !== "" && !DECIMAL.test(priceOut.trim()) ? W.problems.price : null,
    currency: CURRENCY.test(currency) ? null : W.problems.currency,
    params: parsedParams === undefined ? W.problems.params : null,
  };
  const wrong = Object.values(why).some(Boolean);

  const body: EditModel = {
    label: label.trim() || null,
    context: ctx,
    max_output: out,
    capabilities: CAPABILITIES.filter((c) => capabilities.has(c)),
    quirks: ordered((q) => quirks.has(q)),
    price_in: priceIn.trim() || null,
    price_out: priceOut.trim() || null,
    currency,
    scope,
    params: parsedParams ?? {},
    enabled,
  };
  const before: EditModel = {
    label: m.label || null,
    context: m.context,
    max_output: m.max_output,
    capabilities: CAPABILITIES.filter((c) => m.capabilities.includes(c)),
    quirks: ordered((q) => m.quirks.includes(q)),
    price_in: text(m.price_in) || null,
    price_out: text(m.price_out) || null,
    currency: m.currency,
    scope: m.scope,
    params: m.params,
    enabled: m.enabled,
  };
  const changed = JSON.stringify(body) !== JSON.stringify(before);

  const save = useMutation({
    mutationFn: () => llmApi.editModel(m.id, body),
    onSuccess: onDone,
    onSettled: refresh,
  });

  const flip = <T,>(set: ReadonlySet<T>, value: T) => {
    const next = new Set(set);
    if (!next.delete(value)) next.add(value);
    return next;
  };

  return (
    <ModalFrame
      title={MODELS.editTitle(m.id)}
      lead={MODELS.editLead}
      onClose={onDone}
      error={save.error}
      bodyClassName="space-y-5"
      primary={{
        label: MODELS.save,
        pendingLabel: COMMON.saving,
        pending: save.isPending,
        blocked: wrong ? PROVIDER_FORM.fixFields : changed ? null : PROVIDER_FORM.nothingChanged,
        onSubmit: () => save.mutate(),
      }}
    >
      <Field label={W.label}>
        {(control) => (
          <Input {...control} value={label} maxLength={120} onChange={(e) => setLabel(e.target.value)} placeholder={m.served_id} className={INPUT} />
        )}
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={W.context} hint={W.window[windowSource(m, Number.isNaN(ctx) ? undefined : ctx)]} error={why.context}>
          {(control) => <Input {...control} inputMode="numeric" value={context} onChange={(e) => setContext(e.target.value)} className={INPUT} />}
        </Field>
        <Field label={W.maxOutput} hint={W.tokensHint} error={why.maxOutput}>
          {(control) => <Input {...control} inputMode="numeric" value={maxOutput} onChange={(e) => setMaxOutput(e.target.value)} className={INPUT} />}
        </Field>
      </div>
      <FieldSet label={W.capabilities}>
        <div className="grid gap-0.5 sm:grid-cols-2">
          {CAPABILITIES.map((c) => (
            <CheckRow key={c} checked={capabilities.has(c)} onChange={() => setCapabilities((s) => flip(s, c))}>
              {MARKS.capability[c]}
            </CheckRow>
          ))}
        </div>
      </FieldSet>
      <QuirkBoxes
        rows={quirkBoxes}
        checked={quirks}
        state={known.data ? "listed" : known.error ? "unread" : "reading"}
        onFlip={(q) => setQuirks((s) => flip(s, q))}
      />
      <div className="grid gap-4 sm:grid-cols-[1fr_1fr_6rem]">
        <Field label={W.priceIn} hint={W.priceHint} error={why.priceIn}>
          {(control) => <Input {...control} inputMode="decimal" value={priceIn} onChange={(e) => setPriceIn(e.target.value)} className={INPUT} />}
        </Field>
        <Field label={W.priceOut} hint={W.priceHint} error={why.priceOut}>
          {(control) => <Input {...control} inputMode="decimal" value={priceOut} onChange={(e) => setPriceOut(e.target.value)} className={INPUT} />}
        </Field>
        <Field label={W.currency} error={why.currency}>
          {(control) => (
            <Input
              {...control}
              value={currency}
              maxLength={3}
              onChange={(e) => setCurrency(e.target.value.toUpperCase())}
              className={cn(INPUT, "font-mono")}
            />
          )}
        </Field>
      </div>
      <Field label={W.scope} hint={words.scopeHelp}>
        {(control) => (
          <Select {...control} value={scope} onChange={(e) => setScope(e.target.value as Scope)}>
            <option value="product">{words.scopes.product}</option>
            <option value="lab">{words.scopes.lab}</option>
          </Select>
        )}
      </Field>
      <Field label={W.params} hint={W.paramsHint} error={why.params}>
        {(control) => (
          <textarea
            {...control}
            value={params}
            onChange={(e) => setParams(e.target.value)}
            placeholder='{"temperature": 0.2}'
            spellCheck={false}
            className={TEXTAREA}
          />
        )}
      </Field>
      <CheckRow checked={enabled} onChange={() => setEnabled((v) => !v)} className="-mx-2.5 w-auto">
        <span className="font-medium">{W.enabled}</span> <span className="text-muted-foreground">{W.enabledLine}</span>
      </CheckRow>
    </ModalFrame>
  );
}

/** The quirk boxes: the registry's with their help, then the model's own the list does not hold; a line while it loads. */
export function QuirkBoxes({
  rows,
  checked,
  state,
  onFlip,
}: {
  rows: readonly QuirkRow[];
  checked: ReadonlySet<Quirk>;
  state: "listed" | "reading" | "unread";
  onFlip: (quirk: Quirk) => void;
}) {
  const note = state === "reading" ? W.quirksReading : state === "unread" ? W.quirksUnread : undefined;
  return (
    <FieldSet label={W.quirks} hint={note}>
      {rows.map((q) => (
        <CheckRow key={q.name} checked={checked.has(q.name)} onChange={() => onFlip(q.name)} data-quirk={q.name}>
          <span className="font-mono text-xs">{q.name}</span>
          {q.help && <span className="text-muted-foreground"> {q.help}</span>}
        </CheckRow>
      ))}
    </FieldSet>
  );
}
