"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { GeneratorHeader } from "@/components/generated";
import { benchApi } from "@/components/bench/api";
import { BENCH } from "@/components/bench/dictionary";
import { BenchResults } from "@/components/bench/results/bench-results";
import { useFolders } from "@/components/bench/sets/folders";
import { GeneratorPanel } from "@/components/bench/sets/generator-view";
import { SetsCard, type CardAsk } from "@/components/bench/sets/sets-card";
import { folderOf, useLoadedSet } from "@/components/bench/sets/loaded-set";
import { SetsDialog, type DialogState } from "@/components/bench/sets/sets-dialog";
import { SETS_KEY, setName, setsApi, type RecordedMade } from "@/components/bench/sets/api";
import { useTarget } from "@/components/bench/target";
import { Workbench } from "@/components/bench/workbench/workbench";
import type { OpenAt } from "@/lib/bench-results";
import { QueryError } from "../_components/status";
import { reneSetsApi, type ResolvedSet } from "./rene/sets/api";
import { ResolvedReport, useResolveAction } from "./rene/sets/lead-sets";
import { RENE_RESULTS } from "./rene/results-parts";
import { SetDetails } from "./rene/sets/set-details";
import { JobProgress, SetForm, type SetFormState } from "./rene/sets/set-form";
import { layerName } from "./rene/sets/words";

/*
 * The bench, one view (the old « Assistant workbench », ADR-120): on top, the sets' card, one line (round 8: the loaded
 * set, its menu under its name, « Load a set… », « New set ▾ »); every set action happens in one `lg` modal (round 7:
 * the manager, which also loads a set, a set edited, the generator, a conversation or a file read into a draft, a
 * draft saved). The loaded set is kept per browser, so it survives a reload; a first visit loads none. Below, the
 * workbench on the loaded set (its Sessions card, then the questions and the chat); beside it, « Results » as a tab.
 * The generator's view holds René's inputs (`rene/sets/set-form.tsx`) and his job's progress; a generated draft opens
 * in the dialog, and a draft saved lands in the workbench. A click in Results, or a link `?session=12`, opens that
 * session in chat A on its set (the workbench stays mounted while Results is shown, so nothing in it is lost).
 */

const W = BENCH.workbench.page;

/** What the address asks for: a session to open, or Results (with sessions, or two sides). */
export type BenchLink = {
  session: number | null;
  results: boolean;
  sessions: number[];
  sides: { a: number; b: number } | null;
};

type Opened = OpenAt & { tick: number };

