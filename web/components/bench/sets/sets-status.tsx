"use client";

import { BENCH } from "../dictionary";
import { useTarget } from "../target";
import type { Imported, ThreadSetMade } from "./api";

/*
 * What the last import or conversation of this tab made (TC.25, TC.31), said above the workbench while its set is in
 * use: the new set's id, where it came from, its questions, and the notes the API wrote on the way (in amber).
 */

const W = BENCH.sets.status;

function Notes({ notes }: { notes: string[] }) {
  return notes.map((note) => (
    <span key={note} className="block text-warn">
      {note}
    </span>
  ));
}

export function SetsStatus({
  setId,
  imported,
  threadSet,
}: {
  /** The set in use: a line shows only while its set is the one in use. */
  setId: string | null;
  imported: Imported | null;
  threadSet: ThreadSetMade | null;
}) {
  const { name } = useTarget();
  return (
    <>
      {imported && imported.set.set === setId && (
        <p role="status" className="text-xs text-muted-foreground">
          {W.importedAs} <code className="font-mono">{imported.set.set}</code>
          {imported.imported_from.set && (
            <>
              {" "}
              {W.from} <code className="font-mono">{imported.imported_from.set}</code>
            </>
          )}
          {W.imported(imported.set.questions)}
          <Notes notes={imported.notes} />
        </p>
      )}
      {threadSet && threadSet.set.set === setId && (
        <p role="status" className="text-xs text-muted-foreground">
          {W.takenFrom} <code className="font-mono">{threadSet.source.thread_id}</code>
          {W.thread(threadSet.set.questions, threadSet.session.name, name)}
          <Notes notes={threadSet.notes} />
        </p>
      )}
    </>
  );
}
