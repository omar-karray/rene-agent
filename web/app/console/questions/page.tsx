import type { Metadata } from "next";
import { QuestionsPage } from "./questions-page";

export const metadata: Metadata = { title: "Assistant workbench · Console" };

// One view: the question sets' card on top of the workbench (an older `?tab=` link lands here too).
export default function QuestionsRoute() {
  return <QuestionsPage />;
}
