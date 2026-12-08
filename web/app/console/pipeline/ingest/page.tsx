import type { Metadata } from "next";
import { Suspense } from "react";
import { StagePage } from "../_components/stage-page";

export const metadata: Metadata = { title: "Ingest · Console" };

// The page reads `?tab=` (useSearchParams): its Suspense boundary keeps the rest of the console prerendered.
export default function Page() {
  return (
    <Suspense fallback={null}>
      <StagePage id="ingest" />
    </Suspense>
  );
}
