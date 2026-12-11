"use client";

import { useQuery } from "@tanstack/react-query";
import { X } from "lucide-react";
import { useState } from "react";
import { QueryError } from "@/app/console/_components/status";
import { CheckRow, Field, INPUT, SELECT, SearchField } from "@/components/kit/console/fields";
import { ConsoleModal } from "@/components/kit/console/modal";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { parseSessionIds } from "@/lib/bench-results";
import { answersLine, matches, newestFirst, pickedIds, toggled, without, type PickedSession } from "@/lib/bench-pickers";
import { MAX_SIDES, SIDE_KEYS, addToSlots, filled, removeFromSlots, slotColors, type SideKey, type Slots } from "@/lib/bench-versus";
import { cn } from "@/lib/utils";
import { benchApi } from "../api";
import { BENCH } from "../dictionary";
import { SETS_KEY, setName, setsApi } from "../sets/api";
import { Swatch } from "./chart-kit";

/*
 * « Pick sessions » (owner, 2026-12-11: « edits go in our modals like the sessions »): the console's modal standard
 * (`kit/console/modal.tsx`, `fields.tsx`), one for Results' two uses, replacing the round-9 popovers and the inline
 * « or type ids · Read · Edit this selection »:
 *
 * - `read`: the selection Results reads. A set, tick its sessions; another set, tick more; or type ids. The chosen stay
 *   as chips whatever set is shown; it opens on what Results shows (what « Edit this selection » did).
 * - `compare`: two to four sessions, each in its slot (A, the baseline, then B, C, D) with its slot's colour; a session
 *   removed leaves its slot empty, so the others keep their letters and colours; a fifth is refused with a calm line.
 *
 * Data: existing endpoints only, under the pages' own query keys. TODO(kit modal): `ModalFrame` greys the primary for a
 * read-only account; picking sessions writes nothing, so the reader needs the kit's « read-only action » flag.
 */

const W = BENCH.results.picker;

const when = (iso: string) => new Date(iso).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" });

export type SessionsModalProps =
  | { kind: "read"; shown: readonly PickedSession[]; onRead: (ids: number[]) => void }
  | { kind: "compare"; slots: Slots; known: ReadonlyMap<number, PickedSession>; onCompare: (slots: Slots, known: Map<number, PickedSession>) => void };

export function SessionsModal({ open, onOpenChange, ...props }: { open: boolean; onOpenChange: (open: boolean) => void } & SessionsModalProps) {
  return <PickSessions key={String(open)} open={open} onOpenChange={onOpenChange} {...props} />;
}

