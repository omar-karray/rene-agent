import type { Metadata } from "next";
import { pageTitle } from "@/lib/brand";
import { StoriesScreen } from "./stories-screen";

export const metadata: Metadata = { title: pageTitle("User stories") };

export default function Page() {
  return <StoriesScreen />;
}
