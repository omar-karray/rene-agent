import type { Metadata } from "next";
import { StoriesScreen } from "./stories-screen";

export const metadata: Metadata = { title: "User stories · PO Copilot" };

export default function Page() {
  return <StoriesScreen />;
}
