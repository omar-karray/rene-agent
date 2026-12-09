"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type { OpenAt } from "@/lib/bench-results";
import { BRAND } from "@/lib/brand";
import { GeneratorHeader } from "../_components/generated";
import { QueryError } from "../_components/status";
import { questionSetsApi, type Imported, type ResolvedSet, type SetSettings, type ThreadSetMade } from "./api";
import { GeneratorCard } from "./generator-card";
import { BenchResults } from "./bench-results";
import { ResolvedReport } from "./lead-sets";
import { SetForm } from "./set-form";
import { Workbench } from "./workbench";

/*
 * « Assistant workbench » (was « Question generator », renamed with the Playground menu, TC.25): one view (lane D). On
 * top, the sets' card: the set in use (picked, titled, its id copyable), « New set ▾ » (generate, or import a set
 * file) and, unfolded, the form that writes a new one. Below, the workbench (TC.15): the set's questions asked to René
 * on one or two models side by side, every answer judged by the PO. Code picks the objects from the live data and
 * computes what a right answer calls and states; the model words each question and titles the set. Sets are files
 * (`evals/assistant/sets/`); `make eval-assistant` launches one as a session of this workbench (TC.32). A set
 * generated or imported here lands in the workbench with a session opened, ready to launch, and the card folds; the
 * card opens by itself while there is no set. The lead's sets are resolved on today's state from here too (TC.32).
 * Beside the workbench, « Results » (ADR-096): one bench pass across sets, model against model; a click there opens a
 * session's Score here (the workbench stays mounted while Results is shown, so nothing in it is lost).
 */

export function QuestionsPage() {
  const queryClient = useQueryClient();
  const options = useQuery({ queryKey: ["question-sets", "options"], queryFn: questionSetsApi.options });
  const job = useQuery({
    queryKey: ["question-sets", "job"],
    queryFn: questionSetsApi.job,
    refetchInterval: (q) => (q.state.data?.running ? 700 : false),
  });
  const sets = useQuery({ queryKey: ["question-sets", "sets"], queryFn: questionSetsApi.sets });
  const [picked, setPicked] = useState<string | null>(null);
  const setId = picked ?? sets.data?.[0]?.set ?? null;
  const current = useQuery({
    queryKey: ["question-sets", "set", setId],
    queryFn: () => questionSetsApi.set(setId as string),
    enabled: setId !== null,
  });
  // The card: open while there is no set, folded once one is in use, as the PO toggles it otherwise.
  const [cardOpen, setCardOpen] = useState<boolean | null>(null);
  const open = cardOpen ?? sets.data?.length === 0;
  // The set this tab asked the generator for, until it is written; then the set the workbench opens a session on.
  const [awaited, setAwaited] = useState<string | null>(null);
  const [fresh, setFresh] = useState<string | null>(null);
  // The last import from this tab: what it changed, said above the workbench while its set is in use.
  const [imported, setImported] = useState<Imported | null>(null);
  const onImported = (result: Imported) => {
    setImported(result);
    setPicked(result.set.set);
    setFresh(result.set.set);
    setCardOpen(false);
  };
  // The last set taken from a conversation in this tab (TC.31): what was changed on the way, said the same way.
  const [threadSet, setThreadSet] = useState<ThreadSetMade | null>(null);
  const onThreadSet = (made: ThreadSetMade) => {
    setThreadSet(made);
    setPicked(made.set.set);
    setFresh(made.set.set);
    setCardOpen(false);
  };
  // The last « Resolve on today's state » (TC.32): what each source's new version holds and could not resolve.
  const [resolved, setResolved] = useState<ResolvedSet[] | null>(null);
  const onResolved = (result: ResolvedSet[] | null, open: string) => {
    if (result) setResolved(result);
    setPicked(open);
  };
  // « Workbench | Results »; a click in Results opens its session scored, the workbench drawn anew on it.
  const [tab, setTab] = useState<"workbench" | "results">("workbench");
  const [openAt, setOpenAt] = useState<(OpenAt & { tick: number }) | null>(null);
  const onOpen = (at: OpenAt) => {
    setPicked(at.setId);
    setOpenAt((last) => ({ ...at, tick: (last?.tick ?? 0) + 1 }));
    setCardOpen(false);
    setTab("workbench");
  };
  const opened = openAt && openAt.setId === setId ? openAt : null;

  const start = useMutation({
    mutationFn: (settings: SetSettings) => questionSetsApi.start(settings),
    onSuccess: ({ set }) => {
      setAwaited(set);
      void queryClient.invalidateQueries({ queryKey: ["question-sets", "job"] });
    },
  });

  // A run that wrote a set the list does not hold yet: the list is read again (the newest comes first).
  const written = job.data && !job.data.running && !job.data.error ? job.data.set : null;
  const listed = written !== null && sets.data !== undefined && sets.data.some((s) => s.set === written);
  useEffect(() => {
    if (written !== null && sets.data !== undefined && !listed) void queryClient.invalidateQueries({ queryKey: ["question-sets", "sets"] });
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

  return (
    <div className="space-y-4">
      <GeneratorHeader title="Assistant workbench" tag="dev tool · benches René">
        Sets of questions to ask {BRAND.name}, generated from the live data or imported from a set file, with what a right
        answer calls and states, asked on one or two models side by side, every answer scored by code and judged by you.
        The same sets run from a terminal, as sessions of this bench:{" "}
        <code className="font-mono text-xs">make eval-assistant SET=golden|questions|focus|writes|&lt;set&gt;</code>.
      </GeneratorHeader>

      <Tabs value={tab} onValueChange={(v) => setTab(v === "results" ? "results" : "workbench")}>
        <TabsList>
          <TabsTrigger value="workbench">Workbench</TabsTrigger>
          <TabsTrigger value="results">Results</TabsTrigger>
        </TabsList>
        <TabsContent value="results">
          <BenchResults onOpen={onOpen} />
        </TabsContent>
        <TabsContent value="workbench" forceMount className="space-y-4 data-[state=inactive]:hidden">
          {sets.error && <QueryError error={sets.error} />}
          {current.error && <QueryError error={current.error} />}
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
              onResolved={onResolved}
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

          {imported && imported.set.set === setId && (
            <p role="status" className="text-xs text-muted-foreground">
              Imported as <code className="font-mono">{imported.set.set}</code>
              {imported.imported_from.set && (
                <>
                  {" "}
                  from <code className="font-mono">{imported.imported_from.set}</code>
                </>
              )}
              : {imported.set.questions} questions, expected facts as the file wrote them.
              {imported.notes.map((note) => (
                <span key={note} className="block text-warn">
                  {note}
                </span>
              ))}
            </p>
          )}

          {resolved && <ResolvedReport resolved={resolved} onPick={setPicked} />}

          {threadSet && threadSet.set.set === setId && (
            <p role="status" className="text-xs text-muted-foreground">
              Taken from <code className="font-mono">{threadSet.source.thread_id}</code>: {threadSet.set.questions} messages,
              René&apos;s answers kept as René A. Choose René B&apos;s model, then « Launch all ».
              {threadSet.notes.map((note) => (
                <span key={note} className="block text-warn">
                  {note}
                </span>
              ))}
            </p>
          )}

          {setId && (
            <Workbench
              key={`${setId}-${opened?.tick ?? 0}`}
              setId={setId}
              fresh={fresh === setId}
              writes={sets.data?.find((s) => s.set === setId)?.writes ?? 0}
              lineage={Boolean(sets.data?.find((s) => s.set === setId)?.source)}
              open={opened && { session: opened.session, question: opened.question }}
            />
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
}
