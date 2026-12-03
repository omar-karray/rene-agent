import type { Metadata } from "next";
import { StoryEditor } from "./story-editor";

export const metadata: Metadata = { title: "User stories · PO Copilot" };

export default function Page() {
  return <StoryEditor />;
}
