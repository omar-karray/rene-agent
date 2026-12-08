import type { Metadata } from "next";
import { ModelsSettings } from "./models-settings";

export const metadata: Metadata = { title: "Models · Settings · Console" };

export default function ModelsSettingsPage() {
  return <ModelsSettings />;
}
