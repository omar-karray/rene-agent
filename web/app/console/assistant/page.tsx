import type { Metadata } from "next";
import { AssistantBench } from "./bench";

export const metadata: Metadata = { title: "Assistant · Console" };

export default function AssistantPage() {
  return <AssistantBench />;
}
