"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { GeneratorHeader } from "@/components/generated";
import { benchApi } from "@/components/bench/api";
import { BENCH } from "@/components/bench/dictionary";
import { BenchResults } from "@/components/bench/results/bench-results";
import { useFolders } from "@/components/bench/sets/folders";
import { GeneratorDialog } from "@/components/bench/sets/generator-dialog";
import { SetsCard } from "@/components/bench/sets/sets-card";
import { SetsStatus } from "@/components/bench/sets/sets-status";
import { SETS_KEY, setName, setsApi, type Imported, type ThreadSetMade } from "@/components/bench/sets/api";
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
 * The bench, one view (the old « Assistant workbench », ADR-120): on top, the sets' card (the sets by folder, « Set ▾ »
 * for the set in use, « New set ▾ », each set's « Edit set »: every action a modal, round 4); below, the workbench on
 * the set in use (its Sessions card, then the questions and the chat); beside it, « Results » as a tab. The generator's
 * modal holds René's inputs (`rene/sets/set-form.tsx`) and his job's progress. A set generated, imported or taken
 * from a conversation lands in the workbench. A click in Results, or a link `?session=12`, opens that session in chat
 * A on its set (the workbench stays mounted while Results is shown, so nothing in it is lost).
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
  const queryClient = useQueryClient();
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
  const [openAt, setOpenAt] = useState<Opened | null>(null);
  const fromLink: Opened | null =
    link.session !== null && linked.data ? { setId: linked.data.session.set_id, session: link.session, question: null, tick: 0 } : null;
  const opening = openAt ?? fromLink;
  const setId = picked ?? opening?.setId ?? sets.data?.[0]?.set ?? null;
  const current = useQuery({
    queryKey: [...SETS_KEY, "set", setId],
    queryFn: () => setsApi.set(setId as string),
    enabled: setId !== null,
  });
  // The generator's modal, and what René's inputs say in it.
  const [generating, setGenerating] = useState(false);
  const [inputs, setInputs] = useState<SetFormState | null>(null);
  // The set this tab asked the generator for, until it is written; then the set the workbench opens a session on.
  const [awaited, setAwaited] = useState<string | null>(null);
  const [fresh, setFresh] = useState<string | null>(null);
  const [imported, setImported] = useState<Imported | null>(null);
  const [threadSet, setThreadSet] = useState<ThreadSetMade | null>(null);
  const [resolved, setResolved] = useState<ResolvedSet[] | null>(null);
  const [tab, setTab] = useState<"workbench" | "results">(link.results ? "results" : "workbench");

  const landed = (id: string) => {
    setPicked(id);
    setFresh(id);
  };
  const onImported = (result: Imported) => {
    setImported(result);
    landed(result.set.set);
  };
  const onOpen = (at: OpenAt) => {
    setPicked(at.setId);
    setOpenAt((last) => ({ ...at, tick: (last?.tick ?? 0) + 1 }));
    setTab("workbench");
  };
  // A conversation taken as a set comes with its recorded session: it opens in chat A.
  const onThreadSet = (made: ThreadSetMade) => {
    setThreadSet(made);
    setPicked(made.set.set);
    setOpenAt((last) => ({ setId: made.set.set, session: made.session.id, question: null, tick: (last?.tick ?? 0) + 1 }));
  };
  const resolveAction = useResolveAction((result) => {
    setResolved(result);
    if (result[0]) setPicked(result[0].set.set);
  });

  // A run that wrote a set the list does not hold yet: the list is read again (the newest comes first).
  const written = job.data && !job.data.running && !job.data.error ? job.data.set : null;
  const listed = written !== null && sets.data !== undefined && sets.data.some((s) => s.set === written);
  useEffect(() => {
    if (written !== null && sets.data !== undefined && !listed) void queryClient.invalidateQueries({ queryKey: [...SETS_KEY, "sets"] });
  }, [written, listed, sets.data, queryClient]);
  // The set this tab asked for is written and listed: it lands in the workbench, and the generator's modal closes.
  useEffect(() => {
    if (awaited === null || written !== awaited || !listed) return;
    /* eslint-disable react-hooks/set-state-in-effect -- the job is polled: its end is only known here */
    setPicked(awaited);
    setFresh(awaited);
    setGenerating(false);
    setAwaited(null);
    /* eslint-enable react-hooks/set-state-in-effect */
  }, [awaited, written, listed]);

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
              sets={sets.data}
              setId={setId}
              onPick={setPicked}
              onGenerate={() => setGenerating(true)}
              onImported={onImported}
              onThreadSet={onThreadSet}
              onDuplicated={(copy) => setPicked(copy.set)}
              menuActions={[resolveAction]}
              layers={options.data?.layer_info.map((l) => ({ id: l.id, label: layerName(l.id) }))}
              details={(id) => <SetDetailsOf setId={id} />}
            />
          ) : (
            <Skeleton className="h-12" />
          )}
          <GeneratorDialog
            open={generating}
            onOpenChange={setGenerating}
            inputs={
              options.data ? (
                <SetForm options={options.data} running={running} onChange={setInputs} />
              ) : (
                <Skeleton className="h-64" />
              )
            }
            settings={inputs?.settings ?? null}
            blocked={inputs?.blocked ?? null}
            running={running}
            progress={job.data?.set && (job.data.running || job.data.set === awaited || job.data.error) ? <JobProgress job={job.data} /> : null}
            folders={folders}
            onStarted={setAwaited}
          />

          <SetsStatus setId={setId} imported={imported} threadSet={threadSet} />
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
