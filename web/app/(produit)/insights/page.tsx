import type { Metadata } from "next";
import { ThemeList } from "./theme-list";

export const metadata: Metadata = { title: "Insights · PO Copilot" };

export default function Page() {
  return <ThemeList />;
}