/** The modal's state lives here: each opening starts from what Results shows (the key above remounts it). */
function PickSessions({ open, onOpenChange, ...props }: { open: boolean; onOpenChange: (open: boolean) => void } & SessionsModalProps) {
  const first = props.kind === "read" ? props.shown[0]?.set_id : [...props.known.values()][0]?.set_id;
  const [setId, setSetId] = useState<string | null>(first ?? null);
  const [text, setText] = useState("");
  const [typed, setTyped] = useState("");
  const [picked, setPicked] = useState<PickedSession[]>(props.kind === "read" ? [...props.shown] : []);
  const [slots, setSlots] = useState<Slots>(props.kind === "compare" ? props.slots : {});
  const [known, setKnown] = useState(new Map(props.kind === "compare" ? props.known : []));
  const [refused, setRefused] = useState(false);
  const compare = props.kind === "compare";
  const sessions = useQuery({
    queryKey: ["bench", "sessions", { set_id: setId }],
    queryFn: () => benchApi.sessions({ set_id: setId as string }),
    enabled: setId !== null,
    select: newestFirst,
  });
  const chosenIds = compare ? filled(slots).map((k) => slots[k] as number) : pickedIds(picked);
  const ticked = new Set(chosenIds);

  /** Sessions join the chosen ones, in order: each takes the first free slot in a comparison, a fifth is refused. */
  const add = (list: readonly PickedSession[]) => {
    if (!compare) {
      setPicked((current) => list.reduce((acc, s) => (acc.some((p) => p.id === s.id) ? acc : toggled(acc, s)), current));
      return;
    }
    let next = slots;
    let refusedOne = false;
    const names = new Map(known);
    for (const s of list) {
      const step = addToSlots(next, s.id);
      refusedOne ||= step.refused;
      next = step.slots;
      if (!step.refused && !names.has(s.id)) names.set(s.id, s);
    }
    setRefused(refusedOne);
    setSlots(next);
    setKnown(names);
  };
  const remove = (id: number) => {
    setRefused(false);
    if (!compare) return setPicked((list) => without(list, id));
    const key = SIDE_KEYS.find((k) => slots[k] === id);
    if (key) setSlots(removeFromSlots(slots, key));
  };
  const toggle = (s: PickedSession) => (ticked.has(s.id) ? remove(s.id) : add([s]));
  const typedIds = parseSessionIds(typed);
  const typedBad = typed.trim() !== "" && typedIds === null;
  const addTyped = () => {
    if (!typedIds?.length) return;
    add(typedIds.map((id) => known.get(id) ?? picked.find((p) => p.id === id) ?? { id, set_id: "", name: `#${id}` }));
    setTyped("");
  };

  const n = chosenIds.length;
  const submit = () => {
    if (props.kind === "compare") props.onCompare(slots, known);
    else props.onRead(pickedIds(picked));
    onOpenChange(false);
  };
  const primary = compare
    ? { label: n < 2 ? W.compareSome : W.compareMany(n), blocked: n < 2 ? W.compareNone : null, onSubmit: submit }
    : { label: n <= 1 ? W.readOne : W.readMany(n), blocked: n === 0 ? W.readNone : null, onSubmit: submit };
  const note = refused ? <p className="text-muted-foreground">{W.fifth(MAX_SIDES)}</p> : compare ? <p className="text-muted-foreground">{W.chosenOf(n, MAX_SIDES)}</p> : null;
  const listed = sessions.data?.filter((s) => matches(s, text)) ?? [];
  return (
    <ConsoleModal open={open} onOpenChange={onOpenChange} size="md" title={W.pick} lead={compare ? W.compareHint : W.hint} primary={primary} note={note}>
      <div className="space-y-3 text-xs">
        <Field label={W.set}>
          {(control) => (
            <SetSelect {...control} value={setId} onChange={setSetId} />
          )}
        </Field>
        {setId === null ? (
          <p className="text-muted-foreground">{W.noSet}</p>
        ) : sessions.error ? (
          <QueryError error={sessions.error} />
        ) : !sessions.data ? (
          <Skeleton className="h-16" />
        ) : sessions.data.length === 0 ? (
          <p className="text-muted-foreground">{W.noSession}</p>
        ) : (
          <div className="space-y-1.5">
            <SearchField value={text} onChange={setText} label={W.filter} />
            {listed.length === 0 && <p className="text-muted-foreground">{W.noMatch}</p>}
            <fieldset className="max-h-60 min-w-0 space-y-0.5 overflow-y-auto pr-1">
              <legend className="sr-only">{W.legend}</legend>
              {listed.map((s) => (
                <CheckRow key={s.id} checked={ticked.has(s.id)} onChange={() => toggle({ id: s.id, set_id: s.set_id, name: s.name })} aside={<span className="font-mono text-muted-foreground">#{s.id}</span>}>
                  <span className="block truncate">{s.name}</span>
                  <span className="block truncate font-mono text-[10px] text-muted-foreground">
                    {s.provider}:{s.model}
                  </span>
                  {s.description && <span className="block truncate text-muted-foreground">{s.description}</span>}
                  <span className="block text-muted-foreground">
                    {when(s.created_at)} · {answersLine(s.answers)}
                  </span>
                </CheckRow>
              ))}
            </fieldset>
          </div>
        )}
        <Field label={W.typed} hint={W.typedHint} error={typedBad ? BENCH.results.selection.refused : null}>
          {(control) => (
            <span className="flex gap-1.5">
              <Input
                {...control}
                className={cn(INPUT, "flex-1 font-mono")}
                placeholder={BENCH.results.selection.idsPlaceholder}
                value={typed}
                onChange={(e) => setTyped(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault(); // Enter adds the ids; it never submits the modal
                    addTyped();
                  }
                }}
              />
              <Button type="button" size="sm" variant="outline" disabled={!typedIds?.length} onClick={addTyped}>
                {W.add}
              </Button>
            </span>
          )}
        </Field>
        <Chosen
          compare={compare}
          slots={slots}
          known={known}
          picked={picked}
          onRemove={remove}
          onClear={() => {
            setRefused(false);
            if (compare) setSlots({});
            else setPicked([]);
          }}
        />
      </div>
    </ConsoleModal>
  );
}

