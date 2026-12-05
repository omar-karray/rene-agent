import type { Metadata } from "next";
import { pageTitle } from "@/lib/brand";
import { fr } from "@/lib/i18n/fr";
import { SystemHealth } from "./system-health";

// Static metadata is prerendered in the default locale (French); the visible title follows the language switch.
export const metadata: Metadata = { title: pageTitle(fr.screens.etat.title) };

export default function EtatPage() {
  return <SystemHealth />;
}
