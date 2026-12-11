"use client";

import { useQuery } from "@tanstack/react-query";
import { ListChecks, X } from "lucide-react";
import { useState } from "react";
import { QueryError } from "@/app/console/_components/status";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { answersLine, asPicked, matches, newestFirst, pickedIds, toggled, without, type PickedSession } from "@/lib/bench-pickers";
import { benchApi, type SessionRow } from "../api";
import { BENCH } from "../dictionary";
import { SETS_KEY, setName, setsApi } from "../sets/api";
import { ActionHint } from "../action-hint";

/*
 * The bench's session pickers (owner, 2026-12-09: « in the bench results I do not have a dropdown to select sets and
 * sessions? only text to write? »). Two popovers, one beside each typed field, which stay (a shortcut for a PO who
 * knows the ids):
 *
 * - `SessionsPicker` (Results): a set, then tick its sessions; another set, tick more. The ticked ones stay as chips
 *   whatever set is shown, so a selection spans sets. « Read » hands their ids over, the same ids typed would give.
 * - `SidePicker` (Comparison, one per side): a set, then a session (one model, ADR-120), found by its name, model or
 *   description; « Use » writes its id into the side's field: the field stays the one source of truth.
 *
 * Data: existing endpoints only, under the pages' own query keys (`[...SETS_KEY, "sets"]`, `["bench", "sessions", …]`),
 * so the lists are shared, cached, and refreshed when a page invalidates them. The popover sits above the page (z-70):
 * the selects' menus inside it are lifted above it (`MENU_Z`).
 */

const W = BENCH.results.picker;
const MENU_Z = "z-[80]";

const when = (iso: string) => new Date(iso).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" });

function useSessions(setId: string | null) {
  return useQuery({
    queryKey: ["bench", "sessions", { set_id: setId }],
    queryFn: () => benchApi.sessions({ set_id: setId as string }),
    enabled: setId !== null,
    select: newestFirst,
  });
}

/** The question sets, as Sets lists them; a superseded version is said, not hidden: its sessions are still worth
 * reading. */
