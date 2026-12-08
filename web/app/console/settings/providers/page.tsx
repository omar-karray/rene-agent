import type { Metadata } from "next";
import { ProvidersSettings } from "./providers-settings";

export const metadata: Metadata = { title: "Providers · Settings · Console" };

export default function ProvidersSettingsPage() {
  return <ProvidersSettings />;
}
