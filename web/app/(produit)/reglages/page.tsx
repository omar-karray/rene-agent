import type { Metadata } from "next";
import { pageTitle } from "@/lib/brand";
import { fr } from "@/lib/i18n/fr";
import { Settings } from "./settings";

export const metadata: Metadata = { title: pageTitle(fr.screens.reglages.title) };

export default function Page() {
  return <Settings />;
}