function SetSelect({ value, onChange }: { value: string | null; onChange: (setId: string) => void }) {
  const sets = useQuery({ queryKey: [...SETS_KEY, "sets"], queryFn: setsApi.sets });
  if (sets.error) return <QueryError error={sets.error} />;
  return (
    <Select value={value ?? ""} onValueChange={onChange} disabled={!sets.data?.length}>
      <SelectTrigger size="sm" aria-label={W.set} className="w-full min-w-0 text-xs">
        <SelectValue placeholder={sets.isPending ? W.loadingSets : W.chooseSet} />
      </SelectTrigger>
      <SelectContent className={MENU_Z}>
        {sets.data?.map((s) => (
          <SelectItem key={s.set} value={s.set} className="text-xs">
            <span className="min-w-0 truncate">
              {setName(s)}
              {s.source ? ` · ${s.source} v${s.version}` : ""}
              {s.superseded ? ` · ${W.superseded}` : ""}
            </span>
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

/** What a set's session list says while it is not a list: no set yet, loading, failed, empty. Null: show the list. */
function SessionsState({ setId, sessions }: { setId: string | null; sessions: ReturnType<typeof useSessions> }) {
  if (setId === null) return <p className="text-muted-foreground">{W.noSet}</p>;
  if (sessions.error) return <QueryError error={sessions.error} />;
  if (!sessions.data) return <Skeleton className="h-16" />;
  if (sessions.data.length === 0) return <p className="text-muted-foreground">{W.noSession}</p>;
  return null;
}

function Filter({ value, onChange }: { value: string; onChange: (text: string) => void }) {
  return <Input className="h-7 text-xs" placeholder={W.filter} aria-label={W.filter} value={value} onChange={(e) => onChange(e.target.value)} />;
}

// ── Results: several sessions, across sets ───────────────────────────────────────────────────────────────────────

export function SessionsPicker({
  shown,
  onRead,
}: {
  /** The sessions Results reads now: the picker opens on them. */
  shown: readonly { session_id: number; set_id: string; name: string }[];
  onRead: (ids: number[]) => void;
}) {
  const [open, setOpen] = useState(false);
  const [setId, setSetId] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [picked, setPicked] = useState<PickedSession[]>([]);
  const sessions = useSessions(setId);
  const onOpenChange = (next: boolean) => {
    // Each opening starts from what Results shows (as « Edit this selection » does for the typed field), on the set of
    // its first session unless the PO already chose one.
    if (next) {
      setPicked(asPicked(shown));
      setSetId((current) => current ?? shown[0]?.set_id ?? null);
    }
    setOpen(next);
  };
  const ticked = new Set(pickedIds(picked));
  const listed = sessions.data?.filter((s) => matches(s, text)) ?? [];
  return (
    <Popover open={open} onOpenChange={onOpenChange}>
      <PopoverTrigger asChild>
        <Button size="sm" variant="outline">
          <ListChecks aria-hidden /> {W.pick}
        </Button>
      </PopoverTrigger>
      <PopoverContent className="w-[30rem] max-w-[calc(100vw-2rem)] space-y-2">
        <p className="text-muted-foreground">{W.hint}</p>
        <SetSelect value={setId} onChange={setSetId} />
        <SessionsState setId={setId} sessions={sessions} />
        {sessions.data && sessions.data.length > 0 && (
          <>
            <Filter value={text} onChange={setText} />
            {listed.length === 0 && <p className="text-muted-foreground">{W.noMatch}</p>}
            <fieldset className="max-h-60 min-w-0 space-y-0.5 overflow-y-auto pr-1">
              <legend className="sr-only">{W.legend}</legend>
              {listed.map((s) => (
                <label key={s.id} className="flex min-w-0 cursor-pointer items-start gap-2 rounded-md px-1.5 py-1 hover:bg-muted">
                  <input
                    type="checkbox"
                    className="mt-0.5 accent-foreground"
                    checked={ticked.has(s.id)}
                    onChange={() => setPicked((list) => toggled(list, s))}
                  />
                  <SessionLines s={s} />
                </label>
              ))}
            </fieldset>
          </>
        )}
        <div className="space-y-1 border-t pt-2">
          <div className="flex items-center justify-between">
            <span className="text-muted-foreground">{W.chosen(picked.length)}</span>
            {picked.length > 0 && (
              <Button size="xs" variant="ghost" onClick={() => setPicked([])}>
                {W.clear}
              </Button>
            )}
          </div>
          {picked.length > 0 && (
            <ul className="flex flex-wrap gap-1" aria-label={W.chosenList}>
              {picked.map((p) => (
                <ActionHint key={p.id} hint={`${p.name} · ${p.set_id}`}>
                  <li className="inline-flex max-w-full items-center gap-1 rounded-md border py-0.5 pr-0.5 pl-1.5">
                    <span className="font-mono">#{p.id}</span>
                    <span className="max-w-40 truncate text-muted-foreground">{p.name}</span>
                    <Button size="icon-xs" variant="ghost" aria-label={W.remove(p.id)} onClick={() => setPicked((list) => without(list, p.id))}>
                      <X aria-hidden />
                    </Button>
                  </li>
                </ActionHint>
              ))}
            </ul>
          )}
          <Button
            size="sm"
            className="w-full"
            disabled={picked.length === 0}
            onClick={() => {
              onRead(pickedIds(picked));
              setOpen(false);
            }}
          >
            {picked.length === 0 ? W.readNone : picked.length === 1 ? W.readOne : W.readMany(picked.length)}
          </Button>
        </div>
      </PopoverContent>
    </Popover>
  );
}

/** A session in a list: its name, its model and description, when it started and how many answers it holds; its id
 * in mono. */
function SessionLines({ s }: { s: SessionRow }) {
  return (
    <>
      <span className="min-w-0 flex-1">
        <span className="block truncate">{s.name}</span>
        <span className="block truncate font-mono text-[10px] text-muted-foreground">
          {s.provider}:{s.model}
        </span>
        {s.description && <span className="block truncate text-muted-foreground">{s.description}</span>}
        <span className="block text-muted-foreground">
          {when(s.created_at)} · {answersLine(s.answers)}
        </span>
      </span>
      <span className="shrink-0 font-mono text-muted-foreground">#{s.id}</span>
    </>
  );
}

// ── Comparison: one side, one session ────────────────────────────────────────────────────────────────────────────

export function SidePicker({ side, onPick }: { side: "A" | "B"; onPick: (value: string) => void }) {
  const [open, setOpen] = useState(false);
  const [setId, setSetId] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [sessionId, setSessionId] = useState<number | null>(null);
  const sessions = useSessions(setId);
  const listed = sessions.data?.filter((s) => matches(s, text) || s.id === sessionId) ?? [];
  const session = sessions.data?.find((s) => s.id === sessionId) ?? null;
  // A session with no answer yet has no side to offer (an unknown count is let through: the API says).
  const empty = session !== null && session.answers === 0;
  const value = session && !empty ? String(session.id) : null;
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button size="sm" variant="outline" aria-label={W.sideLabel(side)}>
          <ListChecks aria-hidden /> {W.side}
        </Button>
      </PopoverTrigger>
      <PopoverContent className="w-[30rem] max-w-[calc(100vw-2rem)] space-y-2">
        <p className="text-muted-foreground">{W.sideHint(side)}</p>
        <SetSelect
          value={setId}
          onChange={(id) => {
            setSetId(id);
            setSessionId(null);
          }}
        />
        <SessionsState setId={setId} sessions={sessions} />
        {sessions.data && sessions.data.length > 0 && (
          <>
            <Filter value={text} onChange={setText} />
            <Select value={sessionId === null ? "" : String(sessionId)} onValueChange={(v) => setSessionId(Number(v))}>
              <SelectTrigger size="sm" aria-label={W.session} className="w-full min-w-0 text-xs">
                <SelectValue placeholder={W.chooseSession} />
              </SelectTrigger>
              <SelectContent className={MENU_Z}>
                {listed.map((s) => (
                  <SelectItem key={s.id} value={String(s.id)} className="text-xs">
                    <span className="min-w-0 truncate">
                      <span className="font-mono">#{s.id}</span> · {s.name} · <span className="font-mono">{s.model}</span> · {answersLine(s.answers)} ·{" "}
                      {when(s.created_at)}
                    </span>
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            {listed.length === 0 && <p className="text-muted-foreground">{W.noMatch}</p>}
          </>
        )}
        {session?.description && <p className="text-muted-foreground">{session.description}</p>}
        {empty && <p className="text-muted-foreground">{W.empty}</p>}
        <Button
          size="sm"
          className="w-full"
          disabled={value === null}
          onClick={() => {
            if (value === null) return;
            onPick(value);
            setOpen(false);
          }}
        >
          {W.use} {value ? <span className="font-mono">#{value}</span> : W.useIt} {W.asSide(side)}
        </Button>
      </PopoverContent>
    </Popover>
  );
}
