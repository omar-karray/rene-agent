import type { Metadata } from "next";
import { Suspense } from "react";
import { PromptsPage } from "./prompts-page";

export const metadata: Metadata = { title: "Prompts · Console" };

// The page reads `?name=` (useSearchParams): its Suspense boundary keeps the rest of the console prerendered.
export default function Page() {
  return (
    <Suspense fallback={null}>
      <PromptsPage />
    </Suspense>
  );
}
