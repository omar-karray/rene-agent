import type { Metadata } from "next";
import { pageTitle } from "@/lib/brand";
import { fr } from "@/lib/i18n/fr";
import { Catalogue } from "./catalogue";

export const metadata: Metadata = { title: pageTitle(fr.screens.demandes.title) };

export default function Page() {
  return <Catalogue />;
}