/** The question sets, as Sets lists them; a superseded version is said, not hidden. */
function SetSelect({ value, onChange, ...control }: { value: string | null; onChange: (setId: string) => void; id: string }) {
  const sets = useQuery({ queryKey: [...SETS_KEY, "sets"], queryFn: setsApi.sets });
  if (sets.error) return <QueryError error={sets.error} />;
  return (
    <select {...control} className={cn(SELECT, "w-full")} value={value ?? ""} onChange={(e) => onChange(e.target.value)} disabled={!sets.data?.length}>
      <option value="" disabled>
        {sets.isPending ? W.loadingSets : W.chooseSet}
      </option>
      {sets.data?.map((s) => (
        <option key={s.set} value={s.set}>
          {setName(s)}
          {s.source ? ` · ${s.source} v${s.version}` : ""}
          {s.superseded ? ` · ${W.superseded}` : ""}
        </option>
      ))}
    </select>
  );
}

/** The chosen sessions as chips: in a comparison each with its slot's letter and colour, in slot order. */
function Chosen({
  compare,
  slots,
  known,
  picked,
  onRemove,
  onClear,
}: {
  compare: boolean;
  slots: Slots;
  known: ReadonlyMap<number, PickedSession>;
  picked: readonly PickedSession[];
  onRemove: (id: number) => void;
  onClear: () => void;
}) {
  const colors = slotColors(SIDE_KEYS);
  const chips: { id: number; name: string; slot: SideKey | null }[] = compare
    ? filled(slots).map((k) => {
        const id = slots[k] as number;
        return { id, name: known.get(id)?.name ?? "", slot: k };
      })
    : picked.map((p) => ({ id: p.id, name: p.name, slot: null }));
  return (
    <div className="space-y-1 border-t pt-2">
      <div className="flex items-center justify-between">
        <span className="text-muted-foreground">{compare ? W.chosenOf(chips.length, MAX_SIDES) : W.chosen(chips.length)}</span>
        {chips.length > 0 && (
          <Button type="button" size="xs" variant="ghost" onClick={onClear}>
            {W.clear}
          </Button>
        )}
      </div>
      {chips.length > 0 && (
        <ul className="flex flex-wrap gap-1" aria-label={W.chosenList}>
          {chips.map((c) => (
            <li key={c.id} className="inline-flex max-w-full items-center gap-1 rounded-md border py-0.5 pr-0.5 pl-1.5">
              {c.slot && (
                <>
                  <Swatch color={colors[c.slot] ?? "slot-a"} />
                  <span className="font-medium">{c.slot.toUpperCase()}</span>
                </>
              )}
              <span className="font-mono">#{c.id}</span>
              {c.name && !c.name.startsWith("#") && <span className="max-w-40 truncate text-muted-foreground">{c.name}</span>}
              <Button type="button" size="icon-xs" variant="ghost" aria-label={W.remove(c.id)} onClick={() => onRemove(c.id)}>
                <X aria-hidden />
              </Button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
