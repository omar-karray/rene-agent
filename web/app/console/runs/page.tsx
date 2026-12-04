import type { Metadata } from "next";
import { Suspense } from "react";
import { RunsPage } from "./runs-page";

export const metadata: Metadata = { title: "Runs · Console" };

// The page reads `?tab=` (useSearchParams): its Suspense boundary keeps the rest of the console prerendered.
export default function Page() {
  return (
    <Suspense fallback={null}>
      <RunsPage />
    </Suspense>
  );
}
