import type { Metadata } from "next";
import { pageTitle } from "@/lib/brand";
import { fr } from "@/lib/i18n/fr";
import { FluxScreen } from "./flux-screen";

export const metadata: Metadata = { title: pageTitle(fr.screens.flux.title) };

export default function Page() {
  return <FluxScreen />;
}
