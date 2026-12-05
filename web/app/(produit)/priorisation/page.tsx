import type { Metadata } from "next";
import { pageTitle } from "@/lib/brand";
import { fr } from "@/lib/i18n/fr";
import { PriorisationScreen } from "./priorisation-screen";

export const metadata: Metadata = { title: pageTitle(fr.screens.priorisation.title) };

export default function Page() {
  return <PriorisationScreen />;
}
