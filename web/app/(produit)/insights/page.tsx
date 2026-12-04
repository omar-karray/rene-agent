import type { Metadata } from "next";
import { pageTitle } from "@/lib/brand";
import { ThemeList } from "./theme-list";

export const metadata: Metadata = { title: pageTitle("Insights") };

export default function Page() {
  return <ThemeList />;
}
