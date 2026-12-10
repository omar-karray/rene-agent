"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { useCanAct } from "@/app/console/_components/can-act";
import { QueryError } from "@/app/console/_components/status";
import { benchApi, type NewSessions, type SessionRow, type SessionFilter } from "../api";
import { SETS_KEY, setName, setsApi } from "../sets/api";
import { listedSets } from "../sets/listing";
import { DeleteDialog, DescribeDialog, NewSessionDialog } from "./dialogs";
import { modelChoices, parseModel, toggledId } from "./listing";
import { NO_FILTER, SessionsFilters, type SessionsFilter } from "./sessions-filters";
import { SessionsView } from "./sessions-view";

const RUNNING_POLL_MS = 2000;
const TYPING_MS = 300;

/** The value once it has stopped changing for `ms`: the text filter reads the API once the PO stops typing. */
function useSettled<T>(value: T, ms: number): T {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), ms);
    return () => clearTimeout(timer);
  }, [value, ms]);
  return settled;
}

/** The filter as the API reads it (`GET /console/bench/sessions?set_id=&provider=&model=&text=`). */
function apiFilter(f: SessionsFilter): SessionFilter {
  const model = parseModel(f.model);
  return { set_id: f.setId || undefined, provider: model?.provider, model: model?.model, text: f.text.trim() || undefined };
}

/**
 * The Sessions page's container: the sessions read with the filters (polled while one runs), the models and sets the
 * filters and « New session » offer, the launch (then the first session's page), a row renamed, described or deleted,
 * and the sessions picked for Results. `initialSet` (`?new=<set>`, a set row's « New session ») opens the dialog on it.
 */
export function SessionsPage({ initialSet }: { initialSet: string | null }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const canAct = useCanAct();
  const [filter, setFilter] = useState<SessionsFilter>(NO_FILTER);
  const text = useSettled(filter.text, TYPING_MS);
  const query = apiFilter({ ...filter, text });
  const rows = useQuery({
    queryKey: ["bench", "sessions", query],
    queryFn: () => benchApi.sessions(query),
    placeholderData: keepPreviousData,
    refetchInterval: (q) => (q.state.data?.some((r) => r.state === "running") ? RUNNING_POLL_MS : false),
  });
  const models = useQuery({ queryKey: ["bench", "models"], queryFn: benchApi.models });
  const sets = useQuery({ queryKey: [...SETS_KEY, "sets"], queryFn: setsApi.sets });
  const [picked, setPicked] = useState<number[]>([]);
  const [launching, setLaunching] = useState(initialSet !== null);
  const [launchSet, setLaunchSet] = useState(initialSet ?? "");
  const questions = useQuery({
    queryKey: [...SETS_KEY, "set", launchSet],
    queryFn: () => setsApi.set(launchSet),
    enabled: launching && launchSet !== "",
  });
  const [describing, setDescribing] = useState<SessionRow | null>(null);
  const [removing, setRemoving] = useState<SessionRow | null>(null);
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["bench"] });

  const create = useMutation({
    mutationFn: (body: NewSessions) => benchApi.create(body),
    onSuccess: async (launched) => {
      await refresh();
      const first = launched.sessions[0];
      if (first) router.push(`/console/bench/${first.id}`);
    },
  });
  const describe = useMutation({
    mutationFn: ({ id, ...body }: { id: number; name: string; description: string | null }) => benchApi.describe(id, body),
    onSuccess: async () => {
      await refresh();
      setDescribing(null);
    },
  });
  const remove = useMutation({
    mutationFn: (id: number) => benchApi.remove(id),
    onSuccess: async (_, id) => {
      setPicked((ids) => ids.filter((i) => i !== id));
      await refresh();
      setRemoving(null);
    },
  });

  const closeLaunch = (open: boolean) => {
    setLaunching(open);
    // The dialog came from a set's row: the address forgets it, so a reload does not open it again.
    if (!open && initialSet !== null) router.replace("/console/bench");
  };

  if (rows.error) return <QueryError error={rows.error} />;
  if (!rows.data || !sets.data) return <Skeleton className="h-64" />;
  const setTitles = Object.fromEntries(sets.data.map((s) => [s.set, setName(s)]));
  // The dialog offers each lead source's latest version, and the one a set row asked for even when older.
  const latest = new Set(listedSets(sets.data, false).map((s) => s.set));
  const launchable = sets.data.filter((s) => latest.has(s.set) || s.set === initialSet);
  return (
    <>
      <SessionsView
        rows={rows.data}
        filtered={filter.setId !== "" || filter.model !== "" || text.trim() !== ""}
        filters={
          <SessionsFilters sets={sets.data} models={modelChoices(models.data ?? [], rows.data)} value={filter} onChange={setFilter} />
        }
        setTitles={setTitles}
        picked={picked}
        canAct={canAct}
        error={models.error?.message ?? null}
        onNew={() => {
          // The form starts afresh each time it opens: the set whose questions are read starts with it.
          create.reset();
          setLaunchSet(initialSet ?? "");
          setLaunching(true);
        }}
        onPick={(id) => setPicked((ids) => toggledId(ids, id))}
        onClearPicked={() => setPicked([])}
        onDescribe={(row) => {
          describe.reset();
          setDescribing(row);
        }}
        onRemove={(row) => {
          remove.reset();
          setRemoving(row);
        }}
      />
      {models.data && (
        <NewSessionDialog
          open={launching}
          onOpenChange={closeLaunch}
          sets={launchable}
          models={models.data}
          initialSet={initialSet}
          questions={launchSet === "" ? [] : (questions.data?.questions ?? null)}
          canAct={canAct}
          pending={create.isPending}
          error={create.error?.message ?? questions.error?.message ?? null}
          onSetId={setLaunchSet}
          onLaunch={(body) => create.mutate(body)}
        />
      )}
      {describing && (
        <DescribeDialog
          session={describing}
          pending={describe.isPending}
          error={describe.error?.message ?? null}
          onOpenChange={(open) => !open && setDescribing(null)}
          onSave={(body) => describe.mutate({ id: describing.id, ...body })}
        />
      )}
      {removing && (
        <DeleteDialog
          session={removing}
          pending={remove.isPending}
          error={remove.error?.message ?? null}
          onOpenChange={(open) => !open && setRemoving(null)}
          onConfirm={() => remove.mutate(removing.id)}
        />
      )}
    </>
  );
}
