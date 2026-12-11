"use client";

import { useMutation } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { useCanAct } from "@/app/console/_components/can-act";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import {
  CAPABILITIES,
  llmApi,
  QUIRKS,
  type Capability,
  type CatalogModel,
  type EditModel,
  type Quirk,
  type Scope,
} from "./api";
import { parseCount } from "./catalog";
import { ErrorLine, FIELD, SELECT, useRefreshCatalog, WriteButton } from "./parts";
import { COMMON, DEFAULT_HOST_WORDS, MODEL_EDITOR as W, type HostWords } from "./words";

/*
 * A catalog model's settings (`PATCH /console/llm/models/{id}`): its label, limits, capabilities, parameters sent with
 * each call, quirks, prices per million tokens and scope. Code checks the numbers before the API checks them again.
 * The host words whom each scope serves.
 */

const DECIMAL = /^\d+(\.\d+)?$/;
const CURRENCY = /^[A-Z]{3}$/;

function priceText(value: string | number | null): string {
  return value === null ? "" : String(value);
}

export function ModelEditor({
  model: m,
  words = DEFAULT_HOST_WORDS,
  onDone,
}: {
  model: CatalogModel;
  words?: HostWords;
  onDone: () => void;
}) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const [label, setLabel] = useState(m.label);
  const [context, setContext] = useState(m.context === null ? "" : String(m.context));
  const [maxOutput, setMaxOutput] = useState(m.max_output === null ? "" : String(m.max_output));
  const [capabilities, setCapabilities] = useState<ReadonlySet<Capability>>(new Set(m.capabilities));
  const [quirks, setQuirks] = useState<ReadonlySet<Quirk>>(new Set(m.quirks));
  const [priceIn, setPriceIn] = useState(priceText(m.price_in));
  const [priceOut, setPriceOut] = useState(priceText(m.price_out));
  const [currency, setCurrency] = useState(m.currency);
  const [scope, setScope] = useState<Scope>(m.scope);
  const [params, setParams] = useState(Object.keys(m.params).length ? JSON.stringify(m.params, null, 2) : "");

  const ctx = parseCount(context);
  const out = parseCount(maxOutput);
  const parsedParams = readParams(params);
  const problems = [
    ctx !== null && (Number.isNaN(ctx) || ctx < 1) && W.problems.context,
    out !== null && (Number.isNaN(out) || out < 1) && W.problems.maxOutput,
    priceIn.trim() !== "" && !DECIMAL.test(priceIn.trim()) && W.problems.priceIn,
    priceOut.trim() !== "" && !DECIMAL.test(priceOut.trim()) && W.problems.priceOut,
    !CURRENCY.test(currency) && W.problems.currency,
    parsedParams === undefined && W.problems.params,
  ].filter((p): p is string => typeof p === "string");

  const save = useMutation({
    mutationFn: () => {
      const body: EditModel = {
        label: label.trim() || null,
        context: ctx,
        max_output: out,
        capabilities: CAPABILITIES.filter((c) => capabilities.has(c)),
        quirks: QUIRKS.filter((q) => quirks.has(q)),
        price_in: priceIn.trim() || null,
        price_out: priceOut.trim() || null,
        currency,
        scope,
        params: parsedParams ?? {},
      };
      return llmApi.editModel(m.id, body);
    },
    onSuccess: onDone,
    onSettled: refresh,
  });

  return (
    <form
      className="grid gap-x-3 gap-y-2 text-xs md:grid-cols-[8rem_1fr]"
      onSubmit={(e) => {
        e.preventDefault();
        if (problems.length === 0) save.mutate();
      }}
    >
      <Row label={W.label}>
        <Input value={label} maxLength={120} onChange={(e) => setLabel(e.target.value)} placeholder={m.served_id} className={`${FIELD} max-w-72`} />
      </Row>
      <Row label={W.limits}>
        <span className="flex flex-wrap items-center gap-2">
          {W.context}
          <Input inputMode="numeric" value={context} onChange={(e) => setContext(e.target.value)} className={`${FIELD} w-24`} />
          {W.maxOutput}
          <Input inputMode="numeric" value={maxOutput} onChange={(e) => setMaxOutput(e.target.value)} className={`${FIELD} w-24`} />
          {W.tokens}
        </span>
      </Row>
      <Row label={W.capabilities}>
        <Checks all={CAPABILITIES} picked={capabilities} onChange={setCapabilities} name={(c) => c.replace("_", " ")} />
      </Row>
      <Row label={W.quirks}>
        <Checks all={QUIRKS} picked={quirks} onChange={setQuirks} name={(q) => `${q.replace("_", " ")}: ${W.quirkHelp[q]}`} />
      </Row>
      <Row label={W.price}>
        <span className="flex flex-wrap items-center gap-2">
          {W.in}
          <Input inputMode="decimal" value={priceIn} onChange={(e) => setPriceIn(e.target.value)} className={`${FIELD} w-20`} />
          {W.out}
          <Input inputMode="decimal" value={priceOut} onChange={(e) => setPriceOut(e.target.value)} className={`${FIELD} w-20`} />
          <Input value={currency} maxLength={3} onChange={(e) => setCurrency(e.target.value.toUpperCase())} className={`${FIELD} w-14 font-mono`} aria-label={W.currency} />
        </span>
      </Row>
      <Row label={W.scope}>
        <select className={`${SELECT} w-fit`} value={scope} onChange={(e) => setScope(e.target.value as Scope)}>
          <option value="product">{words.scopes.product}</option>
          <option value="lab">{words.scopes.lab}</option>
        </select>
      </Row>
      <Row label={W.params}>
        <Textarea
          value={params}
          onChange={(e) => setParams(e.target.value)}
          placeholder='{"temperature": 0.2}'
          spellCheck={false}
          className="min-h-12 font-mono text-xs md:text-xs"
        />
      </Row>
      <div className="space-y-1 md:col-start-2">
        {problems.map((p) => (
          <p key={p} className="text-[11px] text-bad">
            {p}
          </p>
        ))}
        <div className="flex flex-wrap gap-2">
          <WriteButton canAct={canAct} type="submit" variant="default" disabled={problems.length > 0 || save.isPending}>
            {save.isPending ? COMMON.saving : COMMON.save}
          </WriteButton>
          <Button size="sm" variant="ghost" type="button" onClick={onDone}>
            {COMMON.cancel}
          </Button>
        </div>
        <ErrorLine error={save.error} />
      </div>
    </form>
  );
}

/** The parameters typed as JSON: an object, `{}` when empty, undefined when it is not one. */
function readParams(text: string): Record<string, unknown> | undefined {
  if (text.trim() === "") return {};
  try {
    const value: unknown = JSON.parse(text);
    return typeof value === "object" && value !== null && !Array.isArray(value) ? (value as Record<string, unknown>) : undefined;
  } catch {
    return undefined;
  }
}

function Checks<T extends string>({
  all,
  picked,
  onChange,
  name,
}: {
  all: readonly T[];
  picked: ReadonlySet<T>;
  onChange: (next: ReadonlySet<T>) => void;
  name: (value: T) => string;
}) {
  return (
    <span className="flex flex-wrap gap-x-3 gap-y-1">
      {all.map((value) => (
        <label key={value} className="flex items-center gap-1.5">
          <input
            type="checkbox"
            className="accent-foreground"
            checked={picked.has(value)}
            onChange={() => {
              const next = new Set(picked);
              if (!next.delete(value)) next.add(value);
              onChange(next);
            }}
          />
          {name(value)}
        </label>
      ))}
    </span>
  );
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <>
      <span className="pt-1.5 text-muted-foreground">{label}</span>
      <div className="min-w-0">{children}</div>
    </>
  );
}
