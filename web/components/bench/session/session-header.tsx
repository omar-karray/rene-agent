"use client";

/**
 * The Session page's header: the session's name and description, renamed and described in place; its model, set and
 * mode (a recording said as such, with its source thread); its state and what runs now; and what acts on the whole
 * session: ask all, stop, ask a selection again, export, delete. A recorded session is never asked again: those
 * actions are greyed with why. A read-only account sees every action greyed with why (ADR-107).
 */
import Link from "next/link";
import { Download, Play, Square, Trash2 } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { actionTitle } from "@/lib/account";
import { READ_ONLY_HOVER } from "@/app/console/_components/can-act";
import type { SessionDetail } from "../api";
import { CopyButton } from "../copy-button";
import { BENCH } from "../dictionary";
import { ModeMark, StateMark } from "../marks";

const W = BENCH.session;

export type HeaderActions = {
  onDescribe: (body: { name?: string; description?: string }) => void;
  onAskAll: () => void;
  onStop: () => void;
  onRemove: () => void;
};

export function SessionHeader({
  detail,
  exportUrl,
  canAct,
  busy,
  selection,
  actions,
}: {
  detail: SessionDetail;
  exportUrl: (format: "md" | "json") => string;
  canAct: boolean;
  /** A mutation of the session is on its way. */
  busy: boolean;
  /** The « Select… » trigger (the relaunch dialog), drawn by the page. */
  selection: ReactNode;
  actions: HeaderActions;
}) {
  const { session, progress } = detail;
  const running = progress.queued + progress.running > 0;
  const recorded = session.recorded ? W.actions.recordedHint : null;
  const act = (why: string | null, hint: string) => actionTitle(canAct, why ?? hint);
  return (
    <header className="space-y-2">
      <Link href="/console/bench" className="text-xs text-muted-foreground hover:text-foreground">
        ← {W.back}
      </Link>
      <Described key={`${session.name}|${session.description}`} name={session.name} description={session.description} canAct={canAct} onSave={actions.onDescribe} />
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
        <span>
          {W.header.model} <span className="font-mono text-foreground">{`${session.provider} · ${session.model}`}</span>
        </span>
        <span className="flex items-center">
          {W.header.set} <span className="ml-1 font-mono text-foreground">{session.set_id}</span>
          <CopyButton text={session.set_id} label={W.header.copySet} />
          {detail.set_title && <span lang="fr" className="ml-1">{detail.set_title}</span>}
        </span>
        <ModeMark mode={session.mode} recorded={session.recorded} />
        <StateMark state={detail.state} />
        {running && <span className="text-sky-600 dark:text-sky-400">{W.header.progress(progress.queued, progress.running)}</span>}
        {detail.recording && <span>{W.header.recording(detail.recording.thread_id, detail.recording.title)}</span>}
      </div>
      <div className="flex flex-wrap items-center gap-1.5">
        <Button size="sm" disabled={!canAct || busy || recorded !== null} title={act(recorded, W.actions.askAllHint)} className={READ_ONLY_HOVER} onClick={actions.onAskAll}>
          <Play aria-hidden /> {W.actions.askAll}
        </Button>
        <Button size="sm" variant="outline" disabled={!canAct || !running} title={act(null, W.actions.stopHint)} className={READ_ONLY_HOVER} onClick={actions.onStop}>
          <Square aria-hidden /> {W.actions.stop}
        </Button>
        {selection}
        <span className="ml-auto flex items-center gap-1 text-xs text-muted-foreground">
          <Download aria-hidden className="size-3.5" /> {W.actions.export}
          <a className="underline-offset-2 hover:underline" href={exportUrl("md")} download>
            {W.actions.markdown}
          </a>
          ·
          <a className="underline-offset-2 hover:underline" href={exportUrl("json")} download>
            {W.actions.json}
          </a>
        </span>
        <Button
          size="sm"
          variant="ghost"
          disabled={!canAct || running}
          title={act(running ? W.actions.removeBusy : null, W.actions.removeHint)}
          className={READ_ONLY_HOVER}
          onClick={actions.onRemove}
        >
          <Trash2 aria-hidden /> {W.actions.remove}
        </Button>
      </div>
    </header>
  );
}

/** The name and description, read; « Rename » or a click on the description opens them for editing. */
function Described({
  name,
  description,
  canAct,
  onSave,
}: {
  name: string;
  description: string | null;
  canAct: boolean;
  onSave: (body: { name?: string; description?: string }) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [draftName, setDraftName] = useState(name);
  const [draftDescription, setDraftDescription] = useState(description ?? "");
  const h = W.header;
  if (!editing) {
    return (
      <div className="space-y-0.5">
        <h1 className="flex items-center gap-1 text-lg font-semibold">
          <span className="font-mono">{name}</span>
          <CopyButton text={name} label={h.copyName} />
          <Button size="xs" variant="ghost" disabled={!canAct} title={actionTitle(canAct)} className={READ_ONLY_HOVER} onClick={() => setEditing(true)}>
            {h.rename}
          </Button>
        </h1>
        <p className="text-sm text-muted-foreground">{description ?? h.noDescription}</p>
      </div>
    );
  }
  return (
    <form
      className="space-y-1.5"
      onSubmit={(e) => {
        e.preventDefault();
        setEditing(false);
        onSave({ name: draftName, description: draftDescription });
      }}
    >
      <Input aria-label={h.rename} value={draftName} placeholder={h.namePlaceholder} onChange={(e) => setDraftName(e.target.value)} className="max-w-md font-mono" />
      <Textarea aria-label={h.describe} value={draftDescription} placeholder={h.descriptionPlaceholder} onChange={(e) => setDraftDescription(e.target.value)} className="min-h-12 max-w-2xl text-sm" />
      <div className="flex gap-1.5">
        <Button size="sm" type="submit">
          {h.save}
        </Button>
        <Button size="sm" variant="ghost" type="button" onClick={() => setEditing(false)}>
          {h.cancel}
        </Button>
      </div>
    </form>
  );
}
