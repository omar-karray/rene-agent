"use client";

import { Search, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { BENCH } from "../dictionary";
import { setName, type SetSummary } from "../sets/api";

const W = BENCH.sessions.filters;
const SELECT = "h-8 max-w-64 min-w-0 rounded-md border bg-background px-2 text-xs";

/** What the table is filtered on: a set, a model (`provider:model`), words in a name or a description. */
export type SessionsFilter = { setId: string; model: string; text: string };
export const NO_FILTER: SessionsFilter = { setId: "", model: "", text: "" };

/** The table's filters, on one line. Pure: the page holds the values and reads the API with them. */
export function SessionsFilters({
  sets,
  models,
  value,
  onChange,
}: {
  sets: SetSummary[];
  models: string[];
  value: SessionsFilter;
  onChange: (next: SessionsFilter) => void;
}) {
  const set = (patch: Partial<SessionsFilter>) => onChange({ ...value, ...patch });
  const any = value.setId !== "" || value.model !== "" || value.text !== "";
  return (
    <div role="search" aria-label={W.label} className="flex flex-wrap items-center gap-2">
      <select aria-label={W.set} className={SELECT} value={value.setId} onChange={(e) => set({ setId: e.target.value })}>
        <option value="">{W.allSets}</option>
        {sets.map((s) => (
          <option key={s.set} value={s.set}>
            {setName(s)}
          </option>
        ))}
      </select>
      <select aria-label={W.model} className={`${SELECT} font-mono`} value={value.model} onChange={(e) => set({ model: e.target.value })}>
        <option value="">{W.allModels}</option>
        {models.map((m) => (
          <option key={m} value={m}>
            {m}
          </option>
        ))}
      </select>
      <span className="relative min-w-48 flex-1 sm:max-w-72">
        <Search aria-hidden className="pointer-events-none absolute top-1/2 left-2 size-3.5 -translate-y-1/2 text-muted-foreground" />
        <Input
          type="search"
          aria-label={W.text}
          placeholder={W.textPlaceholder}
          value={value.text}
          onChange={(e) => set({ text: e.target.value })}
          className="h-8 pl-7 text-xs"
        />
      </span>
      {any && (
        <Button size="xs" variant="ghost" className="text-muted-foreground" onClick={() => onChange(NO_FILTER)}>
          <X aria-hidden /> {W.clear}
        </Button>
      )}
    </div>
  );
}
