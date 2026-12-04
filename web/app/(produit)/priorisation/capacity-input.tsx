"use client";

import { useEffect, useId, useState } from "react";
import { RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { Dictionary } from "@/lib/i18n/fr";

const DEBOUNCE_MS = 400;
const MAX_CAPACITY = 500; // the API's bound

/** "40", "12,5" → a number of points the API accepts, or null (empty: the sprint's; invalid: refused). */
function parsePoints(text: string): number | null | "invalid" {
  const trimmed = text.trim();
  if (trimmed === "") return null;
  const points = Number(trimmed.replace(",", "."));
  return Number.isFinite(points) && points >= 0 && points <= MAX_CAPACITY ? points : "invalid";
}

/**
 * A trial sprint capacity, per view and never saved (T7.2): typing re-ranks MoSCoW after a short pause. Empty
 * means the sprint's own capacity (strategy.yaml), shown as the placeholder.
 */
export function CapacityInput({
  value,
  onChange,
  defaultCapacity,
  t,
}: {
  value: number | null;
  onChange: (capacity: number | null) => void;
  defaultCapacity: number | undefined;
  t: Dictionary;
}) {
  const id = useId();
  const [text, setText] = useState(value === null ? "" : String(value));
  const parsed = parsePoints(text);

  useEffect(() => {
    if (parsed === "invalid" || parsed === value) return;
    const timer = setTimeout(() => onChange(parsed), DEBOUNCE_MS);
    return () => clearTimeout(timer);
  }, [parsed, value, onChange]);

  return (
    <div className="flex flex-col gap-1 text-sm">
      <label htmlFor={id} className="text-muted-foreground">
        {t.ranking.capacityInput}
      </label>
      <div className="flex items-center gap-1.5">
        <Input
          id={id}
          inputMode="decimal"
          value={text}
          placeholder={defaultCapacity === undefined ? "" : String(defaultCapacity)}
          onChange={(e) => setText(e.target.value)}
          aria-invalid={parsed === "invalid"}
          aria-describedby={`${id}-unit`}
          className="w-20 font-mono tabular-nums"
        />
        <span id={`${id}-unit`} className="text-xs text-muted-foreground">
          {parsed === "invalid" ? t.ranking.capacityInvalid : t.ranking.capacityUnit}
        </span>
        {value !== null && (
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={t.ranking.capacityReset}
            title={t.ranking.capacityReset}
            onClick={() => {
              setText("");
              onChange(null);
            }}
          >
            <RotateCcw aria-hidden />
          </Button>
        )}
      </div>
    </div>
  );
}
