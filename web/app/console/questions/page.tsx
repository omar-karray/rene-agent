import type { Metadata } from "next";
import { QuestionsPage } from "./questions-page";

export const metadata: Metadata = { title: "Question generator · Console" };

// One view: the generator's card on top of the workbench (an older `?tab=` link lands here too).
export default function QuestionsRoute() {
  return <QuestionsPage />;
}
