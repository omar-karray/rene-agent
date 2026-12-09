"use client";

import { useQuery } from "@tanstack/react-query";
import { ListChecks, X } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import {
  answersLine,
  asPicked,
  chatsOf,
  newestFirst,
  pickedIds,
  sideOf,
  toggled,
  without,
  type PickedSession,
  type PickerSlot,
} from "@/lib/bench-pickers";
import { cn } from "@/lib/utils";
import { QueryError } from "../_components/status";
import { questionSetsApi, setName } from "./api";
import { benchApi, type Session } from "./bench-api";

/*
 * The bench's session pickers (owner, 2026-12-09: « in the bench results I do not have a dropdown to select sets and
 * sessions? only text to write? »). Two popovers, one beside each typed field, which stay (a shortcut for a PO who
 * knows the ids, and the only way to type a form the pickers do not offer):
 *
 * - `SessionsPicker` (Results): a set, then tick its sessions; another set, tick more. The ticked ones stay as chips
 *   whatever set is shown, so a selection spans sets. « Read » hands their ids over, the same ids typed would give.
 * - `SidePicker` (Comparison, one per side): a set, a session, a chat (both, or one deck the session used), then « Use »
 *   writes the side string (« 138 », « 138:a ») into the side's field: the field stays the one source of truth.
 *
 * Data: existing endpoints only, under the workbench's own query keys (`["question-sets", "sets"]`,
 * `["bench", "sessions", setId]`), so the lists are shared with it, cached, and refreshed when it invalidates them.
 * The popover sits above the page (z-70): the selects' menus inside it are lifted above it (`MENU_Z`).
 */

const MENU_Z = "z-[80]";

const when = (iso: string) => new Date(iso).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" });

function useSessions(setId: string | null) {
  return useQuery({
    queryKey: ["bench", "sessions", setId],
    queryFn: () => benchApi.sessions(setId as string),
    enabled: setId !== null,
    select: newestFirst,
  });
}

/** The question sets, as the workbench's set menu lists them; a superseded version is said, not hidden: its sessions
 * are still worth reading. */
