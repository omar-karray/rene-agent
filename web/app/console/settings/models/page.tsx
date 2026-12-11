import type { Metadata } from "next";
import { ModelsPage } from "@/components/kit/console/models";
import { RENE_HOST_WORDS } from "../rene";

export const metadata: Metadata = { title: "Models · Settings · Console" };

/** Settings → Models: the console kit's catalog page (ADR-121), in René's words for a model's scope. */
export default function ModelsSettingsPage() {
  return <ModelsPage words={RENE_HOST_WORDS} />;
}
