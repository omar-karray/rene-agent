import type { Metadata } from "next";
import { ModelCatalog } from "./model-catalog";

export const metadata: Metadata = { title: "Models · Settings · Console" };

export default function ModelsSettingsPage() {
  return <ModelCatalog />;
}
