"use client";

/**
 * Ask a selection again (TC.34, ADR-120): the « Select… » dialog's form. The presets with how many questions each
 * holds now (read by the API from code's score: not answered, fail, partial, not pass, not asked, all), or the API's
 * short syntax typed (`q01 q05 q07-q09`, `fail`), kept to one layer; « Preview » asks the API what that names (and
 * why it names nothing); the options: replay what each question follows first in a new conversation (a conversation
 * session only), into a new session on the same set and model (named, described), the questions that write too.
 * The API resolves everything: this form only holds the words until « Ask again ».
 */
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { actionTitle } from "@/lib/account";
import type { BenchMode, Relaunch, SelectionView } from "../api";
import { BENCH } from "../dictionary";

const W = BENCH.session.relaunch;
const CHECK = "flex items-start gap-2 text-xs";

export function RelaunchForm({
  mode,
  selection,
  error,
  canAct,
  sending,
  onPreview,
  onSubmit,
}: {
  mode: BenchMode;
  /** The presets now, and what the previewed words resolve to. */
  selection: SelectionView | undefined;
  /** Why the previewed words name nothing (the API's 422), or why the relaunch was refused. */
  error: string | null;
  canAct: boolean;
  sending: boolean;
  onPreview: (only: string, layer: string | null) => void;
  onSubmit: (body: Relaunch) => void;
}) {
  const [only, setOnly] = useState("not_pass");
  const [layer, setLayer] = useState<string | null>(null);
  const [replay, setReplay] = useState(false);
  const [newSession, setNewSession] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [writes, setWrites] = useState(false);
  const preview = (words: string, at: string | null) => {
    setOnly(words);
    setLayer(at);
    onPreview(words, at);
  };
  const resolved = selection?.resolved;
  return (
    <form
      className="space-y-3"
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit({
          only,
          layer,
          replay: mode === "conversation" && replay,
          new_session: newSession,
          name: newSession && name.trim() ? name : null,
          description: newSession && description.trim() ? description : null,
          writes,
        });
      }}
    >
      <fieldset className="space-y-1">
        <legend className="text-xs text-muted-foreground">{W.presets}</legend>
        <div className="flex flex-wrap gap-1">
          {selection?.presets.map((p) => (
            <Button
              key={p.name}
              type="button"
              size="xs"
              variant={only === p.name ? "secondary" : "outline"}
              onClick={() => preview(p.name, layer)}
            >
              {W.preset(BENCH.session.presetLabel[p.name], p.questions.length)}
            </Button>
          ))}
        </div>
      </fieldset>
      <div className="flex flex-wrap items-end gap-2">
        <label className="min-w-48 flex-1 space-y-0.5 text-xs">
          <span className="text-muted-foreground">{W.only}</span>
          <Input value={only} placeholder={W.onlyPlaceholder} onChange={(e) => setOnly(e.target.value)} className="font-mono" />
        </label>
        <label className="space-y-0.5 text-xs">
          <span className="block text-muted-foreground">{W.layer}</span>
          <select
            value={layer ?? ""}
            onChange={(e) => preview(only, e.target.value || null)}
            className="h-8 rounded-md border bg-background px-2 text-xs"
          >
            <option value="">{W.allLayers}</option>
            {selection?.layers.map((l) => (
              <option key={l} value={l}>
                {l}
              </option>
            ))}
          </select>
        </label>
        <Button type="button" size="sm" variant="outline" onClick={() => onPreview(only, layer)}>
          {W.preview}
        </Button>
      </div>
      {error && <p className="text-xs text-bad">{error}</p>}
      {resolved && (
        <div className="space-y-0.5 text-xs">
          <p>
            {W.resolved(resolved.questions.length)}
            {resolved.questions.length > 0 && <span className="ml-1.5 font-mono text-muted-foreground">{resolved.questions.join(" ")}</span>}
          </p>
          {resolved.skipped.map((s) => (
            <p key={s.question} className="text-muted-foreground">
              {W.skipped(s.question, s.why)}
            </p>
          ))}
        </div>
      )}
      <div className="space-y-1.5">
        {mode === "conversation" && (
          <label className={CHECK}>
            <input type="checkbox" checked={replay} onChange={(e) => setReplay(e.target.checked)} />
            {W.replay}
          </label>
        )}
        <label className={CHECK}>
          <input type="checkbox" checked={newSession} onChange={(e) => setNewSession(e.target.checked)} />
          {W.newSession}
        </label>
        {newSession && (
          <div className="grid gap-1.5 pl-5 sm:grid-cols-2">
            <Input aria-label={W.name} value={name} placeholder={W.namePlaceholder} onChange={(e) => setName(e.target.value)} className="font-mono" />
            <Input aria-label={W.description2} value={description} placeholder={W.description2} onChange={(e) => setDescription(e.target.value)} />
          </div>
        )}
        <label className={CHECK}>
          <input type="checkbox" checked={writes} onChange={(e) => setWrites(e.target.checked)} />
          {W.writes}
        </label>
      </div>
      <Button type="submit" size="sm" disabled={!canAct || sending} title={actionTitle(canAct)}>
        {W.submit}
      </Button>
    </form>
  );
}