export function BenchPage({ link }: { link: BenchLink }) {
  const { name } = useTarget();
  const options = useQuery({ queryKey: [...SETS_KEY, "options"], queryFn: reneSetsApi.options });
  const job = useQuery({
    queryKey: [...SETS_KEY, "job"],
    queryFn: reneSetsApi.job,
    refetchInterval: (q) => (q.state.data?.running ? 700 : false),
  });
  const sets = useQuery({ queryKey: [...SETS_KEY, "sets"], queryFn: setsApi.sets });
  const folders = useFolders().data ?? [];
  // A linked session: its set is learnt from the session itself, then it opens in chat A.
  const linked = useQuery({
    queryKey: ["bench", "session", link.session],
    queryFn: () => benchApi.session(link.session as number),
    enabled: link.session !== null,
  });
  const [picked, setPicked] = useState<string | null>(null);
  const stored = useLoadedSet();
  const [openAt, setOpenAt] = useState<Opened | null>(null);
  const fromLink: Opened | null =
    link.session !== null && linked.data ? { setId: linked.data.session.set_id, session: link.session, question: null, tick: 0 } : null;
  const opening = openAt ?? fromLink;
  // A set loaded this visit, else the one a link opens, else the one this browser had loaded (if it still exists).
  const kept = link.session === null && sets.data?.some((s) => s.set === stored.setId) ? stored.setId : null;
  const setId = picked ?? opening?.setId ?? kept;
  const keep = stored.keep;
  useEffect(() => {
    if (setId !== null) keep(setId);
  }, [setId, keep]);
  const current = useQuery({
    queryKey: [...SETS_KEY, "set", setId],
    queryFn: () => setsApi.set(setId as string),
    enabled: setId !== null,
  });
  // The sets dialog and its view; what René's inputs say in the generator's view.
  const [panel, setPanel] = useState<DialogState | null>(null);
  const [inputs, setInputs] = useState<SetFormState | null>(null);
  const [older, setOlder] = useState(false);
  // A set just saved from a draft: the workbench opens a session on it.
  const [fresh, setFresh] = useState<string | null>(null);
  const [resolved, setResolved] = useState<ResolvedSet[] | null>(null);
  const [tab, setTab] = useState<"workbench" | "results">(link.results ? "results" : "workbench");

  const onOpen = (at: OpenAt) => {
    setPicked(at.setId);
    setOpenAt((last) => ({ ...at, tick: (last?.tick ?? 0) + 1 }));
    setTab("workbench");
  };
  // A conversation set's recorded session: it opens in chat A.
  const onRecorded = (made: RecordedMade) => {
    setPanel(null);
    onOpen({ setId: made.set.set, session: made.session.id, question: null });
  };
  const onAsk = (ask: CardAsk) => setPanel(typeof ask === "string" ? { kind: ask } : { kind: "edit", setId: ask.edit });
  const resolveAction = useResolveAction((result) => {
    setResolved(result);
    if (result[0]) setPicked(result[0].set.set);
  });

  if (options.error) return <QueryError error={options.error} />;

  const summary = sets.data?.find((s) => s.set === setId);
  const running = job.data?.running === true || options.data?.running === true;
  const opened = opening && opening.setId === setId ? opening : null;
  const waitingForLink = link.session !== null && !linked.data && !linked.error && picked === null && openAt === null;

  return (
    <div className="space-y-4">
      <GeneratorHeader title={W.title} tag={W.tag(name)}>
        {W.intro(name)}
        <code className="font-mono text-xs">{W.command}</code>.
      </GeneratorHeader>

      <Tabs value={tab} onValueChange={(v) => setTab(v === "results" ? "results" : "workbench")}>
        <TabsList>
          <TabsTrigger value="workbench">{W.workbench}</TabsTrigger>
          <TabsTrigger value="results">{W.results}</TabsTrigger>
        </TabsList>
        <TabsContent value="results">
          <BenchResults onOpen={onOpen} parts={RENE_RESULTS} sessions={link.sessions} sides={link.sides} />
        </TabsContent>
        <TabsContent value="workbench" forceMount className="space-y-4 data-[state=inactive]:hidden">
          {sets.error && <QueryError error={sets.error} />}
          {current.error && <QueryError error={current.error} />}
          {linked.error && <QueryError error={linked.error} />}
          {sets.data ? (
            <SetsCard
              loaded={summary ?? null}
              folderName={summary ? folderOf(summary) : null}
              onAsk={onAsk}
              onDuplicated={(copy) => setPicked(copy.set)}
              superseded={sets.data.filter((s) => s.superseded).length}
              older={older}
              onOlder={setOlder}
              menuActions={[resolveAction]}
            />
          ) : (
            <Skeleton className="h-12" />
          )}
          <SetsDialog
            view={panel}
            onView={setPanel}
            sets={sets.data ?? []}
            folders={folders}
            setId={setId}
            older={older}
            layers={options.data?.layer_info.map((l) => ({ id: l.id, label: layerName(l.id) }))}
            details={(id) => <SetDetailsOf setId={id} />}
            generator={(frame) => (
              <GeneratorPanel
                {...frame}
                inputs={options.data ? <SetForm options={options.data} running={running} onChange={setInputs} /> : <Skeleton className="h-64" />}
                settings={inputs?.settings ?? null}
                blocked={inputs?.blocked ?? null}
                running={running}
                job={job.data ?? null}
                progress={job.data ? <JobProgress job={job.data} /> : null}
                folders={folders}
              />
            )}
            onOpen={(id) => {
              setPicked(id);
              setPanel(null);
            }}
            onSaved={(saved) => {
              setPicked(saved.set);
              setFresh(saved.set);
              setPanel(null);
            }}
            onDuplicated={(copy) => setPicked(copy.set)}
            onRecorded={onRecorded}
          />

          {resolved && <ResolvedReport resolved={resolved} onPick={setPicked} />}

          {waitingForLink && link.session !== null ? (
            <p role="status" className="text-sm text-muted-foreground">
              {W.opening(link.session)}
            </p>
          ) : (
            setId && (
              <Workbench
                key={`${setId}-${opened?.tick ?? 0}`}
                setId={setId}
                setName={current.data ? setName(current.data) : summary ? setName(summary) : setId}
                fresh={fresh === setId}
                writes={summary?.writes ?? 0}
                conversationOnly={Boolean(summary?.thread)}
                open={opened && { session: opened.session, question: opened.question }}
              />
            )
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
}

/** How a set was made (René's details), read for the set « Edit set » opened. */
function SetDetailsOf({ setId }: { setId: string }) {
  const qs = useQuery({ queryKey: [...SETS_KEY, "set", setId], queryFn: () => setsApi.set(setId) });
  return qs.data ? <SetDetails qs={qs.data} /> : null;
}
