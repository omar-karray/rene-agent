import type { Metadata } from "next";
import { pageTitle } from "@/lib/brand";
import { fr } from "@/lib/i18n/fr";
import { StoriesScreen } from "./stories-screen";

export const metadata: Metadata = { title: pageTitle(fr.screens.stories.title) };

export default function Page() {
  return <StoriesScreen />;
}
