import type { Metadata } from "next";
import { BENCH } from "@/components/bench/dictionary";
import { SetsWithRene } from "./sets-with-rene";

export const metadata: Metadata = { title: `${BENCH.sets.title} · Bench · Console` };

/** The bench's question sets (ADR-120): the list, the generator, import, a conversation taken as a set, the edits. */
export default function SetsRoute() {
  return <SetsWithRene />;
}
