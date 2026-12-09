"use client";

import { ObjectKey } from "@/components/object-key";
import type { RecordType } from "@/lib/assistant";
import { useRefTitle } from "./catalog";

/**
 * An object's key with its title on hover, read from the catalogue the chat chips use (`useRefTitle`: a request's
 * title, a theme's name). For a place that shows the key without the words beside it.
 */
export function TitledKey({ type, id, className }: { type: RecordType; id: number; className?: string }) {
  const title = useRefTitle({ type, id });
  return <ObjectKey type={type} id={id} title={title} className={className} />;
}
