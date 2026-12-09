import type { Metadata } from "next";
import { pageTitle } from "@/lib/brand";
import { fr } from "@/lib/i18n/fr";
import { AnalyseScreen } from "./analyse-screen";

export const metadata: Metadata = { title: pageTitle(fr.screens.analyse.title) };

export default function Page() {
  return <AnalyseScreen />;
}
