import type { Metadata } from "next";
import { Suspense } from "react";
import { BENCH } from "@/components/bench/dictionary";
import { BenchPage, type BenchLink } from "./bench-page";

export const metadata: Metadata = { title: `${BENCH.workbench.page.title} · Console` };

/**
 * The bench, one view (ADR-120, the old workbench's): the question sets' card on top of the workbench, and Results as a
 * tab. A link may open a session (`?session=12`: its set, the session in chat A), or Results (`?tab=results`, with
 * `sessions=12,15` or `a=12&b=15`). The query is request data, read inside a Suspense boundary (the app renders with
 * `cacheComponents`).
 */
export default function BenchRoute({ searchParams }: PageProps<"/console/bench">) {
  return (
    <Suspense fallback={<p className="text-sm text-muted-foreground">{BENCH.common.loading}</p>}>
      <Bench searchParams={searchParams} />
    </Suspense>
  );
}

const one = (value: string | string[] | undefined) => (typeof value === "string" ? value : undefined);
const id = (value: string | undefined) => {
  const n = Number(value);
  return Number.isInteger(n) && n > 0 ? n : null;
};

async function Bench({ searchParams }: { searchParams: PageProps<"/console/bench">["searchParams"] }) {
  const query = await searchParams;
  const sessions = (one(query.sessions) ?? "")
    .split(",")
    .map((s) => id(s.trim()))
    .filter((n): n is number => n !== null);
  const a = id(one(query.a));
  const b = id(one(query.b));
  const link: BenchLink = {
    session: id(one(query.session)),
    results: one(query.tab) === "results" || sessions.length > 0 || (a !== null && b !== null),
    sessions,
    sides: a !== null && b !== null ? { a, b } : null,
  };
  return <BenchPage key={JSON.stringify(link)} link={link} />;
}
