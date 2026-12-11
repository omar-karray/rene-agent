"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { GeneratorHeader } from "@/components/generated";
import { benchApi } from "@/components/bench/api";
import { BENCH } from "@/components/bench/dictionary";
import { BenchResults } from "@/components/bench/results/bench-results";
import { GeneratorCard } from "@/components/bench/sets/generator-card";
import { SetsStatus } from "@/components/bench/sets/sets-status";
import { SETS_KEY, setName, setsApi, type Imported, type ThreadSetMade } from "@/components/bench/sets/api";
import { useTarget } from "@/components/bench/target";
import { Workbench } from "@/components/bench/workbench/workbench";
import type { OpenAt } from "@/lib/bench-results";
import { QueryError } from "../_components/status";
import { reneSetsApi, type ResolvedSet, type SetSettings } from "./rene/sets/api";
import { ResolvedReport, useResolveAction } from "./rene/sets/lead-sets";
import { RENE_RESULTS } from "./rene/results-parts";
import { SetDetails } from "./rene/sets/set-details";
import { SetForm } from "./rene/sets/set-form";
import { layerName } from "./rene/sets/words";

/*
 * The bench, one view (the old « Assistant workbench », ADR-120): on top, the sets' card (the set in use, « Set ▾ »,
 * « New set ▾ » and, unfolded, the generator's form); below, the workbench on that set (its Sessions card, then the
 * questions and the chat); beside it, « Results » as a tab. A set generated, imported or taken from a conversation lands in the
 * workbench and the card folds; the card opens by itself while there is no set. A click in Results, or a link
 * `?session=12`, opens that session in chat A on its set (the workbench stays mounted while Results is shown, so
 * nothing in it is lost).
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
  // The card: open while there is no set, folded once one is in use, as the PO toggles it otherwise.
  const [cardOpen, setCardOpen] = useState<boolean | null>(null);
  const open = cardOpen ?? (sets.data?.length === 0 && link.session === null);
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
    setCardOpen(false);
  };
  const onImported = (result: Imported) => {
    setImported(result);
    landed(result.set.set);
  };
  const onOpen = (at: OpenAt) => {
    setPicked(at.setId);
    setOpenAt((last) => ({ ...at, tick: (last?.tick ?? 0) + 1 }));
    setCardOpen(false);
    setTab("workbench");
  };
  // A conversation taken as a set comes with its recorded session: it opens in chat A.
  const onThreadSet = (made: ThreadSetMade) => {
    setThreadSet(made);
    setPicked(made.set.set);
    setCardOpen(false);
    setOpenAt((last) => ({ setId: made.set.set, session: made.session.id, question: null, tick: (last?.tick ?? 0) + 1 }));
  };
  const resolveAction = useResolveAction((result) => {
    setResolved(result);
    if (result[0]) setPicked(result[0].set.set);
  });

  const start = useMutation({
    mutationFn: (settings: SetSettings) => reneSetsApi.start(settings),
    onSuccess: ({ set }) => {
      setAwaited(set);
      void queryClient.invalidateQueries({ queryKey: [...SETS_KEY, "job"] });
    },
  });

  // A run that wrote a set the list does not hold yet: the list is read again (the newest comes first).
  const written = job.data && !job.data.running && !job.data.error ? job.data.set : null;
  const listed = written !== null && sets.data !== undefined && sets.data.some((s) => s.set === written);
  useEffect(() => {
    if (written !== null && sets.data !== undefined && !listed) void queryClient.invalidateQueries({ queryKey: [...SETS_KEY, "sets"] });
  }, [written, listed, sets.data, queryClient]);
  // The set this tab asked for is written and listed: it lands in the workbench, and the card folds.
  useEffect(() => {
    if (awaited === null || written !== awaited || !listed) return;
    /* eslint-disable react-hooks/set-state-in-effect -- the job is polled: its end is only known here */
    setPicked(awaited);
    setFresh(awaited);
    setCardOpen(false);
    setAwaited(null);
    /* eslint-enable react-hooks/set-state-in-effect */
  }, [awaited, written, listed]);

  if (options.error) return <QueryError error={options.error} />;

  const summary = sets.data?.find((s) => s.set === setId);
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
            <GeneratorCard
              sets={sets.data}
              setId={setId}
              current={current.data ?? null}
              onPick={setPicked}
              open={open}
              onToggle={() => setCardOpen(!open)}
              onImported={onImported}
              onThreadSet={onThreadSet}
              onDuplicated={(copy) => setPicked(copy.set)}
              menuActions={[resolveAction]}
              layerLabel={layerName}
              details={current.data && <SetDetails qs={current.data} />}
            >
              {options.data ? (
                <SetForm
                  options={options.data}
                  job={job.data}
                  starting={start.isPending}
                  error={start.error?.message ?? null}
                  onStart={(settings) => start.mutate(settings)}
                />
              ) : (
                <Skeleton className="h-64" />
              )}
            </GeneratorCard>
          ) : (
            <Skeleton className="h-12" />
          )}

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
