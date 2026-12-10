import Link from "next/link";
import { BENCH } from "../dictionary";
import type { Imported, ThreadSetMade } from "./api";

const W = BENCH.sets.notice;

function Notes({ notes }: { notes: string[] }) {
  return (
    <>
      {notes.map((note) => (
        <span key={note} className="block text-warn">
          {note}
        </span>
      ))}
    </>
  );
}

/** What the last import wrote, and what it changed on the way (the API's short notes). */
export function ImportNotice({ imported }: { imported: Imported }) {
  return (
    <p role="status" className="text-xs text-muted-foreground">
      {W.imported(imported.set.set, imported.imported_from.set ?? null, imported.set.questions)}
      <Notes notes={imported.notes} />
    </p>
  );
}

/** What the last « From a conversation » made: the set, and its recorded session, one click away. */
export function ThreadNotice({ made }: { made: ThreadSetMade }) {
  return (
    <p role="status" className="text-xs text-muted-foreground">
      {W.thread(made.source.thread_id, made.set.questions)}{" "}
      <Link href={`/console/bench/${made.session.id}`} className="font-medium text-foreground underline-offset-2 hover:underline">
        {W.openSession(made.session.name)}
      </Link>
      <Notes notes={made.notes} />
    </p>
  );
}
