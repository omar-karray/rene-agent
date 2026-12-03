import type { Metadata } from "next";
import { DocsBrowser } from "./docs-browser";

export const metadata: Metadata = { title: "Plan & docs · Console" };

export default function DocsPage() {
  return <DocsBrowser />;
}
