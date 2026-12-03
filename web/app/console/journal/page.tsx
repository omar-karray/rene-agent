import type { Metadata } from "next";
import { Journal } from "./journal";

export const metadata: Metadata = { title: "Journal · Console" };

export default function JournalPage() {
  return <Journal />;
}