function SetSelect({ value, onChange }: { value: string | null; onChange: (setId: string) => void }) {
  const sets = useQuery({ queryKey: ["question-sets", "sets"], queryFn: questionSetsApi.sets });
  if (sets.error) return <QueryError error={sets.error} />;
  return (
    <Select value={value ?? ""} onValueChange={onChange} disabled={!sets.data?.length}>
      <SelectTrigger size="sm" aria-label="Question set" className="w-full min-w-0 text-xs">
        <SelectValue placeholder={sets.isPending ? "loading the sets…" : "choose a set"} />
      </SelectTrigger>
      <SelectContent className={MENU_Z}>
        {sets.data?.map((s) => (
          <SelectItem key={s.set} value={s.set} className="text-xs">
            <span className="min-w-0 truncate">
              {setName(s)}
              {s.source ? ` · ${s.source} v${s.version}` : ""}
              {s.superseded ? " · superseded" : ""}
            </span>
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

/** What a set's session list says while it is not a list: no set yet, loading, failed, empty. Null: show the list. */
function SessionsState({ setId, sessions }: { setId: string | null; sessions: ReturnType<typeof useSessions> }) {
  if (setId === null) return <p className="text-muted-foreground">Choose a set to see its sessions.</p>;
  if (sessions.error) return <QueryError error={sessions.error} />;
  if (!sessions.data) return <Skeleton className="h-16" />;
  if (sessions.data.length === 0) return <p className="text-muted-foreground">No session on this set yet.</p>;
  return null;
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
  return (
    <Popover open={open} onOpenChange={onOpenChange}>
      <PopoverTrigger asChild>
        <Button size="sm" variant="outline">
          <ListChecks aria-hidden /> Pick sessions
        </Button>
      </PopoverTrigger>
      <PopoverContent className="w-[30rem] max-w-[calc(100vw-2rem)] space-y-2">
        <p className="text-muted-foreground">Choose a set and tick its sessions; choose another set to add more.</p>
        <SetSelect value={setId} onChange={setSetId} />
        <SessionsState setId={setId} sessions={sessions} />
        {sessions.data && sessions.data.length > 0 && (
          <fieldset className="max-h-60 min-w-0 space-y-0.5 overflow-y-auto pr-1">
            <legend className="sr-only">Sessions of the set, newest first</legend>
            {sessions.data.map((s) => (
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
        )}
        <div className="space-y-1 border-t pt-2">
          <div className="flex items-center justify-between">
            <span className="text-muted-foreground">Chosen: {picked.length}</span>
            {picked.length > 0 && (
              <Button size="xs" variant="ghost" onClick={() => setPicked([])}>
                Clear
              </Button>
            )}
          </div>
          {picked.length > 0 && (
            <ul className="flex flex-wrap gap-1" aria-label="Chosen sessions">
              {picked.map((p) => (
                <li key={p.id} className="inline-flex max-w-full items-center gap-1 rounded-md border py-0.5 pr-0.5 pl-1.5" title={`${p.name} · ${p.set_id}`}>
                  <span className="font-mono">#{p.id}</span>
                  <span className="max-w-40 truncate text-muted-foreground">{p.name}</span>
                  <Button size="icon-xs" variant="ghost" aria-label={`Remove session ${p.id}`} onClick={() => setPicked((list) => without(list, p.id))}>
                    <X aria-hidden />
                  </Button>
                </li>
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
            {picked.length === 0 ? "Tick a session to read" : picked.length === 1 ? "Read this session" : `Read these ${picked.length} sessions`}
          </Button>
        </div>
      </PopoverContent>
    </Popover>
  );
}

/** A session in a list: its name, then when it started and how many answers it holds; its id in mono. */
function SessionLines({ s }: { s: Session }) {
  return (
    <>
      <span className="min-w-0 flex-1">
        <span className="block truncate">{s.name}</span>
        <span className="block text-muted-foreground">
          {when(s.created_at)} · {answersLine(s.answers)}
        </span>
      </span>
      <span className="shrink-0 font-mono text-muted-foreground">#{s.id}</span>
    </>
  );
}

// ── Comparison: one side, a session and a chat ───────────────────────────────────────────────────────────────────

export function SidePicker({ side, onPick }: { side: "A" | "B"; onPick: (value: string) => void }) {
  const [open, setOpen] = useState(false);
  const [setId, setSetId] = useState<string | null>(null);
  const [sessionId, setSessionId] = useState<number | null>(null);
  // null: every answer of the session, both chats.
  const [slot, setSlot] = useState<PickerSlot | null>(null);
  const sessions = useSessions(setId);
  const session = sessions.data?.find((s) => s.id === sessionId) ?? null;
  const chats = session ? chatsOf(session) : [];
  // A chat kept from another session that this one never used falls back to both.
  const chosenSlot = slot !== null && chats.includes(slot) ? slot : null;
  // A session with no answer yet has no side to offer.
  const value = session && chats.length > 0 ? sideOf(session.id, chosenSlot) : null;
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button size="sm" variant="outline" aria-label={`Pick side ${side} from a set, a session and a chat`}>
          <ListChecks aria-hidden /> Pick
        </Button>
      </PopoverTrigger>
      <PopoverContent className="w-[30rem] max-w-[calc(100vw-2rem)] space-y-2">
        <p className="text-muted-foreground">Side {side}: a session of any set, all of it or one chat&apos;s answers.</p>
        <SetSelect
          value={setId}
          onChange={(id) => {
            setSetId(id);
            setSessionId(null);
          }}
        />
        <SessionsState setId={setId} sessions={sessions} />
        {sessions.data && sessions.data.length > 0 && (
          <Select value={sessionId === null ? "" : String(sessionId)} onValueChange={(v) => setSessionId(Number(v))}>
            <SelectTrigger size="sm" aria-label="Session" className="w-full min-w-0 text-xs">
              <SelectValue placeholder="choose a session" />
            </SelectTrigger>
            <SelectContent className={MENU_Z}>
              {sessions.data.map((s) => (
                <SelectItem key={s.id} value={String(s.id)} className="text-xs">
                  <span className="min-w-0 truncate">
                    <span className="font-mono">#{s.id}</span> · {s.name} · {answersLine(s.answers)} · {when(s.created_at)}
                  </span>
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        )}
        {session && chats.length > 0 && (
          <div role="group" aria-label="Chat" className="flex flex-wrap gap-1">
            <ChatButton pressed={chosenSlot === null} onClick={() => setSlot(null)} title="Every answer of the session">
              both chats
            </ChatButton>
            {chats.map((c) => (
              <ChatButton key={c} pressed={chosenSlot === c} onClick={() => setSlot(c)} title={session.models[c]?.join(", ")}>
                René {c.toUpperCase()}
                <span className="max-w-32 truncate font-mono text-muted-foreground">{session.models[c]?.join(", ")}</span>
              </ChatButton>
            ))}
          </div>
        )}
        {session && chats.length === 0 && <p className="text-muted-foreground">This session holds no answer yet: nothing to compare.</p>}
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
          Use {value ? <span className="font-mono">{value}</span> : "it"} as side {side}
        </Button>
      </PopoverContent>
    </Popover>
  );
}

function ChatButton({ pressed, onClick, title, children }: { pressed: boolean; onClick: () => void; title?: string; children: ReactNode }) {
  return (
    <Button size="xs" variant="outline" aria-pressed={pressed} title={title} className={cn("min-w-0", pressed && "bg-muted")} onClick={onClick}>
      {children}
    </Button>
  );
}
