"use client";

/**
 * What the comparison sets side by side: model against model over the selection above (no picker of its own), or two
 * runs, one session against another, any set (before and after a prompt, a tool set, a model). Each side is a session
 * id, typed or picked by name; « Compare » asks once both are one (`?a=7&b=9`).
 */
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { BENCH } from "../dictionary";
import { SessionPicker } from "./session-picker";
import { parseSide, type Sides, type VersusMode } from "./versus";

const W = BENCH.results.versus;

export function VersusPicker({
  mode,
  onMode,
  sides,
  onSides,
}: {
  mode: VersusMode;
  onMode: (next: VersusMode) => void;
  sides: Sides | null;
  onSides: (next: Sides) => void;
}) {
  const [a, setA] = useState(sides ? String(sides.a) : "");
  const [b, setB] = useState(sides ? String(sides.b) : "");
  const pa = parseSide(a);
  const pb = parseSide(b);
  const refused = (a.trim() !== "" && pa === null) || (b.trim() !== "" && pb === null);
  const tab = (to: VersusMode, label: string) => (
    <Button size="sm" variant="outline" aria-pressed={mode === to} className={cn(mode === to && "bg-muted")} onClick={() => onMode(to)}>
      {label}
    </Button>
  );
  const field = (id: string, side: "A" | "B", value: string, set: (s: string) => void) => (
    <span className="flex items-center gap-1.5">
      <label className="flex items-center gap-1.5" htmlFor={id}>
        <span className="text-muted-foreground">{W.side(side)}</span>
        <Input id={id} className="h-7 w-20 font-mono text-xs" placeholder={W.sidePlaceholder} value={value} aria-invalid={value.trim() !== "" && parseSide(value) === null} onChange={(e) => set(e.target.value)} />
      </label>
      <SessionPicker label={W.side(side)} picked={[]} single onRead={([s]) => s && set(String(s.id))} />
    </span>
  );
  return (
    <div className="flex flex-wrap items-center gap-2 text-xs">
      {tab("models", W.models)}
      {tab("runs", W.runs)}
      {mode === "runs" && (
        <>
          <form
            className="flex flex-wrap items-center gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              if (pa !== null && pb !== null) onSides({ a: pa, b: pb });
            }}
          >
            {field("versus-a", "A", a, setA)}
            {field("versus-b", "B", b, setB)}
            <Button size="sm" variant="outline" type="submit" disabled={pa === null || pb === null}>
              {W.compare}
            </Button>
          </form>
          <span className={cn("text-muted-foreground", refused && "text-bad")}>{W.sideHint}</span>
        </>
      )}
    </div>
  );
}
