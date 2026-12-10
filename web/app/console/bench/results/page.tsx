import type { Metadata } from "next";
import { Suspense } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { BENCH } from "@/components/bench/dictionary";
import { ResultsPage } from "./results-page";

export const metadata: Metadata = { title: `${BENCH.results.title} · Bench · Console` };

/** Results (`/console/bench/results?sessions=7,9`, `?a=7&b=9`): the page reads its URL, so it renders in a Suspense
 * boundary. */
export default function ResultsRoute() {
  return (
    <Suspense fallback={<Skeleton className="h-64" />}>
      <ResultsPage />
    </Suspense>
  );
}
