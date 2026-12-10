import type { Metadata } from "next";
import { Suspense } from "react";
import { BENCH } from "@/components/bench/dictionary";
import { SessionPage } from "./session-page";

export const metadata: Metadata = { title: `${BENCH.session.title} · Bench · Console` };
// The console's own top bar reads the path outside a Suspense boundary; on a route with an id in it that blocks the
// prerender, so this segment renders on request (the console's only dynamic route).
export const instant = false;

/**
 * A bench session's chat view (ADR-120): its id from the URL; a name is a label, never an address. The id is request
 * data, read inside a Suspense boundary (the app renders with `cacheComponents`).
 */
export default function SessionRoute({ params }: PageProps<"/console/bench/[id]">) {
  return (
    <Suspense fallback={<p className="text-sm text-muted-foreground">{BENCH.common.loading}</p>}>
      <Session params={params} />
    </Suspense>
  );
}

async function Session({ params }: { params: PageProps<"/console/bench/[id]">["params"] }) {
  const { id } = await params;
  const sessionId = Number(id);
  if (!Number.isInteger(sessionId) || sessionId <= 0) {
    return <p className="text-sm text-muted-foreground">{BENCH.session.notFound(id)}</p>;
  }
  return <SessionPage id={sessionId} />;
}
