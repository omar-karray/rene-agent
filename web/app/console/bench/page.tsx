import type { Metadata } from "next";
import { Suspense } from "react";
import { BENCH } from "@/components/bench/dictionary";
import { SessionsPage } from "@/components/bench/sessions/sessions-page";

export const metadata: Metadata = { title: `${BENCH.sessions.title} · Bench · Console` };

/**
 * The bench's sessions (ADR-120): the table, its filters, « New session ». `?new=<set>` (a set row's « New session »)
 * opens the dialog with that set picked. The query is request data, read inside a Suspense boundary (the app renders
 * with `cacheComponents`).
 */
export default function SessionsRoute({ searchParams }: PageProps<"/console/bench">) {
  return (
    <Suspense fallback={<p className="text-sm text-muted-foreground">{BENCH.common.loading}</p>}>
      <Sessions searchParams={searchParams} />
    </Suspense>
  );
}

async function Sessions({ searchParams }: { searchParams: PageProps<"/console/bench">["searchParams"] }) {
  const { new: wanted } = await searchParams;
  const initialSet = typeof wanted === "string" && wanted !== "" ? wanted : null;
  return <SessionsPage key={initialSet ?? ""} initialSet={initialSet} />;
}
