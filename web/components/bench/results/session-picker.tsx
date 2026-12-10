"use client";

/**
 * Pick sessions by what the PO knows them by: their name, description and model, across every set. A popover with a
 * filter (words and a model; the API filters, `GET /console/bench/sessions?text=&model=`) and the sessions as rows to
 * tick; the ticked ones stay as chips whatever the filter, so a selection spans sets. `single`: one session (a side
 * of « Two runs »), picked on a click.
 */
import { useQuery } from "@tanstack/react-query";
import { ListChecks, X } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Skeleton } from "@/components/ui/skeleton";
import { QueryError } from "@/app/console/_components/status";
import { cn } from "@/lib/utils";
import { benchApi, type SessionRow } from "../api";
import { BENCH } from "../dictionary";

const W = BENCH.results.picker;
const ANY = "";

/** A session as a chip names it. */
export type PickedSession = { id: number; name: string; model: string };

export function SessionPicker({
  label,
  picked,
  onRead,
  single = false,
}: {
  label: string;
  /** What is read now: the picker opens on it. */
  picked: readonly PickedSession[];
  onRead: (sessions: PickedSession[]) => void;
  single?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [model, setModel] = useState(ANY);
  const [ticked, setTicked] = useState<PickedSession[]>([]);
  const models = useQuery({ queryKey: ["bench", "models"], queryFn: benchApi.models, enabled: open });
  const sessions = useQuery({
    queryKey: ["bench", "sessions", { text, model }],
    queryFn: () => benchApi.sessions({ text: text.trim() || undefined, model: model || undefined }),
    enabled: open,
    placeholderData: (previous) => previous,
  });
  const onOpenChange = (next: boolean) => {
    if (next) setTicked([...picked]); // each opening starts from what the page reads
    setOpen(next);
  };
  const toggle = (s: SessionRow) => {
    const chosen = { id: s.id, name: s.name, model: s.model };
    if (single) {
      onRead([chosen]);
      setOpen(false);
      return;
    }
    setTicked((list) => (list.some((p) => p.id === s.id) ? list.filter((p) => p.id !== s.id) : [...list, chosen]));
  };
  return (
    <Popover open={open} onOpenChange={onOpenChange}>
      <PopoverTrigger asChild>
        <Button size="sm" variant="outline">
          <ListChecks aria-hidden /> {label}
        </Button>
      </PopoverTrigger>
      <PopoverContent className="w-[34rem] max-w-[calc(100vw-2rem)] space-y-2 text-xs">
        <p className="font-medium">{W.title}</p>
        <div className="flex gap-2">
          <Input className="h-7 flex-1 text-xs" placeholder={W.filter} aria-label={W.filter} value={text} onChange={(e) => setText(e.target.value)} />
          <select
            aria-label={W.model}
            className="h-7 max-w-48 rounded-md border bg-background px-1.5 text-xs"
            value={model}
            onChange={(e) => setModel(e.target.value)}
          >
            <option value={ANY}>{W.anyModel}</option>
            {models.data?.map((m) => (
              <option key={`${m.provider}:${m.model}`} value={m.model}>
                {m.model}
              </option>
            ))}
          </select>
        </div>
        {sessions.error && <QueryError error={sessions.error} />}
        {!sessions.data && sessions.isPending && <Skeleton className="h-16" />}
        {sessions.data && <SessionChoices rows={sessions.data} ticked={ticked} single={single} onToggle={toggle} />}
        {!single && (
          <div className="space-y-1 border-t pt-2">
            <PickedChips picked={ticked} onRemove={(id) => setTicked((list) => list.filter((p) => p.id !== id))} />
            <div className="flex items-center gap-2">
              <span className="flex-1 text-muted-foreground">{W.picked(ticked.length)}</span>
              <Button size="xs" variant="ghost" disabled={ticked.length === 0} onClick={() => setTicked([])}>
                {W.clear}
              </Button>
              <Button
                size="xs"
                disabled={ticked.length === 0}
                onClick={() => {
                  onRead(ticked);
                  setOpen(false);
                }}
              >
                {W.read}
              </Button>
            </div>
          </div>
        )}
      </PopoverContent>
    </Popover>
  );
}

/** The sessions the filter keeps, newest first as the API lists them: name, model, description, set. */
export function SessionChoices({
  rows,
  ticked,
  single,
  onToggle,
}: {
  rows: SessionRow[];
  ticked: readonly PickedSession[];
  single?: boolean;
  onToggle: (s: SessionRow) => void;
}) {
  if (rows.length === 0) return <p className="text-muted-foreground">{W.none}</p>;
  const on = new Set(ticked.map((p) => p.id));
  return (
    <fieldset className="max-h-72 min-w-0 space-y-0.5 overflow-y-auto pr-1">
      <legend className="sr-only">{W.title}</legend>
      {rows.map((s) => (
        <label key={s.id} className={cn("flex min-w-0 cursor-pointer items-start gap-2 rounded-md px-1.5 py-1 hover:bg-muted", on.has(s.id) && "bg-muted/60")}>
          <input
            type={single ? "radio" : "checkbox"}
            name={single ? "session" : undefined}
            className="mt-0.5 accent-foreground"
            checked={on.has(s.id)}
            onChange={() => onToggle(s)}
          />
          <span className="min-w-0 flex-1">
            <span className="flex flex-wrap items-baseline gap-x-2">
              <span className="font-mono font-medium">{s.name}</span>
              <span className="font-mono text-muted-foreground">#{s.id}</span>
              <span className="truncate text-muted-foreground">{s.model}</span>
            </span>
            {s.description && <span className="block truncate text-muted-foreground">{s.description}</span>}
            <span className="block truncate font-mono text-[10px] text-muted-foreground">{s.set_id}</span>
          </span>
        </label>
      ))}
    </fieldset>
  );
}

/** The sessions read, as chips: name and model, a cross to drop one. */
export function PickedChips({ picked, onRemove }: { picked: readonly PickedSession[]; onRemove?: (id: number) => void }) {
  if (picked.length === 0) return null;
  return (
    <ul className="flex flex-wrap gap-1">
      {picked.map((p) => (
        <li key={p.id} className="inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-[11px]">
          <span className="font-mono">{p.name}</span>
          <span className="text-muted-foreground">{p.model}</span>
          {onRemove && (
            <button type="button" aria-label={W.remove(p.name)} onClick={() => onRemove(p.id)} className="text-muted-foreground hover:text-foreground">
              <X aria-hidden className="size-3" />
            </button>
          )}
        </li>
      ))}
    </ul>
  );
}
