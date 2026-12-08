import { formatKey, type KeyType } from "@/lib/keys";
import { cn } from "@/lib/utils";

type Props = {
  type: KeyType;
  /** The object's own words on hover (a request's title, a theme's name), when the caller has them. */
  title?: string | null;
  className?: string;
} & (
  | { id: number; label?: undefined }
  /** A key as its own system wrote it: Plane's « CAD-17 », an account's « ACC-05 ». */
  | { label: string; id?: undefined }
);

/**
 * One object's typed key (lib/keys.ts: FB-382, REQ-34, TH-12, US-5, CAD-17, ACC-05, RUN-281) in its type's ink: IBM Plex
 * Mono, tabular figures, coloured by `data-key-type` (globals.css, light and dark). The way the product prints an
 * object's number, never a bare « #34 »: the PO can type what they read to René. Shared by the product and the console.
 */
export function ObjectKey({ type, id, label, title, className }: Props) {
  return (
    <span data-key-type={type} title={title ?? undefined} className={cn("font-mono tabular-nums", className)}>
      {id === undefined ? label : formatKey(type, id)}
    </span>
  );
}
