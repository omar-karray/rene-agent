import type { Metadata } from "next";
import { pageTitle } from "@/lib/brand";
import { RankingTable } from "./ranking-table";

export const metadata: Metadata = { title: pageTitle("Priorisation") };

export default function Page() {
  return <RankingTable />;
}
