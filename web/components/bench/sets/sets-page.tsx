"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { QueryError } from "@/app/console/_components/status";
import { useCanAct } from "@/app/console/_components/can-act";
import { SETS_KEY, setsApi, type Imported, type NewQuestion, type QuestionEdit, type ThreadSetMade } from "./api";
import { EditDialog } from "./edit-dialog";
import { ImportDialog } from "./import-dialog";
import { ImportNotice, ThreadNotice } from "./notices";
import { SetsView } from "./sets-view";
import { ThreadDialog } from "./thread-dialog";

/**
 * The Sets page's container: the sets' list and every change to a set through the API, the dialogs' state, and the
 * last import's or conversation's outcome. The system under test's pieces come in as slots (`makers`, `details`):
 * this file never names it.
 */
export function SetsPage({ makers, details }: { makers?: ReactNode; details?: (setId: string) => ReactNode }) {
  const queryClient = useQueryClient();
  const canAct = useCanAct();
  const sets = useQuery({ queryKey: [...SETS_KEY, "sets"], queryFn: setsApi.sets });
  const [older, setOlder] = useState(false);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [importing, setImporting] = useState(false);
  const [fromThread, setFromThread] = useState(false);
  const [editing, setEditing] = useState<string | null>(null);
  const [outcome, setOutcome] = useState<{ imported: Imported } | { made: ThreadSetMade } | null>(null);
  const refresh = () => queryClient.invalidateQueries({ queryKey: SETS_KEY });

  const rename = useMutation({
    mutationFn: ({ id, title }: { id: string; title: string | null }) => setsApi.rename(id, title),
    onSettled: refresh,
  });
  const duplicate = useMutation({ mutationFn: setsApi.duplicate, onSuccess: refresh });
  const importSet = useMutation({
    mutationFn: setsApi.importSet,
    onSuccess: async (imported) => {
      await refresh();
      setImporting(false);
      setOutcome({ imported });
    },
  });
  const thread = useMutation({
    mutationFn: setsApi.fromThread,
    onSuccess: async (made) => {
      await refresh();
      await queryClient.invalidateQueries({ queryKey: ["bench"] });
      setFromThread(false);
      setOutcome({ made });
    },
  });
  const edited = useQuery({
    queryKey: [...SETS_KEY, "set", editing],
    queryFn: () => setsApi.set(editing as string),
    enabled: editing !== null,
  });
  const edit = useMutation({
    mutationFn: (change: () => Promise<unknown>) => change(),
    onSuccess: refresh,
  });
  const editActions = {
    onSave: (questionId: string, change: QuestionEdit) => edit.mutate(() => setsApi.editQuestion(editing as string, questionId, change)),
    onRemove: (questionId: string) => edit.mutate(() => setsApi.removeQuestion(editing as string, questionId)),
    onAdd: (question: NewQuestion) => edit.mutate(() => setsApi.addQuestion(editing as string, question)),
  };

  if (sets.error) return <QueryError error={sets.error} />;
  if (!sets.data) return <Skeleton className="h-64" />;
  const error = rename.error ?? duplicate.error;
  return (
    <>
      <SetsView
        sets={sets.data}
        older={older}
        expanded={expanded}
        canAct={canAct}
        busy={duplicate.isPending ? (duplicate.variables ?? null) : null}
        error={error?.message ?? null}
        notice={
          outcome && ("imported" in outcome ? <ImportNotice imported={outcome.imported} /> : <ThreadNotice made={outcome.made} />)
        }
        makers={makers}
        details={details}
        actions={{
          onRename: (id, title) => rename.mutate({ id, title }),
          onDuplicate: (id) => duplicate.mutate(id),
          onEdit: setEditing,
          onImport: () => setImporting(true),
          onFromThread: () => setFromThread(true),
          onOlder: setOlder,
          onExpand: setExpanded,
        }}
      />
      <ImportDialog
        open={importing}
        onOpenChange={setImporting}
        pending={importSet.isPending}
        error={importSet.error?.message ?? null}
        onImport={(text) => importSet.mutate(text)}
      />
      <ThreadDialog
        open={fromThread}
        onOpenChange={setFromThread}
        pending={thread.isPending}
        error={thread.error?.message ?? null}
        onMake={(id) => thread.mutate(id)}
      />
      {edited.data && editing !== null && (
        <EditDialog
          qs={edited.data}
          open
          onOpenChange={(open) => !open && setEditing(null)}
          pending={edit.isPending}
          error={edit.error?.message ?? edited.error?.message ?? null}
          actions={editActions}
        />
      )}
    </>
  );
}
